#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI助教系统 - 班级管理API
"""

from fastapi import APIRouter, HTTPException, status, Depends, Query
from typing import List, Optional
import sqlalchemy as sa
from datetime import datetime
import logging

from app.core.database import (
    database, classes_table, class_students_table, users_table,
    courses_table, material_course_visibility_table
)
from app.models.schemas import (
    ClassCreate, ClassUpdate, ClassResponse, UserResponse,
    ResponseModel
)
from app.utils.security import get_current_user_id, get_current_user_with_role, generate_class_code, SecurityLogger
from app.utils.cache import cached, invalidates_cache

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/", response_model=ClassResponse, summary="创建班级")
async def create_class(
    class_data: ClassCreate,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    创建新班级（仅教师可用）
    
    - **class_name**: 班级名称
    - **class_code**: 班级邀请码（可选，自动生成）
    - **grade_level**: 年级水平
    - **subject**: 学科
    - **description**: 班级描述
    """
    try:
        # 检查用户权限
        if current_user.role != "teacher":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只有教师可以创建班级"
            )
        
        # 检查班级名称是否已存在（同一教师）
        query = classes_table.select().where(
            sa.and_(
                classes_table.c.teacher_id == current_user.id,
                classes_table.c.class_name == class_data.class_name,
                classes_table.c.is_active == True
            )
        )
        existing_class = await database.fetch_one(query)
        
        if existing_class:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="您已经创建了同名的班级"
            )
        
        # 生成唯一的班级邀请码
        class_code = class_data.class_code or generate_class_code()

        # 检查邀请码是否已存在，最多重试 10 次
        max_retries = 10
        for _ in range(max_retries):
            code_query = classes_table.select().where(classes_table.c.class_code == class_code)
            existing_code = await database.fetch_one(code_query)
            if not existing_code:
                break
            class_code = generate_class_code()
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="生成唯一邀请码失败，请稍后重试"
            )
        
        # 创建班级
        insert_query = classes_table.insert().values(
            class_name=class_data.class_name,
            class_code=class_code,
            teacher_id=current_user.id,
            grade_level=class_data.grade_level,
            subject=class_data.subject,
            description=class_data.description,
            is_active=True
        )
        
        class_id = await database.execute(insert_query)
        
        # 记录日志
        SecurityLogger.log_api_access(current_user.id, f"/api/classes/", "POST")
        
        # 返回创建的班级信息
        query = classes_table.select().where(classes_table.c.id == class_id)
        created_class = await database.fetch_one(query)
        
        return ClassResponse(
            id=created_class.id,
            class_name=created_class.class_name,
            class_code=created_class.class_code,
            teacher_id=created_class.teacher_id,
            teacher_name=current_user.real_name,
            grade_level=created_class.grade_level,
            subject=created_class.subject,
            description=created_class.description,
            student_count=0,
            created_at=created_class.created_at,
            is_active=created_class.is_active
        )
        
    except HTTPException:
        raise
    except (sa.exc.IntegrityError, sa.exc.OperationalError, AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"创建班级失败: {str(e)}"
        )


