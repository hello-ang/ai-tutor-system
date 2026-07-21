"""
AI Agent API - 基于 LangGraph 工作流的智能对话接口
"""

from fastapi import APIRouter, HTTPException, status, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
import json
import logging

import sqlalchemy as sa

from langchain_core.messages import HumanMessage

logger = logging.getLogger(__name__)

from app.core.database import database, users_table
from app.models.schemas import ResponseModel
from app.utils.security import get_current_user_id, get_current_user_with_role, rate_limiter
from app.ai.workflow import get_workflow
from app.ai.memory import conversation_memory
from app.ai.tools import (
    get_student_profile,
    get_wrong_questions,
    get_weak_points,
    get_assignment_history,
    get_class_overview,
)
from app.ai.prompts import create_reporter_prompt
from app.ai.config import get_llm

router = APIRouter()


# ============================================================
# AI 调用缓存（减少重复请求的 API 开销）
# ============================================================
from hashlib import md5
from time import time as _now

_ai_cache: dict[str, tuple[float, str]] = {}
_AI_CACHE_TTL = 300  # 5 分钟


def _cache_get(key: str) -> str | None:
    if key in _ai_cache:
        ts, val = _ai_cache[key]
        if _now() - ts < _AI_CACHE_TTL:
            return val
        del _ai_cache[key]
    return None


def _cache_set(key: str, val: str):
    _ai_cache[key] = (_now(), val)
    # 简单清理：超过 200 条时删除最旧的
    if len(_ai_cache) > 200:
        oldest = min(_ai_cache, key=lambda k: _ai_cache[k][0])
        del _ai_cache[oldest]


# ============================================================
# 请求/响应模型
# ============================================================

class AgentChatRequest(BaseModel):
    message: str
    conversation_id: str = "default"


class DiagnosticRequest(BaseModel):
    student_id: Optional[int] = None  # 不传则使用当前用户


class RecommendRequest(BaseModel):
    student_id: Optional[int] = None


class ReportRequest(BaseModel):
    report_type: str = "weekly"  # weekly / monthly


class GradeRequest(BaseModel):
    assignment_content: str
    student_answer: str
    rubric: str = "按正确性、完整性、逻辑性评分"


# ============================================================
# API 路由
# ============================================================

@router.post("/chat", summary="AI 助教对话")
async def agent_chat(
    request: AgentChatRequest,
    current_user=Depends(get_current_user_with_role),
):
    """
    与 AI 助教对话。系统会自动：
    1. 识别你的意图（问问题/想诊断/要推荐/闲聊）
    2. 加载你的学习数据作为上下文
    3. 路由到对应的专家 Agent 处理
    4. 返回个性化回复
    """
    # 速率限制：每用户每分钟 20 次
    user_key = f"chat:{current_user['id']}"
    if not rate_limiter.is_allowed(user_key, max_requests=20, window_seconds=60):
        raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")
    try:
        student_id = current_user["id"]
        conversation_id = request.conversation_id

        # 加载对话历史
        chat_history = await conversation_memory.get_history(conversation_id, student_id)

        # 运行工作流
        workflow = get_workflow()
        result = await workflow.ainvoke({
            "messages": chat_history + [HumanMessage(content=request.message)],
            "student_id": student_id,
            "intent": "",
            "student_context": "",
            "response": "",
        })

        response_text = result.get("response", "抱歉，暂时无法回答。")

        # 保存对话
        await conversation_memory.save_exchange(
            conversation_id=conversation_id,
            user_id=student_id,
            user_message=request.message,
            ai_response=response_text,
        )

        return ResponseModel(
            success=True,
            message="对话成功",
            data={
                "response": response_text,
                "intent": result.get("intent", "unknown"),
                "conversation_id": conversation_id,
                "timestamp": datetime.now().isoformat(),
            },
        )

    except HTTPException:
        raise
    except (KeyError, AttributeError, ValueError, sa.exc.SQLAlchemyError) as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"AI 对话失败: {str(e)}",
        )


