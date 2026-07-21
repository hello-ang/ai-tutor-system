#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
WebSocket路由
实现实时通知推送功能
"""

from typing import Dict, List
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, HTTPException, status
from jose import JWTError

from ..utils.websocket_manager import manager, notification_service
from ..utils.security import get_current_user_websocket, verify_token
import logging
import json

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ws", tags=["WebSocket"])

@router.websocket("/connect")
async def websocket_endpoint(websocket: WebSocket, token: str = ""):
    """WebSocket连接端点"""
    try:
        # 验证用户身份
        if not token:
            await websocket.close(code=4001, reason="Missing token")
            return
        
        # 验证token并获取用户信息
        try:
            payload = verify_token(token)
            user_id = payload.get("user_id")
            user_role = payload.get("role", "student")
            
            if not user_id:
                await websocket.close(code=4002, reason="Invalid token")
                return
                
        except JWTError as e:
            logger.error(f"Token验证失败: {e}")
            await websocket.close(code=4002, reason="Invalid token")
            return
        
        # 建立连接
        await manager.connect(websocket, int(user_id), user_role)
        
        try:
            while True:
                # 接收客户端消息
                data = await websocket.receive_text()
                message = json.loads(data)
                
                # 处理不同类型的消息
                await handle_websocket_message(message, int(user_id), user_role)
                
        except WebSocketDisconnect:
            manager.disconnect(websocket, int(user_id))
            logger.info(f"用户 {user_id} WebSocket连接已断开")

    except (json.JSONDecodeError, ConnectionError, RuntimeError) as e:
        logger.error(f"WebSocket连接错误: {e}")
        try:
            await websocket.close(code=4000, reason="Server error")
        except (RuntimeError, ConnectionError, OSError):
            pass

async def handle_websocket_message(message: Dict, user_id: int, user_role: str):
    """处理WebSocket消息"""
    message_type = message.get("type")
    
    if message_type == "ping":
        # 心跳检测
        await manager.send_personal_message({
            "type": "pong",
            "timestamp": message.get("timestamp")
        }, user_id)
        
    elif message_type == "join_room":
        # 加入房间
        room_id = message.get("room_id")
        if room_id:
            await manager.join_room(user_id, room_id)
            
    elif message_type == "leave_room":
        # 离开房间
        room_id = message.get("room_id")
        if room_id:
            await manager.leave_room(user_id, room_id)
            
    elif message_type == "get_online_users" and user_role == "teacher":
        # 获取在线用户（仅教师可用）
        online_users = manager.get_online_users()
        await manager.send_personal_message({
            "type": "online_users",
            "data": online_users
        }, user_id)

# 通知管理API
notification_router = APIRouter(prefix="/notifications", tags=["通知管理"])

@notification_router.post("/send", summary="发送通知")
async def send_notification(
    notification_data: Dict,
    current_user = Depends(get_current_user_websocket)
):
    """发送通知"""
    try:
        notification_type = notification_data.get("type")
        title = notification_data.get("title", "")
        content = notification_data.get("content", "")
        target_type = notification_data.get("target_type", "all")  # all, role, users
        target_value = notification_data.get("target_value", [])
        priority = notification_data.get("priority", "normal")
        
        # 构建通知消息
        message = {
            "type": f"{notification_type}_notification",
            "title": title,
            "content": content,
            "data": notification_data.get("data", {}),
            "timestamp": notification_data.get("timestamp"),
            "priority": priority,
            "sender": {
                "id": current_user.id,
                "name": current_user.real_name or current_user.username,
                "role": current_user.role
            }
        }
        
        # 根据目标类型发送通知
        if target_type == "all":
            await manager.broadcast_to_all(message)
        elif target_type == "role":
            role = target_value
            await manager.send_to_role(message, role)
        elif target_type == "users":
            user_ids = target_value if isinstance(target_value, list) else [target_value]
            for user_id in user_ids:
                await manager.send_personal_message(message, user_id)
        
        return {
            "success": True,
            "message": "通知发送成功",
            "sent_count": len(manager.active_connections) if target_type == "all" else len(target_value)
        }

    except (ConnectionError, RuntimeError) as e:
        logger.error(f"发送通知失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"发送通知失败: {str(e)}"
        )

@notification_router.post("/assignment", summary="发送作业通知")
async def send_assignment_notification(
    assignment_data: Dict,
    current_user = Depends(get_current_user_websocket)
):
    """发送作业通知"""
    try:
        # 获取目标学生列表
        target_users = assignment_data.get("target_users", [])
        
        await notification_service.send_assignment_notification(assignment_data, target_users)
        
        return {
            "success": True,
            "message": "作业通知发送成功"
        }

    except (ConnectionError, RuntimeError, ValueError) as e:
        logger.error(f"发送作业通知失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"发送作业通知失败: {str(e)}"
        )

@notification_router.post("/grade", summary="发送成绩通知")
async def send_grade_notification(
    grade_data: Dict,
    current_user = Depends(get_current_user_websocket)
):
    """发送成绩通知"""
    try:
        student_id = grade_data.get("student_id")
        if not student_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="缺少学生ID"
            )
        
        await notification_service.send_grade_notification(grade_data, student_id)
        
        return {
            "success": True,
            "message": "成绩通知发送成功"
        }

    except HTTPException:
        raise
    except (ConnectionError, RuntimeError, ValueError) as e:
        logger.error(f"发送成绩通知失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"发送成绩通知失败: {str(e)}"
        )

@notification_router.post("/system", summary="发送系统通知")
async def send_system_notification(
    notification_data: Dict,
    current_user = Depends(get_current_user_websocket)
):
    """发送系统通知"""
    try:
        # 只有管理员可以发送系统通知
        if current_user.role not in ["admin", "teacher"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="权限不足"
            )
        
        title = notification_data.get("title", "系统通知")
        content = notification_data.get("content", "")
        priority = notification_data.get("priority", "normal")
        
        await notification_service.send_system_notification(title, content, priority)
        
        return {
            "success": True,
            "message": "系统通知发送成功"
        }

    except HTTPException:
        raise
    except (ConnectionError, RuntimeError, ValueError) as e:
        logger.error(f"发送系统通知失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"发送系统通知失败: {str(e)}"
        )

@notification_router.get("/online-users", summary="获取在线用户")
async def get_online_users(
    current_user = Depends(get_current_user_websocket)
):
    """获取在线用户列表"""
    try:
        # 只有教师可以查看在线用户
        if current_user.role != "teacher":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="权限不足"
            )
        
        online_users = manager.get_online_users()
        role_count = manager.get_user_count_by_role()
        
        return {
            "success": True,
            "data": {
                "online_users": online_users,
                "role_count": role_count,
                "total_count": len(online_users)
            }
        }

    except HTTPException:
        raise
    except (AttributeError, RuntimeError) as e:
        logger.error(f"获取在线用户失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取在线用户失败: {str(e)}"
        )

# 合并路由
router.include_router(notification_router)