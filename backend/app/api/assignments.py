#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI助教系统 - 作业管理API
"""

from fastapi import APIRouter, HTTPException, status, Depends, Query, UploadFile, File
from pydantic import BaseModel
from typing import List, Optional
import sqlalchemy as sa
from datetime import datetime, timedelta
import logging
import openai

logger = logging.getLogger(__name__)

from app.core.database import (
    database, assignments_table, assignment_submissions_table,
    classes_table, users_table, class_students_table,
    assignment_question_submissions_table, courses_table
)
from app.models.schemas import (
    AssignmentCreate, AssignmentUpdate, AssignmentResponse,
    SubmissionCreate, SubmissionUpdate, SubmissionResponse,
    ResponseModel
)
from app.utils.security import get_current_user_id, get_current_user_with_role, check_class_permission, SecurityLogger
from app.api.ai_service import ai_service

router = APIRouter()


@router.post("/", response_model=AssignmentResponse, summary="创建作业")
async def create_assignment(
    assignment_data: AssignmentCreate,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    创建新作业（仅班级教师可用）
    
    - **class_id**: 班级ID
    - **title**: 作业标题
    - **description**: 作业描述
    - **assignment_type**: 作业类型（homework/quiz/project/exam）
    - **difficulty_level**: 难度等级（easy/medium/hard）
    - **total_score**: 总分
    - **due_date**: 截止时间
    """
    try:
        # 检查班级权限（需要教师权限）
        await check_class_permission(assignment_data.class_id, current_user, require_teacher=True)
        
        # 创建作业
        insert_query = assignments_table.insert().values(
            teacher_id=current_user.id,
            class_id=assignment_data.class_id,
            course_id=assignment_data.course_id,
            title=assignment_data.title,
            description=assignment_data.description,
            assignment_type=assignment_data.assignment_type.value,
            difficulty_level=assignment_data.difficulty_level.value,
            total_score=assignment_data.total_score,
            due_date=assignment_data.due_date,
            is_published=False,  # 默认未发布
            auto_grade=False
        )
        
        assignment_id = await database.execute(insert_query)
        
        # 记录日志
        SecurityLogger.log_api_access(current_user.id, f"/api/assignments/", "POST")
        
        # 返回创建的作业信息
        query = assignments_table.select().where(assignments_table.c.id == assignment_id)
        created_assignment = await database.fetch_one(query)
        
        # 获取班级名称
        class_query = classes_table.select().where(classes_table.c.id == created_assignment.class_id)
        class_info = await database.fetch_one(class_query)
        class_name = class_info.class_name if class_info else None

        # 获取课程名称
        course_name = None
        if created_assignment.course_id:
            course_query = courses_table.select().where(courses_table.c.id == created_assignment.course_id)
            course_info = await database.fetch_one(course_query)
            course_name = course_info.course_name if course_info else None

        return AssignmentResponse(
            id=created_assignment.id,
            teacher_id=created_assignment.teacher_id,
            class_id=created_assignment.class_id,
            course_id=created_assignment.course_id,
            course_name=course_name,
            class_name=class_name,
            title=created_assignment.title,
            description=created_assignment.description,
            assignment_type=created_assignment.assignment_type,
            difficulty_level=created_assignment.difficulty_level,
            total_score=created_assignment.total_score,
            due_date=created_assignment.due_date,
            created_at=created_assignment.created_at,
            is_published=created_assignment.is_published,
            auto_grade=created_assignment.auto_grade,
            submission_count=0
        )
        
    except HTTPException:
        raise
    except (sa.exc.IntegrityError, sa.exc.OperationalError, ValueError, AttributeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"创建作业失败: {str(e)}"
        )


