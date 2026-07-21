#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据库示例数据自动注入模块
"""
import logging
import sqlalchemy as sa
from datetime import datetime, timedelta
from app.core.database import (
    database, users_table, classes_table, class_students_table,
    courses_table, assignments_table, wrong_questions_table,
    learning_analytics_table
)
from app.utils.security import get_password_hash

logger = logging.getLogger("uvicorn")

async def init_seed_data():
    """如果数据库为空，则自动注入示例用户、班级、课程和错题数据"""
    try:
        # 生产环境（DEBUG=False）不注入演示数据，避免弱密码账号上线
        from app.core.config import settings
        if not settings.DEBUG:
            logger.info("[DB] 生产环境跳过演示数据注入")
            return

        # 1. 检查用户表是否为空
        count_query = "SELECT COUNT(*) FROM users"
        row = await database.fetch_one(count_query)
        if not row or row[0] > 0:
            # 数据库已有数据，无需注入
            return

        logger.info("[DB] 检测到空白数据库，正在自动注入数字媒体学院（计算机学院）示例演示数据...")

        # 2. 注入示例用户
        seed_users = [
            # username, plain_password, real_name, role, email
            # 密码须符合 validate_password_strength 规则：至少8位 + 大小写 + 数字
            ("student", "Student123", "张三(学生示例)", "student", "student@example.com"),
            ("teacher", "Teacher123", "李老师(教师示例)", "teacher", "teacher@example.com"),
            ("student1", "Student456", "王五(备用学生)", "student", "student1@example.com"),
            ("teacher1", "Teacher456", "陈老师(备用教师)", "teacher", "teacher1@example.com"),
            ("admin", "Admin123", "系统管理员", "admin", "admin@example.com"),
        ]

        inserted_users = {}
        for username, plain_pw, real_name, role, email in seed_users:
            pw_hash = get_password_hash(plain_pw)
            query = users_table.insert().values(
                username=username,
                password_hash=pw_hash,
                real_name=real_name,
                role=role,
                email=email,
                is_active=True
            )
            user_id = await database.execute(query)
            inserted_users[username] = user_id

        teacher_id = inserted_users["teacher"]
        student_id = inserted_users["student"]
        student1_id = inserted_users["student1"]

        # 3. 注入示例班级
        class_query = classes_table.insert().values(
            class_name="人工智能与算法工程2026班",
            class_code="AI-2026",
            teacher_id=teacher_id,
            grade_level="大三",
            subject="人工智能/深度学习",
            description="数字媒体学院（计算机学院）人工智能方向重点班级，专注于大模型、深度学习与自适应导学实践。",
            is_active=True
        )
        class_id = await database.execute(class_query)

        # 4. 建立班级与学生关联
        for s_id in [student_id, student1_id]:
            assoc_query = class_students_table.insert().values(
                class_id=class_id,
                student_id=s_id,
                is_active=True
            )
            await database.execute(assoc_query)

        # 5. 注入示例课程
        courses_data = [
            ("深度学习与神经网络导论", "周一", "09:00", "11:30", "二号机房 (AI重点实验室)"),
            ("Transformer大模型架构实战", "周三", "14:00", "16:30", "四号智慧机房"),
        ]
        for name, day, start, end, room in courses_data:
            course_query = courses_table.insert().values(
                class_id=class_id,
                course_name=name,
                course_date=day,
                start_time=start,
                end_time=end,
                classroom=room,
                status="planned"
            )
            await database.execute(course_query)

        # 6. 注入示例作业 (带 questions_content 格式以兼容前端的自适应做题模式)
        due_time = datetime.now() + timedelta(days=7)
        questions_json = """[
            {
                "index": 1,
                "type": "single_choice",
                "question": "在 Transformer 架构中，以下哪个部分负责计算自注意力（Self-Attention）权重？",
                "options": ["A. 前馈神经网络 (FFN)", "B. 缩放点积注意力 (Scaled Dot-Product)", "C. 层归一化 (LayerNorm)", "D. 位置编码 (Positional Encoding)"],
                "answer": "B",
                "analysis": "自注意力机制使用缩放点积注意力公式：Softmax(Q K^T / sqrt(d_k)) V 来动态决定权重。"
            },
            {
                "index": 2,
                "type": "true_false",
                "question": "PyTorch 中的叶子张量（Leaf Tensor）在进行反向传播后，其 grad_fn 属性通常为 None。",
                "options": ["正确", "错误"],
                "answer": "正确",
                "analysis": "由用户直接创建且 requires_grad=True 的张量称为叶子张量，没有 grad_fn 属性，其梯度会直接累加在 .grad 中。"
            }
        ]"""

        assignment_query = assignments_table.insert().values(
            teacher_id=teacher_id,
            class_id=class_id,
            title="Transformer核心矩阵算力与PyTorch张量计算大作业",
            description="本作业包含选择与判断题，主要考察 Transformer 自注意力公式推导以及 PyTorch 叶子张量与求导机制。",
            assignment_type="homework",
            difficulty_level="medium",
            total_score=100,
            due_date=due_time,
            is_published=True,
            auto_grade=True,
            questions_content=questions_json,
            assignment_source="manual"
        )
        await database.execute(assignment_query)

        # 7. 注入示例错题本条目
        wrong_q_query = wrong_questions_table.insert().values(
            student_id=student_id,
            question_content="在反向传播计算中，若输入张量维度为 [batch_size, 128]，而权重张量为 [256, 128]，则在前向传播矩阵乘法 x W^T 时会发生什么错误？",
            correct_answer="尺寸不匹配，因为 W 维度为 [256, 128]，W^T 维度为 [128, 256]，x 与 W^T 的矩阵乘积 [batch_size, 128] x [128, 256] 尺寸是正确的 [batch_size, 256]，因此不会报错，但如果混淆了乘法顺序或未转置则会触发 Dim Mismatch 维度失配。",
            student_answer="直接矩阵相乘，忽略了矩阵乘法的维度配对规则导致梯度断流。",
            error_type="维度失配 / 张量转置混淆",
            ai_analysis="该同学对 PyTorch 矩阵乘法 (torch.matmul) 与转置 of 权重对应的关系掌握不够牢固，错把权重张量进行了多余的转置或未考虑 Batch 维度，需要多加练习张量变换规律。",
            knowledge_point="PyTorch 张量与矩阵维度运算",
            subject="机器学习与深度学习基础",
            difficulty_level="hard",
            mastered=False
        )
        await database.execute(wrong_q_query)

        # 8. 注入示例学情分析报告 (让仪表盘雷达有数可依)
        analytics_query = learning_analytics_table.insert().values(
            student_id=student_id,
            class_id=class_id,
            date=datetime.now().date(),
            attendance=True,
            participation_score=95,
            homework_completion_rate=100.0,
            average_score=88.5,
            learning_time_minutes=420,
            knowledge_points_learned="Transformer注意力机制, PyTorch自动求导, 动量优化器",
            weak_points="矩阵维度失配, 学习率衰减策略",
            ai_suggestions="建议进一步强化神经网络在多维输入下的反向传播求导过程，尤其是反向传播中的张量形状重塑技巧。多进行沙盒编程演练。",
        )
        await database.execute(analytics_query)

        logger.info("[SUCCESS] 演示数据自动注入成功！")
        logger.info("  学生登录账号: student  密码: Student123")
        logger.info("  教师登录账号: teacher  密码: Teacher123")
        logger.info("  管理登录账号: admin    密码: Admin123")
        logger.info("  (备用账号：student1 密码 Student456 / teacher1 密码 Teacher456)")

    except (sa.exc.SQLAlchemyError, ValueError, TypeError, KeyError) as e:
        logger.error(f"[ERROR] 注入示例演示数据失败: {e}", exc_info=True)
