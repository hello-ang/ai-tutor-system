#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from fastapi import APIRouter, Depends, HTTPException, status, Form
from typing import List, Optional, Dict, Any
from datetime import datetime
import sqlalchemy as sa
import logging

from app.core.database import database, notifications_table, users_table
from app.models.schemas import NotificationResponse, ResponseModel
from app.utils.security import get_current_user_id, get_current_user_with_role
from app.utils.websocket_manager import manager as ws_manager
from app.utils.cache import cached, invalidates_cache

logger = logging.getLogger(__name__)

router = APIRouter()

@router.get("/", response_model=ResponseModel, summary="获取通知列表")
@cached(prefix="notifications", ttl=15)
async def get_notifications(
    skip: int = 0,
    limit: int = 50,
    is_read: Optional[bool] = None,
    notification_type: Optional[str] = None,
    as_sender: bool = False,
    current_user: Dict[str, Any] = Depends(get_current_user_with_role)
):
    """获取当前用户的通知列表

    - 默认查询当前用户**接收**的通知（receiver_id）
    - as_sender=True 时查询当前用户**发送**的通知（sender_id），供教师查看已发列表
    """
    try:
        # 构建查询条件
        if as_sender:
            query_conditions = [notifications_table.c.sender_id == current_user['id']]
        else:
            query_conditions = [notifications_table.c.receiver_id == current_user['id']]

        if is_read is not None:
            query_conditions.append(notifications_table.c.is_read == is_read)

        if notification_type:
            query_conditions.append(notifications_table.c.notification_type == notification_type)

        # 构建查询
        query = sa.select(
            notifications_table.c.id,
            notifications_table.c.sender_id,
            notifications_table.c.receiver_id,
            notifications_table.c.title,
            notifications_table.c.content,
            notifications_table.c.notification_type,
            notifications_table.c.is_read,
            notifications_table.c.created_at,
            users_table.c.real_name.label('sender_name')
        ).select_from(
            notifications_table.outerjoin(
                users_table, notifications_table.c.sender_id == users_table.c.id
            )
        ).where(
            sa.and_(*query_conditions)
        ).order_by(
            notifications_table.c.created_at.desc()
        ).offset(skip).limit(limit)

        notifications_data = await database.fetch_all(query)

        notifications = []
        for row in notifications_data:
            notifications.append(NotificationResponse(
                id=row.id,
                sender_id=row.sender_id,
                receiver_id=row.receiver_id,
                title=row.title,
                content=row.content,
                notification_type=row.notification_type,
                is_read=bool(row.is_read),
                created_at=row.created_at,
                sender_name=row.sender_name or "系统"
            ).model_dump())

        # as_sender 模式下去重：同一批发送给多个学生的通知只显示一条
        if as_sender:
            seen = set()
            unique_notifications = []
            for n in notifications:
                key = (n['title'], n['content'], n['notification_type'])
                if key not in seen:
                    seen.add(key)
                    unique_notifications.append(n)
            notifications = unique_notifications

        return ResponseModel(
            success=True,
            message="获取通知成功",
            data={"notifications": notifications, "total": len(notifications)}
        )

    except (sa.exc.SQLAlchemyError, AttributeError, KeyError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取通知失败: {str(e)}"
        )

@router.post("/", summary="创建通知")
@invalidates_cache("notifications")
async def create_notification(
    title: str = Form(...),
    content: str = Form(...),
    notification_type: str = Form("system"),
    receiver_ids: Optional[List[int]] = Form(None),
    target_role: Optional[str] = Form(None),
    class_id: Optional[int] = Form(None),
    current_user: Dict[str, Any] = Depends(get_current_user_with_role)
):
    """创建并发送通知"""
    try:
        from app.core.database import classes_table, class_students_table

        # 确定接收者
        recipients = []

        if receiver_ids:
            recipients = receiver_ids
        elif class_id:
            # 按班级发送：查找班级所有学生
            class_query = classes_table.select().where(classes_table.c.id == class_id)
            cls = await database.fetch_one(class_query)
            if not cls:
                raise HTTPException(status_code=404, detail="班级不存在")
            # 教师只能给自己的班级发通知
            if current_user['role'] == 'teacher' and cls.teacher_id != current_user['id']:
                raise HTTPException(status_code=403, detail="只能给自己的班级发送通知")
            students_query = sa.select(class_students_table.c.student_id).where(
                sa.and_(class_students_table.c.class_id == class_id, class_students_table.c.is_active == True)
            )
            students = await database.fetch_all(students_query)
            recipients = [s.student_id for s in students]
        elif target_role:
            query = sa.select(users_table.c.id).where(users_table.c.role == target_role)
            users_data = await database.fetch_all(query)
            recipients = [user.id for user in users_data]
        else:
            # 默认发送给所有用户
            query = sa.select(users_table.c.id)
            users_data = await database.fetch_all(query)
            recipients = [user.id for user in users_data]
        
        # 批量插入通知
        notifications_data = []
        for receiver_id in recipients:
            notifications_data.append({
                "sender_id": current_user['id'],
                "receiver_id": receiver_id,
                "title": title,
                "content": content,
                "notification_type": notification_type,
                "is_read": False,
                "created_at": datetime.now()
            })
        
        # 使用批量插入
        if notifications_data:
            insert_query = notifications_table.insert()
            await database.execute_many(insert_query, notifications_data)
        
        # 实时推送通知
        notification_message = {
            "type": "notification",
            "data": {
                "title": title,
                "content": content,
                "notification_type": notification_type,
                "sender_name": current_user['real_name'] or current_user['username'] or '系统',
                "created_at": datetime.now().isoformat()
            }
        }

        for receiver_id in recipients:
            await ws_manager.send_personal_message(notification_message, receiver_id)

        return {
            "success": True,
            "message": f"通知创建成功，已发送给 {len(recipients)} 人",
            "data": {
                "total_recipients": len(recipients)
            }
        }

    except HTTPException:
        raise
    except (sa.exc.SQLAlchemyError, ConnectionError, RuntimeError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"创建通知失败: {str(e)}"
        )