@router.get("/", response_model=List[AssignmentResponse], summary="获取作业列表")
async def get_assignments(
    class_id: Optional[int] = Query(None, description="班级ID过滤"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    assignment_type: Optional[str] = Query(None, description="作业类型过滤"),
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    获取作业列表
    
    - 教师：返回自己创建的作业
    - 学生：返回已发布的作业（仅限加入的班级）
    """
    try:
        offset = (page - 1) * page_size
        
        if current_user.role == "teacher":
            # 教师查看自己创建的作业
            base_query = assignments_table.select().where(
                assignments_table.c.teacher_id == current_user.id
            )
            
            if class_id:
                # 检查班级权限
                await check_class_permission(class_id, current_user, require_teacher=True)
                base_query = base_query.where(assignments_table.c.class_id == class_id)
            
        else:
            # 学生查看已发布的作业（仅限加入的班级）
            if class_id:
                # 检查班级权限
                await check_class_permission(class_id, current_user)
                base_query = assignments_table.select().where(
                    sa.and_(
                        assignments_table.c.class_id == class_id,
                        assignments_table.c.is_published == True
                    )
                )
            else:
                # 获取学生加入的所有班级的作业
                student_classes_subquery = sa.select(
                    class_students_table.c.class_id
                ).where(
                    sa.and_(
                        class_students_table.c.student_id == current_user.id,
                        class_students_table.c.is_active == True
                    )
                )
                
                base_query = assignments_table.select().where(
                    sa.and_(
                        assignments_table.c.class_id.in_(student_classes_subquery),
                        assignments_table.c.is_published == True
                    )
                )
        
        # 添加类型过滤
        if assignment_type:
            base_query = base_query.where(assignments_table.c.assignment_type == assignment_type)
        
        # 获取分页数据
        query = base_query.order_by(assignments_table.c.created_at.desc()).offset(offset).limit(page_size)
        assignments = await database.fetch_all(query)
        
        # 构建响应数据
        assignment_list = []
        for assignment in assignments:
            # 获取提交数量
            submission_count_query = sa.select(sa.func.count()).select_from(
                assignment_submissions_table
            ).where(assignment_submissions_table.c.assignment_id == assignment.id)
            submission_count = await database.fetch_val(submission_count_query)
            
            # 获取班级名称
            class_query = classes_table.select().where(classes_table.c.id == assignment.class_id)
            class_info = await database.fetch_one(class_query)
            class_name = class_info.class_name if class_info else None

            # 获取课程名称
            course_name = None
            if assignment.course_id:
                course_query = courses_table.select().where(courses_table.c.id == assignment.course_id)
                course_info = await database.fetch_one(course_query)
                course_name = course_info.course_name if course_info else None

            assignment_list.append(AssignmentResponse(
                id=assignment.id,
                teacher_id=assignment.teacher_id,
                class_id=assignment.class_id,
                course_id=assignment.course_id,
                course_name=course_name,
                class_name=class_name,
                title=assignment.title,
                description=assignment.description,
                assignment_type=assignment.assignment_type,
                difficulty_level=assignment.difficulty_level,
                total_score=assignment.total_score,
                due_date=assignment.due_date,
                created_at=assignment.created_at,
                is_published=assignment.is_published,
                auto_grade=assignment.auto_grade,
                submission_count=submission_count,
                questions_content=assignment.questions_content,
                assignment_source=assignment.assignment_source,
            ))

        return assignment_list

    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取作业列表失败: {str(e)}"
        )


@router.get("/my-assignments", response_model=List[AssignmentResponse], summary="获取我的作业列表")
async def get_my_assignments(
    current_user: dict = Depends(get_current_user_with_role)
):
    """获取学生可见的作业列表"""
    try:
        # 检查用户权限
        if current_user.role != "student":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只有学生可以查看自己的作业"
            )
        
        # 获取学生加入的所有班级的作业
        student_classes_subquery = sa.select(
            class_students_table.c.class_id
        ).where(
            sa.and_(
                class_students_table.c.student_id == current_user.id,
                class_students_table.c.is_active == True
            )
        )
        
        base_query = assignments_table.select().where(
            sa.and_(
                assignments_table.c.class_id.in_(student_classes_subquery),
                assignments_table.c.is_published == True
            )
        )
        
        assignments = await database.fetch_all(
            base_query.order_by(assignments_table.c.due_date.asc())
        )
        
        # 构建响应数据，包含提交状态
        assignment_list = []
        for assignment in assignments:
            # 检查是否已提交
            submission_query = assignment_submissions_table.select().where(
                sa.and_(
                    assignment_submissions_table.c.assignment_id == assignment.id,
                    assignment_submissions_table.c.student_id == current_user.id
                )
            )
            submission = await database.fetch_one(submission_query)
            
            # 获取班级名称
            class_query = classes_table.select().where(classes_table.c.id == assignment.class_id)
            class_info = await database.fetch_one(class_query)
            class_name = class_info.class_name if class_info else None

            # 获取课程名称
            course_name = None
            if assignment.course_id:
                course_query = courses_table.select().where(courses_table.c.id == assignment.course_id)
                course_info = await database.fetch_one(course_query)
                course_name = course_info.course_name if course_info else None

            # 解析嵌入的题目
            parsed_questions = None
            if assignment.questions_content:
                import json
                try:
                    content = assignment.questions_content
                    if isinstance(content, str):
                        data = json.loads(content)
                    else:
                        data = content
                    parsed_questions = data if isinstance(data, list) else data.get("questions", [])
                except (json.JSONDecodeError, AttributeError):
                    parsed_questions = None

            assignment_list.append(AssignmentResponse(
                id=assignment.id,
                teacher_id=assignment.teacher_id,
                class_id=assignment.class_id,
                course_id=assignment.course_id,
                course_name=course_name,
                class_name=class_name,
                title=assignment.title,
                description=assignment.description,
                assignment_type=assignment.assignment_type,
                difficulty_level=assignment.difficulty_level,
                total_score=assignment.total_score,
                due_date=assignment.due_date,
                created_at=assignment.created_at,
                is_published=assignment.is_published,
                auto_grade=assignment.auto_grade,
                submission_count=1 if submission else 0,
                # 添加学生相关字段
                status=submission.status if submission else 'pending',
                score=submission.score if submission else None,
                submitted_at=submission.submitted_at if submission else None,
                feedback=submission.feedback if submission else None,
                ai_feedback=submission.ai_feedback if submission else None,
                # 题库关联字段
                questions_content=assignment.questions_content,
                assignment_source=assignment.assignment_source,
                questions=parsed_questions,
            ))

        return assignment_list

    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取作业列表失败: {str(e)}"
        )


@router.get("/my-submissions", response_model=List[SubmissionResponse], summary="获取我的作业提交")
async def get_my_submissions(
    class_id: Optional[int] = Query(None, description="班级ID过滤"),
    current_user: dict = Depends(get_current_user_with_role)
):
    """获取当前学生的作业提交记录"""
    try:
        # 检查用户权限
        if current_user.role != "student":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只有学生可以查看自己的提交记录"
            )
        
        # 构建查询
        base_query = sa.select(
            assignment_submissions_table.c.id,
            assignment_submissions_table.c.assignment_id,
            assignment_submissions_table.c.student_id,
            assignment_submissions_table.c.submission_content,
            assignment_submissions_table.c.file_path,
            assignment_submissions_table.c.score,
            assignment_submissions_table.c.feedback,
            assignment_submissions_table.c.ai_feedback,
            assignment_submissions_table.c.submitted_at,
            assignment_submissions_table.c.graded_at,
            assignment_submissions_table.c.status,
            assignments_table.c.title.label("assignment_title"),
            assignments_table.c.total_score.label("assignment_total_score")
        ).select_from(
            assignment_submissions_table.join(assignments_table)
        ).where(
            assignment_submissions_table.c.student_id == current_user.id
        )
        
        if class_id:
            # 检查班级权限
            await check_class_permission(class_id, current_user)
            base_query = base_query.where(assignments_table.c.class_id == class_id)
        
        submissions = await database.fetch_all(
            base_query.order_by(assignment_submissions_table.c.submitted_at.desc())
        )
        
        return [
            SubmissionResponse(
                id=submission.id,
                assignment_id=submission.assignment_id,
                student_id=submission.student_id,
                student_name=current_user.real_name,
                submission_content=submission.submission_content,
                file_path=submission.file_path,
                score=submission.score,
                feedback=submission.feedback,
                ai_feedback=submission.ai_feedback,
                submitted_at=submission.submitted_at,
                graded_at=submission.graded_at,
                status=submission.status
            )
            for submission in submissions
        ]
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取提交记录失败: {str(e)}"
        )


@router.get("/statistics", summary="获取作业统计数据")
async def get_assignment_statistics(
    class_id: Optional[int] = Query(None, description="班级ID过滤"),
    current_user: dict = Depends(get_current_user_with_role)
):
    """获取作业统计数据 — 教师看班级统计，学生看个人统计"""
    try:
        if current_user.role == "teacher":
            base_query = assignments_table.select().where(
                assignments_table.c.teacher_id == current_user.id
            )
            if class_id:
                await check_class_permission(class_id, current_user, require_teacher=True)
                base_query = base_query.where(assignments_table.c.class_id == class_id)
            assignments = await database.fetch_all(base_query)
            total_assignments = len(assignments)
            published_assignments = len([a for a in assignments if a.is_published])
            assignment_ids = [a.id for a in assignments]
            if assignment_ids:
                submissions_query = assignment_submissions_table.select().where(
                    assignment_submissions_table.c.assignment_id.in_(assignment_ids)
                )
                submissions = await database.fetch_all(submissions_query)
                total_submissions = len(submissions)
                graded_submissions = len([s for s in submissions if s.status == "graded"])
                scored = [s.score for s in submissions if s.score]
                avg_score = sum(scored) / len(scored) if scored else 0
            else:
                total_submissions = graded_submissions = avg_score = 0
            return {
                "role": "teacher",
                "total_assignments": total_assignments,
                "published_assignments": published_assignments,
                "total_submissions": total_submissions,
                "graded_submissions": graded_submissions,
                "avg_score": round(avg_score, 2)
            }
        else:
            student_classes_subquery = sa.select(
                class_students_table.c.class_id
            ).where(
                sa.and_(
                    class_students_table.c.student_id == current_user.id,
                    class_students_table.c.is_active == True
                )
            ).scalar_subquery()
            assignments_query = assignments_table.select().where(
                sa.and_(
                    assignments_table.c.class_id.in_(student_classes_subquery),
                    assignments_table.c.is_published == True
                )
            )
            assignments = await database.fetch_all(assignments_query)
            assignment_ids = [a.id for a in assignments]
            if assignment_ids:
                submissions_query = assignment_submissions_table.select().where(
                    sa.and_(
                        assignment_submissions_table.c.assignment_id.in_(assignment_ids),
                        assignment_submissions_table.c.student_id == current_user.id
                    )
                )
                submissions = await database.fetch_all(submissions_query)
            else:
                submissions = []
            total_assignments = len(assignments)
            submitted_assignments = len(submissions)
            graded_assignments = len([s for s in submissions if s.status == "graded"])
            scored = [s.score for s in submissions if s.score]
            avg_score = sum(scored) / len(scored) if scored else 0
            return {
                "role": "student",
                "total_assignments": total_assignments,
                "submitted_assignments": submitted_assignments,
                "graded_assignments": graded_assignments,
                "pending_assignments": total_assignments - submitted_assignments,
                "avg_score": round(avg_score, 2)
            }
    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError, TypeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取统计数据失败: {str(e)}"
        )


@router.get("/deadline-reminders", summary="获取截止日期提醒")
async def get_deadline_reminders(
    days_ahead: int = Query(7, description="提前天数"),
    current_user: dict = Depends(get_current_user_with_role)
):
    """获取即将到期的作业提醒"""
    try:
        deadline_date = datetime.now() + timedelta(days=days_ahead)
        if current_user.role == "teacher":
            query = sa.select(
                assignments_table.c.id,
                assignments_table.c.title,
                assignments_table.c.due_date,
                assignments_table.c.class_id,
                classes_table.c.class_name,
                sa.func.count(assignment_submissions_table.c.id).label('submission_count')
            ).select_from(
                assignments_table.join(classes_table).outerjoin(assignment_submissions_table)
            ).where(
                sa.and_(
                    assignments_table.c.teacher_id == current_user.id,
                    assignments_table.c.is_published == True,
                    assignments_table.c.due_date <= deadline_date,
                    assignments_table.c.due_date >= datetime.now()
                )
            ).group_by(
                assignments_table.c.id,
                assignments_table.c.title,
                assignments_table.c.due_date,
                assignments_table.c.class_id,
                classes_table.c.class_name
            ).order_by(assignments_table.c.due_date)
        else:
            student_classes = sa.select(
                class_students_table.c.class_id
            ).where(
                sa.and_(
                    class_students_table.c.student_id == current_user.id,
                    class_students_table.c.is_active == True
                )
            )
            query = sa.select(
                assignments_table.c.id,
                assignments_table.c.title,
                assignments_table.c.due_date,
                assignments_table.c.class_id,
                classes_table.c.class_name,
                assignment_submissions_table.c.id.label('submission_id')
            ).select_from(
                assignments_table.join(classes_table).outerjoin(
                    assignment_submissions_table,
                    sa.and_(
                        assignment_submissions_table.c.assignment_id == assignments_table.c.id,
                        assignment_submissions_table.c.student_id == current_user.id
                    )
                )
            ).where(
                sa.and_(
                    assignments_table.c.class_id.in_(student_classes),
                    assignments_table.c.is_published == True,
                    assignments_table.c.due_date <= deadline_date,
                    assignments_table.c.due_date >= datetime.now(),
                    assignment_submissions_table.c.id.is_(None)
                )
            ).order_by(assignments_table.c.due_date)
        reminders = await database.fetch_all(query)
        return ResponseModel(
            success=True,
            message="获取截止提醒成功",
            data={
                "days_ahead": days_ahead,
                "deadline_date": deadline_date.isoformat(),
                "reminders": [
                    {
                        "assignment_id": r.id,
                        "title": r.title,
                        "due_date": r.due_date.isoformat() if r.due_date else None,
                        "class_id": r.class_id,
                        "class_name": r.class_name,
                        "submission_count": getattr(r, 'submission_count', 0) if current_user.role == "teacher" else None,
                        "is_submitted": getattr(r, 'submission_id', None) is not None if current_user.role == "student" else None
                    }
                    for r in reminders
                ],
                "total_count": len(reminders)
            }
        )
    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取截止提醒失败: {str(e)}"
        )


@router.get("/{assignment_id}", response_model=AssignmentResponse, summary="获取作业详情")
async def get_assignment_detail(
    assignment_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """获取作业详细信息"""
    try:
        # 获取作业信息
        query = assignments_table.select().where(assignments_table.c.id == assignment_id)
        assignment = await database.fetch_one(query)
        
        if not assignment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="作业不存在"
            )
        
        # 检查权限
        if current_user.role == "teacher":
            # 教师只能查看自己创建的作业
            if assignment.teacher_id != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="您没有权限查看此作业"
                )
        else:
            # 学生只能查看已发布的作业且在相应班级中
            if not assignment.is_published:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="作业尚未发布"
                )
            
            # 检查是否在班级中
            await check_class_permission(assignment.class_id, current_user)
        
        # 获取提交数量
        submission_count_query = sa.select(sa.func.count()).select_from(
            assignment_submissions_table
        ).where(assignment_submissions_table.c.assignment_id == assignment_id)
        submission_count = await database.fetch_val(submission_count_query)
        
        # 获取班级名称
        class_query = classes_table.select().where(classes_table.c.id == assignment.class_id)
        class_info = await database.fetch_one(class_query)
        class_name = class_info.class_name if class_info else None

        # 获取课程名称
        course_name = None
        if assignment.course_id:
            course_query = courses_table.select().where(courses_table.c.id == assignment.course_id)
            course_info = await database.fetch_one(course_query)
            course_name = course_info.course_name if course_info else None

        # 解析嵌入的题目
        parsed_questions = None
        if assignment.questions_content:
            import json
            try:
                content = assignment.questions_content
                if isinstance(content, str):
                    data = json.loads(content)
                else:
                    data = content
                parsed_questions = data if isinstance(data, list) else data.get("questions", [])
            except (json.JSONDecodeError, AttributeError):
                parsed_questions = None

        return AssignmentResponse(
            id=assignment.id,
            teacher_id=assignment.teacher_id,
            class_id=assignment.class_id,
            course_id=assignment.course_id,
            course_name=course_name,
            class_name=class_name,
            title=assignment.title,
            description=assignment.description,
            assignment_type=assignment.assignment_type,
            difficulty_level=assignment.difficulty_level,
            total_score=assignment.total_score,
            due_date=assignment.due_date,
            created_at=assignment.created_at,
            is_published=assignment.is_published,
            auto_grade=assignment.auto_grade,
            submission_count=submission_count,
            questions_content=assignment.questions_content,
            assignment_source=assignment.assignment_source,
            questions=parsed_questions,
        )
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取作业详情失败: {str(e)}"
        )


@router.put("/{assignment_id}", response_model=AssignmentResponse, summary="更新作业")
async def update_assignment(
    assignment_id: int,
    assignment_data: AssignmentUpdate,
    current_user: dict = Depends(get_current_user_with_role)
):
    """更新作业信息（仅作业创建者可用）"""
    try:
        # 检查作业是否存在且属于当前教师
        query = assignments_table.select().where(
            sa.and_(
                assignments_table.c.id == assignment_id,
                assignments_table.c.teacher_id == current_user.id
            )
        )
        existing_assignment = await database.fetch_one(query)
        
        if not existing_assignment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="作业不存在或您没有权限修改"
            )
        
        # 构建更新数据
        update_data = {}
        if assignment_data.title is not None:
            update_data["title"] = assignment_data.title
        if assignment_data.description is not None:
            update_data["description"] = assignment_data.description
        if assignment_data.assignment_type is not None:
            update_data["assignment_type"] = assignment_data.assignment_type.value
        if assignment_data.difficulty_level is not None:
            update_data["difficulty_level"] = assignment_data.difficulty_level.value
        if assignment_data.total_score is not None:
            update_data["total_score"] = assignment_data.total_score
        if assignment_data.due_date is not None:
            update_data["due_date"] = assignment_data.due_date
        if assignment_data.is_published is not None:
            update_data["is_published"] = assignment_data.is_published
        
        # 如果有更新数据，执行更新
        if update_data:
            update_query = assignments_table.update().where(
                assignments_table.c.id == assignment_id
            ).values(**update_data)
            
            await database.execute(update_query)
        
        # 返回更新后的作业信息
        return await get_assignment_detail(assignment_id, current_user)
        
    except HTTPException:
        raise
    except (sa.exc.IntegrityError, sa.exc.OperationalError, ValueError, AttributeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"更新作业失败: {str(e)}"
        )


@router.post("/{assignment_id}/submit", response_model=SubmissionResponse, summary="提交作业")
async def submit_assignment(
    assignment_id: int,
    submission_data: SubmissionCreate,
    current_user: dict = Depends(get_current_user_with_role)
):
    """学生提交作业"""
    try:
        # 检查用户权限
        if current_user.role != "student":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只有学生可以提交作业"
            )
        
        # 获取作业信息
        assignment_query = assignments_table.select().where(assignments_table.c.id == assignment_id)
        assignment = await database.fetch_one(assignment_query)
        
        if not assignment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="作业不存在"
            )
        
        if not assignment.is_published:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="作业尚未发布"
            )
        
        # 检查是否在班级中
        await check_class_permission(assignment.class_id, current_user)
        
        # 检查截止时间
        if assignment.due_date and datetime.now() > assignment.due_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="作业提交已截止"
            )
        
        # 检查是否已经提交
        existing_query = assignment_submissions_table.select().where(
            sa.and_(
                assignment_submissions_table.c.assignment_id == assignment_id,
                assignment_submissions_table.c.student_id == current_user.id
            )
        )
        existing_submission = await database.fetch_one(existing_query)
        
        if existing_submission:
            # 更新已有提交
            update_query = assignment_submissions_table.update().where(
                assignment_submissions_table.c.id == existing_submission.id
            ).values(
                submission_content=submission_data.submission_content,
                file_path=submission_data.file_path,
                submitted_at=datetime.now(),
                status="submitted"
            )
            await database.execute(update_query)
            submission_id = existing_submission.id
        else:
            # 创建新提交
            insert_query = assignment_submissions_table.insert().values(
                assignment_id=assignment_id,
                student_id=current_user.id,
                submission_content=submission_data.submission_content,
                file_path=submission_data.file_path,
                status="submitted"
            )
            submission_id = await database.execute(insert_query)
        
        # 返回提交信息
        submission_query = assignment_submissions_table.select().where(
            assignment_submissions_table.c.id == submission_id
        )
        submission = await database.fetch_one(submission_query)
        
        return SubmissionResponse(
            id=submission.id,
            assignment_id=submission.assignment_id,
            student_id=submission.student_id,
            student_name=current_user.real_name,
            submission_content=submission.submission_content,
            file_path=submission.file_path,
            score=submission.score,
            feedback=submission.feedback,
            ai_feedback=submission.ai_feedback,
            submitted_at=submission.submitted_at,
            graded_at=submission.graded_at,
            status=submission.status
        )
        
    except HTTPException:
        raise
    except (sa.exc.IntegrityError, sa.exc.OperationalError, AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"提交作业失败: {str(e)}"
        )


@router.get("/{assignment_id}/submissions", response_model=List[SubmissionResponse], summary="获取作业提交列表")
async def get_assignment_submissions(
    assignment_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """获取作业提交列表（仅作业创建者可用）"""
    try:
        # 检查作业权限
        assignment_query = assignments_table.select().where(
            sa.and_(
                assignments_table.c.id == assignment_id,
                assignments_table.c.teacher_id == current_user['id']
            )
        )
        assignment = await database.fetch_one(assignment_query)
        
        if not assignment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="作业不存在或您没有权限查看"
            )
        
        # 获取提交列表
        submissions_query = sa.select(
            assignment_submissions_table.c.id,
            assignment_submissions_table.c.assignment_id,
            assignment_submissions_table.c.student_id,
            assignment_submissions_table.c.submission_content,
            assignment_submissions_table.c.file_path,
            assignment_submissions_table.c.score,
            assignment_submissions_table.c.feedback,
            assignment_submissions_table.c.ai_feedback,
            assignment_submissions_table.c.ai_score,
            assignment_submissions_table.c.submitted_at,
            assignment_submissions_table.c.graded_at,
            assignment_submissions_table.c.status,
            users_table.c.real_name.label("student_name")
        ).select_from(
            assignment_submissions_table.join(users_table)
        ).where(
            assignment_submissions_table.c.assignment_id == assignment_id
        ).order_by(assignment_submissions_table.c.submitted_at)

        submissions = await database.fetch_all(submissions_query)

        return [
            SubmissionResponse(
                id=submission.id,
                assignment_id=submission.assignment_id,
                student_id=submission.student_id,
                student_name=submission.student_name,
                submission_content=submission.submission_content,
                file_path=submission.file_path,
                score=submission.score,
                feedback=submission.feedback,
                ai_feedback=submission.ai_feedback,
                ai_score=submission.ai_score,
                ai_graded=bool(submission.ai_feedback),
                submitted_at=submission.submitted_at,
                graded_at=submission.graded_at,
                status=submission.status
            )
            for submission in submissions
        ]
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取提交列表失败: {str(e)}"
        )


@router.put("/{assignment_id}/submissions/{submission_id}/grade", response_model=SubmissionResponse, summary="批改作业")
async def grade_submission(
    assignment_id: int,
    submission_id: int,
    grade_data: SubmissionUpdate,
    current_user: dict = Depends(get_current_user_with_role)
):
    """批改学生作业（仅作业创建者可用）"""
    try:
        # 检查作业权限
        assignment_query = assignments_table.select().where(
            sa.and_(
                assignments_table.c.id == assignment_id,
                assignments_table.c.teacher_id == current_user['id']
            )
        )
        assignment = await database.fetch_one(assignment_query)
        
        if not assignment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="作业不存在或您没有权限批改"
            )
        
        # 检查提交是否存在
        submission_query = assignment_submissions_table.select().where(
            sa.and_(
                assignment_submissions_table.c.id == submission_id,
                assignment_submissions_table.c.assignment_id == assignment_id
            )
        )
        submission = await database.fetch_one(submission_query)
        
        if not submission:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="提交不存在"
            )
        
        # 更新批改信息
        update_data = {
            "graded_at": datetime.now(),
            "status": "graded"
        }
        
        if grade_data.score is not None:
            # 检查分数范围
            if grade_data.score < 0 or grade_data.score > assignment.total_score:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"分数必须在0-{assignment.total_score}之间"
                )
            update_data["score"] = grade_data.score
        
        if grade_data.feedback is not None:
            update_data["feedback"] = grade_data.feedback
        
        # 执行更新
        update_query = assignment_submissions_table.update().where(
            assignment_submissions_table.c.id == submission_id
        ).values(**update_data)
        
        await database.execute(update_query)
        
        # 返回更新后的提交信息
        updated_submission_query = sa.select(
            assignment_submissions_table.c.id,
            assignment_submissions_table.c.assignment_id,
            assignment_submissions_table.c.student_id,
            assignment_submissions_table.c.submission_content,
            assignment_submissions_table.c.file_path,
            assignment_submissions_table.c.score,
            assignment_submissions_table.c.feedback,
            assignment_submissions_table.c.ai_feedback,
            assignment_submissions_table.c.submitted_at,
            assignment_submissions_table.c.graded_at,
            assignment_submissions_table.c.status,
            users_table.c.real_name.label("student_name")
        ).select_from(
            assignment_submissions_table.join(users_table)
        ).where(assignment_submissions_table.c.id == submission_id)
        
        updated_submission = await database.fetch_one(updated_submission_query)
        
        return SubmissionResponse(
            id=updated_submission.id,
            assignment_id=updated_submission.assignment_id,
            student_id=updated_submission.student_id,
            student_name=updated_submission.student_name,
            submission_content=updated_submission.submission_content,
            file_path=updated_submission.file_path,
            score=updated_submission.score,
            feedback=updated_submission.feedback,
            ai_feedback=updated_submission.ai_feedback,
            submitted_at=updated_submission.submitted_at,
            graded_at=updated_submission.graded_at,
            status=updated_submission.status
        )
        
    except HTTPException:
        raise
    except (sa.exc.IntegrityError, sa.exc.OperationalError, AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"批改作业失败: {str(e)}"
        )


@router.delete("/{assignment_id}", response_model=ResponseModel, summary="删除作业")
async def delete_assignment(
    assignment_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """删除作业（仅作业创建者可用）"""
    try:
        # 检查作业权限
        assignment_query = assignments_table.select().where(
            sa.and_(
                assignments_table.c.id == assignment_id,
                assignments_table.c.teacher_id == current_user.id
            )
        )
        assignment = await database.fetch_one(assignment_query)
        
        if not assignment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="作业不存在或您没有权限删除"
            )
        
        # 检查是否有学生已提交
        submission_count_query = sa.select(sa.func.count()).select_from(
            assignment_submissions_table
        ).where(assignment_submissions_table.c.assignment_id == assignment_id)
        submission_count = await database.fetch_val(submission_count_query)
        
        if submission_count > 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"无法删除作业，已有{submission_count}个学生提交了作业"
            )
        
        # 删除作业
        delete_query = assignments_table.delete().where(assignments_table.c.id == assignment_id)
        await database.execute(delete_query)
        
        return ResponseModel(
            success=True,
            message=f"成功删除作业：{assignment.title}",
            data={"assignment_id": assignment_id}
        )
        
    except HTTPException:
        raise
    except (sa.exc.IntegrityError, sa.exc.OperationalError, AttributeError, TypeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"删除作业失败: {str(e)}"
        )


@router.post("/{assignment_id}/auto-grade", response_model=ResponseModel, summary="AI自动批改作业")
async def auto_grade_assignment(
    assignment_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    使用AI自动批改作业的所有提交
    
    权限要求：作业的创建教师
    """
    try:
        # 获取作业信息
        assignment_query = assignments_table.select().where(
            assignments_table.c.id == assignment_id
        )
        assignment = await database.fetch_one(assignment_query)
        
        if not assignment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="作业不存在"
            )
        
        # 权限检查
        if current_user.role != "teacher" or assignment.teacher_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只有作业创建教师可以进行批改"
            )
        
        # 获取所有未批改的提交
        submissions_query = assignment_submissions_table.select().where(
            sa.and_(
                assignment_submissions_table.c.assignment_id == assignment_id,
                assignment_submissions_table.c.status == "submitted"
            )
        )
        submissions = await database.fetch_all(submissions_query)
        
        if not submissions:
            return ResponseModel(
                success=True,
                message="没有需要批改的提交",
                data={"graded_count": 0}
            )
        
        graded_count = 0
        
        for submission in submissions:
            try:
                # 构建AI批改提示
                grade_prompt = f"""
                请作为专业教师批改以下作业：
                
                作业题目：{assignment.title}
                作业要求：{assignment.description}
                学生答案：{submission.submission_content or '学生提交了文件'}
                
                请给出：
                1. 分数（0-{assignment.total_score}分）
                2. 详细评语
                3. 改进建议
                
                请按以下格式返回：
                分数：XX分
                评语：[详细评语]
                建议：[改进建议]
                """
                
                # 调用AI服务
                ai_response = await ai_service.call_deepseek_api([
                    {"role": "system", "content": "你是一位专业的大学教师，负责批改人工智能相关课程作业。请给出客观、建设性的评价。"},
                    {"role": "user", "content": grade_prompt}
                ])
                
                ai_feedback = ai_response["choices"][0]["message"]["content"]
                
                # 解析AI返回的分数（简单解析）
                score = None
                try:
                    import re
                    score_match = re.search(r'分数[:：]\s*(\d+)', ai_feedback)
                    if score_match:
                        score = min(int(score_match.group(1)), assignment.total_score)
                    else:
                        # 默认分数
                        score = assignment.total_score * 0.75  # 75%
                except (ValueError, AttributeError):
                    score = assignment.total_score * 0.75
                
                # 更新提交记录
                update_query = assignment_submissions_table.update().where(
                    assignment_submissions_table.c.id == submission.id
                ).values(
                    score=score,
                    feedback=f"AI自动批改：{ai_feedback[:500]}",
                    ai_feedback=ai_feedback,
                    ai_score=score,
                    graded_at=datetime.now(),
                    status="graded"
                )
                
                await database.execute(update_query)
                graded_count += 1
                
            except (openai.OpenAIError, KeyError, IndexError, TypeError, ValueError, sa.exc.OperationalError) as e:
                logger.error(f"批改提交 {submission.id} 时出错: {str(e)}")
                continue
        
        return ResponseModel(
            success=True,
            message=f"AI自动批改完成，共批改 {graded_count} 份作业",
            data={"graded_count": graded_count}
        )

    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError, TypeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"自动批改失败: {str(e)}"
        )


