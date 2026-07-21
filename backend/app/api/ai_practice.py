"""
AI 智能练习系统 — 根据学生薄弱点自适应出题
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional, List
import json
import logging

import sqlalchemy as sa

from ..utils.security import get_current_user_id

logger = logging.getLogger(__name__)

router = APIRouter(tags=["AI练习推荐"])


class RecommendRequest(BaseModel):
    subject: str = ""
    difficulty: str = "medium"
    count: int = 5
    mode: str = "smart"  # smart=AI推荐, subject=按学科, wrong=错题重练


class SubmitAnswerRequest(BaseModel):
    question_id: int
    question_content: str = ""
    user_answer: str
    correct_answer: str
    subject: str = ""
    is_correct: bool = False
    knowledge_point: str = ""


# ============================================================
# 获取学生薄弱点分析
# ============================================================

async def get_student_weakness(student_id: int) -> dict:
    """分析学生的薄弱知识点和错题分布"""
    from app.core.database import database, wrong_questions_table, assignment_submissions_table
    import sqlalchemy as sa

    # 1. 错题知识点统计
    kp_query = sa.select(
        wrong_questions_table.c.knowledge_point,
        wrong_questions_table.c.subject,
        sa.func.count().label('total'),
        sa.func.sum(sa.case((wrong_questions_table.c.mastered == True, 1), else_=0)).label('mastered')
    ).where(
        wrong_questions_table.c.student_id == student_id
    ).group_by(
        wrong_questions_table.c.knowledge_point, wrong_questions_table.c.subject
    ).order_by(sa.text('total DESC')).limit(20)

    rows = await database.fetch_all(kp_query)

    weak_points = []
    for r in rows:
        if r.knowledge_point:
            mastery = (r.mastered / r.total * 100) if r.total > 0 else 0
            weak_points.append({
                "knowledge_point": r.knowledge_point,
                "subject": r.subject or "",
                "total": r.total,
                "mastered": r.mastered,
                "mastery_rate": round(mastery, 1),
                "status": "薄弱" if mastery < 50 else "需巩固" if mastery < 80 else "已掌握",
            })

    # 2. 最近错题（未掌握）
    recent_wrong = await database.fetch_all(
        wrong_questions_table.select()
        .where(sa.and_(
            wrong_questions_table.c.student_id == student_id,
            wrong_questions_table.c.mastered == False
        ))
        .order_by(wrong_questions_table.c.created_at.desc())
        .limit(10)
    )

    # 3. 按学科统计错题数
    subject_query = sa.select(
        wrong_questions_table.c.subject,
        sa.func.count().label('count')
    ).where(
        wrong_questions_table.c.student_id == student_id
    ).group_by(wrong_questions_table.c.subject)

    subject_stats = await database.fetch_all(subject_query)

    return {
        "weak_points": weak_points,
        "recent_wrong": [
            {
                "id": r.id,
                "question_content": r.question_content,
                "correct_answer": r.correct_answer,
                "student_answer": r.student_answer,
                "knowledge_point": r.knowledge_point,
                "subject": r.subject or "",
            }
            for r in recent_wrong
        ],
        "subject_stats": {r.subject: r.count for r in subject_stats if r.subject},
    }


# ============================================================
# API 端点
# ============================================================

@router.get("/analysis", summary="获取学生练习分析")
async def get_practice_analysis(
    current_user_id: int = Depends(get_current_user_id),
):
    """获取学生的薄弱点分析，用于智能推荐"""
    try:
        analysis = await get_student_weakness(current_user_id)
        return {"success": True, "data": analysis}
    except (sa.exc.SQLAlchemyError, KeyError, AttributeError) as e:
        raise HTTPException(status_code=500, detail=f"分析失败: {str(e)}")


@router.post("/recommend", summary="AI 生成练习题")
async def recommend_questions(
    request: RecommendRequest,
    current_user_id: int = Depends(get_current_user_id),
):
    """根据模式生成练习题：smart=AI智能推荐, subject=按学科, wrong=错题重练"""
    from app.ai.config import get_llm
    from langchain_core.messages import HumanMessage, SystemMessage

    try:
        # 获取学生分析数据
        analysis = await get_student_weakness(current_user_id)
        weak_points = analysis["weak_points"]
        recent_wrong = analysis["recent_wrong"]

        # 根据模式构建 prompt
        if request.mode == "wrong" and recent_wrong:
            # 错题重练：基于错题生成类似题目
            wrong_context = "\n".join([
                f"- [{w['knowledge_point']}] {w['question_content']}（正确答案：{w['correct_answer']}，学生答：{w['student_answer']}）"
                for w in recent_wrong[:8]
            ])
            prompt = f"""基于以下学生的错题，生成 {request.count} 道类似的练习题帮助巩固。

学生错题：
{wrong_context}

要求：
1. 针对错题涉及的知识点重新出题
2. 题型多样化（单选、多选、填空、判断、简答都要有）
3. 难度适中，帮助学生理解概念
4. 每题附带详细解析

