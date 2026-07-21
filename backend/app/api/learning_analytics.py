#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI助教系统 - 学习分析API
"""

from fastapi import APIRouter, HTTPException, status, Depends, Query
from typing import List, Optional, Dict, Any
import sqlalchemy as sa
from datetime import datetime, timedelta, date
import logging

from app.core.database import (
    database, learning_analytics_table, users_table, assignments_table,
    assignment_submissions_table, wrong_questions_table, student_points_table,
    classes_table, class_students_table, ai_conversations_table
)
from app.models.schemas import ResponseModel
from app.utils.security import get_current_user_id, get_current_user_with_role, SecurityLogger

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/student-progress", summary="获取学生学习进度分析")
async def get_student_progress(
    student_id: Optional[int] = Query(None, description="学生ID（教师可查看指定学生）"),
    days: int = Query(30, description="分析天数"),
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    获取学生学习进度分析
    
    包括：
    - 作业完成情况
    - 学习时长统计
    - 知识点掌握情况
    - 错题改进情况
    """
    try:
        # 确定要分析的学生ID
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
        
        # 计算时间范围
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        # 1. 作业完成情况分析
        # 获取时间范围内的作业
        assignments_query = sa.select(
            assignments_table.c.id,
            assignments_table.c.title,
            assignments_table.c.due_date,
            assignments_table.c.total_score,
            assignment_submissions_table.c.score,
            assignment_submissions_table.c.submitted_at,
            assignment_submissions_table.c.status
        ).select_from(
            assignments_table.outerjoin(
                assignment_submissions_table,
                sa.and_(
                    assignment_submissions_table.c.assignment_id == assignments_table.c.id,
                    assignment_submissions_table.c.student_id == target_student_id
                )
            ).join(
                classes_table,
                assignments_table.c.class_id == classes_table.c.id
            ).join(
                class_students_table,
                sa.and_(
                    class_students_table.c.class_id == classes_table.c.id,
                    class_students_table.c.student_id == target_student_id,
                    class_students_table.c.is_active == True
                )
            )
        ).where(
            sa.and_(
                assignments_table.c.is_published == True,
                assignments_table.c.created_at >= start_date,
                assignments_table.c.created_at <= end_date
            )
        )
        
        assignments_data = await database.fetch_all(assignments_query)
        
        # 统计作业情况
        total_assignments = len(assignments_data)
        submitted_assignments = len([a for a in assignments_data if a.submitted_at])
        graded_assignments = len([a for a in assignments_data if a.status == "graded"])
        
        # 计算平均分
        graded_scores = [float(a.score) for a in assignments_data if a.score is not None]
        avg_score = sum(graded_scores) / len(graded_scores) if graded_scores else 0
        
        # 计算完成率
        completion_rate = (submitted_assignments / total_assignments * 100) if total_assignments > 0 else 0
        
        # 2. 错题改进情况
        wrong_questions_query = wrong_questions_table.select().where(
            sa.and_(
                wrong_questions_table.c.student_id == target_student_id,
                wrong_questions_table.c.created_at >= start_date
            )
        )
        wrong_questions_data = await database.fetch_all(wrong_questions_query)
        
        total_wrong_questions = len(wrong_questions_data)
        mastered_wrong_questions = len([q for q in wrong_questions_data if q.mastered])
        wrong_question_mastery_rate = (mastered_wrong_questions / total_wrong_questions * 100) if total_wrong_questions > 0 else 0
        
        # 3. 学习活跃度（基于AI对话记录）
        ai_conversations_query = ai_conversations_table.select().where(
            sa.and_(
                ai_conversations_table.c.user_id == target_student_id,
                ai_conversations_table.c.created_at >= start_date
            )
        )
        ai_conversations_data = await database.fetch_all(ai_conversations_query)
        ai_interaction_count = len(ai_conversations_data)
        
        # 4. 学习积分统计
        points_query = student_points_table.select().where(
            sa.and_(
                student_points_table.c.student_id == target_student_id,
                student_points_table.c.earned_at >= start_date
            )
        )
        points_data = await database.fetch_all(points_query)
        total_points = sum([p.points for p in points_data])
        
        # 5. 按日期统计学习活动
        daily_stats = {}
        current_date = start_date.date()
        end_date_only = end_date.date()
        
        while current_date <= end_date_only:
            daily_stats[current_date.isoformat()] = {
                "assignments_submitted": 0,
                "wrong_questions_added": 0,
                "ai_interactions": 0,
                "points_earned": 0
            }
            current_date += timedelta(days=1)
        
        # 填充每日数据
        for assignment in assignments_data:
            if assignment.submitted_at:
                date_key = assignment.submitted_at.date().isoformat()
                if date_key in daily_stats:
                    daily_stats[date_key]["assignments_submitted"] += 1
        
        for question in wrong_questions_data:
            date_key = question.created_at.date().isoformat()
            if date_key in daily_stats:
                daily_stats[date_key]["wrong_questions_added"] += 1
        
        for conversation in ai_conversations_data:
            date_key = conversation.created_at.date().isoformat()
            if date_key in daily_stats:
                daily_stats[date_key]["ai_interactions"] += 1
        
        for point in points_data:
            date_key = point.earned_at.date().isoformat()
            if date_key in daily_stats:
                daily_stats[date_key]["points_earned"] += point.points
        
        # 6. 知识点掌握分析
        knowledge_points_query = sa.select(
            wrong_questions_table.c.knowledge_point,
            sa.func.count().label('total_count'),
            sa.func.sum(sa.case((wrong_questions_table.c.mastered == True, 1), else_=0)).label('mastered_count')
        ).where(
            sa.and_(
                wrong_questions_table.c.student_id == target_student_id,
                wrong_questions_table.c.knowledge_point.isnot(None),
                wrong_questions_table.c.created_at >= start_date
            )
        ).group_by(wrong_questions_table.c.knowledge_point)
        
        knowledge_points_data = await database.fetch_all(knowledge_points_query)
        
        knowledge_analysis = []
        for kp in knowledge_points_data:
            mastery_rate = (kp.mastered_count / kp.total_count * 100) if kp.total_count > 0 else 0
            knowledge_analysis.append({
                "knowledge_point": kp.knowledge_point,
                "total_questions": kp.total_count,
                "mastered_questions": kp.mastered_count,
                "mastery_rate": round(mastery_rate, 1),
                "status": "优秀" if mastery_rate >= 80 else "良好" if mastery_rate >= 60 else "需要加强"
            })
        
        # 7. 学习趋势分析
        weekly_stats = []
        for i in range(0, days, 7):
            week_start = (start_date + timedelta(days=i)).date()
            week_end = min((start_date + timedelta(days=i+6)).date(), end_date.date())
            
            week_assignments = len([a for a in assignments_data 
                                 if a.submitted_at and week_start <= a.submitted_at.date() <= week_end])
            week_questions = len([q for q in wrong_questions_data 
                                if week_start <= q.created_at.date() <= week_end])
            week_interactions = len([c for c in ai_conversations_data 
                                   if week_start <= c.created_at.date() <= week_end])
            
            weekly_stats.append({
                "week_start": week_start.isoformat(),
                "week_end": week_end.isoformat(),
                "assignments_submitted": week_assignments,
                "wrong_questions_added": week_questions,
                "ai_interactions": week_interactions,
                "activity_score": week_assignments * 3 + week_questions * 2 + week_interactions
            })
        
        return ResponseModel(
            success=True,
            message="获取学习进度分析成功",
            data={
                "student_id": target_student_id,
                "analysis_period": {
                    "start_date": start_date.isoformat(),
                    "end_date": end_date.isoformat(),
                    "days": days
                },
                "overview": {
                    "total_assignments": total_assignments,
                    "submitted_assignments": submitted_assignments,
                    "completion_rate": round(completion_rate, 1),
                    "average_score": round(avg_score, 1),
                    "total_wrong_questions": total_wrong_questions,
                    "wrong_question_mastery_rate": round(wrong_question_mastery_rate, 1),
                    "ai_interaction_count": ai_interaction_count,
                    "total_points_earned": total_points
                },
                "daily_activity": daily_stats,
                "weekly_trends": weekly_stats,
                "knowledge_mastery": knowledge_analysis,
                "performance_indicators": {
                    "learning_consistency": len([day for day in daily_stats.values() 
                                               if day["assignments_submitted"] > 0 or day["ai_interactions"] > 0]),
                    "improvement_trend": "上升" if len(weekly_stats) >= 2 and 
                                       weekly_stats[-1]["activity_score"] > weekly_stats[0]["activity_score"] else "稳定",
                    "engagement_level": "高" if ai_interaction_count > days * 0.5 else 
                                      "中" if ai_interaction_count > days * 0.2 else "低"
                }
            }
        )
        
    except HTTPException:
        raise
    except (sa.exc.SQLAlchemyError, ZeroDivisionError, KeyError, AttributeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取学习进度分析失败: {str(e)}"
        )


