/**
 * API 响应类型定义
 * 与后端 backend/app/models/schemas.py 对应
 */

// ========== 枚举类型 ==========
export type UserRole = 'teacher' | 'student' | 'admin'
export type AssignmentType = 'homework' | 'quiz' | 'project' | 'exam'
export type DifficultyLevel = 'easy' | 'medium' | 'hard'
export type CourseStatus = 'planned' | 'ongoing' | 'completed' | 'cancelled'
export type ProgrammingLanguage = 'python' | 'javascript' | 'java' | 'cpp' | 'csharp'

// ========== 通用响应 ==========
export interface ResponseModel<T = unknown> {
  success: boolean
  message: string
  data?: T
}

export interface PaginatedResponse<T = unknown> {
  items: T[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

// ========== 用户 ==========
export interface User {
  id: number
  username: string
  email?: string | null
  real_name: string
  role: UserRole
  phone?: string | null
  avatar_url?: string | null
  created_at: string
  is_active: boolean
}

export interface UserCreate {
  username: string
  email?: string | null
  real_name: string
  role: UserRole
  phone?: string | null
  password: string
}

export interface UserUpdate {
  email?: string | null
  real_name?: string | null
  phone?: string | null
  avatar_url?: string | null
}

export interface Token {
  access_token: string
  token_type: string
  user: User
}

// ========== 班级 ==========
export interface ClassInfo {
  id: number
  class_name: string
  class_code: string
  teacher_id: number
  teacher_name?: string | null
  grade_level?: string | null
  subject?: string | null
  description?: string | null
  student_count?: number
  created_at: string
  is_active: boolean
}

export interface ClassCreate {
  class_name: string
  class_code?: string
  grade_level?: string | null
  subject?: string | null
  description?: string | null
}

// ========== 作业 ==========
export interface Assignment {
  id: number
  teacher_id: number
  class_id: number
  course_id?: number | null
  course_name?: string | null
  class_name?: string | null
  title: string
  description?: string | null
  assignment_type: AssignmentType
  difficulty_level: DifficultyLevel
  total_score: number
  due_date?: string | null
  created_at: string
  is_published: boolean
  auto_grade: boolean
  submission_count?: number
  // 学生端字段
  status?: string | null
  score?: number | null
  submitted_at?: string | null
  feedback?: string | null
  ai_feedback?: string | null
  ai_score?: number | null
  // 题库字段
  questions_content?: string | null
  assignment_source?: string
  questions?: AssignmentQuestion[] | null
}

export interface AssignmentQuestion {
  id?: string
  type?: string
  content: string
  options?: string[]
  correct_answer?: string | string[]
  explanation?: string
  difficulty?: DifficultyLevel
  knowledge_point?: string
  score?: number
}

export interface AssignmentCreate {
  title: string
  description?: string | null
  assignment_type?: AssignmentType
  difficulty_level?: DifficultyLevel
  total_score?: number
  due_date?: string | null
  class_id: number
  course_id?: number | null
}

// ========== 作业提交 ==========
export interface Submission {
  id: number
  assignment_id: number
  student_id: number
  student_name?: string | null
  submission_content?: string | null
  file_path?: string | null
  score?: number | null
  feedback?: string | null
  ai_feedback?: string | null
  ai_score?: number | null
  ai_graded?: boolean | null
  submitted_at: string
  graded_at?: string | null
  status: string
}

export interface SubmissionCreate {
  assignment_id?: number | null
  submission_content?: string | null
  file_path?: string | null
}

// ========== 课程 ==========
export interface Course {
  id: number
  class_id: number
  class_name?: string | null
  teacher_name?: string | null
  course_name: string
  course_date?: string | null
  start_time?: string | null
  end_time?: string | null
  classroom?: string | null
  course_content?: string | null
  status?: string
  created_at: string
}

// ========== 教案 ==========
export interface LessonPlan {
  id: number
  teacher_id: number
  class_id: number
  title: string
  subject?: string | null
  grade_level?: string | null
  lesson_objectives?: string | null
  lesson_content?: string | null
  teaching_methods?: string | null
  materials_needed?: string | null
  assessment_methods?: string | null
  ai_generated: boolean
  file_path?: string | null
  created_at: string
  updated_at: string
}

// ========== 学情分析 ==========
export interface LearningAnalytics {
  id: number
  student_id: number
  class_id: number
  date: string
  attendance: boolean
  participation_score: number
  homework_completion_rate: number
  average_score?: number | null
  learning_time_minutes: number
  knowledge_points_learned?: string | null
  weak_points?: string | null
  ai_suggestions?: string | null
  created_at: string
}

// ========== AI 对话 ==========
export interface AIConversation {
  id: number
  user_id: number
  conversation_type: string
  user_message: string
  ai_response: string
  context_data?: string | null
  created_at: string
}

// ========== 文件 ==========
export interface FileUploadResponse {
  file_id: number
  filename: string
  file_path: string
  file_size: number
  upload_time: string
}

export interface FileListResponse {
  id: number
  file_name: string
  file_path: string
  file_type: string
  file_size: number
  related_type: string
  related_id?: number | null
  uploader_name?: string
  uploader_role?: string
  uploader_id?: number
  subject?: string
  title?: string
  description?: string
  created_at: string
  is_public?: boolean
  visible_course_count?: number
  course_names?: string[]
}

// ========== 学习资料可见性 ==========
export interface MaterialVisibilityCourse {
  course_id: number
  course_name: string
  class_id: number
  class_name: string
}

export interface MaterialVisibilityResponse {
  material_id: number
  is_public: boolean
  visible_courses: MaterialVisibilityCourse[]
}

// ========== 通知 ==========
export interface Notification {
  id: number
  sender_id?: number | null
  receiver_id: number
  title: string
  content?: string | null
  notification_type: string
  is_read: boolean
  created_at: string
  sender_name?: string | null
  class_id?: number | null
  target_role?: string | null
}

// ========== 错题 ==========
export interface WrongQuestion {
  id: number
  student_id: number
  assignment_id?: number | null
  question_content: string
  correct_answer?: string | null
  student_answer?: string | null
  error_type?: string | null
  knowledge_point?: string | null
  difficulty_level?: DifficultyLevel | null
  ai_analysis?: string | null
  created_at: string
  mastered: boolean
}

// ========== 统计 ==========
export interface DashboardStats {
  total_classes: number
  total_students: number
  total_assignments: number
  avg_score: number
  recent_activities: Array<Record<string, unknown>>
}

export interface StudentStats {
  total_courses: number
  pending_assignments: number
  avg_score: number
  study_streak: number
  learning_time_today: number
}

// ========== 在线编程 ==========
export interface CodingExercise {
  id: number
  created_by?: number | null
  created_by_name?: string | null
  title: string
  description?: string | null
  difficulty_level: DifficultyLevel
  programming_language: ProgrammingLanguage
  starter_code?: string | null
  test_cases?: string | null
  expected_output?: string | null
  knowledge_points?: string | null
  time_limit: number
  memory_limit: number
  created_at: string
  is_active: boolean
}

export interface CodeSubmission {
  id: number
  user_id: number
  exercise_id?: number | null
  exercise_title?: string | null
  code_content: string
  programming_language: ProgrammingLanguage
  execution_result?: string | null
  execution_time?: number | null
  memory_usage?: number | null
  status: string
  error_message?: string | null
  ai_suggestions?: string | null
  ai_score?: number | null
  submitted_at: string
  is_saved: boolean
}

export interface CodeExecutionResult {
  success: boolean
  output?: string | null
  error?: string | null
  execution_time?: number | null
  memory_usage?: number | null
  status: 'success' | 'error' | 'timeout' | 'compilation_error'
}

export interface CodeDraft {
  id: number
  user_id: number
  exercise_id?: number | null
  draft_name?: string | null
  code_content: string
  programming_language: ProgrammingLanguage
  description?: string | null
  created_at: string
  updated_at: string
}

export interface AICodeReview {
  overall_score: number
  code_quality: string
  suggestions: Array<Record<string, unknown>>
  optimizations: Array<Record<string, unknown>>
  algorithm_analysis: Record<string, unknown>
  best_practices: string[]
  security_issues: Array<Record<string, unknown>>
  performance_tips: string[]
}

// ========== 题库 ==========
export interface QuestionBankItem {
  id: number
  title?: string | null
  content: string
  question_type?: string | null
  options?: string | null
  correct_answer?: string | null
  explanation?: string | null
  difficulty_level?: DifficultyLevel | null
  knowledge_point?: string | null
  subject?: string | null
  created_by?: number | null
  created_at: string
  is_public: boolean
}
