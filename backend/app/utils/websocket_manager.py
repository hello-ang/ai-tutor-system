#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
WebSocket连接管理器
用于实现实时通知推送功能
"""

import json
import asyncio
from typing import Dict, List, Set
from fastapi import WebSocket, WebSocketDisconnect
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class ConnectionManager:
    """WebSocket连接管理器"""
    
    def __init__(self):
        # 存储活跃连接 {user_id: [websocket1, websocket2, ...]}
        self.active_connections: Dict[int, List[WebSocket]] = {}
        # 存储用户角色 {user_id: role}
        self.user_roles: Dict[int, str] = {}
        # 存储房间连接 {room_id: {user_id1, user_id2, ...}}
        self.rooms: Dict[str, Set[int]] = {}
    
    async def connect(self, websocket: WebSocket, user_id: int, user_role: str):
        """接受WebSocket连接"""
        await websocket.accept()
        
        if user_id not in self.active_connections:
            self.active_connections[user_id] = []
        
        self.active_connections[user_id].append(websocket)
        self.user_roles[user_id] = user_role
        
        logger.info(f"用户 {user_id} ({user_role}) 已连接WebSocket")
        
        # 发送连接成功消息
        await self.send_personal_message({
            "type": "connection",
            "message": "WebSocket连接成功",
            "timestamp": datetime.now().isoformat()
        }, user_id)
    
    def disconnect(self, websocket: WebSocket, user_id: int):
        """断开WebSocket连接"""
        if user_id in self.active_connections:
            if websocket in self.active_connections[user_id]:
                self.active_connections[user_id].remove(websocket)
            
            # 如果用户没有其他连接，清理数据
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]
                if user_id in self.user_roles:
                    del self.user_roles[user_id]
        
        logger.info(f"用户 {user_id} 已断开WebSocket连接")
    
    async def send_personal_message(self, message: dict, user_id: int):
        """发送个人消息"""
        if user_id in self.active_connections:
            message_str = json.dumps(message, ensure_ascii=False)
            
            # 向用户的所有连接发送消息
            disconnected_connections = []
            for websocket in self.active_connections[user_id]:
                try:
                    await websocket.send_text(message_str)
                except (RuntimeError, ConnectionError, OSError) as e:
                    logger.error(f"发送消息给用户 {user_id} 失败: {e}")
                    disconnected_connections.append(websocket)
            
            # 清理断开的连接
            for websocket in disconnected_connections:
                self.disconnect(websocket, user_id)
    
    async def send_to_role(self, message: dict, role: str):
        """向特定角色的所有用户发送消息

        注意：必须用 list() 复制后再迭代，因为 send_personal_message
        可能调用 disconnect 修改 user_roles 字典，触发
        "dictionary changed size during iteration" RuntimeError。
        """
        for user_id, user_role in list(self.user_roles.items()):
            if user_role == role:
                await self.send_personal_message(message, user_id)

    async def broadcast_to_all(self, message: dict):
        """广播消息给所有连接的用户（同 send_to_role，先复制再迭代）"""
        for user_id in list(self.active_connections.keys()):
            await self.send_personal_message(message, user_id)
    
    async def join_room(self, user_id: int, room_id: str):
        """加入房间"""
        if room_id not in self.rooms:
            self.rooms[room_id] = set()
        self.rooms[room_id].add(user_id)
        
        await self.send_personal_message({
            "type": "room_joined",
            "room_id": room_id,
            "message": f"已加入房间 {room_id}"
        }, user_id)
    
    async def leave_room(self, user_id: int, room_id: str):
        """离开房间"""
        if room_id in self.rooms and user_id in self.rooms[room_id]:
            self.rooms[room_id].remove(user_id)
            
            # 如果房间为空，删除房间
            if not self.rooms[room_id]:
                del self.rooms[room_id]
            
            await self.send_personal_message({
                "type": "room_left",
                "room_id": room_id,
                "message": f"已离开房间 {room_id}"
            }, user_id)
    
    async def send_to_room(self, message: dict, room_id: str):
        """向房间内所有用户发送消息（同 send_to_role，先复制再迭代）"""
        if room_id in self.rooms:
            for user_id in list(self.rooms[room_id]):
                await self.send_personal_message(message, user_id)
    
    def get_online_users(self) -> List[dict]:
        """获取在线用户列表"""
        return [
            {
                "user_id": user_id,
                "role": self.user_roles.get(user_id, "unknown"),
                "connections": len(connections)
            }
            for user_id, connections in self.active_connections.items()
        ]
    
    def get_user_count_by_role(self) -> Dict[str, int]:
        """按角色统计在线用户数"""
        role_count = {}
        for role in self.user_roles.values():
            role_count[role] = role_count.get(role, 0) + 1
        return role_count

# 全局连接管理器实例
manager = ConnectionManager()

class NotificationService:
    """通知服务"""
    
    @staticmethod
    async def send_assignment_notification(assignment_data: dict, target_users: List[int] = None):
        """发送作业通知"""
        message = {
            "type": "assignment_notification",
            "title": "新作业发布",
            "content": f"课程《{assignment_data.get('course_name', '未知课程')}》发布了新作业：{assignment_data.get('title', '未知作业')}",
            "data": assignment_data,
            "timestamp": datetime.now().isoformat(),
            "priority": "normal"
        }
        
        if target_users:
            for user_id in target_users:
                await manager.send_personal_message(message, user_id)
        else:
            # 发送给所有学生
            await manager.send_to_role(message, "student")
    
    @staticmethod
    async def send_grade_notification(grade_data: dict, student_id: int):
        """发送成绩通知"""
        message = {
            "type": "grade_notification",
            "title": "作业已批改",
            "content": f"您的作业《{grade_data.get('assignment_title', '未知作业')}》已批改完成，得分：{grade_data.get('score', 0)}分",
            "data": grade_data,
            "timestamp": datetime.now().isoformat(),
            "priority": "normal"
        }
        
        await manager.send_personal_message(message, student_id)
    
    @staticmethod
    async def send_system_notification(title: str, content: str, priority: str = "normal"):
        """发送系统通知"""
        message = {
            "type": "system_notification",
            "title": title,
            "content": content,
            "timestamp": datetime.now().isoformat(),
            "priority": priority
        }
        
        await manager.broadcast_to_all(message)
    
    @staticmethod
    async def send_reminder_notification(reminder_data: dict, target_users: List[int]):
        """发送提醒通知"""
        message = {
            "type": "reminder_notification",
            "title": reminder_data.get("title", "提醒"),
            "content": reminder_data.get("content", ""),
            "data": reminder_data,
            "timestamp": datetime.now().isoformat(),
            "priority": reminder_data.get("priority", "normal")
        }
        
        for user_id in target_users:
            await manager.send_personal_message(message, user_id)
    
    @staticmethod
    async def send_ai_practice_notification(practice_data: dict, student_id: int):
        """发送AI练习推荐通知"""
        message = {
            "type": "ai_practice_notification",
            "title": "AI智能练习推荐",
            "content": f"根据您的学习情况，AI为您推荐了{practice_data.get('count', 0)}道练习题",
            "data": practice_data,
            "timestamp": datetime.now().isoformat(),
            "priority": "low"
        }
        
        await manager.send_personal_message(message, student_id)

# 导出实例
notification_service = NotificationService()