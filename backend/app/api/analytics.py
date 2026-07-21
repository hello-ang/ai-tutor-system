#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI助教系统 - 学情分析API
"""

from fastapi import APIRouter, HTTPException, status, Depends, Query
from typing import List, Optional, Dict, Any
import sqlalchemy as sa
from datetime import datetime, date, timedelta
import json
import logging

from app.core.database import (
    database, learning_analytics_table, assignment_submissions_table,
    assignments_table, classes_table, users_table, class_students_table,
    wrong_questions_table, ai_conversations_table
)
from app.models.schemas import (
    LearningAnalyticsCreate, LearningAnalyticsResponse,
    ResponseModel
)
from app.utils.security import get_current_user_id, get_current_user_with_role, check_class_permission, SecurityLogger

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/record", response_model=ResponseModel, summary="记录学习数据")
async def record_learning_data(
    analytics_data: LearningAnalyticsCreate,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    记录学生学习数据
    
    - 教师可以为学生记录数据
    - 学生只能记录自己的数据
    """
    try:
        # 权限检查
        if current_user.role == "student":
            # 学生只能记录自己的数据
            if analytics_data.student_id != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="学生只能记录自己的学习数据"
                )
        else:
            # 教师需要检查班级权限
            await check_class_permission(analytics_data.class_id, current_user, require_teacher=True)
        
        # 检查学生是否在班级中
        student_in_class_query = class_students_table.select().where(
            sa.and_(
                class_students_table.c.class_id == analytics_data.class_id,
                class_students_table.c.student_id == analytics_data.student_id,
                class_students_table.c.is_active == True
            )
        )
        if not await database.fetch_one(student_in_class_query):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="学生不在指定班级中"
            )
        
        # 检查当天是否已有记录
        existing_query = learning_analytics_table.select().where(
            sa.and_(
                learning_analytics_table.c.student_id == analytics_data.student_id,
                learning_analytics_table.c.class_id == analytics_data.class_id,
                learning_analytics_table.c.date == analytics_data.date
            )
        )
        existing_record = await database.fetch_one(existing_query)
        
        if existing_record:
            # 更新已有记录
            update_query = learning_analytics_table.update().where(
                learning_analytics_table.c.id == existing_record.id
            ).values(
                attendance=analytics_data.attendance,
                participation_score=analytics_data.participation_score,
                homework_completion_rate=analytics_data.homework_completion_rate,
                average_score=analytics_data.average_score,
                learning_time_minutes=analytics_data.learning_time_minutes,
                knowledge_points_learned=analytics_data.knowledge_points_learned,
                weak_points=analytics_data.weak_points
            )
            await database.execute(update_query)
            message = "学习数据更新成功"
        else:
            # 创建新记录
            insert_query = learning_analytics_table.insert().values(
                student_id=analytics_data.student_id,
                class_id=analytics_data.class_id,
                date=analytics_data.date,
                attendance=analytics_data.attendance,
                participation_score=analytics_data.participation_score,
                homework_completion_rate=analytics_data.homework_completion_rate,
                average_score=analytics_data.average_score,
                learning_time_minutes=analytics_data.learning_time_minutes,
                knowledge_points_learned=analytics_data.knowledge_points_learned,
                weak_points=analytics_data.weak_points
            )
            await database.execute(insert_query)
            message = "学习数据记录成功"
        
        # 记录日志
        SecurityLogger.log_api_access(current_user.id, "/api/analytics/record", "POST")
        
        return ResponseModel(
            success=True,
            message=message,
            data={"date": str(analytics_data.date)}
        )
        
    except HTTPException:
        raise
    except sa.exc.SQLAlchemyError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"记录学习数据失败: {str(e)}"
        )


