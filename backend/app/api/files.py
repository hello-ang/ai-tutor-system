#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI助教系统 - 文件管理API
"""

from fastapi import APIRouter, HTTPException, status, Depends, UploadFile, File, Form
from fastapi.responses import FileResponse
from typing import List, Optional
import sqlalchemy as sa
from datetime import datetime
import os
import shutil
import uuid
import logging
from pathlib import Path
import mimetypes
import base64
from PIL import Image, UnidentifiedImageError
import fitz  # PyMuPDF for PDF preview

logger = logging.getLogger(__name__)

from app.core.database import (
    database, files_table, users_table,
    material_course_visibility_table, courses_table, class_students_table
)
from app.models.schemas import ResponseModel
from app.utils.security import get_current_user_id, get_current_user_with_role, SecurityLogger
from app.core.config import settings

router = APIRouter()


async def check_material_visibility(file_record, current_user) -> None:
    """对非 owner 且非 teacher/admin 的用户执行访问控制。

    - 上传者本人 / 教师 / 管理员：应在调用前已放过（此函数仍做防御性检查）
    - materials 类型：公开（visibility 表无记录）放过；限课程则需学生在该课程所在班级内
    - 非 materials 类型（assignments/submissions/lesson_plans/avatars）：拒绝
      （学生不应能下载/预览他人的作业、提交、教案、头像等）

    限课程可见性判断链：
    material_course_visibility.course_id → courses.class_id → class_students（student_id 在该班）
    """
    if file_record['uploader_id'] == current_user['id']:
        return
    if current_user['role'] in ('teacher', 'admin'):
        return
    # 学生访问
    if file_record['related_type'] != 'materials':
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="没有权限访问此文件"
        )
    # materials 类型：先看是否公开
    vis_count = await database.fetch_val(
        sa.select(sa.func.count()).select_from(material_course_visibility_table).where(
            material_course_visibility_table.c.material_id == file_record['id']
        )
    )
    if vis_count == 0:
        return  # 公开
    # 限课程：学生是否在该课程所在班级内
    in_course_class = await database.fetch_val(
        sa.select(sa.func.count()).select_from(
            material_course_visibility_table.join(
                courses_table,
                material_course_visibility_table.c.course_id == courses_table.c.id
            ).join(
                class_students_table,
                courses_table.c.class_id == class_students_table.c.class_id
            )
        ).where(sa.and_(
            material_course_visibility_table.c.material_id == file_record['id'],
            class_students_table.c.student_id == current_user['id'],
            class_students_table.c.is_active == True,  # noqa: E712
        ))
    )
    if not in_course_class:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="该资料对您所在班级不可见"
        )

# 创建上传目录
UPLOAD_DIR = Path(settings.UPLOAD_DIR)
UPLOAD_DIR.mkdir(exist_ok=True)

# 子目录结构
# 注意：键名必须与目录名一致，related_type/file_type/relative_path 前缀全部用同一个值
SUBDIRS = {
    'assignments': UPLOAD_DIR / 'assignments',
    'submissions': UPLOAD_DIR / 'submissions',
    'lesson_plans': UPLOAD_DIR / 'lesson_plans',
    'materials': UPLOAD_DIR / 'materials',
    'avatars': UPLOAD_DIR / 'avatars'
}

for subdir in SUBDIRS.values():
    subdir.mkdir(exist_ok=True)


def get_file_extension(filename: str) -> str:
    """获取文件扩展名"""
    return filename.split('.')[-1].lower() if '.' in filename else ''


def is_allowed_file(filename: str, file_type: str) -> bool:
    """检查文件类型是否允许"""
    ext = get_file_extension(filename)

    if file_type == 'image':
        return ext in ['jpg', 'jpeg', 'png', 'gif', 'bmp']
    elif file_type == 'document':
        return ext in ['pdf', 'doc', 'docx', 'txt', 'ppt', 'pptx', 'xls', 'xlsx']
    elif file_type == 'code':
        return ext in ['py', 'java', 'cpp', 'c', 'js', 'html', 'css', 'sql']
    elif file_type == 'archive':
        return ext in ['zip', 'rar', '7z', 'tar', 'gz']
    elif file_type == 'all':
        # 学习资料等场景：允许所有上述类型的并集 + 常见多媒体格式
        return ext in [
            'pdf', 'doc', 'docx', 'txt', 'ppt', 'pptx', 'xls', 'xlsx',
            'jpg', 'jpeg', 'png', 'gif', 'bmp',
            'mp4', 'avi', 'mov', 'mkv', 'flv',
            'mp3', 'wav', 'flac', 'aac',
            'zip', 'rar', '7z', 'tar', 'gz',
            'py', 'java', 'cpp', 'c', 'js', 'html', 'css', 'sql',
        ]
    else:
        return ext in getattr(settings, 'ALLOWED_EXTENSIONS', ['pdf', 'doc', 'docx', 'txt', 'jpg', 'jpeg', 'png', 'gif'])


def generate_filename(original_filename: str, user_id: int) -> str:
    """生成唯一文件名"""
    ext = get_file_extension(original_filename)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_id = str(uuid.uuid4())[:8]
    return f"{user_id}_{timestamp}_{unique_id}.{ext}"


def resolve_safe_path(relative_path: str) -> Path:
    """将数据库存储的相对路径解析为绝对路径，并校验未逃逸出 UPLOAD_DIR。

    防止路径穿越攻击（如 file_path 被篡改为 ../../etc/passwd）。
    """
    resolved = (UPLOAD_DIR / relative_path).resolve()
    upload_root = UPLOAD_DIR.resolve()
    if not resolved.is_relative_to(upload_root):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="非法文件路径"
        )
    return resolved


@router.post("/upload", response_model=ResponseModel, summary="上传文件")
async def upload_file(
    file: UploadFile = File(...),
    file_type: str = Form(..., description="文件类型: assignment/submission/lesson_plan/materials/avatar"),
    related_id: Optional[int] = Form(None, description="关联对象ID"),
    current_user: dict = Depends(get_current_user_with_role)
):
    """
    上传文件

    - **file**: 上传的文件
    - **file_type**: 文件类型（与 SUBDIRS 键名、related_type、relative_path 前缀完全一致）
    - **related_id**: 关联的对象ID（如作业ID、提交ID等）
    """
    try:
        # 验证文件类型
        if file_type not in SUBDIRS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"不支持的文件类型: {file_type}"
            )

        # 检查文件大小
        if file.size > settings.MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"文件大小超过限制 ({settings.MAX_FILE_SIZE // 1024 // 1024}MB)"
            )

        # 检查文件扩展名（根据文件类型选择检查规则）
        FILE_CHECK_MAP = {
            'assignment': 'document',
            'submission': 'document',
            'lesson_plan': 'document',
            'materials': 'all',      # 学习资料支持文档/图片/视频/音频/代码/压缩包
            'avatar': 'image',
        }
        check_type = FILE_CHECK_MAP.get(file_type, 'document')
        if not is_allowed_file(file.filename, check_type):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"不支持的文件格式（允许: {check_type}）"
            )

        # 生成文件名和路径
        filename = generate_filename(file.filename, current_user['id'])
        file_path = SUBDIRS[file_type] / filename

        # 保存文件
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # 记录到数据库
        # file_type 与 SUBDIRS 键名、目录名完全一致，直接用作 relative_path 前缀
        relative_path = f"{file_type}/{filename}"
        insert_query = files_table.insert().values(
            uploader_id=current_user['id'],
            file_name=file.filename,
            file_path=relative_path,
            file_type=get_file_extension(file.filename),
            file_size=file.size,
            related_type=file_type,
            related_id=related_id
        )
        
        file_id = await database.execute(insert_query)
        
        # 记录日志
        SecurityLogger.log_api_access(current_user['id'], "/api/files/upload", "POST")
        
        return ResponseModel(
            success=True,
            message="文件上传成功",
            data={
                "file_id": file_id,
                "filename": filename,
                "file_path": relative_path,
                "file_size": file.size
            }
        )
        
    except HTTPException:
        raise
    except (sa.exc.IntegrityError, sa.exc.OperationalError, OSError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"文件上传失败: {str(e)}"
        )


@router.get("/download/{file_id}", summary="下载文件")
async def download_file(
    file_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """下载文件"""
    try:
        # 查询文件信息
        query = files_table.select().where(files_table.c.id == file_id)
        file_record = await database.fetch_one(query)
        
        if not file_record:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文件不存在"
            )
        
        # 权限检查：
        # - 上传者本人可下载
        # - 教师/管理员可下载
        # - 其他用户：对 materials 类型走可见性检查（公开或限班级且在班内）；
        #   非 materials 类型拒绝（防止越权下载他人作业/提交等）
        is_owner = file_record['uploader_id'] == current_user['id']
        is_teacher = current_user['role'] in ('teacher', 'admin')
        if not is_owner and not is_teacher:
            await check_material_visibility(file_record, current_user)
        
        # 构建完整文件路径
        full_path = resolve_safe_path(file_record.file_path)
        
        if not full_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文件已不存在"
            )
        
        return FileResponse(
            path=str(full_path),
            filename=file_record.file_name,
            media_type='application/octet-stream'
        )
        
    except HTTPException:
        raise
    except (OSError, PermissionError, UnicodeDecodeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"文件下载失败: {str(e)}"
        )


@router.get("/list", summary="获取文件列表")
async def get_file_list(
    file_type: Optional[str] = None,
    related_id: Optional[int] = None,
    current_user: dict = Depends(get_current_user_with_role)
):
    """获取用户的文件列表"""
    try:
        query = files_table.select().where(
            files_table.c.uploader_id == current_user['id']
        )
        
        if file_type:
            query = query.where(files_table.c.related_type == file_type)
        
        if related_id:
            query = query.where(files_table.c.related_id == related_id)
        
        query = query.order_by(files_table.c.created_at.desc())
        
        files = await database.fetch_all(query)
        
        file_list = []
        for file_record in files:
            file_list.append({
                "id": file_record.id,
                "file_name": file_record.file_name,
                "file_path": file_record.file_path,
                "file_type": file_record.file_type,
                "file_size": file_record.file_size,
                "related_type": file_record.related_type,
                "related_id": file_record.related_id,
                "created_at": file_record.created_at
            })
        
        return {
            "files": file_list,
            "total": len(file_list)
        }
        
    except (sa.exc.OperationalError, AttributeError, TypeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取文件列表失败: {str(e)}"
        )


@router.delete("/{file_id}", response_model=ResponseModel, summary="删除文件")
async def delete_file(
    file_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """删除文件"""
    try:
        # 查询文件信息
        query = files_table.select().where(files_table.c.id == file_id)
        file_record = await database.fetch_one(query)
        
        if not file_record:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文件不存在"
            )
        
        # 权限检查：仅上传者本人或管理员可删（与 materials.py 对齐，原 != 'teacher' 过宽）
        if file_record['uploader_id'] != current_user['id'] and current_user['role'] != 'admin':
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只能删除自己上传的文件"
            )

        # 删除物理文件
        full_path = resolve_safe_path(file_record.file_path)
        if full_path.exists():
            full_path.unlink()

        # 删除数据库记录
        delete_query = files_table.delete().where(files_table.c.id == file_id)
        await database.execute(delete_query)

        # 若为 materials 类型，联动删除可见性关联记录
        if file_record['related_type'] == 'materials':
            await database.execute(
                material_course_visibility_table.delete().where(
                    material_course_visibility_table.c.material_id == file_id
                )
            )
        
        return ResponseModel(
            success=True,
            message="文件删除成功"
        )
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, sa.exc.IntegrityError, AttributeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"文件删除失败: {str(e)}"
        )


@router.get("/preview/{file_id}", summary="文件预览")
async def preview_file(
    file_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """文件预览功能"""
    try:
        # 查询文件信息
        query = files_table.select().where(files_table.c.id == file_id)
        file_record = await database.fetch_one(query)
        
        if not file_record:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文件不存在"
            )
        
        # 权限检查：owner/teacher 放过；其他用户走可见性/越权检查
        is_owner = file_record['uploader_id'] == current_user['id']
        is_teacher = current_user['role'] in ('teacher', 'admin')
        if not is_owner and not is_teacher:
            await check_material_visibility(file_record, current_user)
        
        # 构建完整文件路径
        full_path = resolve_safe_path(file_record.file_path)
        
        if not full_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文件已不存在"
            )
        
        # 获取文件MIME类型
        mime_type, _ = mimetypes.guess_type(str(full_path))
        file_ext = get_file_extension(file_record.file_name)
        
        preview_data = {
            "file_id": file_id,
            "file_name": file_record.file_name,
            "file_type": file_ext,
            "mime_type": mime_type,
            "file_size": file_record.file_size,
            "preview_type": "unsupported",
            "content": None
        }
        
        # 根据文件类型生成预览
        if mime_type and mime_type.startswith('image/'):
            # 图片预览
            try:
                with open(full_path, "rb") as img_file:
                    img_base64 = base64.b64encode(img_file.read()).decode()
                    preview_data.update({
                        "preview_type": "image",
                        "content": f"data:{mime_type};base64,{img_base64}"
                    })
            except (OSError, UnicodeDecodeError, AttributeError) as e:
                logger.warning(f"图片预览失败: {str(e)}")
        
        elif file_ext == 'pdf':
            # PDF预览 - 生成第一页缩略图
            try:
                with fitz.open(str(full_path)) as doc:
                    if len(doc) > 0:
                        page = doc[0]
                        pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5))
                        img_data = pix.tobytes("png")
                        img_base64 = base64.b64encode(img_data).decode()

                        preview_data.update({
                            "preview_type": "pdf",
                            "content": f"data:image/png;base64,{img_base64}",
                            "page_count": len(doc)
                        })
            except (fitz.FileDataError, RuntimeError, OSError, ValueError) as e:
                logger.warning(f"PDF预览失败: {str(e)}")
        
        elif file_ext in ['txt', 'py', 'java', 'cpp', 'c', 'js', 'html', 'css', 'sql']:
            # 文本文件预览
            try:
                with open(full_path, 'r', encoding='utf-8') as text_file:
                    content = text_file.read(2000)  # 限制前2000字符
                    preview_data.update({
                        "preview_type": "text",
                        "content": content,
                        "language": file_ext
                    })
            except UnicodeDecodeError:
                try:
                    with open(full_path, 'r', encoding='gbk') as text_file:
                        content = text_file.read(2000)
                        preview_data.update({
                            "preview_type": "text",
                            "content": content,
                            "language": file_ext
                        })
                except (OSError, UnicodeDecodeError, AttributeError) as e:
                    logger.warning(f"文本文件预览失败: {str(e)}")
            except (OSError, UnicodeDecodeError, AttributeError) as e:
                logger.warning(f"文本文件预览失败: {str(e)}")
        
        elif file_ext in ['doc', 'docx']:
            # Word文档预览（需要转换为文本）
            try:
                if file_ext == 'docx':
                    import docx
                    doc = docx.Document(str(full_path))
                    content = '\n'.join([paragraph.text for paragraph in doc.paragraphs[:20]])
                    preview_data.update({
                        "preview_type": "document",
                        "content": content
                    })
            except (OSError, KeyError, AttributeError, ValueError) as e:
                print(f"Word文档预览失败: {str(e)}")
        
        return preview_data
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"文件预览失败: {str(e)}"
        )


@router.get("/thumbnail/{file_id}", summary="生成文件缩略图")
async def generate_thumbnail(
    file_id: int,
    size: int = 200,
    current_user: dict = Depends(get_current_user_with_role)
):
    """生成文件缩略图"""
    try:
        # 查询文件信息
        query = files_table.select().where(files_table.c.id == file_id)
        file_record = await database.fetch_one(query)
        
        if not file_record:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文件不存在"
            )
        
        # 权限检查：owner/teacher 放过；其他用户走可见性/越权检查
        is_owner = file_record['uploader_id'] == current_user['id']
        is_teacher = current_user['role'] in ('teacher', 'admin')
        if not is_owner and not is_teacher:
            await check_material_visibility(file_record, current_user)
        
        # 构建完整文件路径
        full_path = resolve_safe_path(file_record.file_path)
        
        if not full_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文件已不存在"
            )
        
        file_ext = get_file_extension(file_record.file_name)
        
        # 生成缩略图
        if file_ext in ['jpg', 'jpeg', 'png', 'gif', 'bmp']:
            # 图片缩略图
            try:
                with Image.open(full_path) as img:
                    img.thumbnail((size, size))
                    from io import BytesIO
                    buffer = BytesIO()
                    img.save(buffer, format='PNG')
                    buffer.seek(0)
                    
                    return FileResponse(
                        path=buffer,
                        media_type='image/png',
                        filename=f"thumbnail_{file_record.file_name}"
                    )
            except (OSError, UnidentifiedImageError, ValueError) as e:
                print(f"图片缩略图生成失败: {str(e)}")
        
        elif file_ext == 'pdf':
            # PDF缩略图
            try:
                with fitz.open(str(full_path)) as doc:
                    if len(doc) > 0:
                        page = doc[0]
                        pix = page.get_pixmap(matrix=fitz.Matrix(0.5, 0.5))
                        img_data = pix.tobytes("png")

                        from io import BytesIO
                        buffer = BytesIO(img_data)
                        buffer.seek(0)

                        return FileResponse(
                            path=buffer,
                            media_type='image/png',
                            filename=f"thumbnail_{file_record.file_name}.png"
                        )
            except (fitz.FileDataError, RuntimeError, OSError, ValueError) as e:
                logger.warning(f"PDF缩略图生成失败: {str(e)}")
        
        # 返回默认图标
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="无法生成缩略图"
        )
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"缩略图生成失败: {str(e)}"
        )


@router.get("/content/{file_id}", summary="获取文件可编辑内容")
async def get_file_content(
    file_id: int,
    current_user: dict = Depends(get_current_user_with_role)
):
    """获取文件的可编辑内容"""
    try:
        # 查询文件信息
        query = files_table.select().where(files_table.c.id == file_id)
        file_record = await database.fetch_one(query)
        
        if not file_record:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文件不存在"
            )
        
        # 权限检查：owner/teacher 放过；其他用户走可见性/越权检查
        is_owner = file_record['uploader_id'] == current_user['id']
        is_teacher = current_user['role'] in ('teacher', 'admin')
        if not is_owner and not is_teacher:
            await check_material_visibility(file_record, current_user)

        # 构建完整文件路径
        full_path = resolve_safe_path(file_record.file_path)

        if not full_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文件已不存在"
            )

        file_ext = get_file_extension(file_record.file_name)
        
        # 检查是否为可编辑文件类型
        editable_types = ['txt', 'py', 'java', 'cpp', 'c', 'js', 'html', 'css', 'sql', 'md', 'json', 'xml', 'yaml']
        if file_ext not in editable_types:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"文件类型 {file_ext} 不支持在线编辑"
            )
        
        # 读取文件内容
        content = ""
        try:
            with open(full_path, 'r', encoding='utf-8') as file:
                content = file.read()
        except UnicodeDecodeError:
            try:
                with open(full_path, 'r', encoding='gbk') as file:
                    content = file.read()
            except (OSError, UnicodeDecodeError, AttributeError) as e:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"文件编码不支持: {str(e)}"
                )
        
        return {
            "file_id": file_id,
            "file_name": file_record.file_name,
            "file_type": file_ext,
            "content": content,
            "file_size": len(content.encode('utf-8')),
            "editable": True,
            "last_modified": file_record.created_at
        }
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, AttributeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取文件内容失败: {str(e)}"
        )


@router.put("/content/{file_id}", response_model=ResponseModel, summary="保存文件编辑内容")
async def save_file_content(
    file_id: int,
    content: str = Form(..., description="新的文件内容"),
    create_backup: bool = Form(True, description="是否创建备份"),
    current_user: dict = Depends(get_current_user_with_role)
):
    """保存编辑后的文件内容"""
    try:
        # 查询文件信息
        query = files_table.select().where(files_table.c.id == file_id)
        file_record = await database.fetch_one(query)
        
        if not file_record:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文件不存在"
            )
        
        # 权限检查
        if file_record.uploader_id != current_user['id'] and current_user['role'] != 'teacher':
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="没有权限编辑此文件"
            )
        
        # 构建完整文件路径
        full_path = resolve_safe_path(file_record.file_path)
        
        if not full_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文件已不存在"
            )
        
        # 创建备份（如果需要）
        if create_backup:
            backup_path = full_path.with_suffix(f'{full_path.suffix}.backup.{datetime.now().strftime("%Y%m%d_%H%M%S")}')
            shutil.copy2(full_path, backup_path)
        
        # 保存新内容
        with open(full_path, 'w', encoding='utf-8') as file:
            file.write(content)
        
        # 更新数据库信息
        new_size = len(content.encode('utf-8'))
        update_query = files_table.update().where(
            files_table.c.id == file_id
        ).values(
            file_size=new_size,
            created_at=datetime.now()  # 更新修改时间
        )
        
        await database.execute(update_query)
        
        # 记录日志
        SecurityLogger.log_api_access(current_user['id'], f"/api/files/content/{file_id}", "PUT")
        
        return ResponseModel(
            success=True,
            message="文件保存成功",
            data={
                "file_id": file_id,
                "new_size": new_size,
                "backup_created": create_backup,
                "modified_at": datetime.now().isoformat()
            }
        )
        
    except HTTPException:
        raise
    except (sa.exc.OperationalError, sa.exc.IntegrityError, OSError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"保存文件失败: {str(e)}"
        )


@router.post("/create-file", response_model=ResponseModel, summary="创建新文件")
async def create_new_file(
    file_name: str = Form(..., description="文件名"),
    file_type: str = Form(..., description="文件类型"),
    content: str = Form("", description="初始内容"),
    related_id: Optional[int] = Form(None, description="关联对象ID"),
    current_user: dict = Depends(get_current_user_with_role)
):
    """创建新的可编辑文件"""
    try:
        # 验证文件类型
        if file_type not in SUBDIRS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"不支持的文件类型: {file_type}"
            )
        
        # 检查文件名是否合法
        file_ext = get_file_extension(file_name)
        editable_types = ['txt', 'py', 'java', 'cpp', 'c', 'js', 'html', 'css', 'sql', 'md', 'json', 'xml', 'yaml']
        
        if file_ext not in editable_types:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"文件类型 {file_ext} 不支持在线编辑"
            )
        
        # 生成文件名和路径
        filename = generate_filename(file_name, current_user['id'])
        file_path = SUBDIRS[file_type] / filename
        
        # 创建文件
        with open(file_path, 'w', encoding='utf-8') as file:
            file.write(content)

        # 记录到数据库
        relative_path = f"{file_type}/{filename}"
        insert_query = files_table.insert().values(
            uploader_id=current_user['id'],
            file_name=file_name,
            file_path=relative_path,
            file_type=file_ext,
            file_size=len(content.encode('utf-8')),
            related_type=file_type,
            related_id=related_id
        )
        
        file_id = await database.execute(insert_query)
        
        # 记录日志
        SecurityLogger.log_api_access(current_user['id'], "/api/files/create-file", "POST")
        
        return ResponseModel(
            success=True,
            message="文件创建成功",
            data={
                "file_id": file_id,
                "file_name": file_name,
                "filename": filename,
                "file_path": relative_path,
                "file_size": len(content.encode('utf-8'))
            }
        )
        
    except HTTPException:
        raise
    except (sa.exc.IntegrityError, sa.exc.OperationalError, OSError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"创建文件失败: {str(e)}"
        )