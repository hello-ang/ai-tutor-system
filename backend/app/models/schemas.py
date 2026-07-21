#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI助教系统 - Pydantic数据模型
用于API请求和响应的数据验证
"""

from pydantic import BaseModel, validator
from typing import Optional, List, Union
from datetime import datetime, date, time
from enum import Enum


# 枚举类型定义
class UserRole(str, Enum):
    teacher = "teacher"
    student = "student"
    admin = "admin"


class AssignmentType(str, Enum):
    homework = "homework"
    quiz = "quiz"
    project = "project"
    exam = "exam"


class DifficultyLevel(str, Enum):
    easy = "easy"
    medium = "medium"
    hard = "hard"


class CourseStatus(str, Enum):
    planned = "planned"
    ongoing = "ongoing"
    completed = "completed"
    cancelled = "cancelled"


# ========== 用户相关模型 ==========

class UserBase(BaseModel):
    username: str
    email: Optional[str] = None
    real_name: str
    role: UserRole
    phone: Optional[str] = None


def validate_password_strength(password: str) -> str:
    """密码强度校验：至少8位，必须含大写字母、小写字母、数字。
    供 UserCreate 与修改密码接口共用，避免规则分散。"""
    import re
    if len(password) < 8:
        raise ValueError('密码长度至少8位')
    if not re.search(r'[A-Z]', password):
        raise ValueError('密码必须包含大写字母')
    if not re.search(r'[a-z]', password):
        raise ValueError('密码必须包含小写字母')
    if not re.search(r'\d', password):
        raise ValueError('密码必须包含数字')
    return password


class UserCreate(UserBase):
    password: str

    @validator('password')
    def validate_password(cls, v):
        return validate_password_strength(v)

    @validator('role')
    def validate_role(cls, v):
        # 公开注册禁止 admin 角色：admin 只能由初始化脚本或内部接口创建
        if v == UserRole.admin:
            raise ValueError('不允许注册管理员账户')
        return v


class UserUpdate(BaseModel):
    email: Optional[str] = None
    real_name: Optional[str] = None
    phone: Optional[str] = None
    avatar_url: Optional[str] = None
    is_active: Optional[bool] = None

class AdminPasswordReset(BaseModel):
    new_password: Optional[str] = None

class UserResponse(UserBase):
    id: int
    avatar_url: Optional[str] = None
    created_at: datetime
    is_active: bool

    class Config:
        from_attributes = True


# User类别名，用于向后兼容
User = UserResponse


class UserLogin(BaseModel):
    username: str
    password: str


# ========== 认证相关模型 ==========

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class TokenData(BaseModel):
    user_id: Optional[int] = None
    jti: Optional[str] = None


# ========== 班级相关模型 ==========

class ClassBase(BaseModel):
    class_name: str
    class_code: str = ""
    grade_level: Optional[str] = None
    subject: Optional[str] = None
    description: Optional[str] = None


class ClassCreate(ClassBase):
    pass


class ClassUpdate(BaseModel):
    class_name: Optional[str] = None
    grade_level: Optional[str] = None
    subject: Optional[str] = None
    description: Optional[str] = None


class ClassResponse(ClassBase):
    id: int
    teacher_id: int
    teacher_name: Optional[str] = None
    student_count: Optional[int] = 0
    created_at: datetime
    is_active: bool

    class Config:
        from_attributes = True


# ========== 作业相关模型 ==========

class AssignmentBase(BaseModel):
    title: str
    description: Optional[str] = None
    assignment_type: AssignmentType = AssignmentType.homework
    difficulty_level: DifficultyLevel = DifficultyLevel.medium
    total_score: int = 100
    due_date: Optional[datetime] = None


class AssignmentCreate(AssignmentBase):
    class_id: int
    course_id: Optional[int] = None


class AssignmentUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    assignment_type: Optional[AssignmentType] = None
    difficulty_level: Optional[DifficultyLevel] = None
    total_score: Optional[int] = None
    due_date: Optional[datetime] = None
    is_published: Optional[bool] = None


class AssignmentResponse(AssignmentBase):
    id: int
    teacher_id: int
    class_id: int
    course_id: Optional[int] = None
    course_name: Optional[str] = None
    class_name: Optional[str] = None  # 班级名称
    created_at: datetime
    is_published: bool
    auto_grade: bool
    submission_count: Optional[int] = 0
    # 学生端相关字段
    status: Optional[str] = None  # 学生的提交状态
    score: Optional[float] = None  # 学生的得分
    submitted_at: Optional[datetime] = None  # 学生的提交时间
    feedback: Optional[str] = None  # 教师批改反馈
    ai_feedback: Optional[str] = None  # AI批改反馈
    # 题库关联字段
    questions_content: Optional[str] = None
    assignment_source: Optional[str] = "manual"
    questions: Optional[list] = None  # 解析后的题目列表

    class Config:
        from_attributes = True


# ========== 作业提交相关模型 ==========

class SubmissionBase(BaseModel):
    submission_content: Optional[str] = None
    file_path: Optional[str] = None


class SubmissionCreate(SubmissionBase):
    assignment_id: Optional[int] = None


class SubmissionUpdate(BaseModel):
    submission_content: Optional[str] = None
    score: Optional[float] = None
    feedback: Optional[str] = None


class SubmissionResponse(SubmissionBase):
    id: int
    assignment_id: int
    student_id: int
    student_name: Optional[str] = None
    score: Optional[float] = None
    feedback: Optional[str] = None
    ai_feedback: Optional[str] = None
    ai_score: Optional[float] = None
    ai_graded: Optional[bool] = None
    submitted_at: datetime
    graded_at: Optional[datetime] = None
    status: str

    class Config:
        from_attributes = True


# ========== 课程相关模型 ==========

class CourseBase(BaseModel):
    course_name: str
    course_date: Optional[Union[date, str]] = None
    start_time: Optional[Union[time, str]] = None
    end_time: Optional[Union[time, str]] = None
    classroom: Optional[str] = None
    course_content: Optional[str] = None
    status: Optional[str] = "planned"


class CourseCreate(CourseBase):
    class_id: int


class CourseUpdate(BaseModel):
    course_name: Optional[str] = None
    course_date: Optional[date] = None
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    classroom: Optional[str] = None
    course_content: Optional[str] = None
    status: Optional[str] = None


class CourseResponse(CourseBase):
    id: int
    class_id: int
    class_name: Optional[str] = None
    teacher_name: Optional[str] = None
    status: Optional[str] = "planned"
    created_at: datetime

    class Config:
        from_attributes = True


# ========== 教案相关模型 ==========

class LessonPlanBase(BaseModel):
    title: str
    subject: Optional[str] = None
    grade_level: Optional[str] = None
    lesson_objectives: Optional[str] = None
    lesson_content: Optional[str] = None
    teaching_methods: Optional[str] = None
    materials_needed: Optional[str] = None
    assessment_methods: Optional[str] = None


class LessonPlanCreate(LessonPlanBase):
    class_id: int


class LessonPlanUpdate(LessonPlanBase):
    pass


class LessonPlanResponse(LessonPlanBase):
    id: int
    teacher_id: int
    class_id: int
    ai_generated: bool
    file_path: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ========== 学情分析相关模型 ==========

class LearningAnalyticsCreate(BaseModel):
    student_id: int
    class_id: int
    date: date
    attendance: bool = True
    participation_score: int = 0
    homework_completion_rate: float = 0.0
    average_score: Optional[float] = None
    learning_time_minutes: int = 0
    knowledge_points_learned: Optional[str] = None
    weak_points: Optional[str] = None


class LearningAnalyticsResponse(LearningAnalyticsCreate):
    id: int
    ai_suggestions: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


# ========== AI对话相关模型 ==========

class AIConversationCreate(BaseModel):
    conversation_type: str
    user_message: str
    context_data: Optional[str] = None


class AIConversationResponse(AIConversationCreate):
    id: int
    user_id: int
    ai_response: str
    created_at: datetime

    class Config:
        from_attributes = True


# ========== 通用响应模型 ==========

class ResponseModel(BaseModel):
    success: bool
    message: str
    data: Optional[dict] = None


class PaginatedResponse(BaseModel):
    items: List[dict]
    total: int
    page: int
    page_size: int
    total_pages: int


# ========== 文件相关模型 ==========

class FileUploadResponse(BaseModel):
    file_id: int
    filename: str
    file_path: str
    file_size: int
    upload_time: datetime

    class Config:
        from_attributes = True


class FileListResponse(BaseModel):
    id: int
    file_name: str
    file_path: str
    file_type: str
    file_size: int
    related_type: str
    related_id: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True


# ========== 通知相关模型 ==========

class NotificationBase(BaseModel):
    title: str
    content: Optional[str] = None
    notification_type: str


class NotificationCreate(NotificationBase):
    receiver_id: int


class NotificationResponse(NotificationBase):
    id: int
    sender_id: Optional[int] = None
    receiver_id: int
    is_read: bool
    created_at: datetime
    sender_name: Optional[str] = None

    class Config:
        from_attributes = True


# ========== 错题相关模型 ==========

class WrongQuestionBase(BaseModel):
    question_content: str
    correct_answer: Optional[str] = None
    student_answer: Optional[str] = None
    error_type: Optional[str] = None
    knowledge_point: Optional[str] = None
    difficulty_level: Optional[DifficultyLevel] = None


class WrongQuestionCreate(WrongQuestionBase):
    assignment_id: Optional[int] = None
    student_id: Optional[int] = None


class WrongQuestionResponse(WrongQuestionBase):
    id: int
    student_id: int
    assignment_id: Optional[int] = None
    ai_analysis: Optional[str] = None
    created_at: datetime
    mastered: bool

    class Config:
        from_attributes = True


# ========== 统计相关模型 ==========

class DashboardStats(BaseModel):
    total_classes: int = 0
    total_students: int = 0
    total_assignments: int = 0
    avg_score: float = 0.0
    recent_activities: List[dict] = []


class StudentStats(BaseModel):
    total_courses: int = 0
    pending_assignments: int = 0
    avg_score: float = 0.0
    study_streak: int = 0
    learning_time_today: int = 0


# ========== 在线编程相关模型 ==========

class ProgrammingLanguage(str, Enum):
    python = "python"
    javascript = "javascript"
    java = "java"
    cpp = "cpp"
    csharp = "csharp"


class CodingExerciseBase(BaseModel):
    title: str
    description: Optional[str] = None
    difficulty_level: DifficultyLevel = DifficultyLevel.medium
    programming_language: ProgrammingLanguage = ProgrammingLanguage.python
    starter_code: Optional[str] = None
    test_cases: Optional[str] = None  # JSON格式
    expected_output: Optional[str] = None
    knowledge_points: Optional[str] = None
    time_limit: int = 1000  # ms
    memory_limit: int = 128  # MB


class CodingExerciseCreate(CodingExerciseBase):
    pass


class CodingExerciseUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    difficulty_level: Optional[DifficultyLevel] = None
    starter_code: Optional[str] = None
    test_cases: Optional[str] = None
    expected_output: Optional[str] = None
    knowledge_points: Optional[str] = None
    is_active: Optional[bool] = None


class CodingExerciseResponse(CodingExerciseBase):
    id: int
    created_by: Optional[int] = None
    created_by_name: Optional[str] = None
    created_at: datetime
    is_active: bool

    class Config:
        from_attributes = True


class CodeSubmissionBase(BaseModel):
    code_content: str
    programming_language: ProgrammingLanguage = ProgrammingLanguage.python


class CodeSubmissionCreate(CodeSubmissionBase):
    exercise_id: Optional[int] = None
    is_saved: bool = False


class CodeExecutionRequest(BaseModel):
    code: str
    language: ProgrammingLanguage = ProgrammingLanguage.python
    input_data: Optional[str] = None
    timeout: int = 10  # 秒


class CodeExecutionResponse(BaseModel):
    success: bool
    output: Optional[str] = None
    error: Optional[str] = None
    execution_time: Optional[float] = None  # ms
    memory_usage: Optional[int] = None  # KB
    status: str  # success/error/timeout/compilation_error


class CodeSubmissionResponse(CodeSubmissionBase):
    id: int
    user_id: int
    exercise_id: Optional[int] = None
    exercise_title: Optional[str] = None
    execution_result: Optional[str] = None
    execution_time: Optional[float] = None
    memory_usage: Optional[int] = None
    status: str
    error_message: Optional[str] = None
    ai_suggestions: Optional[str] = None
    ai_score: Optional[int] = None
    submitted_at: datetime
    is_saved: bool

    class Config:
        from_attributes = True


class CodeDraftBase(BaseModel):
    draft_name: Optional[str] = None
    code_content: str
    programming_language: ProgrammingLanguage = ProgrammingLanguage.python
    description: Optional[str] = None


class CodeDraftCreate(CodeDraftBase):
    exercise_id: Optional[int] = None


class CodeDraftUpdate(BaseModel):
    draft_name: Optional[str] = None
    code_content: Optional[str] = None
    description: Optional[str] = None


class CodeDraftResponse(CodeDraftBase):
    id: int
    user_id: int
    exercise_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AICodeReviewRequest(BaseModel):
    code: str
    language: ProgrammingLanguage = ProgrammingLanguage.python
    exercise_description: Optional[str] = None


class AICodeReviewResponse(BaseModel):
    overall_score: int  # 0-100
    code_quality: str
    suggestions: List[dict]
    optimizations: List[dict]
    algorithm_analysis: dict
    best_practices: List[str]
    security_issues: List[dict]
    performance_tips: List[str] 