#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI助教系统 - 课程管理API
"""

from fastapi import APIRouter, HTTPException, status, Depends, Query
from typing import List, Optional
import sqlalchemy as sa
import logging
from datetime import datetime

from app.core.database import database, courses_table, lesson_plans_table, users_table, classes_table
from app.models.schemas import (
    CourseCreate, CourseUpdate, CourseResponse, 
    LessonPlanCreate, LessonPlanResponse, ResponseModel
)
from app.utils.security import get_current_user_id, get_current_user_with_role, SecurityLogger

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/", response_model=CourseResponse, summary="创建课程")
async def create_course(
    course_data: CourseCreate,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    创建新课程（仅教师可用）

    - **class_id**: 班级ID
    - **course_name**: 课程名称
    - **course_date**: 上课日期
    """
    try:
        # 检查权限
        if current_user['role'] != 'teacher':
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只有教师可以创建课程"
            )

        # 检查课程是否已存在
        existing_course = await database.fetch_one(
            courses_table.select().where(
                sa.and_(
                    courses_table.c.class_id == course_data.class_id,
                    courses_table.c.course_date == course_data.course_date,
                    courses_table.c.start_time == course_data.start_time
                )
            )
        )
        
        if existing_course:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="该时间段已存在相同课程"
            )
        
        # 
        # course_date 
        course_date_value = course_data.course_date
        if hasattr(course_date_value, 'strftime'):  # date
            course_date_value = course_date_value.strftime('%Y-%m-%d')
        elif course_date_value is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="课程日期不能为空"
            )
        
        # start_time 
        start_time_value = course_data.start_time
        if hasattr(start_time_value, 'strftime'):  # time
            start_time_value = start_time_value.strftime('%H:%M')
        elif start_time_value is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="开始时间不能为空"
            )
        
        # end_time 
        end_time_value = course_data.end_time
        if hasattr(end_time_value, 'strftime'):  # time
            end_time_value = end_time_value.strftime('%H:%M')
        elif end_time_value is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="结束时间不能为空"
            )
        
        # 
        insert_query = courses_table.insert().values(
            course_name=course_data.course_name,
            class_id=course_data.class_id,
            course_date=course_date_value,
            start_time=start_time_value,
            end_time=end_time_value,
            classroom=course_data.classroom,
            course_content=course_data.course_content,
            status=course_data.status or "planned"
        )
        
        course_id = await database.execute(insert_query)
        
        # 
        SecurityLogger.log_security_event(
            "",
            f" {current_user['real_name']}  {course_data.course_name}"
        )
        
        # 
        created_course = await database.fetch_one(
            courses_table.select().where(courses_table.c.id == course_id)
        )
        
        return {
            "id": created_course.id,
            "course_name": created_course.course_name,
            "course_date": created_course.course_date,
            "start_time": created_course.start_time,
            "end_time": created_course.end_time,
            "classroom": created_course.classroom,
            "course_content": created_course.course_content,
            "class_id": created_course.class_id,
            "status": created_course.status,
            "created_at": str(created_course.created_at) if created_course.created_at else None
        }
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"创建课程失败: {str(e)}"
        )


@router.get("/", response_model=List[CourseResponse], summary="")
async def get_courses(
    teacher_id: Optional[int] = Query(None, description=""),
    semester: Optional[str] = Query(None, description=""),
    year: Optional[int] = Query(None, description=""),
    skip: int = Query(0, ge=0, description=""),
    limit: int = Query(50, ge=1, le=100, description=""),
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    
    
    
    """
    try:
        # JOIN
        from sqlalchemy import select, join
        
        # JOIN courses, classes, users
        query = select(
            courses_table.c.id,
            courses_table.c.course_name,
            courses_table.c.course_date,
            courses_table.c.start_time,
            courses_table.c.end_time,
            courses_table.c.classroom,
            courses_table.c.course_content,
            courses_table.c.class_id,
            courses_table.c.status,
            courses_table.c.created_at,
            classes_table.c.class_name,
            users_table.c.real_name.label('teacher_name')
        ).select_from(
            courses_table.join(
                classes_table, courses_table.c.class_id == classes_table.c.id
            ).join(
                users_table, classes_table.c.teacher_id == users_table.c.id
            )
        )
        
        # 
        if teacher_id:
            query = query.where(classes_table.c.teacher_id == teacher_id)
        
        # 
        if current_user['role'] == 'teacher':
            query = query.where(classes_table.c.teacher_id == current_user['id'])
        
        # 
        query = query.order_by(courses_table.c.created_at.desc()).offset(skip).limit(limit)
        
        courses = await database.fetch_all(query)
        
        # 
        course_list = []
        for course in courses:
            course_list.append({
                "id": course.id,
                "course_name": course.course_name,
                "course_date": str(course.course_date) if course.course_date else None,
                "start_time": str(course.start_time) if course.start_time else None,
                "end_time": str(course.end_time) if course.end_time else None,
                "classroom": course.classroom,
                "course_content": course.course_content,
                "class_id": course.class_id,
                "class_name": course.class_name,
                "teacher_name": course.teacher_name,
                "status": course.status,
                "created_at": str(course.created_at) if course.created_at else None
            })
        
        return course_list
        
    except HTTPException:
        raise
    except (sa.exc.IntegrityError, sa.exc.OperationalError, AttributeError, TypeError, ValueError) as e:
        import traceback
        print(f"获取课程列表失败: {str(e)}")
        print(traceback.format_exc())
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取课程列表失败: {str(e)}"
        )


@router.get("/{course_id}", response_model=CourseResponse, summary="")
async def get_course(
    course_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    
    
    
    """
    try:
        course = await database.fetch_one(
            courses_table.select().where(courses_table.c.id == course_id)
        )
        
        if not course:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="课程不存在"
            )

        #
        current_students = 0
        
        return {
            "id": course.id,
            "class_id": course.class_id,
            "course_name": course.course_name,
            "course_date": course.course_date,
            "start_time": course.start_time,
            "end_time": course.end_time,
            "classroom": course.classroom,
            "course_content": course.course_content,
            "status": course.status,
            "created_at": course.created_at
        }
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取课程详情失败: {str(e)}"
        )