严格按以下 JSON 输出：
```json
{{
  "questions": [
    {{
      "id": 1,
      "type": "single_choice",
      "knowledge_point": "知识点",
      "difficulty": "medium",
      "question": "题目内容",
      "options": ["A. 选项1", "B. 选项2", "C. 选项3", "D. 选项4"],
      "answer": "A",
      "explanation": "解析"
    }}
  ]
}}
```"""

        elif request.mode == "smart" and weak_points:
            # 智能推荐：根据薄弱点出题
            weak_context = "\n".join([
                f"- {w['knowledge_point']}（掌握率{w['mastery_rate']}%，{w['status']}）"
                for w in weak_points[:8]
            ])
            subject_hint = f"学科：{request.subject}" if request.subject else "根据薄弱点自动选择学科"
            prompt = f"""你是一位 AI 家教。根据学生的薄弱知识点，生成 {request.count} 道针对性练习题。

{subject_hint}
学生薄弱知识点：
{weak_context}

要求：
1. 优先针对掌握率最低的知识点出题
2. 题型多样化（单选、多选、填空、判断、简答）
3. 难度从易到难递进
4. 每题附带详细解析，帮助学生理解

严格按以下 JSON 输出：
```json
{{
  "questions": [
    {{
      "id": 1,
      "type": "single_choice",
      "knowledge_point": "知识点",
      "difficulty": "easy",
      "question": "题目内容",
      "options": ["A. 选项1", "B. 选项2", "C. 选项3", "D. 选项4"],
      "answer": "A",
      "explanation": "解析"
    }}
  ]
}}
```"""

        else:
            # 按学科出题（兜底）
            subject = request.subject or "Python编程"
            difficulty_map = {"easy": "简单", "medium": "中等", "hard": "困难"}
            prompt = f"""为学科「{subject}」生成 {request.count} 道{difficulty_map.get(request.difficulty, '中等')}难度的练习题。

要求：
1. 题型多样化（单选、多选、填空、判断、简答）
2. 覆盖该学科的核心知识点
3. 每题附带解析

严格按以下 JSON 输出：
```json
{{
  "questions": [
    {{
      "id": 1,
      "type": "single_choice",
      "knowledge_point": "知识点",
      "difficulty": "{request.difficulty}",
      "question": "题目内容",
      "options": ["A. 选项1", "B. 选项2", "C. 选项3", "D. 选项4"],
      "answer": "A",
      "explanation": "解析"
    }}
  ]
}}
```"""

        llm = get_llm(temperature=0.7)
        result = await llm.ainvoke([HumanMessage(content=prompt)])
        text = result.content.strip()

        # 提取 JSON
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0].strip()
        elif "```" in text:
            text = text.split("```")[1].split("```")[0].strip()

        data = json.loads(text)
        questions = data if isinstance(data, list) else data.get("questions", [])

        # 验证格式
        validated = []
        for i, q in enumerate(questions):
            if "question" in q:
                validated.append({
                    "id": q.get("id", i + 1),
                    "type": q.get("type", "single_choice"),
                    "question": q["question"],
                    "options": q.get("options", []),
                    "answer": q.get("answer", ""),
                    "explanation": q.get("explanation", ""),
                    "knowledge_point": q.get("knowledge_point", ""),
                    "difficulty": q.get("difficulty", "medium"),
                })

        if not validated:
            raise ValueError("AI 未返回有效题目")

        return {
            "success": True,
            "data": {
                "questions": validated,
                "mode": request.mode,
                "subject": request.subject,
                "weak_points_used": len(weak_points) if request.mode == "smart" else 0,
                "total_count": len(validated),
            },
        }

    except json.JSONDecodeError:
        raise HTTPException(status_code=500, detail="AI 返回格式异常，请重试")
    except (KeyError, AttributeError, ValueError, sa.exc.SQLAlchemyError) as e:
        raise HTTPException(status_code=500, detail=f"生成题目失败: {str(e)}")


@router.post("/submit-answer", summary="提交答案")
async def submit_answer(
    request: SubmitAnswerRequest,
    current_user_id: int = Depends(get_current_user_id),
):
    """提交练习答案，答错自动记录到错题本"""
    try:
        if not request.is_correct:
            from app.core.database import database, wrong_questions_table
            await database.execute(
                wrong_questions_table.insert().values(
                    student_id=current_user_id,
                    question_content=request.question_content or f"练习题 #{request.question_id}",
                    correct_answer=request.correct_answer,
                    student_answer=request.user_answer,
                    error_type="practice",
                    knowledge_point=request.knowledge_point or request.subject,
                    subject=request.subject,
                    mastered=False,
                )
            )

        return {
            "success": True,
            "data": {
                "question_id": request.question_id,
                "is_correct": request.is_correct,
            },
        }
    except (sa.exc.SQLAlchemyError, KeyError) as e:
        raise HTTPException(status_code=500, detail=f"提交失败: {str(e)}")
