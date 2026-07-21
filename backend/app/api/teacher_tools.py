"""
教师 AI 工具 - 独立端点，每个功能使用独立 Prompt，生成后自动保存
"""

from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
from io import BytesIO
import json
import logging
import sqlalchemy as sa

from app.models.schemas import ResponseModel
from app.utils.security import get_current_user_with_role

logger = logging.getLogger(__name__)

router = APIRouter(tags=["教师AI工具"])


# ============================================================
# 请求模型
# ============================================================

class GenerateQuestionsRequest(BaseModel):
    topic: str
    difficulty: str = "medium"
    count: int = 5
    class_id: Optional[int] = None
    class_name: Optional[str] = ""
    course_name: Optional[str] = ""
    subject: Optional[str] = ""


class GenerateLessonRequest(BaseModel):
    topic: str
    objectives: str = ""
    class_id: Optional[int] = None
    class_name: Optional[str] = ""
    course_name: Optional[str] = ""
    subject: Optional[str] = ""
    grade_level: Optional[str] = ""


class AnalyzeClassRequest(BaseModel):
    class_id: Optional[int] = None


class UpdateQuestionRequest(BaseModel):
    topic: Optional[str] = None
    difficulty: Optional[str] = None
    subject: Optional[str] = None
    questions_content: Optional[str] = None
    question_count: Optional[int] = None


class UpdateLessonRequest(BaseModel):
    title: Optional[str] = None
    subject: Optional[str] = None
    grade_level: Optional[str] = None
    lesson_objectives: Optional[str] = None
    lesson_content: Optional[str] = None


# ============================================================
# 端点 — 生成 + 自动保存
# ============================================================

@router.post("/generate-questions", summary="AI 智能出题")
async def generate_questions(
    request: GenerateQuestionsRequest,
    current_user=Depends(get_current_user_with_role),
):
    """AI 根据主题生成练习题，自动保存到题库"""
    if current_user["role"] not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="仅教师可用")

    try:
        from app.ai.question_prompt import generate_questions as do_generate
        from app.core.database import database, question_bank_table

        # 构建班级上下文
        class_context = ""
        if request.class_name:
            class_context += f"班级：{request.class_name}"
        if request.subject:
            class_context += f"，学科：{request.subject}"
        if request.course_name:
            class_context += f"，课程：{request.course_name}"

        import json
        raw_text, questions_list = await do_generate(
            topic=request.topic,
            difficulty=request.difficulty,
            count=request.count,
            class_context=class_context,
        )

        # 保存到题库（同时保存原始文本和结构化 JSON）
        structured_json = json.dumps({"questions": questions_list}, ensure_ascii=False) if questions_list else ""
        record_id = await database.execute(
            question_bank_table.insert().values(
                teacher_id=current_user["id"],
                class_id=request.class_id,
                topic=request.topic,
                difficulty=request.difficulty,
                subject=request.subject or "",
                questions_content=raw_text,
                question_count=request.count,
                is_active=True,
            )
        )

        return ResponseModel(
            success=True,
            message="题目生成成功，已保存到题库",
            data={
                "id": record_id,
                "questions": questions_list if questions_list else raw_text,
                "questions_raw": raw_text,
                "structured": bool(questions_list),
                "topic": request.topic,
                "difficulty": request.difficulty,
                "count": request.count,
                "timestamp": datetime.now().isoformat(),
            },
        )
    except (sa.exc.SQLAlchemyError, json.JSONDecodeError, RuntimeError, ValueError, TypeError) as e:
        raise HTTPException(status_code=500, detail=f"生成失败: {str(e)}")


