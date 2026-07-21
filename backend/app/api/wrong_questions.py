#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI助教系统 - 错题本API
"""

from fastapi import APIRouter, HTTPException, status, Depends, Query
from pydantic import BaseModel
from typing import List, Optional
import sqlalchemy as sa
from datetime import datetime
import openai
import logging

from app.core.database import (
    database, wrong_questions_table, users_table, assignments_table,
    assignment_submissions_table, class_students_table, classes_table
)
from app.models.schemas import (
    WrongQuestionCreate, WrongQuestionResponse, ResponseModel
)
from app.utils.security import get_current_user_id, get_current_user_with_role, SecurityLogger

logger = logging.getLogger(__name__)

router = APIRouter()


class MasteredRequest(BaseModel):
    mastered: bool = True


@router.get("/stats", response_model=ResponseModel, summary="获取错题统计")
async def get_wrong_questions_stats(
    current_user_id: int = Depends(get_current_user_id)
):
    """获取学生错题统计信息"""
    try:
        # 获取错题总数
        total_query = wrong_questions_table.select().where(
            wrong_questions_table.c.student_id == current_user_id
        ).with_only_columns([sa.func.count()])
        total_count = await database.fetch_val(total_query) or 0
        
        # 获取已掌握错题数
        mastered_query = wrong_questions_table.select().where(
            sa.and_(
                wrong_questions_table.c.student_id == current_user_id,
                wrong_questions_table.c.mastered == True
            )
        ).with_only_columns([sa.func.count()])
        mastered_count = await database.fetch_val(mastered_query) or 0
        
        # 获取未掌握错题数
        unmastered_count = total_count - mastered_count
        
        # 获取错误类型分布
        error_types_query = sa.text("""
            SELECT error_type, COUNT(*) as count
            FROM wrong_questions 
            WHERE student_id = :student_id
            GROUP BY error_type
        """)
        error_types = await database.fetch_all(error_types_query, {"student_id": current_user_id})
        
        return ResponseModel(
            success=True,
            message="获取错题统计成功",
            data={
                "total_count": total_count,
                "mastered_count": mastered_count,
                "unmastered_count": unmastered_count,
                "mastery_rate": round((mastered_count / total_count * 100) if total_count > 0 else 0, 1),
                "error_types": [{"type": row["error_type"], "count": row["count"]} for row in error_types]
            }
        )
        
    except (sa.exc.OperationalError, AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取错题统计失败: {str(e)}"
        )


@router.get("/my-questions", response_model=ResponseModel, summary="获取我的错题列表")
async def get_my_wrong_questions(
    page: int = Query(1, ge=1, description="页码"),
    limit: int = Query(10, ge=1, le=100, description="每页数量"),
    error_type: Optional[str] = Query(None, description="错误类型筛选"),
    mastered: Optional[bool] = Query(None, description="掌握状态筛选"),
    current_user_id: int = Depends(get_current_user_id)
):
    """获取学生的错题列表"""
    try:
        # 构建查询条件
        conditions = [wrong_questions_table.c.student_id == current_user_id]
        
        if error_type:
            conditions.append(wrong_questions_table.c.error_type == error_type)
        
        if mastered is not None:
            conditions.append(wrong_questions_table.c.mastered == mastered)
        
        # 获取总数
        count_query = wrong_questions_table.select().where(
            sa.and_(*conditions)
        ).with_only_columns([sa.func.count()])
        total = await database.fetch_val(count_query) or 0
        
        # 获取分页数据
        offset = (page - 1) * limit
        query = wrong_questions_table.select().where(
            sa.and_(*conditions)
        ).order_by(wrong_questions_table.c.created_at.desc()).offset(offset).limit(limit)
        
        questions = await database.fetch_all(query)
        
        return ResponseModel(
            success=True,
            message="获取错题列表成功",
            data={
                "questions": [dict(q) for q in questions],
                "total": total,
                "page": page,
                "limit": limit,
                "pages": (total + limit - 1) // limit
            }
        )
        
    except (sa.exc.OperationalError, AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取错题列表失败: {str(e)}"
        )


@router.post("/", response_model=ResponseModel, summary="添加错题")
async def add_wrong_question(
    question_data: WrongQuestionCreate,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    添加错题到错题本
    
    - **question_content**: 题目内容
    - **correct_answer**: 正确答案
    - **student_answer**: 学生答案
    - **error_type**: 错误类型
    - **knowledge_point**: 知识点
    - **difficulty_level**: 难度等级
    - **assignment_id**: 关联作业ID（可选）
    """
    try:
        # 学生只能添加自己的错题
        if current_user.role == "student":
            student_id = current_user.id
        else:
            # 教师可以为学生添加错题（需要指定学生ID）
            student_id = question_data.student_id
            if not student_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="教师添加错题必须指定 student_id"
                )
        
        # AI分析错题（可选）
        ai_analysis = ""
        if question_data.question_content and question_data.student_answer:
            try:
                from app.api.ai_service import AIService
                ai = AIService()
                
                prompt = f"""分析这道错题：
题目：{question_data.question_content}
正确答案：{question_data.correct_answer or '未提供'}
学生答案：{question_data.student_answer}
知识点：{question_data.knowledge_point or '未指定'}

请分析：
1. 错误原因
2. 知识点掌握情况
3. 改进建议
4. 相关练习推荐"""
                
                messages = [
                    {"role": "system", "content": "你是一个专业的学习分析师，擅长分析学生的错题并提供针对性建议。"},
                    {"role": "user", "content": prompt}
                ]
                
                response = await ai.call_deepseek_api(messages)
                ai_analysis = response["choices"][0]["message"]["content"]
                
            except (openai.OpenAIError, KeyError, IndexError, TypeError, AttributeError) as e:
                print(f"AI分析失败: {str(e)}")
                ai_analysis = "AI分析暂时不可用"
        
        # 添加错题记录
        insert_query = wrong_questions_table.insert().values(
            student_id=student_id,
            assignment_id=question_data.assignment_id,
            question_content=question_data.question_content,
            correct_answer=question_data.correct_answer,
            student_answer=question_data.student_answer,
            error_type=question_data.error_type,
            ai_analysis=ai_analysis,
            knowledge_point=question_data.knowledge_point,
            difficulty_level=question_data.difficulty_level.value if question_data.difficulty_level else "medium",
            mastered=False
        )
        
        question_id = await database.execute(insert_query)
        
        # 记录日志
        SecurityLogger.log_api_access(current_user.id, "/api/wrong-questions/", "POST")
        
        return ResponseModel(
            success=True,
            message="错题添加成功",
            data={
                "question_id": question_id,
                "ai_analysis": ai_analysis
            }
        )
        
    except HTTPException:
        raise
    except (sa.exc.IntegrityError, sa.exc.OperationalError, AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"添加错题失败: {str(e)}"
        )