@router.get("/student/{student_id}", response_model=List[LearningAnalyticsResponse], summary="获取学生学情数据")
async def get_student_analytics(
    student_id: int,
    class_id: Optional[int] = Query(None, description="班级ID过滤"),
    start_date: Optional[date] = Query(None, description="开始日期"),
    end_date: Optional[date] = Query(None, description="结束日期"),
    current_user: dict = Depends(get_current_user_with_role)
):
    """获取学生学情分析数据"""
    try:
        # 权限检查
        if current_user.role == "student":
            # 学生只能查看自己的数据
            if student_id != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="学生只能查看自己的学情数据"
                )
        
        # 构建查询条件
        query_conditions = [learning_analytics_table.c.student_id == student_id]
        
        if class_id:
            # 检查班级权限
            await check_class_permission(class_id, current_user)
            query_conditions.append(learning_analytics_table.c.class_id == class_id)
        
        if start_date:
            query_conditions.append(learning_analytics_table.c.date >= start_date)
        
        if end_date:
            query_conditions.append(learning_analytics_table.c.date <= end_date)
        
        # 执行查询
        query = learning_analytics_table.select().where(
            sa.and_(*query_conditions)
        ).order_by(learning_analytics_table.c.date.desc())
        
        analytics_records = await database.fetch_all(query)
        
        return [
            LearningAnalyticsResponse(
                id=record.id,
                student_id=record.student_id,
                class_id=record.class_id,
                date=record.date,
                attendance=record.attendance,
                participation_score=record.participation_score,
                homework_completion_rate=record.homework_completion_rate,
                average_score=record.average_score,
                learning_time_minutes=record.learning_time_minutes,
                knowledge_points_learned=record.knowledge_points_learned,
                weak_points=record.weak_points,
                ai_suggestions=record.ai_suggestions,
                created_at=record.created_at
            )
            for record in analytics_records
        ]
        
    except HTTPException:
        raise
    except (sa.exc.SQLAlchemyError, AttributeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取学情数据失败: {str(e)}"
        )


