"""
Agent 定义 - 基于 LangChain 的智能体
"""

from .config import get_diagnostic_llm, get_grader_llm
from .prompts import (
    create_diagnostic_prompt,
    create_grader_prompt,
)


def create_diagnostic_agent():
    """创建学习诊断 Agent - 分析学生数据，输出诊断报告"""
    llm = get_diagnostic_llm()
    prompt = create_diagnostic_prompt()

    # 诊断 Agent 用纯 LLM（数据在调用前已准备好）
    return prompt | llm


def create_grader_agent():
    """创建作业批改 Agent - 严格评分"""
    llm = get_grader_llm()
    prompt = create_grader_prompt()

    return prompt | llm