@router.get("/", response_model=List[WrongQuestionResponse], summary="获取错题列表")
async def get_wrong_questions(
    student_id: Optional[int] = Query(None, description="学生ID（教师可查看指定学生）"),
    knowledge_point: Optional[str] = Query(None, description="知识点过滤"),
    difficulty_level: Optional[str] = Query(None, description="难度过滤"),
    mastered: Optional[bool] = Query(None, description="是否已掌握过滤"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    获取错题列表
    
    - 学生：获取自己的错题
    - 教师：可以查看指定学生的错题
    """
    try:
        # 确定要查询的学生ID
        if current_user.role == "student":
            target_student_id = current_user.id
        else:
            # 教师角色
            if student_id:
                target_student_id = student_id
                # 权限检查：确认该学生在当前教师的班级中
                permission_query = (
                    sa.select(class_students_table.c.student_id)
                    .select_from(
                        class_students_table.join(
                            classes_table,
                            class_students_table.c.class_id == classes_table.c.id
                        )
                    )
                    .where(class_students_table.c.student_id == target_student_id)
                    .where(classes_table.c.teacher_id == current_user.id)
                    .where(classes_table.c.is_active == True)
                )
                has_permission = await database.fetch_one(permission_query)
                if not has_permission:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="无权查看该学生的错题：学生不在您的班级"
                    )
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="教师需要指定学生ID"
                )
        
        # 构建查询条件
        query_conditions = [wrong_questions_table.c.student_id == target_student_id]
        
        if knowledge_point:
            query_conditions.append(
                wrong_questions_table.c.knowledge_point.like(f"%{knowledge_point}%")
            )
        
        if difficulty_level:
            query_conditions.append(
                wrong_questions_table.c.difficulty_level == difficulty_level
            )
        
        if mastered is not None:
            query_conditions.append(wrong_questions_table.c.mastered == mastered)
        
        # 分页查询
        offset = (page - 1) * page_size
        
        query = wrong_questions_table.select().where(
            sa.and_(*query_conditions)
        ).order_by(wrong_questions_table.c.created_at.desc()).offset(offset).limit(page_size)
        
        questions = await database.fetch_all(query)
        
        # 转换为响应格式
        result = []
        for q in questions:
            result.append(WrongQuestionResponse(
                id=q.id,
                student_id=q.student_id,
                assignment_id=q.assignment_id,
                question_content=q.question_content,
                correct_answer=q.correct_answer,
                student_answer=q.student_answer,
                error_type=q.error_type,
                ai_analysis=q.ai_analysis,
                knowledge_point=q.knowledge_point,
                difficulty_level=q.difficulty_level,
                created_at=q.created_at,
                mastered=q.mastered
            ))
        
        return result
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取错题列表失败: {str(e)}"
        )


@router.put("/{question_id}/master", response_model=ResponseModel, summary="标记错题掌握状态")
async def mark_question_mastered(
    question_id: int,
    request: MasteredRequest,
    current_user: dict = Depends(get_current_user_with_role)
):
    """标记错题为已掌握或未掌握"""
    try:
        # 查询错题
        query = wrong_questions_table.select().where(wrong_questions_table.c.id == question_id)
        question = await database.fetch_one(query)

        if not question:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="错题不存在"
            )

        # 权限检查
        if current_user.role == "student" and question.student_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只能标记自己的错题"
            )

        # 更新掌握状态
        update_query = wrong_questions_table.update().where(
            wrong_questions_table.c.id == question_id
        ).values(mastered=request.mastered)

        await database.execute(update_query)

        status_text = "掌握" if request.mastered else "未掌握"
        return ResponseModel(
            success=True,
            message=f"错题已标记为{status_text}",
            data={"question_id": question_id, "mastered": request.mastered}
        )
        
    except HTTPException:
        raise
    except (sa.exc.IntegrityError, sa.exc.OperationalError, AttributeError, TypeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"标记错题失败: {str(e)}"
        )


@router.delete("/{question_id}", response_model=ResponseModel, summary="删除错题")
async def delete_wrong_question(
    question_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """删除错题"""
    try:
        # 查询错题
        query = wrong_questions_table.select().where(wrong_questions_table.c.id == question_id)
        question = await database.fetch_one(query)
        
        if not question:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="错题不存在"
            )
        
        # 权限检查
        if current_user.role == "student" and question.student_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只能删除自己的错题"
            )
        
        # 删除错题
        delete_query = wrong_questions_table.delete().where(
            wrong_questions_table.c.id == question_id
        )
        
        await database.execute(delete_query)
        
        return ResponseModel(
            success=True,
            message="错题删除成功",
            data={"question_id": question_id}
        )
        
    except HTTPException:
        raise
    except (sa.exc.IntegrityError, sa.exc.OperationalError, AttributeError, TypeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"删除错题失败: {str(e)}"
        )


@router.get("/statistics", summary="获取错题统计")
async def get_wrong_questions_statistics(
    student_id: Optional[int] = Query(None, description="学生ID（教师可查看指定学生）"),
    current_user: dict = Depends(get_current_user_with_role)
):
    """获取错题统计信息"""
    try:
        # 确定要查询的学生ID
        if current_user.role == "student":
            target_student_id = current_user.id
        else:
            if student_id:
                target_student_id = student_id
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="教师需要指定学生ID"
                )
        
        # 获取总错题数
        total_query = sa.select(sa.func.count()).select_from(wrong_questions_table).where(
            wrong_questions_table.c.student_id == target_student_id
        )
        total_count = await database.fetch_val(total_query)
        
        # 获取已掌握错题数
        mastered_query = sa.select(sa.func.count()).select_from(wrong_questions_table).where(
            sa.and_(
                wrong_questions_table.c.student_id == target_student_id,
                wrong_questions_table.c.mastered == True
            )
        )
        mastered_count = await database.fetch_val(mastered_query)
        
        # 按知识点统计
        knowledge_stats_query = sa.select(
            wrong_questions_table.c.knowledge_point,
            sa.func.count().label('count'),
            sa.func.sum(sa.case((wrong_questions_table.c.mastered == True, 1), else_=0)).label('mastered_count')
        ).where(
            sa.and_(
                wrong_questions_table.c.student_id == target_student_id,
                wrong_questions_table.c.knowledge_point.isnot(None)
            )
        ).group_by(wrong_questions_table.c.knowledge_point).order_by(sa.desc('count'))
        
        knowledge_stats = await database.fetch_all(knowledge_stats_query)
        
        # 按难度统计
        difficulty_stats_query = sa.select(
            wrong_questions_table.c.difficulty_level,
            sa.func.count().label('count'),
            sa.func.sum(sa.case((wrong_questions_table.c.mastered == True, 1), else_=0)).label('mastered_count')
        ).where(
            wrong_questions_table.c.student_id == target_student_id
        ).group_by(wrong_questions_table.c.difficulty_level)
        
        difficulty_stats = await database.fetch_all(difficulty_stats_query)
        
        # 按错误类型统计
        error_type_stats_query = sa.select(
            wrong_questions_table.c.error_type,
            sa.func.count().label('count')
        ).where(
            sa.and_(
                wrong_questions_table.c.student_id == target_student_id,
                wrong_questions_table.c.error_type.isnot(None)
            )
        ).group_by(wrong_questions_table.c.error_type).order_by(sa.desc('count'))
        
        error_type_stats = await database.fetch_all(error_type_stats_query)
        
        return ResponseModel(
            success=True,
            message="获取错题统计成功",
            data={
                "overview": {
                    "total_questions": total_count or 0,
                    "mastered_questions": mastered_count or 0,
                    "pending_questions": (total_count or 0) - (mastered_count or 0),
                    "mastery_rate": round((mastered_count or 0) / (total_count or 1) * 100, 2)
                },
                "knowledge_points": [
                    {
                        "knowledge_point": stat.knowledge_point,
                        "total_count": stat.count,
                        "mastered_count": stat.mastered_count or 0,
                        "mastery_rate": round((stat.mastered_count or 0) / stat.count * 100, 2)
                    }
                    for stat in knowledge_stats
                ],
                "difficulty_levels": [
                    {
                        "difficulty": stat.difficulty_level,
                        "total_count": stat.count,
                        "mastered_count": stat.mastered_count or 0,
                        "mastery_rate": round((stat.mastered_count or 0) / stat.count * 100, 2)
                    }
                    for stat in difficulty_stats
                ],
                "error_types": [
                    {
                        "error_type": stat.error_type,
                        "count": stat.count
                    }
                    for stat in error_type_stats
                ]
            }
        )
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError, TypeError, ValueError, ZeroDivisionError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取错题统计失败: {str(e)}"
        )


@router.post("/ai-practice", summary="AI智能练习推荐")
async def ai_practice_recommendation(
    knowledge_point: str,
    difficulty_level: str = "medium",
    count: int = 5,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    基于错题知识点推荐练习题
    
    - **knowledge_point**: 知识点
    - **difficulty_level**: 难度等级
    - **count**: 推荐题目数量
    """
    try:
        # 获取该知识点的错题信息
        error_pattern_query = wrong_questions_table.select().where(
            sa.and_(
                wrong_questions_table.c.student_id == current_user.id if current_user.role == "student" else True,
                wrong_questions_table.c.knowledge_point.like(f"%{knowledge_point}%"),
                wrong_questions_table.c.mastered == False
            )
        ).limit(5)
        
        error_patterns = await database.fetch_all(error_pattern_query)
        
        # 使用AI生成针对性练习
        from app.api.ai_service import AIService
        ai = AIService()
        
        error_analysis = "\n".join([
            f"错误案例：{ep.question_content[:100]}... 学生答案：{ep.student_answer} 错误类型：{ep.error_type}"
            for ep in error_patterns[:3]
        ]) if error_patterns else "暂无具体错误模式"
        
        prompt = f"""基于学生在"{knowledge_point}"知识点的错误情况，生成{count}道针对性练习题。

学生错误模式分析：
{error_analysis}

要求：
1. 难度等级：{difficulty_level}
2. 针对常见错误设计题目
3. 提供详细解析
4. 包含易错提醒

请按以下格式输出：

题目1：[题目内容]
选项：A. xxx B. xxx C. xxx D. xxx（如果是选择题）
答案：[正确答案]
解析：[详细解析]
易错提醒：[常见错误及避免方法]

题目2：...
"""
        
        messages = [
            {"role": "system", "content": "你是一个专业的题目设计师，擅长根据学生的错误模式设计针对性练习题。"},
            {"role": "user", "content": prompt}
        ]
        
        response = await ai.call_deepseek_api(messages)
        practice_questions = response["choices"][0]["message"]["content"]
        
        return ResponseModel(
            success=True,
            message="AI练习推荐生成成功",
            data={
                "knowledge_point": knowledge_point,
                "difficulty_level": difficulty_level,
                "error_patterns_count": len(error_patterns),
                "practice_questions": practice_questions,
                "generated_at": datetime.now().isoformat()
            }
        )
        
    except HTTPException:
        raise
    except (openai.OpenAIError, KeyError, IndexError, TypeError, AttributeError, sa.exc.OperationalError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"AI练习推荐失败: {str(e)}"
        )