@router.get("/class/{class_id}/summary", response_model=Dict[str, Any], summary="获取班级学情汇总")
async def get_class_analytics_summary(
    class_id: int,
    start_date: Optional[date] = Query(None, description="开始日期"),
    end_date: Optional[date] = Query(None, description="结束日期"),
    current_user: dict = Depends(get_current_user_with_role)
):
    """获取班级学情分析汇总（仅教师可用）"""
    try:
        # 检查班级权限（需要教师权限）
        target_class = await check_class_permission(class_id, current_user, require_teacher=True)
        
        # 设置默认时间范围（最近30天）
        if not end_date:
            end_date = date.today()
        if not start_date:
            start_date = end_date - timedelta(days=30)
        
        # 获取班级学生列表
        students_query = sa.select(
            users_table.c.id,
            users_table.c.real_name
        ).select_from(
            class_students_table.join(users_table)
        ).where(
            sa.and_(
                class_students_table.c.class_id == class_id,
                class_students_table.c.is_active == True,
                users_table.c.is_active == True
            )
        )
        students = await database.fetch_all(students_query)
        total_students = len(students)
        
        if total_students == 0:
            return {
                "class_info": {
                    "class_name": target_class.class_name,
                    "total_students": 0
                },
                "summary": {
                    "attendance_rate": 0,
                    "average_participation": 0,
                    "average_completion_rate": 0,
                    "average_score": 0
                },
                "trends": [],
                "top_performers": [],
                "need_attention": []
            }
        
        # 获取学情数据
        analytics_query = learning_analytics_table.select().where(
            sa.and_(
                learning_analytics_table.c.class_id == class_id,
                learning_analytics_table.c.date >= start_date,
                learning_analytics_table.c.date <= end_date
            )
        )
        analytics_records = await database.fetch_all(analytics_query)
        
        # 计算汇总数据
        if analytics_records:
            attendance_rate = sum(1 for r in analytics_records if r.attendance) / len(analytics_records) * 100
            avg_participation = sum(r.participation_score for r in analytics_records) / len(analytics_records)
            avg_completion_rate = sum(r.homework_completion_rate for r in analytics_records) / len(analytics_records)
            
            # 过滤有效分数记录
            score_records = [r for r in analytics_records if r.average_score is not None]
            avg_score = sum(r.average_score for r in score_records) / len(score_records) if score_records else 0
        else:
            attendance_rate = avg_participation = avg_completion_rate = avg_score = 0
        
        # 按日期统计趋势数据
        trends = {}
        for record in analytics_records:
            date_str = str(record.date)
            if date_str not in trends:
                trends[date_str] = {
                    "attendance_count": 0,
                    "total_records": 0,
                    "avg_participation": 0,
                    "avg_completion": 0
                }
            
            trends[date_str]["total_records"] += 1
            if record.attendance:
                trends[date_str]["attendance_count"] += 1
            trends[date_str]["avg_participation"] += record.participation_score
            trends[date_str]["avg_completion"] += record.homework_completion_rate
        
        # 处理趋势数据
        trend_data = []
        for date_str, data in sorted(trends.items()):
            if data["total_records"] > 0:
                trend_data.append({
                    "date": date_str,
                    "attendance_rate": data["attendance_count"] / data["total_records"] * 100,
                    "avg_participation": data["avg_participation"] / data["total_records"],
                    "avg_completion": data["avg_completion"] / data["total_records"]
                })
        
        # 获取学生表现数据
        student_performance = {}
        for record in analytics_records:
            if record.student_id not in student_performance:
                student_performance[record.student_id] = {
                    "records": [],
                    "avg_participation": 0,
                    "avg_completion": 0,
                    "avg_score": 0,
                    "attendance_rate": 0
                }
            student_performance[record.student_id]["records"].append(record)
        
        # 计算每个学生的平均表现
        for student_id, perf in student_performance.items():
            records = perf["records"]
            if records:
                perf["attendance_rate"] = sum(1 for r in records if r.attendance) / len(records) * 100
                perf["avg_participation"] = sum(r.participation_score for r in records) / len(records)
                perf["avg_completion"] = sum(r.homework_completion_rate for r in records) / len(records)
                
                score_records = [r for r in records if r.average_score is not None]
                perf["avg_score"] = sum(r.average_score for r in score_records) / len(score_records) if score_records else 0
        
        # 获取表现优秀的学生
        top_performers = []
        need_attention = []
        
        for student in students:
            student_id = student.id
            if student_id in student_performance:
                perf = student_performance[student_id]
                overall_score = (
                    perf["attendance_rate"] * 0.2 +
                    perf["avg_participation"] * 0.3 +
                    perf["avg_completion"] * 0.3 +
                    perf["avg_score"] * 0.2
                )
                
                student_data = {
                    "student_id": student_id,
                    "student_name": student.real_name,
                    "overall_score": round(overall_score, 2),
                    "attendance_rate": round(perf["attendance_rate"], 2),
                    "avg_participation": round(perf["avg_participation"], 2),
                    "avg_completion": round(perf["avg_completion"], 2),
                    "avg_score": round(perf["avg_score"], 2)
                }
                
                if overall_score >= 80:
                    top_performers.append(student_data)
                elif overall_score < 60:
                    need_attention.append(student_data)
        
        # 排序
        top_performers.sort(key=lambda x: x["overall_score"], reverse=True)
        need_attention.sort(key=lambda x: x["overall_score"])
        
        return {
            "class_info": {
                "class_name": target_class.class_name,
                "total_students": total_students,
                "date_range": {
                    "start_date": str(start_date),
                    "end_date": str(end_date)
                }
            },
            "summary": {
                "attendance_rate": round(attendance_rate, 2),
                "average_participation": round(avg_participation, 2),
                "average_completion_rate": round(avg_completion_rate, 2),
                "average_score": round(avg_score, 2)
            },
            "trends": trend_data,
            "top_performers": top_performers[:5],  # 前5名
            "need_attention": need_attention[:5]    # 需要关注的5名学生
        }
        
    except HTTPException:
        raise
    except (sa.exc.SQLAlchemyError, ZeroDivisionError, TypeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取班级学情汇总失败: {str(e)}"
        )