@router.post("/generate-lesson", summary="AI 教案生成")
async def generate_lesson(
    request: GenerateLessonRequest,
    current_user=Depends(get_current_user_with_role),
):
    """AI 根据主题生成教案，自动保存到教案库"""
    if current_user["role"] not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="仅教师可用")

    try:
        from app.ai.lesson_prompt import generate_lesson as do_generate
        from app.core.database import database, lesson_plans_table

        # 构建班级上下文
        class_context = ""
        if request.class_name:
            class_context += f"班级：{request.class_name}"
        if request.subject:
            class_context += f"，学科：{request.subject}"
        if request.grade_level:
            class_context += f"，年级：{request.grade_level}"
        if request.course_name:
            class_context += f"，课程：{request.course_name}"

        result = await do_generate(
            topic=request.topic,
            objectives=request.objectives,
            class_context=class_context,
        )

        # 保存到教案表
        record_id = await database.execute(
            lesson_plans_table.insert().values(
                teacher_id=current_user["id"],
                class_id=request.class_id,
                title=request.topic,
                subject=request.subject or "",
                grade_level=request.grade_level or "",
                lesson_objectives=request.objectives,
                lesson_content=result,
                ai_generated=True,
            )
        )

        return ResponseModel(
            success=True,
            message="教案生成成功，已保存到教案库",
            data={
                "id": record_id,
                "lesson": result,
                "topic": request.topic,
                "timestamp": datetime.now().isoformat(),
            },
        )
    except (sa.exc.SQLAlchemyError, RuntimeError) as e:
        raise HTTPException(status_code=500, detail=f"生成失败: {str(e)}")


@router.post("/analyze-class", summary="AI 学情分析")
async def analyze_class(
    request: AnalyzeClassRequest,
    current_user=Depends(get_current_user_with_role),
):
    """AI 班级学情分析，自动保存报告"""
    if current_user["role"] not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="仅教师可用")

    try:
        from app.core.database import (
            database, assignments_table, assignment_submissions_table,
            ai_reports_table, classes_table,
        )
        from app.ai.analysis_prompt import analyze_class as do_analyze
        from app.ai.tools import get_class_overview
        import json

        # 加载班级数据
        teacher_id = current_user["id"]

        # 获取班级名称
        class_name = "全部班级"
        if request.class_id:
            cls = await database.fetch_one(
                classes_table.select().where(classes_table.c.id == request.class_id)
            )
            if cls:
                class_name = cls.class_name

        # 获取教师的作业统计
        assignments = await database.fetch_all(
            assignments_table.select().where(assignments_table.c.teacher_id == teacher_id)
        )
        assignment_ids = [a.id for a in assignments]

        if assignment_ids:
            submissions = await database.fetch_all(
                assignment_submissions_table.select().where(
                    assignment_submissions_table.c.assignment_id.in_(assignment_ids)
                )
            )
            scored = [s for s in submissions if s.score is not None]
            avg_score = sum(float(s.score) for s in scored) / len(scored) if scored else 0
            submitted_count = len(submissions)
            graded_count = len([s for s in submissions if s.status == "graded"])
        else:
            avg_score = 0
            submitted_count = 0
            graded_count = 0

        class_data = (
            f"教师ID: {teacher_id}\n"
            f"作业总数: {len(assignments)}\n"
            f"提交总数: {submitted_count}\n"
            f"已批改: {graded_count}\n"
            f"平均分: {avg_score:.1f}\n"
        )

        # 如果指定了班级，加载班级概览
        if request.class_id:
            overview = await get_class_overview.ainvoke({"class_id": request.class_id})
            class_data += f"\n班级详情:\n{overview}"

        result = await do_analyze(class_data=class_data)

        # 保存报告
        report_id = await database.execute(
            ai_reports_table.insert().values(
                user_id=teacher_id,
                report_type="class_analysis",
                title=f"{class_name} 学情分析 - {datetime.now().strftime('%Y-%m-%d')}",
                class_id=request.class_id,
                report_content=result,
                input_params=json.dumps({"class_id": request.class_id}, ensure_ascii=False),
            )
        )

        return ResponseModel(
            success=True,
            message="学情分析完成，报告已保存",
            data={
                "id": report_id,
                "analysis": result,
                "timestamp": datetime.now().isoformat(),
            },
        )
    except (sa.exc.SQLAlchemyError, json.JSONDecodeError, ZeroDivisionError, TypeError, RuntimeError) as e:
        raise HTTPException(status_code=500, detail=f"分析失败: {str(e)}")