@router.get("/learning-time", summary="获取学习时长统计")
async def get_learning_time_stats(
    student_id: Optional[int] = Query(None, description="学生ID"),
    period: str = Query("week", description="统计周期: day/week/month"),
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    获取学习时长统计
    
    基于学习活动记录估算学习时长
    """
    def safe_date_str(d):
        """处理不同数据库返回的日期格式（字符串或日期对象）"""
        if d is None:
            return None
        if isinstance(d, str):
            return d
        if hasattr(d, 'isoformat'):
            return d.isoformat()
        return str(d)

    try:
        # 确定要分析的学生ID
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
        
        # 根据周期确定时间范围
        if period == "day":
            days_back = 7
        elif period == "week":
            days_back = 30
        else:  # month
            days_back = 90
        
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days_back)
        
        # 获取学习活动数据
        # 1. AI对话时长（估算每次对话5分钟）
        ai_conversations_query = sa.select(
            sa.func.date(ai_conversations_table.c.created_at).label('date'),
            sa.func.count().label('conversation_count')
        ).where(
            sa.and_(
                ai_conversations_table.c.user_id == target_student_id,
                ai_conversations_table.c.created_at >= start_date
            )
        ).group_by(sa.func.date(ai_conversations_table.c.created_at))
        
        ai_data = await database.fetch_all(ai_conversations_query)
        
        # 2. 作业提交活动（估算每次作业30分钟）
        submissions_query = sa.select(
            sa.func.date(assignment_submissions_table.c.submitted_at).label('date'),
            sa.func.count().label('submission_count')
        ).where(
            sa.and_(
                assignment_submissions_table.c.student_id == target_student_id,
                assignment_submissions_table.c.submitted_at >= start_date
            )
        ).group_by(sa.func.date(assignment_submissions_table.c.submitted_at))
        
        submission_data = await database.fetch_all(submissions_query)
        
        # 3. 错题整理活动（估算每题3分钟）
        wrong_questions_query = sa.select(
            sa.func.date(wrong_questions_table.c.created_at).label('date'),
            sa.func.count().label('question_count')
        ).where(
            sa.and_(
                wrong_questions_table.c.student_id == target_student_id,
                wrong_questions_table.c.created_at >= start_date
            )
        ).group_by(sa.func.date(wrong_questions_table.c.created_at))
        
        question_data = await database.fetch_all(wrong_questions_query)
        
        # 计算每日学习时长
        daily_time_stats = {}
        
        # 初始化日期
        current_date = start_date.date()
        while current_date <= end_date.date():
            daily_time_stats[current_date.isoformat()] = {
                "ai_time": 0,
                "assignment_time": 0,
                "question_time": 0,
                "total_time": 0
            }
            current_date += timedelta(days=1)
        
        # 填充AI对话时长
        for record in ai_data:
            date_key = safe_date_str(record.date)
            if date_key in daily_time_stats:
                daily_time_stats[date_key]["ai_time"] = record.conversation_count * 5  # 5分钟/次
        
        # 填充作业时长
        for record in submission_data:
            date_key = safe_date_str(record.date)
            if date_key in daily_time_stats:
                daily_time_stats[date_key]["assignment_time"] = record.submission_count * 30  # 30分钟/次
        
        # 填充错题时长
        for record in question_data:
            date_key = safe_date_str(record.date)
            if date_key in daily_time_stats:
                daily_time_stats[date_key]["question_time"] = record.question_count * 3  # 3分钟/题
        
        # 计算总时长
        for date_key in daily_time_stats:
            stats = daily_time_stats[date_key]
            stats["total_time"] = stats["ai_time"] + stats["assignment_time"] + stats["question_time"]
        
        # 按周期聚合数据
        if period == "week":
            # 按周聚合
            weekly_stats = {}
            for date_str, stats in daily_time_stats.items():
                date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
                week_start = date_obj - timedelta(days=date_obj.weekday())
                week_key = week_start.isoformat()
                
                if week_key not in weekly_stats:
                    weekly_stats[week_key] = {
                        "ai_time": 0,
                        "assignment_time": 0,
                        "question_time": 0,
                        "total_time": 0,
                        "days_active": 0
                    }
                
                weekly_stats[week_key]["ai_time"] += stats["ai_time"]
                weekly_stats[week_key]["assignment_time"] += stats["assignment_time"]
                weekly_stats[week_key]["question_time"] += stats["question_time"]
                weekly_stats[week_key]["total_time"] += stats["total_time"]
                
                if stats["total_time"] > 0:
                    weekly_stats[week_key]["days_active"] += 1
            
            aggregated_stats = weekly_stats
            
        elif period == "month":
            # 按月聚合
            monthly_stats = {}
            for date_str, stats in daily_time_stats.items():
                date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
                month_key = date_obj.strftime("%Y-%m")
                
                if month_key not in monthly_stats:
                    monthly_stats[month_key] = {
                        "ai_time": 0,
                        "assignment_time": 0,
                        "question_time": 0,
                        "total_time": 0,
                        "days_active": 0
                    }
                
                monthly_stats[month_key]["ai_time"] += stats["ai_time"]
                monthly_stats[month_key]["assignment_time"] += stats["assignment_time"]
                monthly_stats[month_key]["question_time"] += stats["question_time"]
                monthly_stats[month_key]["total_time"] += stats["total_time"]
                
                if stats["total_time"] > 0:
                    monthly_stats[month_key]["days_active"] += 1
            
            aggregated_stats = monthly_stats
        else:
            # 按日显示
            aggregated_stats = daily_time_stats
        
        # 计算总体统计
        total_time = sum([stats["total_time"] for stats in daily_time_stats.values()])
        active_days = len([stats for stats in daily_time_stats.values() if stats["total_time"] > 0])
        avg_daily_time = total_time / len(daily_time_stats) if daily_time_stats else 0
        
        return ResponseModel(
            success=True,
            message="获取学习时长统计成功",
            data={
                "student_id": target_student_id,
                "period": period,
                "time_range": {
                    "start_date": start_date.date().isoformat(),
                    "end_date": end_date.date().isoformat(),
                    "days": days_back
                },
                "summary": {
                    "total_time_minutes": total_time,
                    "total_time_hours": round(total_time / 60, 1),
                    "active_days": active_days,
                    "avg_daily_time_minutes": round(avg_daily_time, 1),
                    "consistency_rate": round(active_days / len(daily_time_stats) * 100, 1) if daily_time_stats else 0
                },
                "time_breakdown": {
                    "ai_interaction_time": sum([stats["ai_time"] for stats in daily_time_stats.values()]),
                    "assignment_time": sum([stats["assignment_time"] for stats in daily_time_stats.values()]),
                    "question_review_time": sum([stats["question_time"] for stats in daily_time_stats.values()])
                },
                "detailed_stats": aggregated_stats
            }
        )
        
    except HTTPException:
        raise
    except (sa.exc.SQLAlchemyError, ZeroDivisionError, KeyError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取学习时长统计失败: {str(e)}"
        )


@router.get("/points", summary="获取学生积分统计")
async def get_student_points(
    student_id: Optional[int] = Query(None, description="学生ID"),
    current_user: dict = Depends(get_current_user_with_role)
):
    """获取学生积分统计和历史记录"""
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
        
        # 获取积分记录
        points_query = student_points_table.select().where(
            student_points_table.c.student_id == target_student_id
        ).order_by(student_points_table.c.earned_at.desc())
        
        points_records = await database.fetch_all(points_query)
        
        # 计算总积分
        total_points = sum([record.points for record in points_records])
        
        # 按类型统计积分
        points_by_type = {}
        for record in points_records:
            point_type = record.point_type
            if point_type not in points_by_type:
                points_by_type[point_type] = {"count": 0, "total_points": 0}
            
            points_by_type[point_type]["count"] += 1
            points_by_type[point_type]["total_points"] += record.points
        
        # 最近30天积分趋势
        thirty_days_ago = datetime.now() - timedelta(days=30)
        recent_points = [record for record in points_records if record.earned_at >= thirty_days_ago]
        
        # 按日期统计最近积分
        daily_points = {}
        for i in range(30):
            date_key = (datetime.now() - timedelta(days=i)).date().isoformat()
            daily_points[date_key] = 0
        
        for record in recent_points:
            date_key = record.earned_at.date().isoformat()
            if date_key in daily_points:
                daily_points[date_key] += record.points
        
        return ResponseModel(
            success=True,
            message="获取学生积分统计成功",
            data={
                "student_id": target_student_id,
                "total_points": total_points,
                "points_by_type": points_by_type,
                "recent_records": [
                    {
                        "id": record.id,
                        "points": record.points,
                        "point_type": record.point_type,
                        "description": record.description,
                        "earned_at": record.earned_at.isoformat()
                    }
                    for record in points_records[:20]  # 最近20条记录
                ],
                "daily_trend": daily_points,
                "statistics": {
                    "total_records": len(points_records),
                    "recent_30_days_points": sum([record.points for record in recent_points]),
                    "avg_points_per_activity": round(total_points / len(points_records), 1) if points_records else 0
                }
            }
        )
        
    except HTTPException:
        raise
    except (sa.exc.SQLAlchemyError, AttributeError, ZeroDivisionError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取学生积分统计失败: {str(e)}"
        )


@router.post("/points/earn", summary="记录积分获得")
async def earn_points(
    point_type: str,
    points: int,
    description: str,
    student_id: Optional[int] = None,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    记录学生获得积分
    
    积分类型：
    - assignment_submit: 作业提交 (+10分)
    - assignment_excellent: 作业优秀 (+20分)
    - question_master: 错题掌握 (+5分)
    - ai_interaction: AI互动 (+2分)
    - daily_login: 每日登录 (+1分)
    """
    try:
        # 确定获得积分的学生ID
        if current_user.role == "student":
            target_student_id = current_user.id
        else:
            if student_id:
                target_student_id = student_id
            else:
                target_student_id = current_user.id
        
        # 验证积分值
        if points <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="积分值必须大于0"
            )
        
        # 记录积分
        insert_query = student_points_table.insert().values(
            student_id=target_student_id,
            points=points,
            point_type=point_type,
            description=description,
            earned_at=datetime.now()
        )
        
        point_id = await database.execute(insert_query)
        
        # 记录日志
        SecurityLogger.log_api_access(
            current_user.id,
            "/api/analytics/points/earn",
            "POST",
            f"学生{target_student_id}获得{points}积分: {description}"
        )
        
        return ResponseModel(
            success=True,
            message=f"成功获得{points}积分",
            data={
                "point_id": point_id,
                "student_id": target_student_id,
                "points": points,
                "point_type": point_type,
                "description": description,
                "earned_at": datetime.now().isoformat()
            }
        )
        
    except HTTPException:
        raise
    except sa.exc.SQLAlchemyError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"记录积分失败: {str(e)}"
        )