@router.get("/student/{student_id}/report", response_model=Dict[str, Any], summary="生成学生学情报告")
async def generate_student_report(
    student_id: int,
    class_id: int,
    start_date: Optional[date] = Query(None, description="开始日期"),
    end_date: Optional[date] = Query(None, description="结束日期"),
    current_user: dict = Depends(get_current_user_with_role)
):
    """生成学生个人学情报告"""
    try:
        # 权限检查
        if current_user.role == "student" and student_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="学生只能查看自己的学情报告"
            )
        
        # 检查班级权限
        target_class = await check_class_permission(class_id, current_user)
        
        # 获取学生信息
        student_query = users_table.select().where(users_table.c.id == student_id)
        student = await database.fetch_one(student_query)
        
        if not student:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="学生不存在"
            )
        
        # 设置默认时间范围（最近30天）
        if not end_date:
            end_date = date.today()
        if not start_date:
            start_date = end_date - timedelta(days=30)
        
        # 获取学情数据
        analytics_query = learning_analytics_table.select().where(
            sa.and_(
                learning_analytics_table.c.student_id == student_id,
                learning_analytics_table.c.class_id == class_id,
                learning_analytics_table.c.date >= start_date,
                learning_analytics_table.c.date <= end_date
            )
        ).order_by(learning_analytics_table.c.date)
        
        analytics_records = await database.fetch_all(analytics_query)
        
        # 获取作业完成情况
        assignments_query = sa.select(
            assignments_table.c.id,
            assignments_table.c.title,
            assignments_table.c.total_score,
            assignments_table.c.due_date,
            assignment_submissions_table.c.score,
            assignment_submissions_table.c.submitted_at,
            assignment_submissions_table.c.status
        ).select_from(
            assignments_table.outerjoin(
                assignment_submissions_table,
                sa.and_(
                    assignments_table.c.id == assignment_submissions_table.c.assignment_id,
                    assignment_submissions_table.c.student_id == student_id
                )
            )
        ).where(
            sa.and_(
                assignments_table.c.class_id == class_id,
                assignments_table.c.is_published == True,
                assignments_table.c.created_at >= start_date,
                assignments_table.c.created_at <= end_date
            )
        )
        
        assignments_data = await database.fetch_all(assignments_query)
        
        # 获取错题记录
        wrong_questions_query = wrong_questions_table.select().where(
            sa.and_(
                wrong_questions_table.c.student_id == student_id,
                wrong_questions_table.c.created_at >= start_date,
                wrong_questions_table.c.created_at <= end_date
            )
        ).order_by(wrong_questions_table.c.created_at.desc())
        
        wrong_questions = await database.fetch_all(wrong_questions_query)
        
        # 计算学习统计
        total_records = len(analytics_records)
        if total_records > 0:
            attendance_rate = sum(1 for r in analytics_records if r.attendance) / total_records * 100
            avg_participation = sum(r.participation_score for r in analytics_records) / total_records
            avg_completion = sum(r.homework_completion_rate for r in analytics_records) / total_records
            total_learning_time = sum(r.learning_time_minutes for r in analytics_records)
            
            score_records = [r for r in analytics_records if r.average_score is not None]
            avg_score = sum(r.average_score for r in score_records) / len(score_records) if score_records else 0
        else:
            attendance_rate = avg_participation = avg_completion = avg_score = total_learning_time = 0
        
        # 作业统计
        total_assignments = len(assignments_data)
        completed_assignments = sum(1 for a in assignments_data if a.submitted_at is not None)
        assignment_completion_rate = completed_assignments / total_assignments * 100 if total_assignments > 0 else 0
        
        graded_assignments = [a for a in assignments_data if a.score is not None]
        assignment_avg_score = sum(a.score for a in graded_assignments) / len(graded_assignments) if graded_assignments else 0
        
        # 知识点分析
        knowledge_points = []
        weak_points = []
        
        for record in analytics_records:
            if record.knowledge_points_learned:
                knowledge_points.extend(record.knowledge_points_learned.split(','))
            if record.weak_points:
                weak_points.extend(record.weak_points.split(','))
        
        # 去重并统计
        knowledge_points_count = {}
        for point in knowledge_points:
            point = point.strip()
            knowledge_points_count[point] = knowledge_points_count.get(point, 0) + 1
        
        weak_points_count = {}
        for point in weak_points:
            point = point.strip()
            weak_points_count[point] = weak_points_count.get(point, 0) + 1
        
        # 生成AI建议
        ai_suggestions = []
        latest_record = analytics_records[-1] if analytics_records else None
        if latest_record and latest_record.ai_suggestions:
            ai_suggestions.append(latest_record.ai_suggestions)
        
        # 根据数据生成建议
        if attendance_rate < 80:
            ai_suggestions.append("建议提高出勤率，按时参加课程学习")
        
        if avg_participation < 60:
            ai_suggestions.append("建议在课堂上更积极地参与讨论和互动")
        
        if assignment_completion_rate < 80:
            ai_suggestions.append("建议按时完成作业，提高作业完成率")
        
        if len(wrong_questions) > 5:
            ai_suggestions.append("错题较多，建议重点复习薄弱知识点")
        
        return {
            "student_info": {
                "student_id": student.id,
                "student_name": student.real_name,
                "class_name": target_class.class_name
            },
            "time_range": {
                "start_date": str(start_date),
                "end_date": str(end_date),
                "total_days": (end_date - start_date).days + 1
            },
            "learning_statistics": {
                "attendance_rate": round(attendance_rate, 2),
                "average_participation": round(avg_participation, 2),
                "average_completion_rate": round(avg_completion, 2),
                "average_score": round(avg_score, 2),
                "total_learning_time_hours": round(total_learning_time / 60, 2)
            },
            "assignment_statistics": {
                "total_assignments": total_assignments,
                "completed_assignments": completed_assignments,
                "completion_rate": round(assignment_completion_rate, 2),
                "average_score": round(assignment_avg_score, 2)
            },
            "knowledge_analysis": {
                "mastered_points": sorted(knowledge_points_count.items(), key=lambda x: x[1], reverse=True)[:10],
                "weak_points": sorted(weak_points_count.items(), key=lambda x: x[1], reverse=True)[:10],
                "wrong_questions_count": len(wrong_questions)
            },
            "ai_suggestions": ai_suggestions,
            "trends": [
                {
                    "date": str(record.date),
                    "attendance": record.attendance,
                    "participation_score": record.participation_score,
                    "homework_completion_rate": record.homework_completion_rate,
                    "average_score": record.average_score,
                    "learning_time_minutes": record.learning_time_minutes
                }
                for record in analytics_records
            ]
        }
        
    except HTTPException:
        raise
    except (sa.exc.SQLAlchemyError, ZeroDivisionError, TypeError, AttributeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"生成学情报告失败: {str(e)}"
        )