# ============================================================
# 历史记录查询端点
# ============================================================

@router.get("/history/questions", summary="题库历史")
async def get_question_history(
    class_id: Optional[int] = Query(None),
    current_user=Depends(get_current_user_with_role),
):
    """获取教师的AI出题历史"""
    if current_user["role"] not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="仅教师可用")

    from app.core.database import database, question_bank_table

    query = question_bank_table.select().where(
        question_bank_table.c.teacher_id == current_user["id"]
    ).order_by(question_bank_table.c.created_at.desc())

    if class_id:
        query = query.where(question_bank_table.c.class_id == class_id)

    rows = await database.fetch_all(query.limit(50))
    return {
        "success": True,
        "data": [
            {
                "id": r.id,
                "topic": r.topic,
                "difficulty": r.difficulty,
                "subject": r.subject,
                "question_count": r.question_count,
                "questions_content": r.questions_content,
                "created_at": str(r.created_at) if r.created_at else None,
            }
            for r in rows
        ],
    }


@router.get("/history/lessons", summary="教案历史")
async def get_lesson_history(
    class_id: Optional[int] = Query(None),
    current_user=Depends(get_current_user_with_role),
):
    """获取教师的AI教案历史"""
    if current_user["role"] not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="仅教师可用")

    from app.core.database import database, lesson_plans_table

    query = lesson_plans_table.select().where(
        lesson_plans_table.c.teacher_id == current_user["id"]
    ).where(
        lesson_plans_table.c.ai_generated == True
    ).order_by(lesson_plans_table.c.created_at.desc())

    if class_id:
        query = query.where(lesson_plans_table.c.class_id == class_id)

    rows = await database.fetch_all(query.limit(50))
    return {
        "success": True,
        "data": [
            {
                "id": r.id,
                "title": r.title,
                "subject": r.subject,
                "grade_level": r.grade_level,
                "lesson_objectives": r.lesson_objectives,
                "lesson_content": r.lesson_content,
                "created_at": str(r.created_at) if r.created_at else None,
            }
            for r in rows
        ],
    }


@router.get("/history/reports", summary="分析报告历史")
async def get_report_history(
    class_id: Optional[int] = Query(None),
    report_type: Optional[str] = Query(None),
    current_user=Depends(get_current_user_with_role),
):
    """获取教师的AI分析报告历史"""
    if current_user["role"] not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="仅教师可用")

    from app.core.database import database, ai_reports_table

    query = ai_reports_table.select().where(
        ai_reports_table.c.user_id == current_user["id"]
    ).order_by(ai_reports_table.c.created_at.desc())

    if class_id:
        query = query.where(ai_reports_table.c.class_id == class_id)
    if report_type:
        query = query.where(ai_reports_table.c.report_type == report_type)

    rows = await database.fetch_all(query.limit(50))
    return {
        "success": True,
        "data": [
            {
                "id": r.id,
                "report_type": r.report_type,
                "title": r.title,
                "report_content": r.report_content,
                "created_at": str(r.created_at) if r.created_at else None,
            }
            for r in rows
        ],
    }


# ============================================================
# CRUD — 题库
# ============================================================

