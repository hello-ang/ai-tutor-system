"""
AI 服务错误处理 - 把 openai 错误转成友好的 HTTP 响应

设计原则：
- 所有 AI 服务错误统一返回 500（前端已有 500 处理逻辑，会读 detail 显示）
- detail 字段给出明确原因，让用户知道发生了什么（欠费 / Key 失效 / 限流 / 超时）
- 即使 DEBUG=False，AI 错误也返回有用的提示（不能只是"请联系管理员"）
- 配合前端系统配置页：管理员可在线修改 API Key，空值时自动回退到 .env
"""

import logging
from typing import Optional

from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)

# 欠费 / 余额不足的关键词（中英文，覆盖 DeepSeek 和 OpenRouter 的常见报错文案）
INSUFFICIENT_QUOTA_KEYWORDS = (
    "quota", "insufficient", "余额", "欠费", "payment",
    "balance", "credit", "no enough", "账户余额", "充值",
)


def handle_ai_error(exc: Exception) -> Optional[JSONResponse]:
    """
    识别 openai 错误并返回友好的 HTTP 响应。
    如果不是 AI 相关错误，返回 None，由全局处理器走默认逻辑。

    调用方（全局异常处理器）使用方式：
        ai_response = handle_ai_error(exc)
        if ai_response:
            return ai_response
        # 走默认处理
    """
    # AI 配置缺失（get_llm / _ensure_client 抛的 ValueError，消息含"未配置"）
    # 优先级最高，不依赖 openai 是否安装
    if isinstance(exc, ValueError) and "未配置" in str(exc):
        logger.exception(f"AI 配置缺失: {exc}")
        return JSONResponse(
            status_code=500,
            content={
                "message": "AI 服务未配置",
                "detail": str(exc),
            },
        )

    try:
        from openai import (
            AuthenticationError,
            RateLimitError,
            APIConnectionError,
            APITimeoutError,
            InternalServerError,
            APIError,
        )
    except ImportError:
        # openai 未安装，走默认处理
        return None

    # 非 openai 错误，走默认处理
    if not isinstance(exc, APIError):
        return None

    # 提取状态码和消息（用于判断欠费等具体情况）
    status_code = getattr(exc, "status_code", None) or 0
    msg = str(exc).lower()

    # 欠费 / 余额不足（DeepSeek 欠费通常返回 402 或消息含 quota/balance）
    # 优先级最高：即使是 RateLimitError 或 APIError，只要消息含欠费关键词，都按欠费处理
    if status_code == 402 or any(kw in msg for kw in INSUFFICIENT_QUOTA_KEYWORDS):
        logger.exception(f"AI 服务欠费（status={status_code}）: {exc}")
        return JSONResponse(
            status_code=500,
            content={
                "message": "AI 服务余额不足",
                "detail": "AI 服务已欠费，请联系管理员充值后重试",
            },
        )

    # API Key 无效 / 认证失败
    if isinstance(exc, AuthenticationError):
        logger.exception(f"AI 服务认证失败（API Key 无效）: {exc}")
        return JSONResponse(
            status_code=500,
            content={
                "message": "AI 服务配置异常",
                "detail": "AI 服务 API Key 无效，请联系管理员检查「系统配置」中的 API Key",
            },
        )

    # 限流（非欠费）
    if isinstance(exc, RateLimitError):
        logger.exception(f"AI 服务限流: {exc}")
        return JSONResponse(
            status_code=500,
            content={
                "message": "AI 服务繁忙",
                "detail": "AI 服务调用过于频繁，请稍后再试",
            },
        )

    # 网络超时 / 连接失败
    if isinstance(exc, (APIConnectionError, APITimeoutError)):
        logger.exception(f"AI 服务网络异常: {exc}")
        return JSONResponse(
            status_code=500,
            content={
                "message": "AI 服务网络异常",
                "detail": "AI 服务连接超时或网络中断，请稍后再试",
            },
        )

    # AI 服务端内部错误（5xx）
    if isinstance(exc, InternalServerError):
        logger.exception(f"AI 服务内部错误: {exc}")
        return JSONResponse(
            status_code=500,
            content={
                "message": "AI 服务内部错误",
                "detail": "AI 服务暂时不可用，请稍后再试",
            },
        )

    # 其他 openai 错误（BadRequestError / PermissionDeniedError / NotFoundError 等）
    logger.exception(f"AI 服务异常（status={status_code}）: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "message": "AI 服务异常",
            "detail": "AI 服务暂时不可用，请稍后再试",
        },
    )
