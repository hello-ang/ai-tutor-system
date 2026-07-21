import { ref, computed } from 'vue'
import api from '@/utils/api'
import { ElMessage } from 'element-plus'
import type { ClassInfo, ResponseModel } from '@/types/api'

export type PracticeMode = 'smart' | 'subject' | 'wrong'
export type PracticePhase = 'select' | 'loading' | 'practicing' | 'result'

export interface PracticeQuestion {
  id?: string | number
  type?: string
  question: string
  options?: string[]
  answer: string
  explanation?: string
  knowledge_point?: string
  difficulty?: string
}

export interface StudentAnalysis {
  weak_points?: Array<{
    knowledge_point: string
    status: string
    mastery_rate: number
  }>
  recent_wrong?: unknown[]
}

/** AI 推荐练习题响应（兼容 {data: {...}} 和 {...} 两种格式） */
interface PracticeRecommendResponse {
  questions?: PracticeQuestion[]
  data?: PracticeRecommendResponse
}

export function usePracticeData() {
  const phase = ref<PracticePhase>('select')
  const practiceMode = ref<PracticeMode>('smart')
  const selectedSubject = ref('')
  const difficulty = ref('medium')
  const questionCount = ref(5)

  const analysis = ref<StudentAnalysis | null>(null)
  const analysisLoading = ref(false)

  const questions = ref<PracticeQuestion[]>([])
  const currentIndex = ref(0)
  const answers = ref<Record<number, string | string[]>>({})
  const showResult = ref<Record<number, boolean>>({})
  const correctCount = ref(0)

  const subjects = ref<string[]>([])
  const classesLoading = ref(false)

  const currentQuestion = computed<PracticeQuestion | undefined>(() => {
    return questions.value[currentIndex.value]
  })

  async function loadMyClasses() {
    classesLoading.value = true
    try {
      const res = await api.get('/classes/') as ResponseModel<ClassInfo[]> | ClassInfo[]
      const classesList = (res as ResponseModel<ClassInfo[]>).data || (res as ClassInfo[]) || []
      const uniqueSubjects = [...new Set(classesList.map((c: ClassInfo) => c.subject).filter(Boolean))] as string[]
      subjects.value = uniqueSubjects
    } catch {
      subjects.value = []
    } finally {
      classesLoading.value = false
    }
  }

  async function loadAnalysis() {
    analysisLoading.value = true
    try {
      const res = await api.get('/ai-practice/analysis') as ResponseModel<StudentAnalysis> | StudentAnalysis
      analysis.value = (res as ResponseModel<StudentAnalysis>).data || (res as StudentAnalysis)
    } catch {
      analysis.value = null
    } finally {
      analysisLoading.value = false
    }
  }

  function questionTypeMap(type?: string): string {
    if (!type) return '基础习题'
    const map: Record<string, string> = {
      single_choice: '单选题',
      multi_choice: '多选题',
      fill_blank: '填空题',
      true_false: '判断题',
      short_answer: '简答题',
    }
    return map[type] || type
  }

  function optionLetter(opt: string): string {
    const match = opt.match(/^([A-Za-z])[.、.：:\s]/)
    return match && match[1] ? match[1].toUpperCase() : opt.charAt(0).toUpperCase()
  }

  function isOptionSelected(idx: number, opt: string): boolean {
    const ans = answers.value[idx]
    if (ans === undefined || ans === null) return false
    const letter = optionLetter(opt)
    if (Array.isArray(ans)) return ans.includes(letter)
    return String(ans).toUpperCase() === letter
  }

  function isCorrectOption(q: PracticeQuestion | undefined, opt: string): boolean {
    if (!q || !q.answer) return false
    const letter = optionLetter(opt)
    if (q.type === 'multi_choice') {
      return String(q.answer).split(',').map(a => a.trim().toUpperCase()).includes(letter)
    }
    return letter === String(q.answer).trim().toUpperCase()
  }

  function toggleMultiChoice(idx: number, option: string) {
    const currentRaw = answers.value[idx]
    const currentList: string[] = Array.isArray(currentRaw) ? [...currentRaw] : []
    const letter = optionLetter(option)
    const pos = currentList.indexOf(letter)
    if (pos >= 0) {
      currentList.splice(pos, 1)
    } else {
      currentList.push(letter)
    }
    answers.value[idx] = currentList
  }

  async function startPractice() {
    phase.value = 'loading'
    try {
      const payload: Record<string, unknown> = {
        mode: practiceMode.value,
        count: questionCount.value,
        difficulty: difficulty.value,
      }
      if (practiceMode.value === 'subject') {
        if (!selectedSubject.value) {
          ElMessage.warning('请先选定某一学科板块再启动题库抽样')
          phase.value = 'select'
          return
        }
        payload.subject = selectedSubject.value
      }

      const res = await api.post<PracticeRecommendResponse>('/ai-practice/recommend', payload)
      const data = res?.data || res || {}
      questions.value = data.questions || []

      if (questions.value.length === 0) {
        ElMessage.warning('该条件或错题记录下暂无匹配练习题，请更换条件稍后重试')
        phase.value = 'select'
        return
      }

      answers.value = {}
      showResult.value = {}
      correctCount.value = 0
      currentIndex.value = 0
      phase.value = 'practicing'
    } catch {
      ElMessage.error('AI 自适应题库抽取服务连接超时')
      phase.value = 'select'
    }
  }

  async function submitAnswer() {
    const q = currentQuestion.value
    if (!q) return
    const ans = answers.value[currentIndex.value]

    if (ans === undefined || ans === null || ans === '' || (Array.isArray(ans) && ans.length === 0)) {
      ElMessage.warning('请勾选或填入解答内容后再提交核对')
      return
    }

    let isCorrect = false
    if (q.type === 'single_choice' || q.type === 'true_false') {
      isCorrect = String(ans).trim().toUpperCase() === String(q.answer).trim().toUpperCase()
    } else if (q.type === 'multi_choice') {
      const userList = Array.isArray(ans) ? ans : [String(ans)]
      const userSet = new Set(userList.map(a => a.trim().toUpperCase()).sort())
      const correctSet = new Set(String(q.answer).split(',').map(a => a.trim().toUpperCase()).sort())
      isCorrect = userSet.size === correctSet.size && [...userSet].every(v => correctSet.has(v))
    } else if (q.type === 'fill_blank') {
      isCorrect = String(ans).trim().toLowerCase() === String(q.answer).trim().toLowerCase()
    }

    if (isCorrect) correctCount.value++
    showResult.value[currentIndex.value] = true

    try {
      await api.post('/ai-practice/submit-answer', {
        question_id: q.id || currentIndex.value + 1,
        question_content: q.question,
        user_answer: Array.isArray(ans) ? ans.join(',') : String(ans),
        correct_answer: q.answer,
        subject: q.knowledge_point || selectedSubject.value,
        is_correct: isCorrect,
        knowledge_point: q.knowledge_point || '',
      })
    } catch { /* 自动同步失败不影响展示 */ }
  }

  function nextQuestion() {
    if (currentIndex.value < questions.value.length - 1) {
      currentIndex.value++
    } else {
      phase.value = 'result'
    }
  }

  function restart() {
    phase.value = 'select'
    questions.value = []
    answers.value = {}
    showResult.value = {}
    correctCount.value = 0
    currentIndex.value = 0
  }

  function isAnswerCorrect(idx: number): boolean {
    const q = questions.value[idx]
    const ans = answers.value[idx]
    if (!q || ans === undefined || ans === null) return false
    if (q.type === 'single_choice' || q.type === 'true_false') {
      return String(ans).trim().toUpperCase() === String(q.answer).trim().toUpperCase()
    }
    if (q.type === 'multi_choice') {
      const userList = Array.isArray(ans) ? ans : [String(ans)]
      const userSet = new Set(userList.map(a => a.trim().toUpperCase()).sort())
      const correctSet = new Set(String(q.answer).split(',').map(a => a.trim().toUpperCase()).sort())
      return userSet.size === correctSet.size && [...userSet].every(v => correctSet.has(v))
    }
    if (q.type === 'fill_blank') {
      return String(ans).trim().toLowerCase() === String(q.answer).trim().toLowerCase()
    }
    return false
  }

  return {
    phase,
    practiceMode,
    selectedSubject,
    difficulty,
    questionCount,
    analysis,
    analysisLoading,
    questions,
    currentIndex,
    answers,
    showResult,
    correctCount,
    subjects,
    classesLoading,
    currentQuestion,
    loadMyClasses,
    loadAnalysis,
    questionTypeMap,
    optionLetter,
    isOptionSelected,
    isCorrectOption,
    toggleMultiChoice,
    startPractice,
    submitAnswer,
    nextQuestion,
    restart,
    isAnswerCorrect
  }
}
