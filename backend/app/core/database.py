#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI助教系统数据库连接配置
"""

import sqlalchemy as sa
from sqlalchemy import create_engine, MetaData
from databases import Database
from .config import settings

# 数据库URL
DATABASE_URL = settings.get_database_url()

# 创建数据库连接
database = Database(DATABASE_URL)
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
metadata = MetaData()

# 定义数据库表结构（对应我们之前创建的schema）

# 用户表
users_table = sa.Table(
    "users",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("username", sa.String(50), unique=True, nullable=False),
    sa.Column("password_hash", sa.String(255), nullable=False),
    sa.Column("email", sa.String(100), unique=True),
    sa.Column("real_name", sa.String(50), nullable=False),
    sa.Column("role", sa.String(20), nullable=False),
    sa.Column("avatar_url", sa.String(255)),
    sa.Column("phone", sa.String(20)),
    sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    sa.Column("updated_at", sa.DateTime, server_default=sa.func.now()),
    sa.Column("is_active", sa.Boolean, default=True)
)

# 登录失败记录表（用于账户锁定：连续失败5次锁定15分钟）
login_attempts_table = sa.Table(
    "login_attempts",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("username", sa.String(50), nullable=False),
    sa.Column("failed_count", sa.Integer, default=0, nullable=False),
    sa.Column("locked_until", sa.DateTime, nullable=True),
    sa.Column("last_attempt_at", sa.DateTime, server_default=sa.func.now()),
    sa.UniqueConstraint("username", name="uq_login_attempts_username")
)

# JWT 黑名单表（登出后令牌主动失效）
revoked_tokens_table = sa.Table(
    "revoked_tokens",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("jti", sa.String(36), unique=True, nullable=False),
    sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
    sa.Column("revoked_at", sa.DateTime, server_default=sa.func.now()),
    sa.Column("expires_at", sa.DateTime, nullable=False)
)

# 班级表
classes_table = sa.Table(
    "classes",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("class_name", sa.String(100), nullable=False),
    sa.Column("class_code", sa.String(20), unique=True, nullable=False),
    sa.Column("teacher_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
    sa.Column("grade_level", sa.String(20)),
    sa.Column("subject", sa.String(50)),
    sa.Column("description", sa.Text),
    sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    sa.Column("is_active", sa.Boolean, default=True)
)

# 班级学生关联表
class_students_table = sa.Table(
    "class_students",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("class_id", sa.Integer, sa.ForeignKey("classes.id"), nullable=False),
    sa.Column("student_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
    sa.Column("joined_at", sa.DateTime, server_default=sa.func.now()),
    sa.Column("is_active", sa.Boolean, default=True)
)

# 课程表
courses_table = sa.Table(
    "courses",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("class_id", sa.Integer, sa.ForeignKey("classes.id"), nullable=False),
    sa.Column("course_name", sa.String(100), nullable=False),
    sa.Column("course_date", sa.String(20), nullable=False),
    sa.Column("start_time", sa.String(10), nullable=False),
    sa.Column("end_time", sa.String(10), nullable=False),
    sa.Column("classroom", sa.String(50)),
    sa.Column("course_content", sa.Text),
    sa.Column("status", sa.String(20), default="planned"),
    sa.Column("created_at", sa.DateTime, server_default=sa.func.now())
)

# 教案表
lesson_plans_table = sa.Table(
    "lesson_plans",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("teacher_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
    sa.Column("class_id", sa.Integer, sa.ForeignKey("classes.id"), nullable=False),
    sa.Column("title", sa.String(200), nullable=False),
    sa.Column("subject", sa.String(50)),
    sa.Column("grade_level", sa.String(20)),
    sa.Column("lesson_objectives", sa.Text),
    sa.Column("lesson_content", sa.Text),
    sa.Column("teaching_methods", sa.Text),
    sa.Column("materials_needed", sa.Text),
    sa.Column("assessment_methods", sa.Text),
    sa.Column("ai_generated", sa.Boolean, default=False),
    sa.Column("file_path", sa.String(255)),
    sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    sa.Column("updated_at", sa.DateTime, server_default=sa.func.now())
)

# 作业表
assignments_table = sa.Table(
    "assignments",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("teacher_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
    sa.Column("class_id", sa.Integer, sa.ForeignKey("classes.id"), nullable=False),
    sa.Column("course_id", sa.Integer, sa.ForeignKey("courses.id"), nullable=True),
    sa.Column("title", sa.String(200), nullable=False),
    sa.Column("description", sa.Text),
    sa.Column("assignment_type", sa.String(20), default="homework"),
    sa.Column("difficulty_level", sa.String(20), default="medium"),
    sa.Column("total_score", sa.Integer, default=100),
    sa.Column("due_date", sa.DateTime),
    sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    sa.Column("is_published", sa.Boolean, default=False),
    sa.Column("auto_grade", sa.Boolean, default=False),
    sa.Column("file_path", sa.String(255)),
    sa.Column("questions_content", sa.Text),
    sa.Column("assignment_source", sa.String(20), default="manual")
)

# 按题提交表（结构化答题）
assignment_question_submissions_table = sa.Table(
    "assignment_question_submissions",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("assignment_id", sa.Integer, sa.ForeignKey("assignments.id"), nullable=False),
    sa.Column("student_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
    sa.Column("question_index", sa.Integer, nullable=False),
    sa.Column("question_content", sa.Text),
    sa.Column("student_answer", sa.Text),
    sa.Column("correct_answer", sa.Text),
    sa.Column("is_correct", sa.Boolean, default=False),
    sa.Column("score", sa.Numeric(5, 2), default=0),
    sa.Column("submitted_at", sa.DateTime, server_default=sa.func.now())
)

# 学生作业提交表
assignment_submissions_table = sa.Table(
    "assignment_submissions",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("assignment_id", sa.Integer, sa.ForeignKey("assignments.id"), nullable=False),
    sa.Column("student_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
    sa.Column("submission_content", sa.Text),
    sa.Column("file_path", sa.String(255)),
    sa.Column("score", sa.Numeric(5, 2)),
    sa.Column("feedback", sa.Text),
    sa.Column("ai_feedback", sa.Text),
    sa.Column("ai_score", sa.Numeric(5, 2)),
    sa.Column("submitted_at", sa.DateTime, server_default=sa.func.now()),
    sa.Column("graded_at", sa.DateTime),
    sa.Column("status", sa.String(20), default="submitted")
)

# 错题本表
wrong_questions_table = sa.Table(
    "wrong_questions",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("student_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
    sa.Column("assignment_id", sa.Integer, sa.ForeignKey("assignments.id")),
    sa.Column("question_content", sa.Text, nullable=False),
    sa.Column("correct_answer", sa.Text),
    sa.Column("student_answer", sa.Text),
    sa.Column("error_type", sa.String(50)),
    sa.Column("ai_analysis", sa.Text),
    sa.Column("knowledge_point", sa.String(100)),
    sa.Column("subject", sa.String(50)),
    sa.Column("difficulty_level", sa.String(20)),
    sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    sa.Column("mastered", sa.Boolean, default=False)
)

# 学情分析表
learning_analytics_table = sa.Table(
    "learning_analytics",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("student_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
    sa.Column("class_id", sa.Integer, sa.ForeignKey("classes.id"), nullable=False),
    sa.Column("date", sa.Date, nullable=False),
    sa.Column("attendance", sa.Boolean, default=True),
    sa.Column("participation_score", sa.Integer, default=0),
    sa.Column("homework_completion_rate", sa.Numeric(5, 2), default=0),
    sa.Column("average_score", sa.Numeric(5, 2)),
    sa.Column("learning_time_minutes", sa.Integer, default=0),
    sa.Column("knowledge_points_learned", sa.Text),
    sa.Column("weak_points", sa.Text),
    sa.Column("ai_suggestions", sa.Text),
    sa.Column("created_at", sa.DateTime, server_default=sa.func.now())
)

# AI对话记录表
ai_conversations_table = sa.Table(
    "ai_conversations",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
    sa.Column("conversation_type", sa.String(50), nullable=False),
    sa.Column("user_message", sa.Text, nullable=False),
    sa.Column("ai_response", sa.Text, nullable=False),
    sa.Column("context_data", sa.Text),
    sa.Column("created_at", sa.DateTime, server_default=sa.func.now())
)

# 通知表
notifications_table = sa.Table(
    "notifications",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("sender_id", sa.Integer, sa.ForeignKey("users.id")),
    sa.Column("receiver_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
    sa.Column("title", sa.String(200), nullable=False),
    sa.Column("content", sa.Text),
    sa.Column("notification_type", sa.String(20), nullable=False),
    sa.Column("is_read", sa.Boolean, default=False),
    sa.Column("created_at", sa.DateTime, server_default=sa.func.now())
)

# 文件管理表
files_table = sa.Table(
    "files",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("uploader_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
    sa.Column("file_name", sa.String(255), nullable=False),
    sa.Column("file_path", sa.String(500), nullable=False),
    sa.Column("file_type", sa.String(50)),
    sa.Column("file_size", sa.Integer),
    sa.Column("related_type", sa.String(50), nullable=False),
    sa.Column("related_id", sa.Integer),
    sa.Column("created_at", sa.DateTime, server_default=sa.func.now())
)

# 学习资料 - 课程可见性关联表
# 语义：某条 material 在本表无记录 = 全员公开；有记录 = 仅指定课程可见
# 课程(courses)已关联班级(classes)，选课程即隐含选班级，且能区分同一班级的不同科目
material_course_visibility_table = sa.Table(
    "material_course_visibility",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("material_id", sa.Integer, sa.ForeignKey("files.id"), nullable=False),
    sa.Column("course_id", sa.Integer, sa.ForeignKey("courses.id"), nullable=False),
    sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    sa.UniqueConstraint("material_id", "course_id", name="uq_material_course")
)

# 学习积分表
student_points_table = sa.Table(
    "student_points",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("student_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
    sa.Column("points", sa.Integer, default=0),
    sa.Column("point_type", sa.String(50), nullable=False),
    sa.Column("description", sa.String(200)),
    sa.Column("earned_at", sa.DateTime, server_default=sa.func.now())
)

# 在线编程练习表
coding_exercises_table = sa.Table(
    "coding_exercises",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("title", sa.String(200), nullable=False),
    sa.Column("description", sa.Text),
    sa.Column("difficulty_level", sa.String(20), default="medium"),
    sa.Column("programming_language", sa.String(50), default="python"),
    sa.Column("starter_code", sa.Text),
    sa.Column("test_cases", sa.Text),  # JSON格式存储测试用例
    sa.Column("expected_output", sa.Text),
    sa.Column("knowledge_points", sa.Text),  # 相关知识点
    sa.Column("time_limit", sa.Integer, default=1000),  # 执行时间限制(ms)
    sa.Column("memory_limit", sa.Integer, default=128),  # 内存限制(MB)
    sa.Column("created_by", sa.Integer, sa.ForeignKey("users.id")),
    sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    sa.Column("is_active", sa.Boolean, default=True)
)

# 代码提交历史表
code_submissions_table = sa.Table(
    "code_submissions",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
    sa.Column("exercise_id", sa.Integer, sa.ForeignKey("coding_exercises.id")),
    sa.Column("code_content", sa.Text, nullable=False),
    sa.Column("programming_language", sa.String(50), default="python"),
    sa.Column("execution_result", sa.Text),  # 执行结果
    sa.Column("execution_time", sa.Numeric(10, 3)),  # 执行时间(ms)
    sa.Column("memory_usage", sa.Integer),  # 内存使用(KB)
    sa.Column("status", sa.String(20), default="pending"),  # pending/running/success/error/timeout
    sa.Column("error_message", sa.Text),
    sa.Column("ai_suggestions", sa.Text),  # AI代码建议
    sa.Column("ai_score", sa.Integer),  # AI评分(0-100)
    sa.Column("submitted_at", sa.DateTime, server_default=sa.func.now()),
    sa.Column("is_saved", sa.Boolean, default=False)  # 是否为保存的代码
)

# 用户代码草稿表
code_drafts_table = sa.Table(
    "code_drafts",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
    sa.Column("exercise_id", sa.Integer, sa.ForeignKey("coding_exercises.id")),
    sa.Column("draft_name", sa.String(100)),
    sa.Column("code_content", sa.Text, nullable=False),
    sa.Column("programming_language", sa.String(50), default="python"),
    sa.Column("description", sa.Text),
    sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    sa.Column("updated_at", sa.DateTime, server_default=sa.func.now())
)

# AI题库表 — 保存AI生成的题目
question_bank_table = sa.Table(
    "question_bank",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("teacher_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
    sa.Column("class_id", sa.Integer, sa.ForeignKey("classes.id")),
    sa.Column("topic", sa.String(200), nullable=False),
    sa.Column("difficulty", sa.String(20), default="medium"),
    sa.Column("subject", sa.String(100)),
    sa.Column("questions_content", sa.Text, nullable=False),  # AI生成的题目原文
    sa.Column("question_count", sa.Integer, default=0),
    sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    sa.Column("updated_at", sa.DateTime, server_default=sa.func.now()),
    sa.Column("is_active", sa.Boolean, default=True)
)

# AI报告表 — 保存AI生成的各类报告
ai_reports_table = sa.Table(
    "ai_reports",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
    sa.Column("report_type", sa.String(50), nullable=False),  # class_analysis, learning_report, diagnosis
    sa.Column("title", sa.String(200)),
    sa.Column("class_id", sa.Integer, sa.ForeignKey("classes.id")),
    sa.Column("report_content", sa.Text, nullable=False),
    sa.Column("input_params", sa.Text),  # 生成时的参数JSON
    sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    sa.Column("updated_at", sa.DateTime, server_default=sa.func.now())
)

# 系统设置表 (用于存储大模型API Key等配置)
system_settings_table = sa.Table(
    "system_settings",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("setting_key", sa.String(100), unique=True, nullable=False),
    sa.Column("setting_value", sa.Text),
    sa.Column("description", sa.String(255)),
    sa.Column("updated_at", sa.DateTime, server_default=sa.func.now())
)

# 数据库依赖注入函数
async def get_db():
    """获取数据库连接"""
    return database 