@router.put("/{course_id}", response_model=CourseResponse, summary="")
async def update_course(
    course_id: int,
    course_data: CourseUpdate,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    
    
    
    """
    try:
        # 
        course = await database.fetch_one(
            courses_table.select().where(courses_table.c.id == course_id)
        )
        
        if not course:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="课程不存在"
            )

        #  - class_id
        class_query = classes_table.select().where(classes_table.c.id == course.class_id)
        class_info = await database.fetch_one(class_query)

        #
        #
        if class_info and class_info.teacher_id != current_user['id']:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只有课程所属教师可以修改此课程"
            )

        #
        update_data = {}
        
        if hasattr(course_data, 'course_name') and course_data.course_name is not None:
            update_data['course_name'] = course_data.course_name
        if hasattr(course_data, 'course_date') and course_data.course_date is not None:
            # date
            if hasattr(course_data.course_date, 'strftime'):
                update_data['course_date'] = course_data.course_date.strftime('%Y-%m-%d')
            else:
                update_data['course_date'] = course_data.course_date
        if hasattr(course_data, 'start_time') and course_data.start_time is not None:
            # time
            if hasattr(course_data.start_time, 'strftime'):
                update_data['start_time'] = course_data.start_time.strftime('%H:%M')
            else:
                update_data['start_time'] = course_data.start_time
        if hasattr(course_data, 'end_time') and course_data.end_time is not None:
            # time
            if hasattr(course_data.end_time, 'strftime'):
                update_data['end_time'] = course_data.end_time.strftime('%H:%M')
            else:
                update_data['end_time'] = course_data.end_time
        if hasattr(course_data, 'classroom') and course_data.classroom is not None:
            update_data['classroom'] = course_data.classroom
        if hasattr(course_data, 'course_content') and course_data.course_content is not None:
            update_data['course_content'] = course_data.course_content
        if hasattr(course_data, 'status') and course_data.status is not None:
            update_data['status'] = course_data.status
        
        if not update_data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="未提供任何更新数据"
            )
        
        # updated_atcourses
        
        # 
        update_query = courses_table.update().where(
            courses_table.c.id == course_id
        ).values(**update_data)
        
        await database.execute(update_query)
        
        # 
        SecurityLogger.log_security_event(
            "",
            f" {current_user['real_name']}  {course.course_name}"
        )
        
        # 
        updated_course = await database.fetch_one(
            courses_table.select().where(courses_table.c.id == course_id)
        )
        
        return {
            "id": updated_course.id,
            "class_id": updated_course.class_id,
            "course_name": updated_course.course_name,
            "course_date": str(updated_course.course_date) if updated_course.course_date else None,
            "start_time": str(updated_course.start_time) if updated_course.start_time else None,
            "end_time": str(updated_course.end_time) if updated_course.end_time else None,
            "classroom": updated_course.classroom,
            "course_content": updated_course.course_content,
            "status": updated_course.status,
            "created_at": str(updated_course.created_at) if updated_course.created_at else None
        }
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, sa.exc.IntegrityError, AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"更新课程失败: {str(e)}"
        )


@router.delete("/{course_id}", response_model=ResponseModel, summary="")
async def delete_course(
    course_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    
    
    
    """
    try:
        # 
        course = await database.fetch_one(
            courses_table.select().where(courses_table.c.id == course_id)
        )
        
        if not course:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="课程不存在"
            )

        #  - class_id
        class_query = classes_table.select().where(classes_table.c.id == course.class_id)
        class_info = await database.fetch_one(class_query)

        #
        #
        if class_info and class_info.teacher_id != current_user['id']:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只有课程所属教师可以删除此课程"
            )

        #
        # lesson_planscourse_id
        
        # 
        delete_query = courses_table.delete().where(courses_table.c.id == course_id)
        await database.execute(delete_query)
        
        # 
        SecurityLogger.log_security_event(
            "",
            f" {current_user['real_name']}  {course.course_name}"
        )
        
        return ResponseModel(
            success=True,
            message=f" {course.course_name} "
        )
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, sa.exc.IntegrityError, AttributeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"删除课程失败: {str(e)}"
        )