@router.post("/{assignment_id}/submissions/{submission_id}/ai-grade", summary="AI批改单个提交")
async def ai_grade_single_submission(
    assignment_id: int,
    submission_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    使用AI批改单个提交

    权限要求：作业的创建教师
    """
    try:
        # 获取作业信息
        assignment = await database.fetch_one(
            assignments_table.select().where(assignments_table.c.id == assignment_id)
        )
        if not assignment:
            raise HTTPException(status_code=404, detail="作业不存在")

        # 权限检查
        if current_user.role != "teacher" or assignment.teacher_id != current_user.id:
            raise HTTPException(status_code=403, detail="只有作业创建教师可以进行批改")

        # 获取提交信息
        submission = await database.fetch_one(
            assignment_submissions_table.select().where(
                sa.and_(
                    assignment_submissions_table.c.id == submission_id,
                    assignment_submissions_table.c.assignment_id == assignment_id
                )
            )
        )
        if not submission:
            raise HTTPException(status_code=404, detail="提交不存在")

        # 构建AI批改提示
        grade_prompt = f"""
        请作为专业教师批改以下作业：

        作业题目：{assignment.title}
        作业要求：{assignment.description}
        学生答案：{submission.submission_content or '学生提交了文件'}

        请给出：
        1. 分数（0-{assignment.total_score}分）
        2. 详细评语
        3. 改进建议

        请按以下格式返回：
        分数：XX分
        评语：[详细评语]
        建议：[改进建议]
        """

        # 调用AI服务
        ai_response = await ai_service.call_deepseek_api([
            {"role": "system", "content": "你是一位专业的大学教师，负责批改人工智能相关课程作业。请给出客观、建设性的评价。"},
            {"role": "user", "content": grade_prompt}
        ])

        ai_feedback = ai_response["choices"][0]["message"]["content"]

        # 解析AI返回的分数
        import re
        score = None
        try:
            score_match = re.search(r'分数[:：]\s*(\d+)', ai_feedback)
            if score_match:
                score = min(int(score_match.group(1)), assignment.total_score)
            else:
                score = assignment.total_score * 0.75
        except (ValueError, AttributeError):
            score = assignment.total_score * 0.75

        # 更新提交记录
        update_query = assignment_submissions_table.update().where(
            assignment_submissions_table.c.id == submission_id
        ).values(
            score=score,
            feedback=f"AI自动批改：{ai_feedback[:500]}",
            ai_feedback=ai_feedback,
            ai_score=score,
            graded_at=datetime.now(),
            status="graded"
        )

        await database.execute(update_query)

        return {
            "success": True,
            "message": "AI批改完成",
            "data": {
                "score": score,
                "ai_feedback": ai_feedback
            }
        }

    except HTTPException:
        raise
    except (openai.OpenAIError, KeyError, IndexError, TypeError, ValueError, sa.exc.IntegrityError, sa.exc.OperationalError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"AI批改失败: {str(e)}"
        )


@router.post("/templates", summary="创建作业模板")
async def create_assignment_template(
    template_data: dict,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    创建作业模板（仅教师可用）
    
    - **name**: 模板名称
    - **subject**: 学科
    - **template_content**: 模板内容
    - **difficulty_level**: 难度级别
    """
    try:
        # 检查权限
        if current_user.role != "teacher":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只有教师可以创建作业模板"
            )
        
        # 这里可以存储到数据库的模板表，目前简化处理
        template_id = f"template_{current_user.id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        return ResponseModel(
            success=True,
            message="作业模板创建成功",
            data={
                "template_id": template_id,
                "name": template_data.get("name"),
                "subject": template_data.get("subject"),
                "created_at": datetime.now().isoformat()
            }
        )
        
    except HTTPException:
        raise
    except (AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"创建作业模板失败: {str(e)}"
        )


