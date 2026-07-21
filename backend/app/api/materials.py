#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI助教系统 - 学习资料管理API

可见性模型：material_course_visibility（material_id + course_id）
- 空表 = 全员公开
- 有记录 = 仅指定课程的学生可见（课程已关联班级，学生在该课程所在班级即可见）
- 课程比班级更细粒度：同一班级的不同科目可分别设置可见性，避免一个老师带同班两门课时资料混乱
"""

from fastapi import APIRouter, HTTPException, status, Depends, Query, UploadFile, File, Form
from typing import List, Optional
import sqlalchemy as sa
import logging
from datetime import datetime
from pathlib import Path

from app.core.database import (
    database, files_table, users_table,
    classes_table, class_students_table, courses_table,
    material_course_visibility_table
)
from app.models.schemas import ResponseModel
from app.utils.security import get_current_user_id, get_current_user_with_role, SecurityLogger
from app.api.files import upload_file, resolve_safe_path

router = APIRouter()
logger = logging.getLogger(__name__)


def build_student_visibility_filter(current_user_id: int):
    """学生可见性 WHERE 子句：自己上传 OR 公开教师资料 OR 限课程且学生在该课程所在班级内。

    用 scalar_subquery 而非 JOIN，避免一条资料有多个可见课程时 row 翻倍导致 pagination.total 失真。
    调用方需在 select_from 中包含 files_table 和 users_table（JOIN）。

    限课程可见性判断链：
    material_course_visibility.course_id → courses_table.class_id → class_students（student_id 在该班）
    """
    visibility_count_subq = sa.select(sa.func.count()).select_from(
        material_course_visibility_table
    ).where(
        material_course_visibility_table.c.material_id == files_table.c.id
    ).scalar_subquery()

    student_in_visible_course_subq = sa.select(sa.func.count()).select_from(
        material_course_visibility_table.join(
            courses_table,
            material_course_visibility_table.c.course_id == courses_table.c.id
        ).join(
            class_students_table,
            courses_table.c.class_id == class_students_table.c.class_id
        )
    ).where(
        sa.and_(
            material_course_visibility_table.c.material_id == files_table.c.id,
            class_students_table.c.student_id == current_user_id,
            class_students_table.c.is_active == True,  # noqa: E712
        )
    ).scalar_subquery()

    return sa.or_(
        files_table.c.uploader_id == current_user_id,
        sa.and_(visibility_count_subq == 0, users_table.c.role == "teacher"),
        student_in_visible_course_subq > 0,
    )


@router.get("/", summary="获取学习资料列表")
async def get_materials(
    page: int = Query(1, ge=1, description="页码"),
    limit: int = Query(20, ge=1, le=100, description="每页数量"),
    file_type: Optional[str] = Query(None, description="文件类型筛选"),
    subject: Optional[str] = Query(None, description="科目筛选"),
    search: Optional[str] = Query(None, description="搜索关键词"),
    sort_by: str = Query("newest", description="排序方式: newest/oldest/name/downloads"),
    current_user: dict = Depends(get_current_user_with_role)
):
    """获取学习资料列表，支持多种筛选和排序"""
    try:
        # 可见课程数子查询（用于响应里展示"限 N 个课程"）
        visible_course_count_subq = sa.select(sa.func.count()).select_from(
            material_course_visibility_table
        ).where(
            material_course_visibility_table.c.material_id == files_table.c.id
        ).scalar_subquery().label("visible_course_count")

        # 构建基础查询 - files JOIN users LEFT JOIN courses（取第一个可见课程的名称用于展示）
        # 注：一条资料可能关联多个课程，这里用标量子查询取课程名列表聚合，避免 row 翻倍
        course_names_subq = sa.select(
            sa.func.group_concat(courses_table.c.course_name.distinct())
        ).select_from(
            material_course_visibility_table.join(
                courses_table,
                material_course_visibility_table.c.course_id == courses_table.c.id
            )
        ).where(
            material_course_visibility_table.c.material_id == files_table.c.id
        ).scalar_subquery().label("course_names")

        base_query = sa.select(
            files_table.c.id,
            files_table.c.file_name,
            files_table.c.file_path,
            files_table.c.file_type,
            files_table.c.file_size,
            files_table.c.created_at,
            files_table.c.uploader_id,
            users_table.c.real_name.label("uploader_name"),
            users_table.c.role.label("uploader_role"),
            visible_course_count_subq,
            course_names_subq
        ).select_from(
            files_table.join(users_table, files_table.c.uploader_id == users_table.c.id)
        ).where(
            files_table.c.related_type == "materials"
        )

        # 学生可见性过滤
        if current_user['role'] == "student":
            base_query = base_query.where(build_student_visibility_filter(current_user['id']))

        # 文件类型筛选
        if file_type:
            if file_type == "pdf":
                base_query = base_query.where(files_table.c.file_type == "pdf")
            elif file_type == "doc":
                base_query = base_query.where(files_table.c.file_type.in_(["doc", "docx"]))
            elif file_type == "ppt":
                base_query = base_query.where(files_table.c.file_type.in_(["ppt", "pptx"]))
            elif file_type == "video":
                base_query = base_query.where(files_table.c.file_type.in_(["mp4", "avi", "mov", "wmv"]))
            elif file_type == "image":
                base_query = base_query.where(files_table.c.file_type.in_(["jpg", "jpeg", "png", "gif", "bmp"]))
            elif file_type == "audio":
                base_query = base_query.where(files_table.c.file_type.in_(["mp3", "wav", "flac"]))

        # 关键词搜索
        if search:
            search_pattern = f"%{search}%"
            base_query = base_query.where(files_table.c.file_name.like(search_pattern))

        # 排序
        if sort_by == "newest":
            base_query = base_query.order_by(files_table.c.created_at.desc())
        elif sort_by == "oldest":
            base_query = base_query.order_by(files_table.c.created_at.asc())
        elif sort_by == "name":
            base_query = base_query.order_by(files_table.c.file_name.asc())
        else:
            base_query = base_query.order_by(files_table.c.created_at.desc())

        # 获取总数（条件与 base_query 一致）
        count_query = sa.select(sa.func.count()).select_from(
            files_table.join(users_table, files_table.c.uploader_id == users_table.c.id)
        ).where(files_table.c.related_type == "materials")

        if current_user['role'] == "student":
            count_query = count_query.where(build_student_visibility_filter(current_user['id']))

        if file_type:
            if file_type == "pdf":
                count_query = count_query.where(files_table.c.file_type == "pdf")
            elif file_type == "doc":
                count_query = count_query.where(files_table.c.file_type.in_(["doc", "docx"]))
            elif file_type == "ppt":
                count_query = count_query.where(files_table.c.file_type.in_(["ppt", "pptx"]))
            elif file_type == "video":
                count_query = count_query.where(files_table.c.file_type.in_(["mp4", "avi", "mov", "wmv"]))
            elif file_type == "image":
                count_query = count_query.where(files_table.c.file_type.in_(["jpg", "jpeg", "png", "gif", "bmp"]))
            elif file_type == "audio":
                count_query = count_query.where(files_table.c.file_type.in_(["mp3", "wav", "flac"]))

        if search:
            search_pattern = f"%{search}%"
            count_query = count_query.where(files_table.c.file_name.like(search_pattern))

        total = await database.fetch_val(count_query) or 0

        # 分页查询
        offset = (page - 1) * limit
        materials = await database.fetch_all(base_query.offset(offset).limit(limit))

        # 格式化响应数据
        material_list = []
        for material in materials:
            visible_count = material['visible_course_count'] or 0
            uploader_role = material['uploader_role']
            is_public = visible_count == 0 and uploader_role == "teacher"
            # course_names 形如 "数学,物理"
            course_names_str = material['course_names'] or ""
            course_names = [n for n in course_names_str.split(",") if n] if course_names_str else []

            file_info = {
                "id": material['id'],
                "file_name": material['file_name'],
                "file_path": material['file_path'],
                "file_type": material['file_type'],
                "file_size": material['file_size'],
                "created_at": material['created_at'],
                "uploader_id": material['uploader_id'],
                "uploader_name": material['uploader_name'],
                "uploader_role": uploader_role,
                "is_public": is_public,
                "visible_course_count": visible_count,
                "course_names": course_names,
                "can_download": True,
                "can_preview": material['file_type'] in ["pdf", "txt", "jpg", "jpeg", "png", "gif"]
            }

            # 添加标签和描述（基于文件名推断）
            tags = []
            description = ""
            filename_lower = material['file_name'].lower()
            if "数学" in filename_lower or "math" in filename_lower:
                tags.append("数学")
            if "物理" in filename_lower or "physics" in filename_lower:
                tags.append("物理")
            if "化学" in filename_lower or "chemistry" in filename_lower:
                tags.append("化学")
            if "英语" in filename_lower or "english" in filename_lower:
                tags.append("英语")
            if "计算机" in filename_lower or "computer" in filename_lower:
                tags.append("计算机")

            if material['file_type'] == "pdf":
                description = "PDF文档，适合阅读和打印"
            elif material['file_type'] in ["doc", "docx"]:
                description = "Word文档，可编辑文本内容"
            elif material['file_type'] in ["ppt", "pptx"]:
                description = "PowerPoint演示文稿"
            elif material['file_type'] in ["mp4", "avi", "mov"]:
                description = "视频文件，包含音频和图像"
            elif material['file_type'] in ["jpg", "jpeg", "png", "gif"]:
                description = "图片文件，可直接预览"

            file_info.update({
                "tags": tags,
                "description": description,
                "subject": course_names[0] if course_names else (tags[0] if tags else "通用")
            })

            material_list.append(file_info)

        return ResponseModel(
            success=True,
            message="获取学习资料列表成功",
            data={
                "materials": material_list,
                "pagination": {
                    "total": total,
                    "page": page,
                    "limit": limit,
                    "pages": (total + limit - 1) // limit
                },
                "filters": {
                    "file_type": file_type,
                    "subject": subject,
                    "search": search,
                    "sort_by": sort_by
                }
            }
        )

    except (sa.exc.OperationalError, AttributeError, TypeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取学习资料列表失败: {str(e)}"
        )


@router.post("/upload", summary="上传学习资料")
async def upload_material(
    file: UploadFile = File(...),
    title: Optional[str] = Form(None, description="资料标题"),
    description: Optional[str] = Form(None, description="资料描述"),
    subject: Optional[str] = Form(None, description="所属科目"),
    tags: Optional[str] = Form(None, description="标签，逗号分隔"),
    visible_course_ids: List[int] = Form([], description="可见课程ID列表，空=公开"),
    current_user: dict = Depends(get_current_user_with_role)
):
    """上传学习资料。

    可见性：visible_course_ids 为空 = 全员公开；非空 = 仅指定课程所在班级的学生可见。
    课程已关联班级，选课程即隐含选班级，且能区分同一班级的不同科目。
    """
    try:
        # 1. role 校验
        if current_user['role'] not in ('teacher', 'admin'):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="仅教师可上传学习资料"
            )

        # 2. 课程归属校验（教师只能选自己班级下的课程；admin 可选任意）
        unique_course_ids = sorted(set(visible_course_ids))
        if unique_course_ids and current_user['role'] == 'teacher':
            # 教师拥有 = courses.class_id 对应的 classes.teacher_id == current_user.id
            own_query = sa.select(courses_table.c.id).select_from(
                courses_table.join(
                    classes_table,
                    courses_table.c.class_id == classes_table.c.id
                )
            ).where(sa.and_(
                classes_table.c.teacher_id == current_user['id'],
                classes_table.c.is_active == True,  # noqa: E712
                courses_table.c.id.in_(unique_course_ids)
            ))
            own_set = {r['id'] for r in await database.fetch_all(own_query)}
            invalid = set(unique_course_ids) - own_set
            if invalid:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"无权对以下课程设置可见性: {sorted(invalid)}"
                )

        # 3. 调用通用文件上传API
        upload_result = await upload_file(
            file=file,
            file_type="materials",
            related_id=None,
            current_user=current_user
        )

        if not upload_result.success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=upload_result.message
            )

        # 4. 批量插入 visibility 记录
        file_id = upload_result.data['file_id']
        for cid in unique_course_ids:
            await database.execute(
                material_course_visibility_table.insert().values(
                    material_id=file_id, course_id=cid
                )
            )

        SecurityLogger.log_api_access(
            current_user['id'],
            "/api/materials/upload",
            "POST",
            f"上传资料: {file.filename}, 可见课程: {unique_course_ids}"
        )

        return ResponseModel(
            success=True,
            message="学习资料上传成功",
            data={
                **upload_result.data,
                "title": title or file.filename,
                "description": description,
                "subject": subject,
                "tags": tags.split(",") if tags else [],
                "uploader": current_user['real_name'],
                "upload_time": datetime.now().isoformat(),
                "is_public": len(unique_course_ids) == 0,
                "visible_course_ids": unique_course_ids
            }
        )

    except HTTPException:
        raise
    except (sa.exc.IntegrityError, sa.exc.OperationalError, OSError, AttributeError, TypeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"上传学习资料失败: {str(e)}"
        )


@router.get("/categories", summary="获取资料分类统计")
async def get_material_categories(
    current_user: dict = Depends(get_current_user_with_role)
):
    """获取学习资料的分类统计信息"""
    try:
        type_stats_query = sa.select(
            files_table.c.file_type,
            sa.func.count().label('count')
        ).select_from(
            files_table.join(users_table, files_table.c.uploader_id == users_table.c.id)
        ).where(
            files_table.c.related_type == "materials"
        )

        if current_user['role'] == "student":
            type_stats_query = type_stats_query.where(
                build_student_visibility_filter(current_user['id'])
            )

        type_stats_query = type_stats_query.group_by(files_table.c.file_type)
        type_stats = await database.fetch_all(type_stats_query)

        categories = {
            "pdf": {"name": "PDF文档", "count": 0, "icon": "fas fa-file-pdf"},
            "doc": {"name": "Word文档", "count": 0, "icon": "fas fa-file-word"},
            "ppt": {"name": "PPT课件", "count": 0, "icon": "fas fa-file-powerpoint"},
            "video": {"name": "视频资料", "count": 0, "icon": "fas fa-video"},
            "image": {"name": "图片资料", "count": 0, "icon": "fas fa-image"},
            "audio": {"name": "音频资料", "count": 0, "icon": "fas fa-music"},
            "other": {"name": "其他文件", "count": 0, "icon": "fas fa-file"}
        }

        for stat in type_stats:
            raw_type = stat['file_type'] if stat['file_type'] else ""
            file_type = raw_type.lower() if raw_type else "other"
            count = stat['count']

            if file_type == "pdf":
                categories["pdf"]["count"] += count
            elif file_type in ["doc", "docx"]:
                categories["doc"]["count"] += count
            elif file_type in ["ppt", "pptx"]:
                categories["ppt"]["count"] += count
            elif file_type in ["mp4", "avi", "mov", "wmv"]:
                categories["video"]["count"] += count
            elif file_type in ["jpg", "jpeg", "png", "gif", "bmp"]:
                categories["image"]["count"] += count
            elif file_type in ["mp3", "wav", "flac"]:
                categories["audio"]["count"] += count
            else:
                categories["other"]["count"] += count

        total_query = sa.select(sa.func.count()).select_from(
            files_table.join(users_table, files_table.c.uploader_id == users_table.c.id)
        ).where(files_table.c.related_type == "materials")

        if current_user['role'] == "student":
            total_query = total_query.where(
                build_student_visibility_filter(current_user['id'])
            )

        total_count = await database.fetch_val(total_query) or 0

        return ResponseModel(
            success=True,
            message="获取资料分类成功",
            data={
                "categories": categories,
                "total_count": total_count,
                "user_role": current_user['role']
            }
        )

    except (sa.exc.SQLAlchemyError, AttributeError, TypeError, KeyError) as e:
        logger.exception("获取资料分类失败")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取资料分类失败: {str(e)}"
        )


@router.get("/recent", summary="获取最近上传的资料")
async def get_recent_materials(
    limit: int = Query(10, ge=1, le=50, description="返回数量"),
    current_user: dict = Depends(get_current_user_with_role)
):
    """获取最近上传的学习资料"""
    try:
        query = sa.select(
            files_table.c.id,
            files_table.c.file_name,
            files_table.c.file_type,
            files_table.c.file_size,
            files_table.c.created_at,
            users_table.c.real_name.label("uploader_name")
        ).select_from(
            files_table.join(users_table, files_table.c.uploader_id == users_table.c.id)
        ).where(
            files_table.c.related_type == "materials"
        )

        if current_user['role'] == "student":
            query = query.where(build_student_visibility_filter(current_user['id']))

        query = query.order_by(files_table.c.created_at.desc()).limit(limit)
        recent_materials = await database.fetch_all(query)

        return ResponseModel(
            success=True,
            message="获取最近资料成功",
            data={
                "materials": [dict(material) for material in recent_materials],
                "count": len(recent_materials)
            }
        )

    except (sa.exc.OperationalError, AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取最近资料失败: {str(e)}"
        )


@router.get("/search", summary="搜索学习资料")
async def search_materials(
    q: str = Query(..., description="搜索关键词"),
    file_type: Optional[str] = Query(None, description="文件类型筛选"),
    page: int = Query(1, ge=1, description="页码"),
    limit: int = Query(20, ge=1, le=100, description="每页数量"),
    current_user: dict = Depends(get_current_user_with_role)
):
    """搜索学习资料"""
    try:
        search_pattern = f"%{q}%"

        base_query = sa.select(
            files_table.c.id,
            files_table.c.file_name,
            files_table.c.file_path,
            files_table.c.file_type,
            files_table.c.file_size,
            files_table.c.created_at,
            users_table.c.real_name.label("uploader_name")
        ).select_from(
            files_table.join(users_table, files_table.c.uploader_id == users_table.c.id)
        ).where(
            sa.and_(
                files_table.c.related_type == "materials",
                files_table.c.file_name.like(search_pattern)
            )
        )

        if current_user['role'] == "student":
            base_query = base_query.where(build_student_visibility_filter(current_user['id']))

        if file_type:
            if file_type == "doc":
                base_query = base_query.where(files_table.c.file_type.in_(["doc", "docx"]))
            elif file_type == "ppt":
                base_query = base_query.where(files_table.c.file_type.in_(["ppt", "pptx"]))
            elif file_type == "video":
                base_query = base_query.where(files_table.c.file_type.in_(["mp4", "avi", "mov", "wmv"]))
            elif file_type == "image":
                base_query = base_query.where(files_table.c.file_type.in_(["jpg", "jpeg", "png", "gif"]))
            else:
                base_query = base_query.where(files_table.c.file_type == file_type)

        count_query = sa.select(sa.func.count()).select_from(
            files_table.join(users_table, files_table.c.uploader_id == users_table.c.id)
        ).where(
            sa.and_(
                files_table.c.related_type == "materials",
                files_table.c.file_name.like(search_pattern)
            )
        )

        if current_user['role'] == "student":
            count_query = count_query.where(build_student_visibility_filter(current_user['id']))

        if file_type:
            if file_type == "doc":
                count_query = count_query.where(files_table.c.file_type.in_(["doc", "docx"]))
            elif file_type == "ppt":
                count_query = count_query.where(files_table.c.file_type.in_(["ppt", "pptx"]))
            elif file_type == "video":
                count_query = count_query.where(files_table.c.file_type.in_(["mp4", "avi", "mov", "wmv"]))
            elif file_type == "image":
                count_query = count_query.where(files_table.c.file_type.in_(["jpg", "jpeg", "png", "gif"]))
            else:
                count_query = count_query.where(files_table.c.file_type == file_type)

        total = await database.fetch_val(count_query) or 0

        offset = (page - 1) * limit
        results = await database.fetch_all(
            base_query.order_by(files_table.c.created_at.desc()).offset(offset).limit(limit)
        )

        return ResponseModel(
            success=True,
            message=f"搜索到 {total} 个相关资料",
            data={
                "results": [dict(result) for result in results],
                "search_query": q,
                "total": total,
                "page": page,
                "limit": limit,
                "pages": (total + limit - 1) // limit
            }
        )

    except (sa.exc.OperationalError, AttributeError, TypeError, ValueError, ZeroDivisionError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"搜索资料失败: {str(e)}"
        )


@router.get("/statistics", summary="获取资料统计信息")
async def get_material_statistics(
    current_user: dict = Depends(get_current_user_with_role)
):
    """获取学习资料的统计信息"""
    try:
        base_condition = files_table.c.related_type == "materials"

        if current_user['role'] == "student":
            base_condition = sa.and_(
                base_condition,
                build_student_visibility_filter(current_user['id'])
            )

        total_query = sa.select(sa.func.count()).select_from(
            files_table.join(users_table, files_table.c.uploader_id == users_table.c.id)
        ).where(base_condition)
        total_materials = await database.fetch_val(total_query) or 0

        month_start = datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        monthly_query = sa.select(sa.func.count()).select_from(
            files_table.join(users_table, files_table.c.uploader_id == users_table.c.id)
        ).where(
            sa.and_(
                base_condition,
                files_table.c.created_at >= month_start
            )
        )
        monthly_materials = await database.fetch_val(monthly_query) or 0

        type_stats_query = sa.select(
            files_table.c.file_type,
            sa.func.count().label('count')
        ).select_from(
            files_table.join(users_table, files_table.c.uploader_id == users_table.c.id)
        ).where(base_condition).group_by(files_table.c.file_type)

        type_stats = await database.fetch_all(type_stats_query)

        my_materials = 0
        if current_user['role'] == "teacher":
            my_query = sa.select(sa.func.count()).select_from(files_table).where(
                sa.and_(
                    files_table.c.related_type == "materials",
                    files_table.c.uploader_id == current_user['id']
                )
            )
            my_materials = await database.fetch_val(my_query) or 0

        return ResponseModel(
            success=True,
            message="获取资料统计成功",
            data={
                "overview": {
                    "total_materials": total_materials,
                    "monthly_materials": monthly_materials,
                    "my_materials": my_materials if current_user['role'] == "teacher" else None
                },
                "type_distribution": [
                    {"type": stat['file_type'], "count": stat['count']}
                    for stat in type_stats
                ],
                "user_role": current_user['role']
            }
        )

    except (sa.exc.OperationalError, AttributeError, TypeError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取资料统计失败: {str(e)}"
        )


@router.get("/{material_id}/visibility", summary="获取资料可见性设置")
async def get_material_visibility(
    material_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """获取学习资料的课程可见性设置（仅上传者或管理员）"""
    try:
        material = await database.fetch_one(
            files_table.select().where(sa.and_(
                files_table.c.id == material_id,
                files_table.c.related_type == "materials"
            ))
        )
        if not material:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="学习资料不存在"
            )

        if material['uploader_id'] != current_user['id'] and current_user['role'] != 'admin':
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权查看此资料的可见性设置"
            )

        # 查询可见课程（含课程名和所在班级名）
        visible_courses = await database.fetch_all(
            sa.select(
                courses_table.c.id.label("course_id"),
                courses_table.c.course_name,
                courses_table.c.class_id,
                classes_table.c.class_name
            ).select_from(
                material_course_visibility_table.join(
                    courses_table,
                    material_course_visibility_table.c.course_id == courses_table.c.id
                ).join(
                    classes_table,
                    courses_table.c.class_id == classes_table.c.id
                )
            ).where(
                material_course_visibility_table.c.material_id == material_id
            )
        )

        return ResponseModel(
            success=True,
            message="获取可见性设置成功",
            data={
                "material_id": material_id,
                "is_public": len(visible_courses) == 0,
                "visible_courses": [dict(c) for c in visible_courses]
            }
        )

    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError, TypeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取可见性设置失败: {str(e)}"
        )


@router.put("/{material_id}/visibility", summary="修改资料可见性设置")
async def update_material_visibility(
    material_id: int,
    visible_course_ids: List[int] = Form([], description="可见课程ID列表，空=公开"),
    current_user: dict = Depends(get_current_user_with_role)
):
    """修改学习资料的课程可见性（仅上传者或管理员）"""
    try:
        material = await database.fetch_one(
            files_table.select().where(sa.and_(
                files_table.c.id == material_id,
                files_table.c.related_type == "materials"
            ))
        )
        if not material:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="学习资料不存在"
            )

        if material['uploader_id'] != current_user['id'] and current_user['role'] != 'admin':
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权修改此资料的可见性设置"
            )

        # 课程归属校验（教师只能选自己班级下的课程）
        unique_course_ids = sorted(set(visible_course_ids))
        if unique_course_ids and current_user['role'] == 'teacher':
            own_query = sa.select(courses_table.c.id).select_from(
                courses_table.join(
                    classes_table,
                    courses_table.c.class_id == classes_table.c.id
                )
            ).where(sa.and_(
                classes_table.c.teacher_id == current_user['id'],
                classes_table.c.is_active == True,  # noqa: E712
                courses_table.c.id.in_(unique_course_ids)
            ))
            own_set = {r['id'] for r in await database.fetch_all(own_query)}
            invalid = set(unique_course_ids) - own_set
            if invalid:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"无权对以下课程设置可见性: {sorted(invalid)}"
                )

        # 整批替换：先删后插
        await database.execute(
            material_course_visibility_table.delete().where(
                material_course_visibility_table.c.material_id == material_id
            )
        )
        for cid in unique_course_ids:
            await database.execute(
                material_course_visibility_table.insert().values(
                    material_id=material_id, course_id=cid
                )
            )

        SecurityLogger.log_api_access(
            current_user['id'],
            f"/api/materials/{material_id}/visibility",
            "PUT",
            f"修改可见性: {unique_course_ids}"
        )

        return ResponseModel(
            success=True,
            message="可见性设置已更新",
            data={
                "material_id": material_id,
                "is_public": len(unique_course_ids) == 0,
                "visible_course_ids": unique_course_ids
            }
        )

    except HTTPException:
        raise
    except (sa.exc.IntegrityError, sa.exc.OperationalError, AttributeError, TypeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"修改可见性设置失败: {str(e)}"
        )


@router.delete("/{material_id}", summary="删除学习资料")
async def delete_material(
    material_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """删除学习资料（仅限上传者或管理员）"""
    try:
        query = files_table.select().where(
            sa.and_(
                files_table.c.id == material_id,
                files_table.c.related_type == "materials"
            )
        )
        material = await database.fetch_one(query)

        if not material:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="学习资料不存在"
            )

        if material['uploader_id'] != current_user['id'] and current_user['role'] != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只能删除自己上传的资料"
            )

        # 先删除可见性关联记录
        await database.execute(
            material_course_visibility_table.delete().where(
                material_course_visibility_table.c.material_id == material_id
            )
        )

        # 删除文件记录
        delete_query = files_table.delete().where(files_table.c.id == material_id)
        await database.execute(delete_query)

        # 删除物理文件
        try:
            file_path = resolve_safe_path(material['file_path'])
            if file_path.exists():
                file_path.unlink()
                logger.info(f"已删除物理文件: {file_path}")
            else:
                logger.warning(f"物理文件不存在（可能已被清理）: {material['file_path']}")
        except (OSError, HTTPException) as e:
            logger.warning(f"删除物理文件失败: {str(e)}")

        SecurityLogger.log_api_access(
            current_user['id'],
            f"/api/materials/{material_id}",
            "DELETE",
            f"删除资料: {material['file_name']}"
        )

        return ResponseModel(
            success=True,
            message="学习资料删除成功",
            data={"material_id": material_id, "file_name": material['file_name']}
        )

    except HTTPException:
        raise
    except (sa.exc.OperationalError, sa.exc.IntegrityError, OSError, AttributeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"删除学习资料失败: {str(e)}"
        )
