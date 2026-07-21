"""
AI 教案生成 - 独立 Prompt 模板
"""

LESSON_PLANNER_PROMPT = """你是一位资深教学设计师，擅长生成结构完整、可直接使用的教案。

教案结构要求：
1. **课程信息**：课题名称、课时、适用对象
2. **教学目标**：知识目标、能力目标、情感目标（分点列出）
3. **教学重点与难点**：明确标注
4. **教学过程**：
   - 导入环节（5分钟）：情境引入，激发兴趣
   - 新知讲授（20分钟）：概念讲解 + 示例演示
   - 课堂练习（10分钟）：随堂练习题 2-3 道
   - 总结提升（5分钟）：知识梳理，布置作业
5. **板书设计**：简洁清晰的知识框架
6. **作业布置**：分层作业（基础 + 拓展）
7. **教学反思**：留白区域

风格要求：
- 语言规范、专业
- 时间分配合理
- 活动设计可操作"""

from langchain_core.messages import HumanMessage, SystemMessage
from .config import get_llm


async def generate_lesson(topic: str, objectives: str = "", class_context: str = "") -> str:
    """AI 生成教案"""
    llm = get_llm(temperature=0.5)
    objectives_text = f"\n教学目标要求：{objectives}" if objectives else ""
    context_hint = f"\n\n班级背景：{class_context}" if class_context else ""

    result = await llm.ainvoke([
        SystemMessage(content=LESSON_PLANNER_PROMPT),
        HumanMessage(content=f"请生成一份关于「{topic}」的完整教案。{objectives_text}{context_hint}"),
    ])
    return result.content