@router.post("/batch-import", summary="批量导入作业")
async def batch_import_assignments(
    class_id: int,
    assignments_data: List[dict],
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    批量导入作业（仅教师可用）
    
    - **class_id**: 目标班级ID
    - **assignments_data**: 作业数据列表
    """
    try:
        # 检查班级权限（需要教师权限）
        await check_class_permission(class_id, current_user, require_teacher=True)
        
        created_assignments = []
        failed_assignments = []
        
        for i, assignment_data in enumerate(assignments_data):
            try:
                # 验证必要字段
                required_fields = ['title', 'description']
                for field in required_fields:
                    if field not in assignment_data:
                        raise ValueError(f"缺少必要字段: {field}")
                
                # 创建作业
                insert_query = assignments_table.insert().values(
                    teacher_id=current_user.id,
                    class_id=class_id,
                    title=assignment_data['title'],
                    description=assignment_data['description'],
                    assignment_type=assignment_data.get('assignment_type', 'homework'),
                    difficulty_level=assignment_data.get('difficulty_level', 'medium'),
                    total_score=assignment_data.get('total_score', 100),
                    due_date=assignment_data.get('due_date'),
                    is_published=assignment_data.get('is_published', False),
                    auto_grade=assignment_data.get('auto_grade', False)
                )
                
                assignment_id = await database.execute(insert_query)
                created_assignments.append({
                    "id": assignment_id,
                    "title": assignment_data['title'],
                    "index": i + 1
                })
                
            except (sa.exc.IntegrityError, sa.exc.OperationalError, KeyError, ValueError, AttributeError) as e:
                failed_assignments.append({
                    "index": i + 1,
                    "title": assignment_data.get('title', 'Unknown'),
                    "error": str(e)
                })
        
        return ResponseModel(
            success=True,
            message=f"批量导入完成，成功{len(created_assignments)}个，失败{len(failed_assignments)}个",
            data={
                "created_count": len(created_assignments),
                "failed_count": len(failed_assignments),
                "created_assignments": created_assignments,
                "failed_assignments": failed_assignments
            }
        )
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError, TypeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"批量导入作业失败: {str(e)}"
        )


@router.post("/ai-recommend", summary="AI智能推荐作业")
async def ai_recommend_assignments(
    class_id: int,
    topic: str,
    student_level: str = "medium",
    count: int = 3,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    AI智能推荐作业（仅教师可用）
    
    - **class_id**: 班级ID
    - **topic**: 主题
    - **student_level**: 学生水平
    - **count**: 推荐数量
    """
    try:
        # 检查班级权限（需要教师权限）
        target_class = await check_class_permission(class_id, current_user, require_teacher=True)
        
        # 使用AI服务生成作业建议
        from app.api.ai_service import AIService
        ai = AIService()
        
        prompt = f"""你是一个专业的{target_class.subject}教师，请为{target_class.grade_level}学生设计{count}个关于"{topic}"的作业。

学生水平：{student_level}
请按照以下格式输出：

作业1：
标题：[作业标题]
描述：[作业描述和要求]
难度：[简单/中等/困难]
预估时间：[XX分钟]

作业2：
..."""
        
        messages = [
            {"role": "system", "content": "你是一个专业的教学设计师，擅长根据不同水平的学生设计合适的作业。"},
            {"role": "user", "content": prompt}
        ]
        
        response = await ai.call_deepseek_api(messages)
        recommendations = response["choices"][0]["message"]["content"]
        
        return ResponseModel(
            success=True,
            message="AI作业推荐生成成功",
            data={
                "topic": topic,
                "student_level": student_level,
                "class_info": {
                    "id": target_class.id,
                    "name": target_class.class_name,
                    "subject": target_class.subject
                },
                "recommendations": recommendations,
                "generated_at": datetime.now().isoformat()
            }
        )
        
    except HTTPException:
        raise
    except (openai.OpenAIError, KeyError, IndexError, TypeError, AttributeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"AI作业推荐失败: {str(e)}"
        )


# ============================================================
# 结构化答题（题库发送的练习）
# ============================================================

class QuestionAnswer(BaseModel):
    question_index: int
    student_answer: str


class SubmitAnswersRequest(BaseModel):
    answers: List[QuestionAnswer]


@router.post("/{assignment_id}/submit-answers", summary="学生结构化答题提交")
async def submit_answers(
    assignment_id: int,
    request: SubmitAnswersRequest,
    current_user_id: int = Depends(get_current_user_id),
):
    import json

    # 1. 获取作业
    assignment = await database.fetch_one(
        assignments_table.select().where(assignments_table.c.id == assignment_id)
    )
    if not assignment:
        raise HTTPException(status_code=404, detail="作业不存在")
    if not assignment.is_published:
        raise HTTPException(status_code=400, detail="作业未发布")

    # 2. 检查是否已提交过
    existing = await database.fetch_one(
        assignment_submissions_table.select().where(sa.and_(
            assignment_submissions_table.c.assignment_id == assignment_id,
            assignment_submissions_table.c.student_id == current_user_id,
        ))
    )
    if existing:
        raise HTTPException(status_code=400, detail="你已经提交过此作业")

    # 3. 解析题目
    if not assignment.questions_content:
        raise HTTPException(status_code=400, detail="该作业没有嵌入题目")

    try:
        content = assignment.questions_content
        if isinstance(content, str):
            data = json.loads(content)
        else:
            data = content
        questions = data if isinstance(data, list) else data.get("questions", [])
    except (json.JSONDecodeError, AttributeError):
        raise HTTPException(status_code=400, detail="题目格式异常")

    if not questions:
        raise HTTPException(status_code=400, detail="题目为空")

    # 4. 逐题判断对错
    total_score = float(assignment.total_score or 100)
    per_question_score = total_score / len(questions)
    correct_count = 0
    results = []

    for ans in request.answers:
        if ans.question_index < 0 or ans.question_index >= len(questions):
            continue

        q = questions[ans.question_index]
        q_type = q.get("type", "single_choice")
        correct_answer = str(q.get("answer", ""))
        user_answer = ans.student_answer.strip()

        # 判断对错
        is_correct = False
        if q_type in ("single_choice", "true_false"):
            is_correct = user_answer.upper() == correct_answer.upper()
        elif q_type == "multi_choice":
            user_set = set(sorted([a.strip().upper() for a in user_answer.split(",") if a.strip()]))
            correct_set = set(sorted([a.strip().upper() for a in correct_answer.split(",") if a.strip()]))
            is_correct = user_set == correct_set
        elif q_type == "fill_blank":
            is_correct = user_answer.lower() == correct_answer.lower()
        else:
            # 简答题不做自动判断
            is_correct = False

        if is_correct:
            correct_count += 1

        score = per_question_score if is_correct else 0

        # 写入按题提交表
        await database.execute(
            assignment_question_submissions_table.insert().values(
                assignment_id=assignment_id,
                student_id=current_user_id,
                question_index=ans.question_index,
                question_content=q.get("question", ""),
                student_answer=user_answer,
                correct_answer=correct_answer,
                is_correct=is_correct,
                score=score,
            )
        )

        results.append({
            "question_index": ans.question_index,
            "is_correct": is_correct,
            "score": round(score, 1),
            "correct_answer": correct_answer,
        })

    # 5. 写入总提交记录
    earned_score = round(correct_count * per_question_score, 1)
    await database.execute(
        assignment_submissions_table.insert().values(
            assignment_id=assignment_id,
            student_id=current_user_id,
            submission_content=json.dumps({"answers": [r for r in results]}, ensure_ascii=False),
            score=earned_score,
            status="submitted",
        )
    )

    return {
        "success": True,
        "data": {
            "total_questions": len(questions),
            "correct_count": correct_count,
            "score": earned_score,
            "total_score": total_score,
            "details": results,
        },
    }


@router.get("/{assignment_id}/question-submissions", summary="教师查看逐题答题情况")
async def get_question_submissions(
    assignment_id: int,
    current_user_id: int = Depends(get_current_user_id),
):
    # 验证教师权限
    assignment = await database.fetch_one(
        assignments_table.select().where(assignments_table.c.id == assignment_id)
    )
    if not assignment:
        raise HTTPException(status_code=404, detail="作业不存在")
    if assignment.teacher_id != current_user_id:
        raise HTTPException(status_code=403, detail="无权查看")

    # 获取所有学生的逐题提交
    submissions = await database.fetch_all(
        assignment_question_submissions_table.select()
        .where(assignment_question_submissions_table.c.assignment_id == assignment_id)
        .order_by(
            assignment_question_submissions_table.c.student_id,
            assignment_question_submissions_table.c.question_index,
        )
    )

    # 按学生分组
    student_map: dict = {}
    for s in submissions:
        sid = s.student_id
        if sid not in student_map:
            student_map[sid] = {
                "student_id": sid,
                "answers": [],
            }
        student_map[sid]["answers"].append({
            "question_index": s.question_index,
            "question_content": s.question_content,
            "student_answer": s.student_answer,
            "correct_answer": s.correct_answer,
            "is_correct": s.is_correct,
            "score": float(s.score) if s.score else 0,
        })

    # 获取学生信息
    for sid, info in student_map.items():
        user = await database.fetch_one(
            users_table.select().where(users_table.c.id == sid)
        )
        info["student_name"] = user.real_name if user else f"学生{sid}"

    return {
        "success": True,
        "data": list(student_map.values()),
    }