@router.post("/{course_id}/lesson-plans", response_model=LessonPlanResponse, summary="")
async def create_lesson_plan(
    course_id: int,
    lesson_data: LessonPlanCreate,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    
    
    
    """
    try:
        # 
        course = await database.fetch_one(
            courses_table.select().where(courses_table.c.id == course_id)
        )
        
        if not course:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="课程不存在"
            )

        # 根据课程关联的班级ID查询班级信息
        class_info = await database.fetch_one(
            classes_table.select().where(classes_table.c.id == course.class_id)
        )

        if not class_info:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="关联班级不存在"
            )
        
        if class_info.teacher_id != current_user['id']:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只有课程所属教师可以创建教案"
            )
        
        # 注意：lesson_plans 表通过 class_id 关联班级（无 course_id 列），
        # 因此用课程关联的 class_id 写入，而不是 URL 参数 course_id
        insert_query = lesson_plans_table.insert().values(
            class_id=course.class_id,
            teacher_id=current_user['id'],
            title=lesson_data.title,
            subject=lesson_data.subject,
            grade_level=lesson_data.grade_level,
            lesson_objectives=lesson_data.lesson_objectives,
            lesson_content=lesson_data.lesson_content,
            teaching_methods=lesson_data.teaching_methods,
            materials_needed=lesson_data.materials_needed,
            assessment_methods=lesson_data.assessment_methods,
            created_at=datetime.now(),
            updated_at=datetime.now()
        )

        lesson_plan_id = await database.execute(insert_query)

        #
        created_lesson = await database.fetch_one(
            lesson_plans_table.select().where(lesson_plans_table.c.id == lesson_plan_id)
        )

        return LessonPlanResponse(
            id=created_lesson.id,
            teacher_id=created_lesson.teacher_id,
            class_id=created_lesson.class_id,
            title=created_lesson.title,
            subject=created_lesson.subject,
            grade_level=created_lesson.grade_level,
            lesson_objectives=created_lesson.lesson_objectives,
            lesson_content=created_lesson.lesson_content,
            teaching_methods=created_lesson.teaching_methods,
            materials_needed=created_lesson.materials_needed,
            assessment_methods=created_lesson.assessment_methods,
            ai_generated=created_lesson.ai_generated,
            file_path=created_lesson.file_path,
            created_at=created_lesson.created_at,
            updated_at=created_lesson.updated_at
        )
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError, TypeError, ValueError, ZeroDivisionError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"创建教案失败: {str(e)}"
        )


@router.get("/{course_id}/lesson-plans", response_model=List[LessonPlanResponse], summary="")
async def get_course_lesson_plans(
    course_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    
    
    
    """
    try:
        # 
        course = await database.fetch_one(
            courses_table.select().where(courses_table.c.id == course_id)
        )
        
        if not course:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="课程不存在"
            )

        # 通过课程关联的 class_id 查询教案（lesson_plans 表无 course_id 列）
        lesson_plans = await database.fetch_all(
            lesson_plans_table.select().where(
                lesson_plans_table.c.class_id == course.class_id
            ).order_by(lesson_plans_table.c.created_at.desc())
        )

        lesson_plan_list = []
        for lesson in lesson_plans:
            lesson_plan_list.append(LessonPlanResponse(
                id=lesson.id,
                teacher_id=lesson.teacher_id,
                class_id=lesson.class_id,
                title=lesson.title,
                subject=lesson.subject,
                grade_level=lesson.grade_level,
                lesson_objectives=lesson.lesson_objectives,
                lesson_content=lesson.lesson_content,
                teaching_methods=lesson.teaching_methods,
                materials_needed=lesson.materials_needed,
                assessment_methods=lesson.assessment_methods,
                ai_generated=lesson.ai_generated,
                file_path=lesson.file_path,
                created_at=lesson.created_at,
                updated_at=lesson.updated_at
            ))
        
        return lesson_plan_list
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError, TypeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取教案列表失败: {str(e)}"
        )


@router.get("/stats/summary", summary="")
async def get_course_stats(
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    
    
    
    """
    try:
        if current_user['role'] == 'teacher':
            #  - classes
            from sqlalchemy import select, func
            
            # 
            query = select(func.count()).select_from(
                courses_table.join(
                    classes_table, courses_table.c.class_id == classes_table.c.id
                )
            ).where(classes_table.c.teacher_id == current_user['id'])
            
            my_courses_count = await database.fetch_val(query)
            
            return {
                "my_courses": my_courses_count,
                "total_lesson_plans": 0,  # 
                "active_assignments": 0   # 
            }
        else:
            # 
            total_courses = await database.fetch_val(
                sa.select(sa.func.count()).select_from(courses_table)
            )
            
            return {
                "total_courses": total_courses,
                "available_courses": total_courses,  # 
                "enrolled_courses": 0  # 
            }
        
    except (sa.exc.OperationalError, AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取课程统计失败: {str(e)}"
        )