@router.post("/diagnose", summary="学习诊断")
async def diagnose(
    request: DiagnosticRequest,
    current_user=Depends(get_current_user_with_role),
):
    """AI 分析学生学习数据，生成诊断报告"""
    try:
        student_id = request.student_id or current_user["id"]

        # 教师可以诊断其他学生
        if request.student_id and current_user["role"] != "teacher":
            raise HTTPException(status_code=403, detail="只有教师可以查看其他学生数据")

        # 加载数据
        profile = await get_student_profile.ainvoke({"student_id": student_id})
        weak = await get_weak_points.ainvoke({"student_id": student_id})
        wrong = await get_wrong_questions.ainvoke({"student_id": student_id, "limit": 10})

        # 运行诊断 Agent
        from app.ai.agents import create_diagnostic_agent
        agent = create_diagnostic_agent()
        result = await agent.ainvoke({
            "student_data": f"画像：\n{profile}\n\n薄弱点：\n{weak}\n\n错题：\n{wrong}",
        })

        return ResponseModel(
            success=True,
            message="诊断完成",
            data={
                "report": result.content,
                "student_id": student_id,
                "timestamp": datetime.now().isoformat(),
            },
        )

    except HTTPException:
        raise
    except (KeyError, AttributeError, ValueError, sa.exc.SQLAlchemyError) as e:
        raise HTTPException(status_code=500, detail=f"诊断失败: {str(e)}")


@router.post("/recommend", summary="智能推荐")
async def recommend(
    request: RecommendRequest,
    current_user=Depends(get_current_user_with_role),
):
    """AI 根据学生薄弱点推荐练习题"""
    try:
        student_id = request.student_id or current_user["id"]

        # 权限检查：学生只能查自己，教师可查任意学生
        if current_user["role"] == "student" and student_id != current_user["id"]:
            raise HTTPException(status_code=403, detail="学生只能获取自己的推荐")

        # 检查缓存
        cache_key = md5(f"recommend:{student_id}".encode()).hexdigest()
        cached = _cache_get(cache_key)
        if cached:
            return ResponseModel(
                success=True,
                message="推荐生成成功（缓存）",
                data={
                    "recommendations": cached,
                    "student_id": student_id,
                    "timestamp": datetime.now().isoformat(),
                },
            )

        profile = await get_student_profile.ainvoke({"student_id": student_id})
        weak = await get_weak_points.ainvoke({"student_id": student_id})

        from app.ai.prompts import create_recommender_prompt
        prompt = create_recommender_prompt()
        llm = get_llm(temperature=0.5)
        chain = prompt | llm

        result = await chain.ainvoke({
            "student_profile": profile,
            "weak_points": weak,
        })

        _cache_set(cache_key, result.content)

        return ResponseModel(
            success=True,
            message="推荐生成成功",
            data={
                "recommendations": result.content,
                "student_id": student_id,
                "timestamp": datetime.now().isoformat(),
            },
        )

    except HTTPException:
        raise
    except (KeyError, AttributeError, ValueError) as e:
        raise HTTPException(status_code=500, detail=f"推荐失败: {str(e)}")


@router.post("/grade", summary="AI 批改作业")
async def grade_assignment(
    request: GradeRequest,
    current_user=Depends(get_current_user_with_role),
):
    """AI 批改作业，给出分数和详细反馈"""
    try:
        from app.ai.agents import create_grader_agent
        agent = create_grader_agent()

        result = await agent.ainvoke({
            "assignment_content": request.assignment_content,
            "student_answer": request.student_answer,
            "rubric": request.rubric,
        })

        return ResponseModel(
            success=True,
            message="批改完成",
            data={
                "feedback": result.content,
                "timestamp": datetime.now().isoformat(),
            },
        )

    except HTTPException:
        raise
    except (AttributeError, ValueError, KeyError) as e:
        raise HTTPException(status_code=500, detail=f"批改失败: {str(e)}")