@router.get("/", response_model=List[ClassResponse], summary="获取班级列表")
@cached(prefix="classes", ttl=30)
async def get_classes(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    subject: Optional[str] = Query(None, description="学科过滤"),
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    获取班级列表
    
    - 教师：返回自己创建的班级
    - 学生：返回已加入的班级
    """
    try:
        offset = (page - 1) * page_size
        
        if current_user.role == "teacher":
            # 教师查看自己创建的班级
            base_query = classes_table.select().where(
                sa.and_(
                    classes_table.c.teacher_id == current_user.id,
                    classes_table.c.is_active == True
                )
            )
            
            if subject:
                base_query = base_query.where(classes_table.c.subject == subject)
            
            # 获取总数
            count_query = sa.select(sa.func.count()).select_from(base_query.alias())
            total = await database.fetch_val(count_query)
            
            # 获取分页数据
            query = base_query.order_by(classes_table.c.created_at.desc()).offset(offset).limit(page_size)
            classes = await database.fetch_all(query)
            
        else:
            # 学生查看已加入的班级
            join_query = sa.select(
                classes_table.c.id,
                classes_table.c.class_name,
                classes_table.c.class_code,
                classes_table.c.teacher_id,
                classes_table.c.grade_level,
                classes_table.c.subject,
                classes_table.c.description,
                classes_table.c.created_at,
                classes_table.c.is_active,
                users_table.c.real_name.label("teacher_name")
            ).select_from(
                class_students_table.join(classes_table).join(users_table)
            ).where(
                sa.and_(
                    class_students_table.c.student_id == current_user.id,
                    class_students_table.c.is_active == True,
                    classes_table.c.is_active == True
                )
            )
            
            if subject:
                join_query = join_query.where(classes_table.c.subject == subject)
            
            # 获取总数
            count_query = sa.select(sa.func.count()).select_from(join_query.alias())
            total = await database.fetch_val(count_query)
            
            # 获取分页数据
            query = join_query.order_by(classes_table.c.created_at.desc()).offset(offset).limit(page_size)
            classes = await database.fetch_all(query)
        
        # 构建响应数据
        class_list = []
        for class_record in classes:
            # 获取学生数量
            student_count_query = sa.select(sa.func.count()).select_from(
                class_students_table
            ).where(
                sa.and_(
                    class_students_table.c.class_id == class_record.id,
                    class_students_table.c.is_active == True
                )
            )
            student_count = await database.fetch_val(student_count_query)
            
            teacher_name = getattr(class_record, 'teacher_name', current_user.real_name)
            
            class_list.append(ClassResponse(
                id=class_record.id,
                class_name=class_record.class_name,
                class_code=class_record.class_code,
                teacher_id=class_record.teacher_id,
                teacher_name=teacher_name,
                grade_level=class_record.grade_level,
                subject=class_record.subject,
                description=class_record.description,
                student_count=student_count,
                created_at=class_record.created_at,
                is_active=class_record.is_active
            ))
        
        return class_list
        
    except (sa.exc.OperationalError, AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取班级列表失败: {str(e)}"
        )


@router.get("/{class_id}", response_model=ClassResponse, summary="获取班级详情")
async def get_class_detail(
    class_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """获取班级详细信息"""
    try:
        # 检查班级是否存在
        query = sa.select(
            classes_table.c.id,
            classes_table.c.class_name,
            classes_table.c.class_code,
            classes_table.c.teacher_id,
            classes_table.c.grade_level,
            classes_table.c.subject,
            classes_table.c.description,
            classes_table.c.created_at,
            classes_table.c.is_active,
            users_table.c.real_name.label("teacher_name")
        ).select_from(
            classes_table.join(users_table, classes_table.c.teacher_id == users_table.c.id)
        ).where(
            sa.and_(
                classes_table.c.id == class_id,
                classes_table.c.is_active == True
            )
        )
        
        class_record = await database.fetch_one(query)
        
        if not class_record:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="班级不存在"
            )
        
        # 检查用户权限
        if current_user.role == "teacher":
            # 教师只能查看自己的班级
            if class_record.teacher_id != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="您没有权限查看此班级"
                )
        else:
            # 学生只能查看已加入的班级
            student_query = class_students_table.select().where(
                sa.and_(
                    class_students_table.c.class_id == class_id,
                    class_students_table.c.student_id == current_user.id,
                    class_students_table.c.is_active == True
                )
            )
            student_in_class = await database.fetch_one(student_query)
            
            if not student_in_class:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="您没有权限查看此班级"
                )
        
        # 获取学生数量
        student_count_query = sa.select(sa.func.count()).select_from(
            class_students_table
        ).where(
            sa.and_(
                class_students_table.c.class_id == class_id,
                class_students_table.c.is_active == True
            )
        )
        student_count = await database.fetch_val(student_count_query)
        
        return ClassResponse(
            id=class_record.id,
            class_name=class_record.class_name,
            class_code=class_record.class_code,
            teacher_id=class_record.teacher_id,
            teacher_name=class_record.teacher_name,
            grade_level=class_record.grade_level,
            subject=class_record.subject,
            description=class_record.description,
            student_count=student_count,
            created_at=class_record.created_at,
            is_active=class_record.is_active
        )
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError, TypeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取班级详情失败: {str(e)}"
        )


@router.put("/{class_id}", response_model=ClassResponse, summary="更新班级信息")
@invalidates_cache("classes")
async def update_class(
    class_id: int,
    class_data: ClassUpdate,
    current_user: dict = Depends(get_current_user_with_role)
):
    """更新班级信息（仅班级教师可用）"""
    try:
        # 检查用户权限
        if current_user.role != "teacher":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只有教师可以修改班级信息"
            )
        
        # 检查班级是否存在且属于当前教师
        query = classes_table.select().where(
            sa.and_(
                classes_table.c.id == class_id,
                classes_table.c.teacher_id == current_user.id,
                classes_table.c.is_active == True
            )
        )
        existing_class = await database.fetch_one(query)
        
        if not existing_class:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="班级不存在或您没有权限修改"
            )
        
        # 构建更新数据
        update_data = {}
        if class_data.class_name is not None:
            update_data["class_name"] = class_data.class_name
        if class_data.grade_level is not None:
            update_data["grade_level"] = class_data.grade_level
        if class_data.subject is not None:
            update_data["subject"] = class_data.subject
        if class_data.description is not None:
            update_data["description"] = class_data.description
        
        # 如果有更新数据，执行更新
        if update_data:
            update_query = classes_table.update().where(
                classes_table.c.id == class_id
            ).values(**update_data)
            
            await database.execute(update_query)
        
        # 获取更新后的班级信息
        return await get_class_detail(class_id, current_user)
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, sa.exc.IntegrityError, AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"更新班级信息失败: {str(e)}"
        )


@router.post("/{class_id}/join", response_model=ResponseModel, summary="加入班级")
@invalidates_cache("classes")
async def join_class(
    class_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """学生加入班级"""
    try:
        # 检查用户权限
        if current_user.role != "student":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只有学生可以加入班级"
            )
        
        # 检查班级是否存在
        query = classes_table.select().where(
            sa.and_(
                classes_table.c.id == class_id,
                classes_table.c.is_active == True
            )
        )
        target_class = await database.fetch_one(query)
        
        if not target_class:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="班级不存在"
            )
        
        # 检查是否已经加入
        existing_query = class_students_table.select().where(
            sa.and_(
                class_students_table.c.class_id == class_id,
                class_students_table.c.student_id == current_user.id
            )
        )
        existing_relation = await database.fetch_one(existing_query)
        
        if existing_relation:
            if existing_relation.is_active:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="您已经加入了这个班级"
                )
            else:
                # 重新激活关系
                update_query = class_students_table.update().where(
                    class_students_table.c.id == existing_relation.id
                ).values(is_active=True)
                await database.execute(update_query)
        else:
            # 创建新的关系
            insert_query = class_students_table.insert().values(
                class_id=class_id,
                student_id=current_user.id,
                is_active=True
            )
            await database.execute(insert_query)
        
        return ResponseModel(
            success=True,
            message=f"成功加入班级：{target_class.class_name}",
            data={"class_name": target_class.class_name}
        )

    except HTTPException:
        raise
    except (sa.exc.OperationalError, sa.exc.IntegrityError, AttributeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"加入班级失败: {str(e)}"
        )


@router.post("/join-by-code", response_model=ResponseModel, summary="通过邀请码加入班级")
@invalidates_cache("classes")
async def join_by_code(
    class_code: str,
    current_user: dict = Depends(get_current_user_with_role)
):
    """学生通过邀请码加入班级"""
    try:
        # 检查用户权限
        if current_user.role != "student":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只有学生可以加入班级"
            )
        
        # 查找班级
        query = classes_table.select().where(
            sa.and_(
                classes_table.c.class_code == class_code.upper(),
                classes_table.c.is_active == True
            )
        )
        target_class = await database.fetch_one(query)
        
        if not target_class:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="班级邀请码无效"
            )
        
        # 调用加入班级逻辑
        return await join_class(target_class.id, current_user)

    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError, TypeError, ValueError, ZeroDivisionError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"加入班级失败: {str(e)}"
        )


@router.get("/{class_id}/students", response_model=List[UserResponse], summary="获取班级学生列表")
async def get_class_students(
    class_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """获取班级学生列表（仅班级教师可用）"""
    try:
        # 检查班级权限
        class_query = classes_table.select().where(
            sa.and_(
                classes_table.c.id == class_id,
                classes_table.c.is_active == True
            )
        )
        target_class = await database.fetch_one(class_query)
        
        if not target_class:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="班级不存在"
            )
        
        # 检查权限
        if current_user.role == "teacher" and target_class.teacher_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="您没有权限查看此班级的学生"
            )
        elif current_user.role == "student":
            # 学生需要是班级成员才能查看同班同学
            student_query = class_students_table.select().where(
                sa.and_(
                    class_students_table.c.class_id == class_id,
                    class_students_table.c.student_id == current_user.id,
                    class_students_table.c.is_active == True
                )
            )
            if not await database.fetch_one(student_query):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="您没有权限查看此班级的学生"
                )
        
        # 获取学生列表
        students_query = sa.select(
            users_table.c.id,
            users_table.c.username,
            users_table.c.real_name,
            users_table.c.email,
            users_table.c.role,
            users_table.c.avatar_url,
            users_table.c.created_at,
            users_table.c.is_active,
            class_students_table.c.joined_at
        ).select_from(
            class_students_table.join(users_table)
        ).where(
            sa.and_(
                class_students_table.c.class_id == class_id,
                class_students_table.c.is_active == True,
                users_table.c.is_active == True
            )
        ).order_by(class_students_table.c.joined_at)
        
        students = await database.fetch_all(students_query)
        
        return [
            UserResponse(
                id=student.id,
                username=student.username,
                real_name=student.real_name,
                email=student.email,
                role=student.role,
                avatar_url=student.avatar_url,
                created_at=student.created_at,
                is_active=student.is_active
            )
            for student in students
        ]
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError, TypeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取学生列表失败: {str(e)}"
        )


@router.post("/{class_id}/students", response_model=ResponseModel, summary="教师分配学生到班级")
@invalidates_cache("classes")
async def assign_students_to_class(
    class_id: int,
    student_data: dict,
    current_user: dict = Depends(get_current_user_with_role)
):
    """教师将学生分配到班级"""
    try:
        # 检查用户权限
        if current_user.role != "teacher":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只有教师可以分配学生"
            )
        
        # 检查班级权限
        class_query = classes_table.select().where(
            sa.and_(
                classes_table.c.id == class_id,
                classes_table.c.teacher_id == current_user.id,
                classes_table.c.is_active == True
            )
        )
        target_class = await database.fetch_one(class_query)
        
        if not target_class:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="班级不存在或您没有权限"
            )
        
        # 支持 student_id 或 username 两种方式
        student_id = student_data.get("student_id")
        username = student_data.get("username")

        if not student_id and not username:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="请提供学生ID或用户名"
            )

        # 按用户名查找
        if not student_id and username:
            student_query = users_table.select().where(
                sa.and_(
                    users_table.c.username == username,
                    users_table.c.role == "student",
                    users_table.c.is_active == True
                )
            )
            student = await database.fetch_one(student_query)
            if not student:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"用户名为 {username} 的学生不存在，请先创建账户"
                )
            student_id = student.id
        else:
            # 按ID查找
            student_query = users_table.select().where(
                sa.and_(
                    users_table.c.id == student_id,
                    users_table.c.role == "student",
                    users_table.c.is_active == True
                )
            )
            student = await database.fetch_one(student_query)
        
        if not student:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="学生不存在"
            )
        
        # 检查是否已经在班级中
        existing_query = class_students_table.select().where(
            sa.and_(
                class_students_table.c.class_id == class_id,
                class_students_table.c.student_id == student_id
            )
        )
        existing_relation = await database.fetch_one(existing_query)
        
        if existing_relation:
            if existing_relation.is_active:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"学生 {student.real_name} 已经在此班级中"
                )
            else:
                # 重新激活关系
                update_query = class_students_table.update().where(
                    class_students_table.c.id == existing_relation.id
                ).values(is_active=True)
                await database.execute(update_query)
        else:
            # 创建新的关系
            insert_query = class_students_table.insert().values(
                class_id=class_id,
                student_id=student_id,
                is_active=True
            )
            await database.execute(insert_query)
        
        return ResponseModel(
            success=True,
            message=f"成功将学生 {student.real_name} 分配到班级 {target_class.class_name}",
            data={"student_name": student.real_name, "class_name": target_class.class_name}
        )
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, sa.exc.IntegrityError, AttributeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"分配学生失败: {str(e)}"
        )


@router.delete("/{class_id}/students/{student_id}", response_model=ResponseModel, summary="移除学生")
async def remove_student(
    class_id: int,
    student_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """从班级中移除学生（仅班级教师可用）"""
    try:
        # 检查用户权限
        if current_user.role != "teacher":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只有教师可以移除学生"
            )
        
        # 检查班级权限
        class_query = classes_table.select().where(
            sa.and_(
                classes_table.c.id == class_id,
                classes_table.c.teacher_id == current_user.id,
                classes_table.c.is_active == True
            )
        )
        target_class = await database.fetch_one(class_query)
        
        if not target_class:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="班级不存在或您没有权限"
            )
        
        # 检查学生是否在班级中
        relation_query = class_students_table.select().where(
            sa.and_(
                class_students_table.c.class_id == class_id,
                class_students_table.c.student_id == student_id,
                class_students_table.c.is_active == True
            )
        )
        relation = await database.fetch_one(relation_query)
        
        if not relation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="学生不在此班级中"
            )
        
        # 获取学生信息
        student_query = users_table.select().where(users_table.c.id == student_id)
        student = await database.fetch_one(student_query)
        
        # 移除学生（软删除）
        update_query = class_students_table.update().where(
            class_students_table.c.id == relation.id
        ).values(is_active=False)
        
        await database.execute(update_query)
        
        return ResponseModel(
            success=True,
            message=f"成功移除学生：{student.real_name if student else '未知'}",
            data={"student_id": student_id}
        )
        
    except HTTPException:
        raise
    except (sa.exc.IntegrityError, sa.exc.OperationalError, AttributeError, TypeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"移除学生失败: {str(e)}"
        )


@router.delete("/{class_id}", response_model=ResponseModel, summary="删除班级")
@invalidates_cache("classes")
async def delete_class(
    class_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """删除班级（仅班级教师可用）"""
    try:
        # 检查用户权限
        if current_user.role != "teacher":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只有教师可以删除班级"
            )
        
        # 检查班级权限
        class_query = classes_table.select().where(
            sa.and_(
                classes_table.c.id == class_id,
                classes_table.c.teacher_id == current_user.id,
                classes_table.c.is_active == True
            )
        )
        target_class = await database.fetch_one(class_query)
        
        if not target_class:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="班级不存在或您没有权限"
            )
        
        # 软删除班级
        update_query = classes_table.update().where(
            classes_table.c.id == class_id
        ).values(is_active=False)
        
        await database.execute(update_query)
        
        # 同时移除所有学生关系
        students_update = class_students_table.update().where(
            class_students_table.c.class_id == class_id
        ).values(is_active=False)

        await database.execute(students_update)

        # 联动删除该班级下所有课程的资料可见性记录
        # material_course_visibility 用 course_id 关联，需先通过 courses_table 找该班所有课程 id
        # （班级被软删除后学生已退出，visibility 引用无意义，避免脏数据）
        await database.execute(
            material_course_visibility_table.delete().where(
                material_course_visibility_table.c.course_id.in_(
                    sa.select(courses_table.c.id).where(
                        courses_table.c.class_id == class_id
                    )
                )
            )
        )
        
        return ResponseModel(
            success=True,
            message=f"成功删除班级：{target_class.class_name}",
            data={"class_id": class_id}
        )
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, sa.exc.IntegrityError, AttributeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"删除班级失败: {str(e)}"
        )


@router.get("/{class_id}/statistics", summary="获取班级统计信息")
async def get_class_statistics(
    class_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    获取班级统计信息（仅教师可用）
    
    返回班级的详细统计数据
    """
    try:
        # 检查权限
        if current_user.role != "teacher":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只有教师可以查看班级统计"
            )
        
        # 检查班级是否存在且属于当前教师
        class_query = classes_table.select().where(
            sa.and_(
                classes_table.c.id == class_id,
                classes_table.c.teacher_id == current_user.id,
                classes_table.c.is_active == True
            )
        )
        target_class = await database.fetch_one(class_query)
        
        if not target_class:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="班级不存在或无权限访问"
            )
        
        # 获取学生统计
        students_query = sa.select(
            sa.func.count().label('total_students')
        ).select_from(
            class_students_table
        ).where(
            sa.and_(
                class_students_table.c.class_id == class_id,
                class_students_table.c.is_active == True
            )
        )
        student_stats = await database.fetch_one(students_query)
        
        # 获取作业统计
        from app.core.database import assignments_table, assignment_submissions_table
        
        assignments_query = sa.select(
            sa.func.count().label('total_assignments')
        ).select_from(
            assignments_table
        ).where(
            sa.and_(
                assignments_table.c.class_id == class_id,
                assignments_table.c.is_published == True
            )
        )
        assignment_stats = await database.fetch_one(assignments_query)
        
        # 获取作业提交统计
        submissions_query = sa.select(
            sa.func.count().label('total_submissions'),
            sa.func.avg(assignment_submissions_table.c.score).label('average_score')
        ).select_from(
            assignment_submissions_table.join(
                assignments_table,
                assignments_table.c.id == assignment_submissions_table.c.assignment_id
            )
        ).where(
            sa.and_(
                assignments_table.c.class_id == class_id,
                assignment_submissions_table.c.status == 'graded'
            )
        )
        submission_stats = await database.fetch_one(submissions_query)
        
        # 获取课程统计
        from app.core.database import courses_table
        
        courses_query = sa.select(
            sa.func.count().label('total_courses')
        ).select_from(
            courses_table
        ).where(
            courses_table.c.class_id == class_id
        )
        course_stats = await database.fetch_one(courses_query)
        
        return ResponseModel(
            success=True,
            message="获取班级统计成功",
            data={
                "class_info": {
                    "id": target_class.id,
                    "name": target_class.class_name,
                    "code": target_class.class_code,
                    "subject": target_class.subject,
                    "grade_level": target_class.grade_level
                },
                "students": {
                    "total": student_stats.total_students if student_stats else 0
                },
                "assignments": {
                    "total": assignment_stats.total_assignments if assignment_stats else 0,
                    "submissions": submission_stats.total_submissions if submission_stats else 0,
                    "average_score": float(submission_stats.average_score) if submission_stats and submission_stats.average_score else 0
                },
                "courses": {
                    "total": course_stats.total_courses if course_stats else 0
                }
            }
        )
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取班级统计失败: {str(e)}"
        )


