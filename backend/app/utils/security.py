#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI助教系统 - 安全工具函数
包含密码加密、JWT令牌处理等功能
"""

from datetime import datetime, timedelta, timezone
from typing import Optional
import logging
from jose import JWTError, jwt
import bcrypt
import hmac
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import sqlalchemy as sa

from app.core.config import settings
from app.models.schemas import TokenData

logger = logging.getLogger(__name__)

# 安全审计日志专用 logger：写 logs/security.log，并向上传播让 uvicorn 控制台也能输出
security_logger = logging.getLogger("security_audit")
security_logger.setLevel(logging.INFO)
if not security_logger.handlers:
    import os as _os
    _log_dir = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))), "logs")
    _os.makedirs(_log_dir, exist_ok=True)
    _file_handler = logging.FileHandler(_os.path.join(_log_dir, "security.log"), encoding="utf-8")
    _file_handler.setFormatter(logging.Formatter('%(asctime)s | %(levelname)s | %(message)s'))
    security_logger.addHandler(_file_handler)

# HTTP Bearer认证
security = HTTPBearer()


def verify_password(plain_password: str, stored_password: str) -> bool:
    """验证密码

    优先用 bcrypt 校验哈希；仅当历史明文数据无法识别为 bcrypt 哈希时
    走恒定时间比较兜底，并记录 warning 提示运维尽快强制重置。
    """
    if stored_password.startswith("$2"):
        return bcrypt.checkpw(plain_password.encode(), stored_password.encode())
    # 明文兼容（历史数据）：用恒定时间比较防止时序攻击
    logger.warning("检测到明文密码存储，建议尽快强制用户重置密码")
    return hmac.compare_digest(plain_password, stored_password)


def get_password_hash(password: str) -> str:
    """获取密码 bcrypt 哈希"""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def needs_rehash(stored_password: str) -> bool:
    """检查密码是否需要重新哈希（明文 → bcrypt）"""
    return not stored_password.startswith("$2")


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """创建访问令牌

    自动注入 jti（JWT ID）以支持登出黑名单：登出时把 jti 写入 revoked_tokens 表，
    后续请求若 jti 命中黑名单则拒绝。
    """
    import uuid

    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({"exp": expire, "jti": str(uuid.uuid4())})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt


def verify_token(token: str) -> dict:
    """验证令牌"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="无法验证凭据",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: int = payload.get("user_id")
        if user_id is None:
            raise credentials_exception
        return payload
    except JWTError:
        raise credentials_exception