@router.get("/student-context/{student_id}", summary="查询学生上下文")
async def get_student_context(
    student_id: int,
    current_user=Depends(get_current_user_with_role),
):
    """查询学生的完整 AI 上下文（画像+薄弱点+错题）— 仅教师可查他人"""
    try:
        # 权限检查：学生只能查自己，教师可查任意学生
        if current_user["role"] == "student" and current_user["id"] != student_id:
            raise HTTPException(status_code=403, detail="学生只能查看自己的数据")

        profile = await get_student_profile.ainvoke({"student_id": student_id})
        weak = await get_weak_points.ainvoke({"student_id": student_id})
        history = await get_assignment_history.ainvoke({"student_id": student_id})

        # 使用大模型生成真实的结构化画像
        from langchain_core.prompts import PromptTemplate
        prompt = PromptTemplate.from_template('''你是一个AI学习分析专家。基于以下学生数据，生成一份结构化的全息画像数据分析结果，必须严格返回合法的JSON格式数据。

【学生画像数据】
{profile}

【薄弱知识点】
{weak}

【作业历史】
{history}

请提取/推断以下数据，并严格按如下JSON结构返回：
{{
  "radar_dimensions": [
    {{ "subject": "Python与数据结构算法", "score": 评分(0-100), "fullMark": 100 }},
    {{ "subject": "机器学习与深度学习理论", "score": 评分(0-100), "fullMark": 100 }},
    {{ "subject": "PyTorch/Tensor运算推导", "score": 评分(0-100), "fullMark": 100 }},
    {{ "subject": "大语言模型与提示词工程", "score": 评分(0-100), "fullMark": 100 }},
    {{ "subject": "AI工程化实战与部署", "score": 评分(0-100), "fullMark": 100 }}
  ],
  "streak_days": 连续学习天数(整数，通过作业提交频率推断，如果没有则为0),
  "profile_summary": "一段约100字的AI综合评价（语气专业鼓励，分析学习状态）",
  "weak_points": "精简版的薄弱点分析（纯文本）",
  "assignment_history": "精简版的作业历史总结（纯文本）"
}}

请务必只输出JSON字符串，不要包含任何Markdown格式，不要包含 ```json。
''')
        llm = get_llm(temperature=0.2)
        chain = prompt | llm
        result = await chain.ainvoke({
            "profile": profile,
            "weak": weak,
            "history": history
        })
        
        try:
            import json
            content = result.content.strip()
            if content.startswith('```json'):
                content = content[7:]
            if content.startswith('```'):
                content = content[3:]
            if content.endswith('```'):
                content = content[:-3]
            parsed_data = json.loads(content.strip())
        except Exception as e:
            logger.error(f"JSON parsing failed for AI profile: {e}\nContent: {result.content}")
            parsed_data = {
                "profile_summary": f"学生基础信息：\n{profile}",
                "radar_dimensions": [],
                "streak_days": 0,
                "weak_points": weak,
                "assignment_history": history,
            }

        return ResponseModel(
            success=True,
            message="查询成功",
            data=parsed_data,
        )

    except HTTPException:
        raise
    except (KeyError, AttributeError, sa.exc.SQLAlchemyError) as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@router.post("/report", summary="生成学习报告")
async def generate_report(
    request: ReportRequest,
    current_user=Depends(get_current_user_with_role),
):
    """AI 生成学生学习报告（周报/月报）"""
    try:
        student_id = current_user["id"]

        # 加载学生数据
        profile = await get_student_profile.ainvoke({"student_id": student_id})
        weak = await get_weak_points.ainvoke({"student_id": student_id})
        history = await get_assignment_history.ainvoke({"student_id": student_id, "limit": 20})
        wrong = await get_wrong_questions.ainvoke({"student_id": student_id, "limit": 20})

        period = "一周" if request.report_type == "weekly" else "一个月"
        analytics_data = f"""
报告周期：近{period}
学生画像：{profile}
薄弱知识点：{weak}
作业历史：{history}
错题记录：{wrong}
"""

        prompt = create_reporter_prompt()
        llm = get_llm(temperature=0.3)
        chain = prompt | llm
        result = await chain.ainvoke({"analytics_data": analytics_data})

        # 保存报告到数据库
        from app.core.database import database, ai_reports_table
        report_title = f"{'周报' if request.report_type == 'weekly' else '月报'} - {datetime.now().strftime('%Y-%m-%d')}"
        report_id = await database.execute(
            ai_reports_table.insert().values(
                user_id=student_id,
                report_type="learning_report",
                title=report_title,
                report_content=result.content,
            )
        )

        return ResponseModel(
            success=True,
            message="报告生成成功，已保存",
            data={
                "id": report_id,
                "report": result.content,
                "report_type": request.report_type,
                "timestamp": datetime.now().isoformat(),
            },
        )

    except HTTPException:
        raise
    except (KeyError, AttributeError, ValueError, sa.exc.SQLAlchemyError) as e:
        raise HTTPException(status_code=500, detail=f"报告生成失败: {str(e)}")