@router.post("/{class_id}/batch-invite", summary="批量邀请学生")
@invalidates_cache("classes")
async def batch_invite_students(
    class_id: int,
    student_usernames: List[str],
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    批量邀请学生加入班级（仅教师可用）
    
    - **student_usernames**: 学生用户名列表
    """
    try:
        # 检查权限
        if current_user.role != "teacher":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只有教师可以邀请学生"
            )
        
        # 检查班级是否存在且属于当前教师
        class_query = classes_table.select().where(
            sa.and_(
                classes_table.c.id == class_id,
                classes_table.c.teacher_id == current_user.id,
                classes_table.c.is_active == True
            )
        )
        target_class = await database.fetch_one(class_query)
        
        if not target_class:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="班级不存在或无权限访问"
            )
        
        # 查找学生
        students_query = users_table.select().where(
            sa.and_(
                users_table.c.username.in_(student_usernames),
                users_table.c.role == "student",
                users_table.c.is_active == True
            )
        )
        students = await database.fetch_all(students_query)
        
        found_usernames = [s.username for s in students]
        not_found = [u for u in student_usernames if u not in found_usernames]
        
        # 批量添加学生
        success_count = 0
        already_in_class = []
        
        for student in students:
            # 检查是否已在班级中
            existing_query = class_students_table.select().where(
                sa.and_(
                    class_students_table.c.class_id == class_id,
                    class_students_table.c.student_id == student.id
                )
            )
            existing = await database.fetch_one(existing_query)
            
            if existing:
                if existing.is_active:
                    already_in_class.append(student.username)
                else:
                    # 重新激活
                    update_query = class_students_table.update().where(
                        class_students_table.c.id == existing.id
                    ).values(is_active=True)
                    await database.execute(update_query)
                    success_count += 1
            else:
                # 新增学生
                insert_query = class_students_table.insert().values(
                    class_id=class_id,
                    student_id=student.id,
                    is_active=True
                )
                await database.execute(insert_query)
                success_count += 1
        
        return ResponseModel(
            success=True,
            message=f"批量邀请完成，成功添加{success_count}名学生",
            data={
                "success_count": success_count,
                "total_requested": len(student_usernames),
                "already_in_class": already_in_class,
                "not_found": not_found
            }
        )
        
    except HTTPException:
        raise
    except (sa.exc.IntegrityError, sa.exc.OperationalError, AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"批量邀请学生失败: {str(e)}"
        )


@router.get("/{class_id}/export", summary="导出班级数据")
async def export_class_data(
    class_id: int,
    format: str = Query("csv", description="导出格式: csv, excel"),
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    导出班级数据（仅教师可用）
    
    导出包括学生信息、成绩等数据
    """
    try:
        # 检查权限
        if current_user.role != "teacher":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只有教师可以导出班级数据"
            )
        
        # 检查班级是否存在且属于当前教师
        class_query = classes_table.select().where(
            sa.and_(
                classes_table.c.id == class_id,
                classes_table.c.teacher_id == current_user.id,
                classes_table.c.is_active == True
            )
        )
        target_class = await database.fetch_one(class_query)
        
        if not target_class:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="班级不存在或无权限访问"
            )
        
        # 获取学生信息和成绩
        export_query = sa.select(
            users_table.c.username,
            users_table.c.real_name,
            users_table.c.email,
            class_students_table.c.joined_at
        ).select_from(
            class_students_table.join(users_table)
        ).where(
            sa.and_(
                class_students_table.c.class_id == class_id,
                class_students_table.c.is_active == True
            )
        ).order_by(users_table.c.real_name)
        
        students_data = await database.fetch_all(export_query)
        
        # 构造导出数据
        export_data = {
            "class_info": {
                "class_name": target_class.class_name,
                "class_code": target_class.class_code,
                "subject": target_class.subject,
                "grade_level": target_class.grade_level,
                "teacher_name": current_user.real_name
            },
            "students": [
                {
                    "username": s.username,
                    "real_name": s.real_name,
                    "email": s.email,
                    "joined_at": str(s.joined_at)
                }
                for s in students_data
            ],
            "export_time": datetime.now().isoformat(),
            "total_students": len(students_data)
        }
        
        return ResponseModel(
            success=True,
            message="导出数据生成成功",
            data=export_data
        )
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError, TypeError, ValueError, ZeroDivisionError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"导出班级数据失败: {str(e)}"
        ) 