@router.get("/class-overview", summary="获取班级学习概况")
async def get_class_overview(
    class_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """获取班级整体学习概况（仅教师可用）"""
    try:
        # 权限检查
        if current_user.role != "teacher":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只有教师可以查看班级概况"
            )
        
        # 验证班级权限
        class_query = classes_table.select().where(
            sa.and_(
                classes_table.c.id == class_id,
                classes_table.c.teacher_id == current_user.id
            )
        )
        class_info = await database.fetch_one(class_query)
        
        if not class_info:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="班级不存在或无权限访问"
            )
        
        # 获取班级学生列表
        students_query = sa.select(
            users_table.c.id,
            users_table.c.real_name
        ).select_from(
            users_table.join(
                class_students_table,
                sa.and_(
                    class_students_table.c.student_id == users_table.c.id,
                    class_students_table.c.class_id == class_id,
                    class_students_table.c.is_active == True
                )
            )
        )
        
        students = await database.fetch_all(students_query)
        student_ids = [s.id for s in students]
        
        if not student_ids:
            return ResponseModel(
                success=True,
                message="班级暂无学生",
                data={
                    "class_info": dict(class_info),
                    "student_count": 0,
                    "overview": {}
                }
            )
        
        # 统计班级作业情况
        assignments_stats_query = sa.select(
            sa.func.count(assignments_table.c.id).label('total_assignments'),
            sa.func.count(assignment_submissions_table.c.id).label('total_submissions'),
            sa.func.avg(assignment_submissions_table.c.score).label('avg_score')
        ).select_from(
            assignments_table.outerjoin(
                assignment_submissions_table,
                sa.and_(
                    assignment_submissions_table.c.assignment_id == assignments_table.c.id,
                    assignment_submissions_table.c.student_id.in_(student_ids)
                )
            )
        ).where(
            assignments_table.c.class_id == class_id
        )
        
        assignments_stats = await database.fetch_one(assignments_stats_query)
        
        # 统计错题情况
        wrong_questions_stats_query = sa.select(
            sa.func.count().label('total_wrong_questions'),
            sa.func.sum(sa.case((wrong_questions_table.c.mastered == True, 1), else_=0)).label('mastered_questions')
        ).where(
            wrong_questions_table.c.student_id.in_(student_ids)
        )
        
        wrong_questions_stats = await database.fetch_one(wrong_questions_stats_query)
        
        # 统计AI互动情况
        ai_interactions_query = sa.select(
            sa.func.count().label('total_interactions')
        ).where(
            ai_conversations_table.c.user_id.in_(student_ids)
        )
        
        ai_interactions = await database.fetch_val(ai_interactions_query) or 0
        
        # 计算班级平均积分
        # 修复：原 sa.func.avg(sa.func.sum(...)) 是嵌套聚合，SQL 标准不允许，SQLite 会报错
        # 改用子查询：先 SUM 每个学生的积分，再 AVG 这些 SUM
        student_totals_subq = sa.select(
            sa.func.sum(student_points_table.c.points).label('total')
        ).where(
            student_points_table.c.student_id.in_(student_ids)
        ).group_by(student_points_table.c.student_id).subquery()

        avg_points_query = sa.select(
            sa.func.avg(student_totals_subq.c.total).label('avg_points')
        )

        avg_points = await database.fetch_val(avg_points_query) or 0
        
        return ResponseModel(
            success=True,
            message="获取班级概况成功",
            data={
                "class_info": {
                    "id": class_info.id,
                    "class_name": class_info.class_name,
                    "subject": class_info.subject,
                    "grade_level": class_info.grade_level
                },
                "student_count": len(students),
                "overview": {
                    "assignments": {
                        "total_assignments": assignments_stats.total_assignments or 0,
                        "total_submissions": assignments_stats.total_submissions or 0,
                        "avg_score": round(float(assignments_stats.avg_score or 0), 1),
                        "completion_rate": round(
                            (assignments_stats.total_submissions or 0) / 
                            ((assignments_stats.total_assignments or 1) * len(students)) * 100, 1
                        )
                    },
                    "wrong_questions": {
                        "total_questions": wrong_questions_stats.total_wrong_questions or 0,
                        "mastered_questions": wrong_questions_stats.mastered_questions or 0,
                        "mastery_rate": round(
                            (wrong_questions_stats.mastered_questions or 0) / 
                            (wrong_questions_stats.total_wrong_questions or 1) * 100, 1
                        )
                    },
                    "engagement": {
                        "ai_interactions": ai_interactions,
                        "avg_interactions_per_student": round(ai_interactions / len(students), 1),
                        "avg_points_per_student": round(float(avg_points or 0), 1)
                    }
                },
                "students": [{"id": s.id, "name": s.real_name} for s in students]
            }
        )
        
    except HTTPException:
        raise
    except (sa.exc.SQLAlchemyError, ZeroDivisionError, TypeError, AttributeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取班级概况失败: {str(e)}"
        )