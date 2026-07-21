"""
AI 配置 - LLM 连接与模型配置
"""

import logging
from langchain_openai import ChatOpenAI
from app.core.config import settings

logger = logging.getLogger(__name__)


def get_llm(model: str = None, temperature: float = 0.7, streaming: bool = False) -> ChatOpenAI:
    """获取 LLM 实例（通过 OpenAI 兼容接口连接 DeepSeek / OpenRouter）"""
    provider = settings.AI_PROVIDER

    if provider == "deepseek":
        if not settings.DEEPSEEK_API_KEY:
            logger.error("DEEPSEEK_API_KEY 未配置：请在 backend/.env 或管理界面「系统配置」中设置")
            raise ValueError("DEEPSEEK_API_KEY 未配置：请在 backend/.env 或管理界面「系统配置」中设置")
        return ChatOpenAI(
            model=model or "deepseek-chat",
            api_key=settings.DEEPSEEK_API_KEY,
            base_url=settings.DEEPSEEK_BASE_URL,
            temperature=temperature,
            streaming=streaming,
        )
    elif provider == "openrouter":
        if not settings.OPENROUTER_API_KEY:
            logger.error("OPENROUTER_API_KEY 未配置：请在 backend/.env 或管理界面「系统配置」中设置")
            raise ValueError("OPENROUTER_API_KEY 未配置：请在 backend/.env 或管理界面「系统配置」中设置")
        return ChatOpenAI(
            model=model or settings.AI_MODEL,
            api_key=settings.OPENROUTER_API_KEY,
            base_url=settings.OPENROUTER_BASE_URL,
            temperature=temperature,
            streaming=streaming,
            default_headers={
                "HTTP-Referer": "https://ai-tutor-system.com",
                "X-Title": "AI Tutor System",
            },
        )
    else:
        logger.error(f"不支持的 AI_PROVIDER: {provider}")
        raise ValueError(f"不支持的 AI_PROVIDER: {provider}（仅支持 deepseek / openrouter）")


# 不同场景的 LLM 配置
def get_tutor_llm() -> ChatOpenAI:
    """对话辅导 - 需要创造性"""
    return get_llm(temperature=0.8, streaming=True)


def get_diagnostic_llm() -> ChatOpenAI:
    """学习诊断 - 需要准确性"""
    return get_llm(temperature=0.3)


def get_grader_llm() -> ChatOpenAI:
    """作业批改 - 需要严格性"""
    return get_llm(temperature=0.2)