@router.post("/generate-suggestions/{student_id}", response_model=ResponseModel, summary="生成AI学习建议")
async def generate_ai_suggestions(
    student_id: int,
    class_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """为学生生成AI学习建议"""
    try:
        # 权限检查
        if current_user.role == "student" and student_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="学生只能为自己生成学习建议"
            )
        
        # 检查班级权限
        await check_class_permission(class_id, current_user)
        
        # 获取最近的学情数据
        recent_analytics = await database.fetch_one(
            learning_analytics_table.select().where(
                sa.and_(
                    learning_analytics_table.c.student_id == student_id,
                    learning_analytics_table.c.class_id == class_id
                )
            ).order_by(learning_analytics_table.c.date.desc())
        )
        
        if not recent_analytics:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="没有找到学生的学情数据"
            )
        
        # 这里可以集成真实的AI服务来生成建议
        # 目前使用规则引擎生成建议
        suggestions = []
        
        # 基于出勤率的建议
        if not recent_analytics.attendance:
            suggestions.append("建议按时参加课程，保持良好的出勤率")
        
        # 基于参与度的建议
        if recent_analytics.participation_score < 60:
            suggestions.append("建议在课堂上更积极地参与讨论，提高参与度")
        elif recent_analytics.participation_score >= 80:
            suggestions.append("课堂参与度很好，继续保持积极的学习态度")
        
        # 基于作业完成率的建议
        if recent_analytics.homework_completion_rate < 80:
            suggestions.append("建议按时完成作业，提高作业完成率")
        elif recent_analytics.homework_completion_rate >= 90:
            suggestions.append("作业完成情况很好，继续保持")
        
        # 基于平均分的建议
        if recent_analytics.average_score and recent_analytics.average_score < 70:
            suggestions.append("成绩有待提高，建议加强基础知识学习")
        elif recent_analytics.average_score and recent_analytics.average_score >= 85:
            suggestions.append("成绩优秀，可以尝试挑战更高难度的内容")
        
        # 基于学习时间的建议
        if recent_analytics.learning_time_minutes < 60:
            suggestions.append("建议增加学习时间，每天至少学习1小时")
        
        # 基于薄弱点的建议
        if recent_analytics.weak_points:
            weak_points = recent_analytics.weak_points.split(',')
            if len(weak_points) > 3:
                suggestions.append(f"发现薄弱知识点较多：{', '.join(weak_points[:3])}等，建议重点复习")
        
        # 更新数据库中的AI建议
        ai_suggestions_text = "; ".join(suggestions)
        update_query = learning_analytics_table.update().where(
            learning_analytics_table.c.id == recent_analytics.id
        ).values(ai_suggestions=ai_suggestions_text)
        
        await database.execute(update_query)
        
        return ResponseModel(
            success=True,
            message="AI学习建议生成成功",
            data={
                "suggestions": suggestions,
                "generated_at": datetime.now().isoformat()
            }
        )
        
    except HTTPException:
        raise
    except (sa.exc.SQLAlchemyError, AttributeError, TypeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"生成AI建议失败: {str(e)}"
        )