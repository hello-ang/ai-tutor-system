#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI助教系统 - 认证API
包含用户登录、注册、令牌验证等功能
"""

from fastapi import APIRouter, HTTPException, status, Depends
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel
from datetime import datetime, timedelta
import logging

import sqlalchemy as sa
from jose import JWTError

from app.core.database import database, users_table, login_attempts_table, revoked_tokens_table
from app.models.schemas import UserLogin, UserCreate, Token, UserResponse, ResponseModel, validate_password_strength
from app.utils.security import (
    verify_password, get_password_hash, create_access_token,
    get_current_user_id, security, SecurityLogger, validate_email, validate_phone,
    needs_rehash, verify_token_data
)
from app.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter()


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str


# 登录失败锁定策略
MAX_LOGIN_FAILURES = 5
LOCK_MINUTES = 15


async def record_login_failure(username: str):
    """记录登录失败，连续失败 MAX_LOGIN_FAILURES 次锁定 LOCK_MINUTES 分钟"""
    now = datetime.now()
    attempt = await database.fetch_one(
        login_attempts_table.select().where(
            login_attempts_table.c.username == username
        )
    )
    if attempt:
        new_count = attempt['failed_count'] + 1
        locked_until = None
        if new_count >= MAX_LOGIN_FAILURES:
            locked_until = now + timedelta(minutes=LOCK_MINUTES)
            SecurityLogger.log_security_event(
                "账户锁定", f"用户 {username} 连续失败 {new_count} 次，锁定 {LOCK_MINUTES} 分钟"
            )
        await database.execute(
            login_attempts_table.update().where(
                login_attempts_table.c.username == username
            ).values(
                failed_count=new_count,
                locked_until=locked_until,
                last_attempt_at=now
            )
        )
    else:
        await database.execute(
            login_attempts_table.insert().values(
                username=username,
                failed_count=1,
                locked_until=None,
                last_attempt_at=now
            )
        )


@router.post("/login", response_model=Token, summary="用户登录")
async def login(user_credentials: UserLogin):
    """
    用户登录

    - **username**: 用户名
    - **password**: 密码
    """
    try:
        username = user_credentials.username

        # 1. 检查账户是否被锁定（防暴力破解）
        attempt = await database.fetch_one(
            login_attempts_table.select().where(
                login_attempts_table.c.username == username
            )
        )
        
        # 预先查询用户，以便后续知道角色
        query = users_table.select().where(users_table.c.username == username)
        user = await database.fetch_one(query)
        
        if attempt and attempt['locked_until']:
            if attempt['locked_until'] > datetime.now():
                remaining = int((attempt['locked_until'] - datetime.now()).total_seconds() / 60) + 1
                
                # 获取动态通知
                notice = "请联系管理员重置密码。"
                if user:
                    from app.core.database import system_settings_table
                    notice_key = "STUDENT_BLOCKED_NOTICE" if user.role == "student" else "TEACHER_BLOCKED_NOTICE"
                    setting = await database.fetch_one(
                        system_settings_table.select().where(system_settings_table.c.setting_key == notice_key)
                    )
                    if setting and setting.setting_value:
                        notice = setting.setting_value
                    elif user.role == "student":
                        notice = "请联系您的任课教师重置密码。"
                        
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"账户已锁定，请 {remaining} 分钟后再试。{notice}"
                )

        if not user:
            await record_login_failure(username)
            SecurityLogger.log_login_attempt(username, False)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="用户名或密码错误"
            )

        # 3. 检查用户是否激活
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="账户已被禁用"
            )

        # 4. 验证密码
        password_valid = verify_password(user_credentials.password, user.password_hash)

        if not password_valid:
            await record_login_failure(username)
            SecurityLogger.log_login_attempt(username, False)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="用户名或密码错误"
            )

        # 5. 登录成功：清除失败记录
        await database.execute(
            login_attempts_table.delete().where(
                login_attempts_table.c.username == username
            )
        )

        # 6. 自动升级明文密码为 bcrypt 哈希
        if needs_rehash(user.password_hash):
            new_hash = get_password_hash(user_credentials.password)
            upgrade_query = users_table.update().where(
                users_table.c.id == user.id
            ).values(password_hash=new_hash)
            await database.execute(upgrade_query)

        # 7. 创建访问令牌
        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"user_id": user.id},
            expires_delta=access_token_expires
        )

        # 8. 记录成功登录
        SecurityLogger.log_login_attempt(username, True)

        # 9. 返回令牌和用户信息
        user_response = UserResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            real_name=user.real_name,
            role=user.role,
            phone=user.phone,
            avatar_url=user.avatar_url,
            created_at=user.created_at,
            is_active=user.is_active
        )

        return Token(
            access_token=access_token,
            token_type="bearer",
            user=user_response
        )

    except HTTPException:
        raise
    except (sa.exc.SQLAlchemyError, JWTError, ValueError, TypeError):
        logger.exception("登录接口异常")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="登录失败，请稍后重试"
        )


@router.post("/register", response_model=ResponseModel, summary="用户注册")
async def register(user_data: UserCreate):
    """
    用户注册
    
    - **username**: 用户名（唯一）
    - **password**: 密码（至少6位）
    - **email**: 邮箱（可选）
    - **real_name**: 真实姓名
    - **role**: 角色（teacher/student）
    - **phone**: 手机号（可选）
    """
    try:
        # 验证邮箱格式
        if user_data.email and not validate_email(user_data.email):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="邮箱格式不正确"
            )
        
        # 验证手机号格式
        if user_data.phone and not validate_phone(user_data.phone):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="手机号格式不正确"
            )
        
        # 检查用户名是否已存在
        query = users_table.select().where(users_table.c.username == user_data.username)
        existing_user = await database.fetch_one(query)
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="用户名已存在"
            )
        
        # 检查邮箱是否已存在
        if user_data.email:
            query = users_table.select().where(users_table.c.email == user_data.email)
            existing_email = await database.fetch_one(query)
            if existing_email:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="邮箱已被注册"
                )
        
        # 创建新用户
        # 安全策略：公开注册仅允许 student 角色，防止攻击者自助注册 admin/teacher
        forced_role = "student"
        if user_data.role.value != "student":
            logger.warning(
                f"注册接口拒绝非 student 角色: username={user_data.username}, "
                f"attempted_role={user_data.role.value}"
            )
        hashed_password = get_password_hash(user_data.password)
        query = users_table.insert().values(
            username=user_data.username,
            password_hash=hashed_password,
            email=user_data.email,
            real_name=user_data.real_name,
            role=forced_role,
            phone=user_data.phone,
            is_active=True
        )
        
        await database.execute(query)
        
        return ResponseModel(
            success=True,
            message="注册成功",
            data={"username": user_data.username}
        )
        
    except HTTPException:
        raise
    except (sa.exc.SQLAlchemyError, ValueError, TypeError):
        logger.exception("注册接口异常")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="注册失败，请稍后重试"
        )


@router.get("/me", response_model=UserResponse, summary="获取当前用户信息")
async def get_current_user(current_user_id: int = Depends(get_current_user_id)):
    """
    获取当前登录用户信息
    """
    try:
        query = users_table.select().where(users_table.c.id == current_user_id)
        user = await database.fetch_one(query)
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )
        
        return UserResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            real_name=user.real_name,
            role=user.role,
            phone=user.phone,
            avatar_url=user.avatar_url,
            created_at=user.created_at,
            is_active=user.is_active
        )
        
    except HTTPException:
        raise
    except sa.exc.SQLAlchemyError:
        logger.exception("获取用户信息异常")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取用户信息失败"
        )


@router.post("/verify", response_model=ResponseModel, summary="验证令牌")
async def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """
    验证访问令牌是否有效
    """
    try:
        from app.utils.security import verify_token_data
        token_data = verify_token_data(credentials.credentials)

        # 检查用户是否存在
        query = users_table.select().where(users_table.c.id == token_data.user_id)
        user = await database.fetch_one(query)
        
        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="令牌无效"
            )
        
        return ResponseModel(
            success=True,
            message="令牌有效",
            data={"user_id": token_data.user_id}
        )
        
    except HTTPException:
        raise
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="认证失败，请重新登录"
        )
    except sa.exc.SQLAlchemyError as e:
        logger.error(f"数据库错误: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="服务器内部错误"
        )


@router.post("/refresh", response_model=Token, summary="刷新令牌")
async def refresh_token(current_user_id: int = Depends(get_current_user_id)):
    """
    刷新访问令牌
    """
    try:
        # 获取用户信息
        query = users_table.select().where(users_table.c.id == current_user_id)
        user = await database.fetch_one(query)
        
        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="用户不存在或已被禁用"
            )
        
        # 创建新的访问令牌
        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"user_id": user.id},
            expires_delta=access_token_expires
        )
        
        user_response = UserResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            real_name=user.real_name,
            role=user.role,
            phone=user.phone,
            avatar_url=user.avatar_url,
            created_at=user.created_at,
            is_active=user.is_active
        )
        
        return Token(
            access_token=access_token,
            token_type="bearer",
            user=user_response
        )
        
    except HTTPException:
        raise
    except (sa.exc.SQLAlchemyError, JWTError):
        logger.exception("刷新令牌异常")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="刷新令牌失败，请重新登录"
        )


@router.post("/change-password", response_model=ResponseModel, summary="修改密码")
async def change_password(
    request: ChangePasswordRequest,
    current_user_id: int = Depends(get_current_user_id)
):
    """
    修改密码

    - **old_password**: 旧密码
    - **new_password**: 新密码（至少8位，必须含大写字母、小写字母和数字）
    """
    try:
        old_password = request.old_password
        new_password = request.new_password

        # 验证新密码强度（与注册同规则）
        try:
            validate_password_strength(new_password)
        except ValueError as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(e)
            )
        
        # 获取用户当前密码
        query = users_table.select().where(users_table.c.id == current_user_id)
        user = await database.fetch_one(query)
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )
        
        # 验证旧密码
        if not verify_password(old_password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="旧密码错误"
            )
        
        # 更新密码
        new_password_hash = get_password_hash(new_password)
        update_query = users_table.update().where(
            users_table.c.id == current_user_id
        ).values(password_hash=new_password_hash)
        
        await database.execute(update_query)
        
        return ResponseModel(
            success=True,
            message="密码修改成功",
            data=None
        )
        
    except HTTPException:
        raise
    except (sa.exc.SQLAlchemyError, ValueError, TypeError):
        logger.exception("修改密码异常")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="修改密码失败，请稍后重试"
        )


@router.post("/logout", response_model=ResponseModel, summary="用户登出")
async def logout(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """用户登出

    将当前 token 的 jti 写入 revoked_tokens 黑名单，使其立即失效。
    即使前端不调用此接口，token 也会在过期时间到达后自然失效。
    """
    try:
        token = credentials.credentials
        token_data = verify_token_data(token)

        if not token_data.jti or not token_data.user_id:
            # 没有 jti 的旧令牌直接放行（无法黑名单），前端清本地状态即可
            return ResponseModel(success=True, message="已登出", data=None)

        # 计算 token 剩余有效期作为黑名单记录的 expires_at（避免黑名单无限增长）
        from jose import jwt as _jwt
        payload = _jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        exp = payload.get("exp")
        expires_at = datetime.fromtimestamp(exp) if exp else datetime.now() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

        # 插入黑名单（jti 唯一约束：重复登出直接忽略）
        try:
            await database.execute(
                revoked_tokens_table.insert().values(
                    jti=token_data.jti,
                    user_id=token_data.user_id,
                    revoked_at=datetime.now(),
                    expires_at=expires_at
                )
            )
        except sa.exc.IntegrityError:
            # 同一 token 已登出过，幂等返回成功
            pass

        SecurityLogger.log_security_event(
            "用户登出", f"用户ID {token_data.user_id} 主动登出，token 已加入黑名单",
            user_id=token_data.user_id
        )

        return ResponseModel(success=True, message="已登出", data=None)

    except HTTPException:
        raise
    except JWTError:
        # token 已失效，视为登出成功
        return ResponseModel(success=True, message="已登出", data=None)
    except sa.exc.SQLAlchemyError:
        logger.exception("登出接口异常")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="登出失败，请稍后重试"
        )