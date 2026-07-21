import { ref, computed } from 'vue'
import api from '@/utils/api'
import { ElMessage } from 'element-plus'
import type { Assignment, FileUploadResponse, ResponseModel } from '@/types/api'

export interface QuizQuestion {
  id?: string
  type?: string
  question?: string
  content?: string
  options?: string[]
  answer?: string
  correct_answer?: string | string[]
  explanation?: string
  knowledge_point?: string
  difficulty?: string
  score?: number
}

export type StudentAssignment = Omit<Assignment, 'questions'> & {
  questions?: QuizQuestion[] | null
}

export interface QuizResult {
  score: number
  total_score: number
  correct_count: number
  total_questions: number
  details: Array<{
    question_index: number
    is_correct: boolean
    correct_answer?: string
  }>
}

export function useStudentAssignments() {
  const assignments = ref<Assignment[]>([])
  const loading = ref(true)
  const selectedAssignment = ref<StudentAssignment | null>(null)
  
  // 提交及答题弹窗状态
  const submitDialogVisible = ref(false)
  const submitContent = ref('')
  const submitting = ref(false)
  const uploadedFiles = ref<FileUploadResponse[]>([])
  
  const quizMode = ref(false)
  const quizAnswers = ref<Record<number, string | string[]>>({})
  const quizSubmitted = ref(false)
  const quizResult = ref<QuizResult | null>(null)

  // 详情与批阅弹窗
  const detailDialogVisible = ref(false)
  const detailData = ref<Assignment | null>(null)
  const gradeDialogVisible = ref(false)
  const gradeData = ref<Assignment | null>(null)

  // 状态筛选过滤 (全部 / 待完成 / 已批改 / 在线练习)
  const activeTab = ref('all')
  const filteredAssignments = computed(() => {
    if (activeTab.value === 'pending') {
      return assignments.value.filter(a => a.status === 'pending')
    }
    if (activeTab.value === 'graded') {
      return assignments.value.filter(a => a.status === 'graded')
    }
    if (activeTab.value === 'practice') {
      return assignments.value.filter(a => a.assignment_source === 'question_bank')
    }
    return assignments.value
  })

  async function loadAssignments() {
    loading.value = true
    try {
      const res = await api.get('/assignments/my-assignments') as ResponseModel<Assignment[]> | Assignment[]
      assignments.value = (res as ResponseModel<Assignment[]>).data || (res as Assignment[]) || []
    } catch {
      ElMessage.error('加载作业列表失败，请检查网络状态')
    } finally {
      loading.value = false
    }
  }

  // 状态与样式字典
  function statusInfo(status: string) {
    const map: Record<string, { type: 'info' | 'warning' | 'success' | 'danger'; label: string; color: string }> = {
      pending: { type: 'info', label: '待完成', color: '#FFB03A' },
      submitted: { type: 'warning', label: '已批测/待阅', color: '#5B8FF9' },
      graded: { type: 'success', label: '已出分/AI点评', color: '#00C49F' },
      overdue: { type: 'danger', label: '已逾期', color: '#FF5252' }
    }
    return map[status] || { type: 'info', label: status, color: '#968A7C' }
  }

  // 题目选项辅助处理
  const questionTypeMap: Record<string, string> = {
    single_choice: '单选题', multi_choice: '多选题',
    fill_blank: '填空题', true_false: '判断题', short_answer: '简答题',
  }

  function optionLetter(opt: string): string {
    const match = opt.match(/^([A-Za-z])[.、.：:\s]/)
    return match && match[1] ? match[1].toUpperCase() : opt.charAt(0).toUpperCase()
  }

  function isOptionSelected(idx: number, opt: string): boolean {
    const ans = quizAnswers.value[idx]
    const letter = optionLetter(opt)
    if (Array.isArray(ans)) return ans.includes(letter)
    return String(ans).toUpperCase() === letter
  }

  function toggleMultiChoice(idx: number, opt: string) {
    const rawVal = quizAnswers.value[idx]
    const current = Array.isArray(rawVal) ? [...rawVal] : rawVal ? [String(rawVal)] : []
    const letter = optionLetter(opt)
    const i = current.indexOf(letter)
    if (i >= 0) current.splice(i, 1)
    else current.push(letter)
    quizAnswers.value[idx] = current
  }

  function openSubmit(assignment: Assignment) {
    selectedAssignment.value = assignment
    quizSubmitted.value = false
    quizResult.value = null
    quizAnswers.value = {}

    // 只要作业带有结构化习题，均自动开启在线答题界面
    if (assignment.questions && assignment.questions.length > 0) {
      quizMode.value = true
    } else {
      quizMode.value = false
      submitContent.value = ''
      uploadedFiles.value = []
    }
    submitDialogVisible.value = true
  }

  async function submitTextAssignment() {
    if (!selectedAssignment.value) return
    if (!submitContent.value.trim() && uploadedFiles.value.length === 0) {
      ElMessage.warning('请输入作业文本内容或上传作业附件文件')
      return
    }
    submitting.value = true
    try {
      const filePath = uploadedFiles.value.length > 0 ? uploadedFiles.value[0]?.file_path : null
      await api.post(`/assignments/${selectedAssignment.value.id}/submit`, {
        submission_content: submitContent.value,
        file_path: filePath,
      })
      ElMessage.success('作业提交成功！AI 导学引擎正在后台协助预评')
      submitDialogVisible.value = false
      await loadAssignments()
    } catch {
      ElMessage.error('作业提交遭遇网络异常')
    } finally {
      submitting.value = false
    }
  }

  async function submitQuiz() {
    const questions = selectedAssignment.value?.questions
    if (!questions?.length) return

    const unanswered = questions.filter((_: QuizQuestion, idx: number) => {
      const ans = quizAnswers.value[idx]
      return ans === undefined || ans === '' || (Array.isArray(ans) && ans.length === 0)
    })
    if (unanswered.length > 0) {
      ElMessage.warning(`提示：还有 ${unanswered.length} 道习题未完成解答，请先完成全部解答`)
      return
    }

    submitting.value = true
    try {
      const answers = questions.map((_: QuizQuestion, idx: number) => ({
        question_index: idx,
        student_answer: Array.isArray(quizAnswers.value[idx])
          ? (quizAnswers.value[idx] as string[]).join(',')
          : String(quizAnswers.value[idx]),
      }))

      const res = await api.post(`/assignments/${selectedAssignment.value?.id}/submit-answers`, { answers }) as ResponseModel<QuizResult> | QuizResult
      quizResult.value = (res as ResponseModel<QuizResult>).data || (res as QuizResult)
      quizSubmitted.value = true
      ElMessage.success(`自动测评完成！智能获得得分：${quizResult.value?.score}/${quizResult.value?.total_score}`)
      await loadAssignments()
    } catch (e: unknown) {
      const err = e as { response?: { data?: { detail?: string } } }
      ElMessage.error(err?.response?.data?.detail || '在线测评反馈数据异常')
    } finally {
      submitting.value = false
    }
  }

  async function viewDetail(assignment: Assignment) {
    try {
      const res = await api.get(`/assignments/${assignment.id}`) as ResponseModel<Assignment> | Assignment
      detailData.value = (res as ResponseModel<Assignment>).data || (res as Assignment)
      detailDialogVisible.value = true
    } catch {
      ElMessage.error('拉取作业详细参数出错')
    }
  }

  function viewGrade(assignment: Assignment) {
    gradeData.value = assignment
    gradeDialogVisible.value = true
  }

  const hasTeacherGrade = computed(() => {
    if (!gradeData.value?.feedback) return false
    return !gradeData.value.feedback.startsWith('AI自动批改')
  })

  const teacherFeedback = computed(() => {
    return gradeData.value?.feedback || ''
  })

  return {
    assignments,
    loading,
    activeTab,
    filteredAssignments,
    selectedAssignment,
    submitDialogVisible,
    submitContent,
    submitting,
    uploadedFiles,
    quizMode,
    quizAnswers,
    quizSubmitted,
    quizResult,
    detailDialogVisible,
    detailData,
    gradeDialogVisible,
    gradeData,
    hasTeacherGrade,
    teacherFeedback,
    loadAssignments,
    statusInfo,
    questionTypeMap,
    optionLetter,
    isOptionSelected,
    toggleMultiChoice,
    openSubmit,
    submitTextAssignment,
    submitQuiz,
    viewDetail,
    viewGrade
  }
}
