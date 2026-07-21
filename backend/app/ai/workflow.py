"""
LangGraph 工作流 - Supervisor 模式的 AI 助教系统
"""

from typing import Annotated, TypedDict, Literal
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

from .config import get_llm
from .prompts import (
    TUTOR_SYSTEM_PROMPT,
    DIAGNOSTIC_SYSTEM_PROMPT,
    GRADER_SYSTEM_PROMPT,
    RECOMMENDER_SYSTEM_PROMPT,
)
from .tools import (
    get_student_profile,
    get_wrong_questions,
    get_weak_points,
    get_assignment_history,
    get_class_overview,
)


# ============================================================
# 状态定义
# ============================================================

class TutorState(TypedDict):
    """助教工作流状态"""
    messages: Annotated[list, add_messages]  # 对话历史
    student_id: int | None  # 当前学生ID
    intent: str  # 识别出的意图
    student_context: str  # 学生上下文数据
    response: str  # 最终回复


# ============================================================
# 节点函数
# ============================================================

async def classify_intent(state: TutorState) -> TutorState:
    """意图识别节点 - 判断学生想做什么"""
    llm = get_llm(temperature=0.1)

    last_msg = state["messages"][-1].content if state["messages"] else ""

    result = await llm.ainvoke([
        SystemMessage(content="""判断用户意图，只输出以下类别之一：
- chat: 日常对话、问好、闲聊
- question: 学习问题、概念疑问
- diagnose: 想了解自己的学习情况、薄弱点
- recommend: 想要练习题推荐
- homework: 作业相关问题
- other: 其他

只输出类别名称，不要解释。"""),
        HumanMessage(content=last_msg),
    ])

    intent = result.content.strip().lower()
    valid_intents = ["chat", "question", "diagnose", "recommend", "homework", "other"]
    if intent not in valid_intents:
        intent = "question"

    return {"intent": intent}


async def load_student_context(state: TutorState) -> TutorState:
    """加载学生上下文节点 - 查询学生数据供后续 Agent 使用"""
    student_id = state.get("student_id")
    if not student_id:
        return {"student_context": "未知学生"}

    # 并行加载多个数据
    profile = await get_student_profile.ainvoke({"student_id": student_id})
    weak = await get_weak_points.ainvoke({"student_id": student_id})
    wrong = await get_wrong_questions.ainvoke({"student_id": student_id, "limit": 5})

    context = (
        f"=== 学生画像 ===\n{profile}\n\n"
        f"=== 薄弱知识点 ===\n{weak}\n\n"
        f"=== 最近错题 ===\n{wrong}"
    )

    return {"student_context": context}


async def tutor_response(state: TutorState) -> TutorState:
    """对话辅导节点 - 基于上下文生成个性化回复"""
    llm = get_llm(temperature=0.7, streaming=True)

    context = state.get("student_context", "")
    intent = state.get("intent", "question")
    messages = state["messages"]

    system_msg = f"""{TUTOR_SYSTEM_PROMPT}

当前学生数据：
{context}

当前意图：{intent}
请根据学生的真实数据给出个性化回复。"""

    full_messages = [SystemMessage(content=system_msg)] + list(messages)
    result = await llm.ainvoke(full_messages)

    return {"response": result.content, "messages": [AIMessage(content=result.content)]}


async def diagnose_response(state: TutorState) -> TutorState:
    """学习诊断节点 - 分析学生数据生成诊断报告"""
    llm = get_llm(temperature=0.3)
    context = state.get("student_context", "")

    result = await llm.ainvoke([
        SystemMessage(content=DIAGNOSTIC_SYSTEM_PROMPT),
        HumanMessage(content=f"请分析以下学生的学习数据：\n\n{context}"),
    ])

    return {"response": result.content, "messages": [AIMessage(content=result.content)]}


async def recommend_response(state: TutorState) -> TutorState:
    """推荐节点 - 基于薄弱点推荐练习"""
    llm = get_llm(temperature=0.5)
    context = state.get("student_context", "")

    result = await llm.ainvoke([
        SystemMessage(content=RECOMMENDER_SYSTEM_PROMPT),
        HumanMessage(content=f"学生信息：\n{context}\n\n请推荐适合的练习题。"),
    ])

    return {"response": result.content, "messages": [AIMessage(content=result.content)]}


async def general_response(state: TutorState) -> TutorState:
    """通用回复节点 - 处理闲聊等"""
    llm = get_llm(temperature=0.8)
    messages = state["messages"]

    result = await llm.ainvoke(
        [SystemMessage(content="你是一位友好的 AI 助教。简短回复，保持亲切。")] + list(messages)
    )

    return {"response": result.content, "messages": [AIMessage(content=result.content)]}


# ============================================================
# 路由函数
# ============================================================

def route_by_intent(state: TutorState) -> str:
    """根据意图路由到不同节点"""
    intent = state.get("intent", "question")
    routing = {
        "chat": "general",
        "question": "tutor",
        "diagnose": "diagnose",
        "recommend": "recommend",
        "homework": "tutor",
        "other": "general",
    }
    return routing.get(intent, "tutor")


# ============================================================
# 构建工作流图
# ============================================================

def build_tutor_workflow():
    """构建 AI 助教工作流"""
    graph = StateGraph(TutorState)

    # 添加节点
    graph.add_node("classify", classify_intent)
    graph.add_node("load_context", load_student_context)
    graph.add_node("tutor", tutor_response)
    graph.add_node("diagnose", diagnose_response)
    graph.add_node("recommend", recommend_response)
    graph.add_node("general", general_response)

    # 定义边
    graph.set_entry_point("classify")
    graph.add_edge("classify", "load_context")
    graph.add_conditional_edges(
        "load_context",
        route_by_intent,
        {
            "tutor": "tutor",
            "diagnose": "diagnose",
            "recommend": "recommend",
            "general": "general",
        },
    )
    graph.add_edge("tutor", END)
    graph.add_edge("diagnose", END)
    graph.add_edge("recommend", END)
    graph.add_edge("general", END)

    return graph.compile()


# 全局工作流实例
tutor_workflow = None


def get_workflow():
    """获取或创建工作流实例"""
    global tutor_workflow
    if tutor_workflow is None:
        tutor_workflow = build_tutor_workflow()
    return tutor_workflow
