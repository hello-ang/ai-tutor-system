#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI助教系统 - Redis 异步缓存

适用场景：多 worker / Docker 部署。
所有 worker 共享同一个 Redis 实例，缓存一致。

用法：
    from app.utils.cache import cached, invalidates_cache, init_redis, close_redis

    # 1. 装饰器用法（推荐）
    @router.get("/")
    @cached(prefix="classes", ttl=30)
    async def get_classes(...):
        ...

    # 2. 写操作失效
    @router.post("/")
    @invalidates_cache("classes")
    async def create_class(...):
        ...

    # 3. lifespan 初始化（在 main.py 中调用）
    await init_redis()
    ...
    await close_redis()
"""

import json
import logging
import functools
from typing import Any, Callable, Optional

import redis.asyncio as redis
from redis.exceptions import RedisError, ConnectionError as RedisConnectionError, TimeoutError as RedisTimeoutError

from app.core.config import settings

logger = logging.getLogger(__name__)

# 全局 Redis 客户端（在 main.py lifespan 中初始化）
_redis_client: Optional[redis.Redis] = None


async def init_redis() -> redis.Redis:
    """初始化 Redis 连接（在 main.py lifespan 启动时调用）

    失败不抛异常，缓存层会自动降级为直查 DB。
    但建议在启动日志中观察是否连接成功。
    """
    global _redis_client
    try:
        _redis_client = redis.Redis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=False,  # 存 bytes，由我们手动序列化
            max_connections=20,
            socket_connect_timeout=3,
            socket_timeout=3,
            retry_on_timeout=True,
        )
        # 测试连接
        await _redis_client.ping()
        logger.info(f"✅ Redis 连接成功: {settings.REDIS_URL}")
    except (RedisError, OSError) as e:
        logger.warning(f"⚠️ Redis 连接失败，缓存层将降级（每次直查 DB）: {e}")
        _redis_client = None
    return _redis_client


async def close_redis() -> None:
    """关闭 Redis 连接（在 main.py lifespan 关闭时调用）"""
    global _redis_client
    if _redis_client is not None:
        try:
            await _redis_client.aclose()
        except (RedisError, OSError) as e:
            logger.warning(f"Redis 关闭异常: {e}")
        finally:
            _redis_client = None
            logger.info("Redis 连接已关闭")


def _get_redis() -> Optional[redis.Redis]:
    """获取 Redis 客户端，未初始化或连接失败时返回 None"""
    return _redis_client


def _serialize(value: Any) -> bytes:
    """把任意 Python 对象序列化为 bytes 存入 Redis

    支持：Pydantic 模型、list[Pydantic 模型]、dict、原生类型
    datetime 等特殊类型用 default=str 转 ISO 字符串
    """
    # Pydantic v2 模型
    if hasattr(value, "model_dump"):
        value = value.model_dump()
    elif isinstance(value, list):
        value = [v.model_dump() if hasattr(v, "model_dump") else v for v in value]
    elif isinstance(value, dict):
        value = {k: (v.model_dump() if hasattr(v, "model_dump") else v) for k, v in value.items()}
    return json.dumps(value, default=str, ensure_ascii=False).encode("utf-8")


def _deserialize(data: bytes) -> Any:
    """从 Redis 读取 bytes 并反序列化为 Python 对象"""
    if data is None:
        return None
    return json.loads(data.decode("utf-8"))


def _serialize_arg(arg: Any) -> str:
    """把函数参数序列化为 cache key 的一部分

    修复历史 bug：原实现只取 dict 的 id/role，导致不同 class_id 的 dict 参数
    生成相同 cache key，引发班级间数据互串。
    现在：current_user（同时含 id 和 role）用 user:{id}:{role} 标识；
    其他 dict 用完整 JSON 序列化确保唯一性。
    """
    if isinstance(arg, (str, int, float, bool)) or arg is None:
        return str(arg)
    if isinstance(arg, dict):
        # current_user 特征：同时含 id 和 role，用 user:{id}:{role} 标识
        # 同一用户的不同请求可共享缓存（角色变更后会重新登录拿新 token）
        if "id" in arg and "role" in arg:
            return f"user:{arg['id']}:{arg['role']}"
        # 其他 dict（如 class_dict、filter_dict 等）：完整 JSON 序列化
        # 避免不同 dict 因 id 相同（user.id=1 vs class.id=1）而串数据
        try:
            return f"dict:{json.dumps(arg, sort_keys=True, default=str, ensure_ascii=False)}"
        except (TypeError, ValueError):
            return f"dict:{sorted(arg.keys())}"
    return arg.__class__.__name__


def _build_key(prefix: str, func_name: str, args: tuple, kwargs: dict) -> str:
    """根据函数参数构建 cache key"""
    parts = [prefix, func_name]
    for arg in args:
        parts.append(_serialize_arg(arg))
    for k in sorted(kwargs.keys()):
        parts.append(f"{k}={_serialize_arg(kwargs[k])}")
    return "|".join(parts)


def cached(prefix: str, ttl: int = 30):
    """装饰器：给 async 函数加 Redis TTL 缓存

    用法：
        @router.get("/")
        @cached(prefix="classes", ttl=30)
        async def get_classes(...):
            ...

    特性：
    - Redis 故障时自动降级为直查 DB（不影响业务）
    - current_user 等 dict 参数会提取 user_id 作为 key 的一部分
    - 返回 None 的结果不缓存
    - 装饰器顺序：@router.get 在外，@cached 在内
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            key = _build_key(prefix, func.__name__, args, kwargs)
            client = _get_redis()

            # 尝试读缓存
            if client is not None:
                try:
                    cached_data = await client.get(key)
                    if cached_data is not None:
                        return _deserialize(cached_data)
                except (RedisError, OSError) as e:
                    logger.warning(f"Redis 读取失败，降级直查: key={key}, err={e}")

            # 直查 DB
            result = await func(*args, **kwargs)

            # 写入缓存（None 不缓存）
            if result is not None and client is not None:
                try:
                    await client.set(key, _serialize(result), ex=ttl)
                except (RedisError, OSError) as e:
                    logger.warning(f"Redis 写入失败: key={key}, err={e}")

            return result
        wrapper._cached_prefix = prefix  # type: ignore
        return wrapper
    return decorator


def invalidates_cache(prefix: str):
    """装饰器：写操作成功返回后失效指定前缀的所有缓存

    用法：
        @router.post("/")
        @invalidates_cache("classes")
        async def create_class(...):
            ...

    特性：
    - 仅在函数正常返回时失效缓存（抛 HTTPException 时不清，DB 未变更）
    - 用 SCAN 模式遍历 key（不阻塞 Redis）
    - Redis 故障时静默失败，不影响业务
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            result = await func(*args, **kwargs)
            client = _get_redis()
            if client is not None:
                pattern = f"{prefix}|*"
                try:
                    cursor = 0
                    while True:
                        cursor, keys = await client.scan(
                            cursor=cursor, match=pattern, count=100
                        )
                        if keys:
                            await client.delete(*keys)
                        if cursor == 0:
                            break
                except (RedisError, OSError) as e:
                    logger.warning(f"Redis 失效缓存失败: prefix={prefix}, err={e}")
            return result
        return wrapper
    return decorator