def verify_token_data(token: str) -> TokenData:
    """验证令牌并返回TokenData（含 jti，供黑名单检查）"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="无法验证凭据",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: int = payload.get("user_id")
        if user_id is None:
            raise credentials_exception
        jti: Optional[str] = payload.get("jti")
        token_data = TokenData(user_id=user_id, jti=jti)
    except JWTError:
        raise credentials_exception

    return token_data


async def get_current_user_id(credentials: HTTPAuthorizationCredentials = Depends(security)) -> int:
    """获取当前用户ID

    增加黑名单校验：若 token 的 jti 已被撤销（登出），拒绝请求。
    """
    from app.core.database import database, revoked_tokens_table

    token = credentials.credentials
    token_data = verify_token_data(token)

    if token_data.jti:
        revoked = await database.fetch_one(
            revoked_tokens_table.select().where(
                revoked_tokens_table.c.jti == token_data.jti
            )
        )
        if revoked:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="登录已失效，请重新登录",
                headers={"WWW-Authenticate": "Bearer"},
            )

    return token_data.user_id


async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """获取当前用户信息（含 jti 黑名单校验）

    与 get_current_user_id 一致：若 token 的 jti 已被撤销（登出），拒绝请求。
    """
    from app.core.database import get_db, users_table, revoked_tokens_table

    token = credentials.credentials
    token_data = verify_token_data(token)

    db = await get_db()

    # jti 黑名单校验：若 token 已被撤销（登出），拒绝请求
    if token_data.jti:
        revoked = await db.fetch_one(
            revoked_tokens_table.select().where(
                revoked_tokens_table.c.jti == token_data.jti
            )
        )
        if revoked:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="登录已失效，请重新登录",
                headers={"WWW-Authenticate": "Bearer"},
            )

    query = users_table.select().where(users_table.c.id == token_data.user_id)
    user = await db.fetch_one(query)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


async def get_current_user_with_role(current_user_id: int = Depends(get_current_user_id)):
    """获取当前用户及其角色信息（供API路由使用）"""
    from app.core.database import database, users_table

    query = users_table.select().where(users_table.c.id == current_user_id)
    user = await database.fetch_one(query)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在"
        )

    return user


async def check_class_permission(class_id: int, user, require_teacher: bool = False):
    """检查班级权限"""
    from app.core.database import database, classes_table, class_students_table

    class_query = classes_table.select().where(
        sa.and_(classes_table.c.id == class_id, classes_table.c.is_active == True)
    )
    target_class = await database.fetch_one(class_query)

    if not target_class:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="班级不存在"
        )

    if require_teacher:
        if user.role != "teacher" or target_class.teacher_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="只有班级教师可以执行此操作"
            )
    else:
        if user.role == "teacher":
            if target_class.teacher_id != user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="您没有权限访问此班级"
                )
        else:
            student_query = class_students_table.select().where(
                sa.and_(
                    class_students_table.c.class_id == class_id,
                    class_students_table.c.student_id == user.id,
                    class_students_table.c.is_active == True
                )
            )
            if not await database.fetch_one(student_query):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="您没有权限访问此班级"
                )

    return target_class


async def get_current_user_websocket(token: str):
    """WebSocket用户认证 - 查库获取最新角色，避免 JWT 中 role 过期"""
    from app.core.database import database, users_table

    try:
        payload = verify_token(token)
        user_id = payload.get("user_id")

        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="无效的令牌"
            )

        # 查库获取最新用户信息（角色变更后立即生效）
        query = users_table.select().where(users_table.c.id == user_id)
        user = await database.fetch_one(query)

        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="用户不存在"
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="用户已被禁用"
            )

        return user

    except HTTPException:
        raise
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="认证失败"
        )
    except sa.exc.SQLAlchemyError as e:
        logger.error(f"数据库错误: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="服务器内部错误"
        )


def generate_class_code() -> str:
    """生成班级邀请码（密码学安全）

    用 secrets.choice 替代 random.choice，防止攻击者预测邀请码
    （random 用 Mersenne Twister，状态可被推断）。
    """
    import secrets
    import string

    # 生成8位随机字符串
    chars = string.ascii_uppercase + string.digits
    code = ''.join(secrets.choice(chars) for _ in range(8))
    return code


def validate_email(email: str) -> bool:
    """验证邮箱格式"""
    import re
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))


def validate_phone(phone: str) -> bool:
    """验证手机号格式"""
    import re
    # 中国手机号格式
    pattern = r'^1[3-9]\d{9}$'
    return bool(re.match(pattern, phone))


class SecurityLogger:
    """安全日志记录器（持久化到 logs/security.log）"""

    @staticmethod
    def log_login_attempt(username: str, success: bool, ip_address: str = None):
        """记录登录尝试"""
        status_text = "成功" if success else "失败"
        ip_info = f", IP: {ip_address}" if ip_address else ""
        security_logger.info(f"登录{status_text} - 用户: {username}{ip_info}")

    @staticmethod
    def log_file_upload(user_id: int, filename: str, file_size: int):
        """记录文件上传"""
        size_mb = round(file_size / (1024 * 1024), 2)
        security_logger.info(f"文件上传 - 用户ID: {user_id}, 文件: {filename}, 大小: {size_mb}MB")

    @staticmethod
    def log_api_access(user_id: int, endpoint: str, method: str, description: str = ""):
        """记录API访问

        - user_id: 用户ID
        - endpoint: 接口路径
        - method: HTTP 方法
        - description: 可选，附加描述（如上传的文件名、操作详情等）
        """
        desc_info = f", 详情: {description}" if description else ""
        security_logger.info(f"API访问 - 用户ID: {user_id}, 接口: {method} {endpoint}{desc_info}")

    @staticmethod
    def log_security_event(event_type: str, description: str, user_id: int = None):
        """记录安全事件"""
        user_info = f", 用户ID: {user_id}" if user_id else ""
        security_logger.warning(f"安全事件 - {event_type}: {description}{user_info}")


class RateLimiter:
    """基于内存的速率限制器"""

    def __init__(self):
        self._requests: dict[str, list[float]] = {}

    def is_allowed(self, key: str, max_requests: int = 30, window_seconds: int = 60) -> bool:
        import time
        now = time.time()
        if key not in self._requests:
            self._requests[key] = []
        # 清理过期记录
        self._requests[key] = [t for t in self._requests[key] if now - t < window_seconds]
        if len(self._requests[key]) >= max_requests:
            return False
        self._requests[key].append(now)
        return True


rate_limiter = RateLimiter()