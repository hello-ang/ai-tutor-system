"""
Agent Tools - 让 AI 能访问学生真实数据的工具
"""

from langchain_core.tools import tool
from app.core.database import (
    database,
    users_table,
    wrong_questions_table,
    assignments_table,
    assignment_submissions_table,
    learning_analytics_table,
    classes_table,
    class_students_table,
)


@tool
async def get_student_profile(student_id: int) -> str:
    """查询学生画像：基本信息、班级、学习统计。输入学生ID。"""
    # 基本信息
    user = await database.fetch_one(
        users_table.select().where(users_table.c.id == student_id)
    )
    if not user:
        return f"未找到ID为{student_id}的学生"

    # 所在班级
    classes = await database.fetch_all(
        classes_table.select()
        .join(class_students_table, classes_table.c.id == class_students_table.c.class_id)
        .where(class_students_table.c.student_id == student_id)
    )

    # 错题统计
    wrong_count = await database.fetch_one(
        "SELECT COUNT(*) as total, SUM(CASE WHEN mastered = 1 THEN 1 ELSE 0 END) as mastered "
        "FROM wrong_questions WHERE student_id = :sid",
        {"sid": student_id},
    )

    # 作业统计
    submission_stats = await database.fetch_all(
        "SELECT s.status, COUNT(*) as cnt FROM assignment_submissions s "
        "WHERE s.student_id = :sid GROUP BY s.status",
        {"sid": student_id},
    )

    class_names = [c["class_name"] for c in classes] if classes else ["未分班"]
    total_wrong = wrong_count["total"] if wrong_count else 0
    mastered = wrong_count["mastered"] if wrong_count else 0

    status_map = {s["status"]: s["cnt"] for s in submission_stats} if submission_stats else {}

    return (
        f"学生：{user['real_name']}（ID:{student_id}）\n"
        f"班级：{', '.join(class_names)}\n"
        f"错题：共{total_wrong}道，已掌握{mastered}道，掌握率{'%.0f' % (mastered / total_wrong * 100) if total_wrong else 0}%\n"
        f"作业提交：{status_map.get('submitted', 0)}次已提交，{status_map.get('graded', 0)}次已批改"
    )


@tool
async def get_wrong_questions(student_id: int, limit: int = 10) -> str:
    """查询学生的错题记录。返回最近的错题列表，包含题目、答案、知识点、AI分析。"""
    rows = await database.fetch_all(
        wrong_questions_table.select()
        .where(wrong_questions_table.c.student_id == student_id)
        .order_by(wrong_questions_table.c.created_at.desc())
        .limit(limit)
    )

    if not rows:
        return "该学生暂无错题记录"

    result = []
    for i, r in enumerate(rows, 1):
        mastered = "已掌握" if r["mastered"] else "未掌握"
        result.append(
            f"{i}. [{mastered}] 知识点：{r['knowledge_point'] or '未分类'}\n"
            f"   题目：{r['question_content'][:100]}...\n"
            f"   学生答案：{r['student_answer'] or '未作答'}\n"
            f"   正确答案：{r['correct_answer'] or '未提供'}"
        )

    return "\n\n".join(result)


@tool
async def get_weak_points(student_id: int) -> str:
    """分析学生的薄弱知识点。基于错题数据统计每个知识点的错误率。"""
    rows = await database.fetch_all(
        "SELECT knowledge_point, COUNT(*) as error_count, "
        "SUM(CASE WHEN mastered = 1 THEN 1 ELSE 0 END) as mastered_count "
        "FROM wrong_questions "
        "WHERE student_id = :sid AND knowledge_point IS NOT NULL "
        "GROUP BY knowledge_point "
        "ORDER BY error_count DESC "
        "LIMIT 10",
        {"sid": student_id},
    )

    if not rows:
        return "暂无知识点数据"

    result = ["薄弱知识点排行："]
    for i, r in enumerate(rows, 1):
        mastery_rate = r["mastered_count"] / r["error_count"] * 100 if r["error_count"] else 0
        result.append(
            f"{i}. {r['knowledge_point']}：错{r['error_count']}次，掌握率{mastery_rate:.0f}%"
        )

    return "\n".join(result)


@tool
async def get_assignment_history(student_id: int, limit: int = 5) -> str:
    """查询学生的作业历史。返回最近的作业提交和批改情况。"""
    rows = await database.fetch_all(
        "SELECT a.title, a.total_score, s.score, s.status, s.ai_feedback, s.submitted_at "
        "FROM assignment_submissions s "
        "JOIN assignments a ON s.assignment_id = a.id "
        "WHERE s.student_id = :sid "
        "ORDER BY s.submitted_at DESC "
        "LIMIT :lim",
        {"sid": student_id, "lim": limit},
    )

    if not rows:
        return "该学生暂无作业提交记录"

    result = []
    for r in rows:
        score_str = f"{r['score']}/{r['total_score']}" if r["score"] else "未评分"
        result.append(
            f"- {r['title']}：{score_str}（{r['status']}）\n"
            f"  提交时间：{r['submitted_at']}\n"
            f"  AI反馈：{r['ai_feedback'][:80] if r['ai_feedback'] else '无'}..."
        )

    return "\n\n".join(result)


@tool
async def get_class_overview(class_id: int) -> str:
    """查询班级概况：学生数、平均成绩、薄弱知识点。"""
    # 班级信息
    cls = await database.fetch_one(
        classes_table.select().where(classes_table.c.id == class_id)
    )
    if not cls:
        return f"未找到ID为{class_id}的班级"

    # 学生数
    student_count = await database.fetch_one(
        "SELECT COUNT(*) as cnt FROM class_students WHERE class_id = :cid AND is_active = 1",
        {"cid": class_id},
    )

    # 平均分
    avg_score = await database.fetch_one(
        "SELECT AVG(s.score) as avg_s FROM assignment_submissions s "
        "JOIN assignments a ON s.assignment_id = a.id "
        "WHERE a.class_id = :cid AND s.score IS NOT NULL",
        {"cid": class_id},
    )

    # 班级共性薄弱点
    weak_points = await database.fetch_all(
        "SELECT w.knowledge_point, COUNT(*) as cnt "
        "FROM wrong_questions w "
        "JOIN class_students cs ON w.student_id = cs.student_id "
        "WHERE cs.class_id = :cid AND w.knowledge_point IS NOT NULL "
        "GROUP BY w.knowledge_point "
        "ORDER BY cnt DESC LIMIT 5",
        {"cid": class_id},
    )

    avg = avg_score["avg_s"] if avg_score and avg_score["avg_s"] else 0
    weak_list = "\n".join(
        f"  - {w['knowledge_point']}（{w['cnt']}人次出错）" for w in weak_points
    ) if weak_points else "  暂无数据"

    return (
        f"班级：{cls['class_name']}\n"
        f"学科：{cls['subject'] or '未设置'}\n"
        f"学生数：{student_count['cnt'] if student_count else 0}\n"
        f"平均分：{avg:.1f}\n"
        f"共性薄弱点：\n{weak_list}"
    )


# 所有工具列表
ALL_TOOLS = [
    get_student_profile,
    get_wrong_questions,
    get_weak_points,
    get_assignment_history,
    get_class_overview,
]