@router.put("/{notification_id}/read", summary="标记通知为已读")
async def mark_notification_read(
    notification_id: int,
    current_user: Dict[str, Any] = Depends(get_current_user_with_role)
):
    """标记通知为已读"""
    try:
        # 检查通知是否存在且属于当前用户
        query = notifications_table.select().where(
            sa.and_(
                notifications_table.c.id == notification_id,
                notifications_table.c.receiver_id == current_user['id']
            )
        )
        notification = await database.fetch_one(query)
        
        if not notification:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="通知不存在"
            )
        
        # 更新通知状态
        update_query = notifications_table.update().where(
            notifications_table.c.id == notification_id
        ).values(is_read=True)
        
        await database.execute(update_query)
        
        return {
            "success": True,
            "message": "通知已标记为已读"
        }
        
    except HTTPException:
        raise
    except sa.exc.SQLAlchemyError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"标记通知失败: {str(e)}"
        )

@router.put("/read-all", summary="标记所有通知为已读")
@invalidates_cache("notifications")
async def mark_all_notifications_read(
    current_user: Dict[str, Any] = Depends(get_current_user_with_role)
):
    """标记所有通知为已读"""
    try:
        update_query = notifications_table.update().where(
            sa.and_(
                notifications_table.c.receiver_id == current_user['id'],
                notifications_table.c.is_read == False
            )
        ).values(is_read=True)
        
        await database.execute(update_query)
        
        return {
            "success": True,
            "message": "所有通知已标记为已读"
        }

    except sa.exc.SQLAlchemyError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"标记通知失败: {str(e)}"
        )

@router.delete("/{notification_id}", summary="删除通知")
@invalidates_cache("notifications")
async def delete_notification(
    notification_id: int,
    current_user: Dict[str, Any] = Depends(get_current_user_with_role)
):
    """删除通知"""
    try:
        # 检查通知是否存在且属于当前用户
        query = notifications_table.select().where(
            sa.and_(
                notifications_table.c.id == notification_id,
                notifications_table.c.receiver_id == current_user['id']
            )
        )
        notification = await database.fetch_one(query)
        
        if not notification:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="通知不存在"
            )
        
        # 删除通知
        delete_query = notifications_table.delete().where(
            notifications_table.c.id == notification_id
        )
        await database.execute(delete_query)
        
        return {
            "success": True,
            "message": "通知删除成功"
        }
        
    except HTTPException:
        raise
    except sa.exc.SQLAlchemyError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"删除通知失败: {str(e)}"
        )

@router.get("/unread-count", summary="获取未读通知数量")
@cached(prefix="notifications", ttl=15)
async def get_unread_count(
    current_user: Dict[str, Any] = Depends(get_current_user_with_role)
):
    """获取未读通知数量"""
    try:
        query = sa.select(sa.func.count()).select_from(notifications_table).where(
            sa.and_(
                notifications_table.c.receiver_id == current_user['id'],
                notifications_table.c.is_read == False
            )
        )
        count = await database.fetch_val(query)
        
        return {
            "success": True,
            "data": {
                "unread_count": count or 0
            }
        }

    except sa.exc.SQLAlchemyError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取未读数量失败: {str(e)}"
        )

# 便捷函数：发送系统通知
async def send_system_notification(
    title: str,
    content: str,
    target_user_ids: Optional[List[int]] = None,
    target_role: Optional[str] = None,
    notification_type: str = "system"
):
    """发送系统通知的便捷函数"""
    # 确定接收者
    recipients = []

    if target_user_ids:
        recipients = target_user_ids
    elif target_role:
        query = sa.select(users_table.c.id).where(users_table.c.role == target_role)
        users_data = await database.fetch_all(query)
        recipients = [user.id for user in users_data]
    else:
        query = sa.select(users_table.c.id)
        users_data = await database.fetch_all(query)
        recipients = [user.id for user in users_data]

    # 批量插入通知
    notifications_data = []
    for receiver_id in recipients:
        notifications_data.append({
            "sender_id": None,  # 系统通知，sender_id为空
            "receiver_id": receiver_id,
            "title": title,
            "content": content,
            "notification_type": notification_type,
            "is_read": False,
            "created_at": datetime.now()
        })

    # 使用批量插入
    if notifications_data:
        insert_query = notifications_table.insert()
        await database.execute_many(insert_query, notifications_data)

    # 实时推送
    notification_message = {
        "type": "notification",
        "data": {
            "title": title,
            "content": content,
            "notification_type": notification_type,
            "sender_name": "系统",
            "created_at": datetime.now().isoformat()
        }
    }

    for receiver_id in recipients:
        await ws_manager.send_personal_message(notification_message, receiver_id)

    return {
        "total_recipients": len(recipients)
    }