@router.get("/questions", summary="题库列表（分页）")
async def list_questions(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    class_id: Optional[int] = Query(None),
    subject: Optional[str] = Query(None),
    difficulty: Optional[str] = Query(None),
    keyword: Optional[str] = Query(None),
    current_user=Depends(get_current_user_with_role),
):
    if current_user["role"] not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="仅教师可用")

    from app.core.database import database, question_bank_table

    query = question_bank_table.select().where(
        question_bank_table.c.teacher_id == current_user["id"]
    )
    if class_id:
        query = query.where(question_bank_table.c.class_id == class_id)
    if subject:
        query = query.where(question_bank_table.c.subject == subject)
    if difficulty:
        query = query.where(question_bank_table.c.difficulty == difficulty)
    if keyword:
        query = query.where(question_bank_table.c.topic.contains(keyword))

    # 获取总数
    from sqlalchemy import func
    count_query = query.with_only_columns(func.count())
    total = await database.fetch_val(count_query)

    # 分页
    offset = (page - 1) * page_size
    rows = await database.fetch_all(
        query.order_by(question_bank_table.c.created_at.desc())
        .offset(offset).limit(page_size)
    )

    return {
        "success": True,
        "data": [
            {
                "id": r.id,
                "topic": r.topic,
                "difficulty": r.difficulty,
                "subject": r.subject,
                "question_count": r.question_count,
                "questions_content": r.questions_content,
                "class_id": r.class_id,
                "created_at": str(r.created_at) if r.created_at else None,
                "updated_at": str(r.updated_at) if hasattr(r, 'updated_at') and r.updated_at else None,
            }
            for r in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/questions/{question_id}", summary="题库详情")
async def get_question(question_id: int, current_user=Depends(get_current_user_with_role)):
    from app.core.database import database, question_bank_table

    row = await database.fetch_one(
        question_bank_table.select().where(question_bank_table.c.id == question_id)
    )
    if not row:
        raise HTTPException(status_code=404, detail="题目不存在")
    if row.teacher_id != current_user["id"] and current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="无权访问")

    return {
        "success": True,
        "data": {
            "id": row.id,
            "topic": row.topic,
            "difficulty": row.difficulty,
            "subject": row.subject,
            "question_count": row.question_count,
            "questions_content": row.questions_content,
            "class_id": row.class_id,
            "created_at": str(row.created_at) if row.created_at else None,
        },
    }


@router.put("/questions/{question_id}", summary="编辑题目")
async def update_question(
    question_id: int,
    request: UpdateQuestionRequest,
    current_user=Depends(get_current_user_with_role),
):
    from app.core.database import database, question_bank_table

    row = await database.fetch_one(
        question_bank_table.select().where(question_bank_table.c.id == question_id)
    )
    if not row:
        raise HTTPException(status_code=404, detail="题目不存在")
    if row.teacher_id != current_user["id"]:
        raise HTTPException(status_code=403, detail="无权编辑")

    values = {}
    if request.topic is not None:
        values["topic"] = request.topic
    if request.difficulty is not None:
        values["difficulty"] = request.difficulty
    if request.subject is not None:
        values["subject"] = request.subject
    if request.questions_content is not None:
        values["questions_content"] = request.questions_content
    if request.question_count is not None:
        values["question_count"] = request.question_count
    values["updated_at"] = datetime.now()

    await database.execute(
        question_bank_table.update().where(
            question_bank_table.c.id == question_id
        ).values(**values)
    )
    return {"success": True, "message": "更新成功"}


@router.delete("/questions/{question_id}", summary="删除题目")
async def delete_question(question_id: int, current_user=Depends(get_current_user_with_role)):
    from app.core.database import database, question_bank_table

    row = await database.fetch_one(
        question_bank_table.select().where(question_bank_table.c.id == question_id)
    )
    if not row:
        raise HTTPException(status_code=404, detail="题目不存在")
    if row.teacher_id != current_user["id"]:
        raise HTTPException(status_code=403, detail="无权删除")

    await database.execute(
        question_bank_table.delete().where(question_bank_table.c.id == question_id)
    )
    return {"success": True, "message": "删除成功"}


@router.get("/questions/{question_id}/export", summary="导出题目为 Word")
async def export_question(question_id: int, current_user=Depends(get_current_user_with_role)):
    from app.core.database import database, question_bank_table
    from docx import Document as DocxDocument

    row = await database.fetch_one(
        question_bank_table.select().where(question_bank_table.c.id == question_id)
    )
    if not row:
        raise HTTPException(status_code=404, detail="题目不存在")

    doc = DocxDocument()
    doc.add_heading(row.topic, level=1)
    doc.add_paragraph(f"学科：{row.subject or '未设置'}  |  难度：{row.difficulty}  |  题数：{row.question_count}")
    doc.add_paragraph("")
    doc.add_paragraph(row.questions_content)

    buffer = BytesIO()
    doc.save(buffer)
    buffer.seek(0)

    filename = f"{row.topic}_题目.docx"
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )


# ============================================================
# CRUD — 教案库
# ============================================================

@router.get("/lessons", summary="教案列表（分页）")
async def list_lessons(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    class_id: Optional[int] = Query(None),
    subject: Optional[str] = Query(None),
    keyword: Optional[str] = Query(None),
    current_user=Depends(get_current_user_with_role),
):
    if current_user["role"] not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="仅教师可用")

    from app.core.database import database, lesson_plans_table
    from sqlalchemy import func

    query = lesson_plans_table.select().where(
        lesson_plans_table.c.teacher_id == current_user["id"]
    )
    if class_id:
        query = query.where(lesson_plans_table.c.class_id == class_id)
    if subject:
        query = query.where(lesson_plans_table.c.subject == subject)
    if keyword:
        query = query.where(lesson_plans_table.c.title.contains(keyword))

    count_query = query.with_only_columns(func.count())
    total = await database.fetch_val(count_query)

    offset = (page - 1) * page_size
    rows = await database.fetch_all(
        query.order_by(lesson_plans_table.c.created_at.desc())
        .offset(offset).limit(page_size)
    )

    return {
        "success": True,
        "data": [
            {
                "id": r.id,
                "title": r.title,
                "subject": r.subject,
                "grade_level": r.grade_level,
                "lesson_objectives": r.lesson_objectives,
                "lesson_content": r.lesson_content,
                "class_id": r.class_id,
                "ai_generated": r.ai_generated,
                "created_at": str(r.created_at) if r.created_at else None,
                "updated_at": str(r.updated_at) if r.updated_at else None,
            }
            for r in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/lessons/{lesson_id}", summary="教案详情")
async def get_lesson(lesson_id: int, current_user=Depends(get_current_user_with_role)):
    from app.core.database import database, lesson_plans_table

    row = await database.fetch_one(
        lesson_plans_table.select().where(lesson_plans_table.c.id == lesson_id)
    )
    if not row:
        raise HTTPException(status_code=404, detail="教案不存在")
    if row.teacher_id != current_user["id"] and current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="无权访问")

    return {
        "success": True,
        "data": {
            "id": row.id,
            "title": row.title,
            "subject": row.subject,
            "grade_level": row.grade_level,
            "lesson_objectives": row.lesson_objectives,
            "lesson_content": row.lesson_content,
            "teaching_methods": row.teaching_methods,
            "materials_needed": row.materials_needed,
            "assessment_methods": row.assessment_methods,
            "class_id": row.class_id,
            "ai_generated": row.ai_generated,
            "created_at": str(row.created_at) if row.created_at else None,
        },
    }


@router.put("/lessons/{lesson_id}", summary="编辑教案")
async def update_lesson(
    lesson_id: int,
    request: UpdateLessonRequest,
    current_user=Depends(get_current_user_with_role),
):
    from app.core.database import database, lesson_plans_table

    row = await database.fetch_one(
        lesson_plans_table.select().where(lesson_plans_table.c.id == lesson_id)
    )
    if not row:
        raise HTTPException(status_code=404, detail="教案不存在")
    if row.teacher_id != current_user["id"]:
        raise HTTPException(status_code=403, detail="无权编辑")

    values = {}
    if request.title is not None:
        values["title"] = request.title
    if request.subject is not None:
        values["subject"] = request.subject
    if request.grade_level is not None:
        values["grade_level"] = request.grade_level
    if request.lesson_objectives is not None:
        values["lesson_objectives"] = request.lesson_objectives
    if request.lesson_content is not None:
        values["lesson_content"] = request.lesson_content
    values["updated_at"] = datetime.now()

    await database.execute(
        lesson_plans_table.update().where(
            lesson_plans_table.c.id == lesson_id
        ).values(**values)
    )
    return {"success": True, "message": "更新成功"}


@router.delete("/lessons/{lesson_id}", summary="删除教案")
async def delete_lesson(lesson_id: int, current_user=Depends(get_current_user_with_role)):
    from app.core.database import database, lesson_plans_table

    row = await database.fetch_one(
        lesson_plans_table.select().where(lesson_plans_table.c.id == lesson_id)
    )
    if not row:
        raise HTTPException(status_code=404, detail="教案不存在")
    if row.teacher_id != current_user["id"]:
        raise HTTPException(status_code=403, detail="无权删除")

    await database.execute(
        lesson_plans_table.delete().where(lesson_plans_table.c.id == lesson_id)
    )
    return {"success": True, "message": "删除成功"}


@router.get("/lessons/{lesson_id}/export", summary="导出教案为 Word")
async def export_lesson(lesson_id: int, current_user=Depends(get_current_user_with_role)):
    from app.core.database import database, lesson_plans_table
    from docx import Document as DocxDocument

    row = await database.fetch_one(
        lesson_plans_table.select().where(lesson_plans_table.c.id == lesson_id)
    )
    if not row:
        raise HTTPException(status_code=404, detail="教案不存在")

    doc = DocxDocument()
    doc.add_heading(row.title, level=1)
    doc.add_paragraph(f"学科：{row.subject or '未设置'}  |  年级：{row.grade_level or '未设置'}")
    if row.lesson_objectives:
        doc.add_heading("教学目标", level=2)
        doc.add_paragraph(row.lesson_objectives)
    doc.add_heading("教学内容", level=2)
    doc.add_paragraph(row.lesson_content or "")

    buffer = BytesIO()
    doc.save(buffer)
    buffer.seek(0)

    filename = f"{row.title}_教案.docx"
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )


# ============================================================
# CRUD — 学情分析报告
# ============================================================

@router.get("/reports", summary="分析报告列表（分页）")
async def list_reports(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    class_id: Optional[int] = Query(None),
    report_type: Optional[str] = Query(None),
    keyword: Optional[str] = Query(None),
    current_user=Depends(get_current_user_with_role),
):
    if current_user["role"] not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="仅教师可用")

    from app.core.database import database, ai_reports_table
    from sqlalchemy import func

    query = ai_reports_table.select().where(
        ai_reports_table.c.user_id == current_user["id"]
    )
    if class_id:
        query = query.where(ai_reports_table.c.class_id == class_id)
    if report_type:
        query = query.where(ai_reports_table.c.report_type == report_type)
    if keyword:
        query = query.where(ai_reports_table.c.title.contains(keyword))

    count_query = query.with_only_columns(func.count())
    total = await database.fetch_val(count_query)

    offset = (page - 1) * page_size
    rows = await database.fetch_all(
        query.order_by(ai_reports_table.c.created_at.desc())
        .offset(offset).limit(page_size)
    )

    return {
        "success": True,
        "data": [
            {
                "id": r.id,
                "report_type": r.report_type,
                "title": r.title,
                "class_id": r.class_id,
                "report_content": r.report_content,
                "created_at": str(r.created_at) if r.created_at else None,
                "updated_at": str(r.updated_at) if r.updated_at else None,
            }
            for r in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/reports/{report_id}", summary="报告详情")
async def get_report(report_id: int, current_user=Depends(get_current_user_with_role)):
    from app.core.database import database, ai_reports_table

    row = await database.fetch_one(
        ai_reports_table.select().where(ai_reports_table.c.id == report_id)
    )
    if not row:
        raise HTTPException(status_code=404, detail="报告不存在")
    if row.user_id != current_user["id"] and current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="无权访问")

    return {
        "success": True,
        "data": {
            "id": row.id,
            "report_type": row.report_type,
            "title": row.title,
            "class_id": row.class_id,
            "report_content": row.report_content,
            "input_params": row.input_params,
            "created_at": str(row.created_at) if row.created_at else None,
        },
    }


@router.delete("/reports/{report_id}", summary="删除报告")
async def delete_report(report_id: int, current_user=Depends(get_current_user_with_role)):
    from app.core.database import database, ai_reports_table

    row = await database.fetch_one(
        ai_reports_table.select().where(ai_reports_table.c.id == report_id)
    )
    if not row:
        raise HTTPException(status_code=404, detail="报告不存在")
    if row.user_id != current_user["id"]:
        raise HTTPException(status_code=403, detail="无权删除")

    await database.execute(
        ai_reports_table.delete().where(ai_reports_table.c.id == report_id)
    )
    return {"success": True, "message": "删除成功"}


@router.get("/reports/{report_id}/export", summary="导出报告为 Word")
async def export_report(report_id: int, current_user=Depends(get_current_user_with_role)):
    from app.core.database import database, ai_reports_table
    from docx import Document as DocxDocument

    row = await database.fetch_one(
        ai_reports_table.select().where(ai_reports_table.c.id == report_id)
    )
    if not row:
        raise HTTPException(status_code=404, detail="报告不存在")

    doc = DocxDocument()
    doc.add_heading(row.title or "学情分析报告", level=1)
    doc.add_paragraph(f"报告类型：{row.report_type}  |  生成时间：{str(row.created_at)[:19] if row.created_at else ''}")
    doc.add_paragraph("")
    doc.add_paragraph(row.report_content)

    buffer = BytesIO()
    doc.save(buffer)
    buffer.seek(0)

    filename = f"{row.title or '报告'}.docx"
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )


# ============================================================
# 题库 → 发送为练习/作业
# ============================================================

class SendAsAssignmentRequest(BaseModel):
    question_bank_id: int
    class_id: int
    title: str = ""
    due_date: Optional[str] = None
    total_score: int = 100


@router.post("/send-as-assignment", summary="从题库发送练习给学生")
async def send_as_assignment(
    request: SendAsAssignmentRequest,
    current_user=Depends(get_current_user_with_role),
):
    from app.core.database import (
        database, question_bank_table, assignments_table, classes_table, class_students_table
    )
    import sqlalchemy as sa

    if current_user["role"] != "teacher":
        raise HTTPException(status_code=403, detail="只有教师可以发送练习")

    # 1. 读取题库条目
    qb = await database.fetch_one(
        question_bank_table.select().where(question_bank_table.c.id == request.question_bank_id)
    )
    if not qb:
        raise HTTPException(status_code=404, detail="题库条目不存在")
    if qb.teacher_id != current_user["id"]:
        raise HTTPException(status_code=403, detail="只能发送自己创建的题目")

    # 2. 验证班级
    cls = await database.fetch_one(
        classes_table.select().where(classes_table.c.id == request.class_id)
    )
    if not cls:
        raise HTTPException(status_code=404, detail="班级不存在")
    if cls.teacher_id != current_user["id"]:
        raise HTTPException(status_code=403, detail="只能发送给自己管理的班级")

    # 3. 创建作业
    title = request.title or f"练习：{qb.topic}"
    due_date = None
    if request.due_date:
        try:
            due_date = datetime.fromisoformat(request.due_date)
        except ValueError:
            pass

    assignment_id = await database.execute(
        assignments_table.insert().values(
            teacher_id=current_user["id"],
            class_id=request.class_id,
            title=title,
            description=f"来自题库「{qb.topic}」，共 {qb.question_count} 题",
            assignment_type="quiz",
            difficulty_level=qb.difficulty or "medium",
            total_score=request.total_score,
            due_date=due_date,
            is_published=True,
            auto_grade=True,
            questions_content=qb.questions_content,
            assignment_source="question_bank",
        )
    )

    return {
        "success": True,
        "data": {
            "assignment_id": assignment_id,
            "title": title,
            "question_count": qb.question_count,
            "class_name": cls.class_name,
        },
        "message": f"已发送「{title}」到班级「{cls.class_name}」",
    }