@router.get("/report-history", summary="学习报告历史")
async def get_report_history(
    current_user=Depends(get_current_user_with_role),
):
    """获取当前用户的学习报告历史"""
    try:
        from app.core.database import database, ai_reports_table

        rows = await database.fetch_all(
            ai_reports_table.select()
            .where(ai_reports_table.c.user_id == current_user["id"])
            .where(ai_reports_table.c.report_type == "learning_report")
            .order_by(ai_reports_table.c.created_at.desc())
            .limit(20)
        )
        return {
            "success": True,
            "data": [
                {
                    "id": r.id,
                    "title": r.title,
                    "report_content": r.report_content,
                    "created_at": str(r.created_at) if r.created_at else None,
                }
                for r in rows
            ],
        }
    except (sa.exc.SQLAlchemyError, AttributeError) as e:
        raise HTTPException(status_code=500, detail=f"获取历史失败: {str(e)}")


@router.get("/alerts", summary="智能提醒")
async def get_alerts(
    current_user=Depends(get_current_user_with_role),
):
    """分析学生数据，生成智能提醒（教师端使用）"""
    try:
        from app.core.database import database, assignment_submissions_table, assignments_table

        alerts = []

        if current_user["role"] in ("teacher", "admin"):
            # 查询逾期未提交的作业
            overdue_query = """
                SELECT u.id as student_id, u.real_name, a.title, a.due_date
                FROM assignments a
                CROSS JOIN users u
                LEFT JOIN assignment_submissions s ON s.assignment_id = a.id AND s.student_id = u.id
                WHERE s.id IS NULL AND a.due_date < datetime('now')
                AND u.role = 'student'
                LIMIT 20
            """
            overdue_rows = await database.fetch_all(overdue_query)
            for row in overdue_rows:
                alerts.append({
                    "type": "overdue",
                    "level": "warning",
                    "student_id": row["student_id"],
                    "student_name": row["real_name"],
                    "message": f"{row['real_name']} 未提交作业「{row['title']}」（已逾期）",
                    "timestamp": datetime.now().isoformat(),
                })

            # 查询成绩下滑的学生（最近 3 次作业平均分 < 60）
            low_score_query = """
                SELECT u.id as student_id, u.real_name, AVG(s.score) as avg_score, COUNT(s.id) as count
                FROM assignment_submissions s
                JOIN users u ON u.id = s.student_id
                JOIN assignments a ON a.id = s.assignment_id
                WHERE s.score IS NOT NULL
                GROUP BY u.id
                HAVING avg_score < 60 AND count >= 2
                ORDER BY avg_score ASC
                LIMIT 10
            """
            low_rows = await database.fetch_all(low_score_query)
            for row in low_rows:
                alerts.append({
                    "type": "low_score",
                    "level": "danger",
                    "student_id": row["student_id"],
                    "student_name": row["real_name"],
                    "message": f"{row['real_name']} 平均分仅 {row['avg_score']:.1f}（共 {row['count']} 次作业），需要关注",
                    "timestamp": datetime.now().isoformat(),
                })

        return ResponseModel(
            success=True,
            message="提醒获取成功",
            data={"alerts": alerts, "total": len(alerts)},
        )

    except (sa.exc.SQLAlchemyError, KeyError) as e:
        raise HTTPException(status_code=500, detail=f"获取提醒失败: {str(e)}")
