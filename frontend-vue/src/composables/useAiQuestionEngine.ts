import { ref, reactive } from 'vue'
import api from '@/utils/api'
import { ElMessage } from 'element-plus'
import type { ClassInfo, Course } from '@/types/api'

export interface QuestionHistoryItem {
  id: number
  topic: string
  created_at: string
  questions_content?: string
  difficulty?: string
  question_count?: number
}

export interface GeneratedQuestion {
  id?: number | string
  question?: string
  content?: string
  type?: string
  options?: string[]
  answer?: string | string[]
  explanation?: string
  difficulty?: string
  knowledge_point?: string
}

export interface QuestionInspirationPill {
  label: string
  topic: string
  difficulty: 'easy' | 'medium' | 'hard' | 'challenge'
  types: string[]
}

export function useAiQuestionEngine() {
  const classes = ref<ClassInfo[]>([])
  const courses = ref<Course[]>([])
  const loadingClasses = ref(false)

  const selectedClassId = ref<number | null>(null)
  const selectedCourseId = ref<number | null>(null)

  const questionForm = reactive({
    topic: '',
    difficulty: 'medium' as 'easy' | 'medium' | 'hard' | 'challenge',
    count: 5,
    questionTypes: ['single_choice', 'multi_choice', 'fill_blank'] as string[],
  })

  const generatedQuestions = ref('')
  const parsedQuestions = ref<GeneratedQuestion[]>([])
  const isStructured = ref(false)
  const generating = ref(false)
  const currentHistoryId = ref<number | null>(null)

  // 历史记录快照
  const historyList = ref<QuestionHistoryItem[]>([])
  const historyLoading = ref(false)

  const inspirationPills: QuestionInspirationPill[] = [
    {
      label: '⚡ 二叉树平衡与树高算法',
      topic: '二叉树AVL树与红黑树旋转平衡机制及时间复杂度评估',
      difficulty: 'medium',
      types: ['single_choice', 'multi_choice', 'fill_blank'],
    },
    {
      label: '⚡ 列表推导式与内存效率',
      topic: 'Python 列表与字典推导式高阶语法及生成器内存管理',
      difficulty: 'easy',
      types: ['single_choice', 'fill_blank'],
    },
    {
      label: '⚡ HTTP/HTTPS 底层加密协议',
      topic: 'HTTP三次握手四次挥手、TLS证书校验与网络安全防护机制',
      difficulty: 'hard',
      types: ['single_choice', 'multi_choice'],
    },
    {
      label: '⚡ SQL 复杂连接与索引优化',
      topic: 'SQL多表联查(JOIN)与B+树索引底层性能优化实战',
      difficulty: 'hard',
      types: ['single_choice', 'multi_choice', 'fill_blank'],
    },
    {
      label: '⚡ React 响应式 Fiber 架构',
      topic: 'React Hooks 深度原理与 Fiber 虚拟DOM Diff 对比机制',
      difficulty: 'challenge',
      types: ['single_choice', 'multi_choice'],
    },
    {
      label: '⚡ 3D 图形学 PBR 光照着色',
      topic: '实时3D渲染管线中的 PBR 物理材质光照计算与 BRDF 公式',
      difficulty: 'challenge',
      types: ['single_choice', 'multi_choice', 'fill_blank'],
    },
  ]

  async function loadInitialData() {
    loadingClasses.value = true
    try {
      const res = await api.get<ClassInfo[]>('/classes/')
      classes.value = res || []
    } catch {
      ElMessage.error('拉取班级列表失败')
    } finally {
      loadingClasses.value = false
    }
    await loadHistory()
  }

  async function onClassChange(classId: number | null) {
    selectedClassId.value = classId
    selectedCourseId.value = null
    courses.value = []
    if (classId) {
      try {
        const res = await api.get<Course[]>('/courses/')
        const allCourses = res || []
        courses.value = allCourses.filter((c: Course) => c.class_id === classId)
      } catch {}
    }
    await loadHistory()
  }

  function applyInspiration(pill: QuestionInspirationPill) {
    questionForm.topic = pill.topic
    questionForm.difficulty = pill.difficulty
    questionForm.questionTypes = [...pill.types]
    ElMessage.success(`🎉 已填入出题灵感：${pill.label}`)
  }

  async function generateQuestions() {
    if (!questionForm.topic.trim()) {
      ElMessage.warning('请填写或点击灵感胶囊输入题目主题')
      return
    }
    generating.value = true
    try {
      const selectedClass = classes.value.find((c: ClassInfo) => c.id === selectedClassId.value)
      const selectedCourse = courses.value.find((c: Course) => c.id === selectedCourseId.value)

      const res = await api.post<{
        success: boolean
        message: string
        data: {
          structured: boolean
          questions: string | GeneratedQuestion[]
          questions_raw?: string
        }
      }>('/teacher-tools/generate-questions', {
        topic: questionForm.topic,
        difficulty: questionForm.difficulty,
        count: questionForm.count,
        class_id: selectedClassId.value,
        class_name: selectedClass?.class_name || '',
        course_name: selectedCourse?.course_name || '',
        subject: selectedClass?.subject || '计算机科学与技术',
      })
      const data = res.data
      currentHistoryId.value = null
      if (data.structured && Array.isArray(data.questions)) {
        parsedQuestions.value = data.questions
        isStructured.value = true
        generatedQuestions.value = ''
      } else {
        const raw = typeof data.questions === 'string' ? data.questions : data.questions_raw || '生成失败'
        generatedQuestions.value = raw
        // 尝试解析是否是 JSON 字符串
        try {
          const tryJson = JSON.parse(raw) as { questions?: GeneratedQuestion[] } | GeneratedQuestion[]
          if (Array.isArray(tryJson)) {
            parsedQuestions.value = tryJson
            isStructured.value = true
          } else if (tryJson && Array.isArray(tryJson.questions)) {
            parsedQuestions.value = tryJson.questions
            isStructured.value = true
          } else {
            parsedQuestions.value = []
            isStructured.value = false
          }
        } catch {
          parsedQuestions.value = []
          isStructured.value = false
        }
      }
      ElMessage.success('🚀 AI 智能多维出题完毕！已自动归档至题库')
      await loadHistory()
    } catch {
      ElMessage.error('多维出题生成出错，请检查模型连接或重试')
    } finally {
      generating.value = false
    }
  }

  async function loadHistory() {
    historyLoading.value = true
    try {
      const res = await api.get<{ success: boolean; data: QuestionHistoryItem[] }>('/teacher-tools/history/questions', {
        params: { class_id: selectedClassId.value },
      })
      historyList.value = res.data || []
    } catch {
      historyList.value = []
    } finally {
      historyLoading.value = false
    }
  }

  function selectHistoryItem(item: QuestionHistoryItem) {
    currentHistoryId.value = item.id
    const content = item.questions_content || ''
    generatedQuestions.value = content
    questionForm.topic = item.topic
    if (item.difficulty && ['easy', 'medium', 'hard', 'challenge'].includes(item.difficulty)) {
      questionForm.difficulty = item.difficulty as 'easy' | 'medium' | 'hard' | 'challenge'
    }
    if (item.question_count) {
      questionForm.count = item.question_count
    }

    try {
      const data = JSON.parse(content) as { questions?: GeneratedQuestion[] } | GeneratedQuestion[]
      if (Array.isArray(data)) {
        parsedQuestions.value = data
        isStructured.value = true
      } else if (data && Array.isArray(data.questions)) {
        parsedQuestions.value = data.questions
        isStructured.value = true
      } else {
        parsedQuestions.value = []
        isStructured.value = false
      }
    } catch {
      parsedQuestions.value = []
      isStructured.value = false
    }
    ElMessage.info(`📋 已加载出题快照：${item.topic}`)
  }

  function clearCanvas() {
    parsedQuestions.value = []
    generatedQuestions.value = ''
    isStructured.value = false
    currentHistoryId.value = null
    ElMessage.info('🗑️ 当前预览画布已清空')
  }

  // 导出 JSON
  function exportToJson() {
    if (parsedQuestions.value.length === 0 && !generatedQuestions.value) {
      ElMessage.warning('暂无内容可导出')
      return
    }
    const exportData = isStructured.value ? { topic: questionForm.topic, questions: parsedQuestions.value } : { topic: questionForm.topic, raw: generatedQuestions.value }
    const blob = new Blob([JSON.stringify(exportData, null, 2)], { type: 'application/json;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${questionForm.topic || '智能出题'}_题库数据.json`
    a.click()
    URL.revokeObjectURL(url)
    ElMessage.success('📦 JSON 题库结构已下载')
  }

  // 导出 Word / 试卷 (.doc格式下载)
  function exportToWord() {
    if (parsedQuestions.value.length === 0 && !generatedQuestions.value) {
      ElMessage.warning('暂无内容可导出')
      return
    }
    let htmlContent = `
      <html xmlns:o='urn:schemas-microsoft-com:office:office' xmlns:w='urn:schemas-microsoft-com:office:word' xmlns='http://www.w3.org/TR/REC-html40'>
      <head><meta charset='utf-8'><title>${questionForm.topic || '试卷'}</title></head>
      <body style="font-family: 'Microsoft YaHei', sans-serif;">
        <h1 style="text-align: center; color: #333;">${questionForm.topic || 'AI 智能多维测评试卷'}</h1>
        <p style="text-align: center; color: #666; font-size: 14px;">难度：${difficultyLabel(questionForm.difficulty)} | 题目总数：${parsedQuestions.value.length || questionForm.count}</p>
        <hr/>
    `

    if (isStructured.value && parsedQuestions.value.length > 0) {
      parsedQuestions.value.forEach((q, idx) => {
        htmlContent += `<div style="margin-top: 20px;">`
        htmlContent += `<p style="font-size: 16px; font-weight: bold; color: #111;">${idx + 1}. [${questionTypeLabel(q.type)}] ${q.question || q.content || ''}</p>`
        if (q.options && q.options.length > 0) {
          htmlContent += `<div style="margin-left: 20px; color: #444;">`
          q.options.forEach(opt => {
            htmlContent += `<p style="margin: 4px 0;">${opt}</p>`
          })
          htmlContent += `</div>`
        }
        htmlContent += `<div style="margin-top: 10px; padding: 10px; background: #fffaf5; border-left: 4px solid #ff9f43; color: #333;">`
        htmlContent += `<p style="margin: 0; font-weight: bold; color: #d97706;">答案：${formatAnswer(q)}</p>`
        if (q.explanation) {
          htmlContent += `<p style="margin: 4px 0 0; color: #666; font-size: 14px;">解析：${q.explanation}</p>`
        }
        htmlContent += `</div></div>`
      })
    } else {
      htmlContent += `<pre style="white-space: pre-wrap; font-size: 15px; line-height: 1.8;">${generatedQuestions.value}</pre>`
    }

    htmlContent += `</body></html>`
    const blob = new Blob([htmlContent], { type: 'application/msword;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${questionForm.topic || 'AI智能测评试卷'}.doc`
    a.click()
    URL.revokeObjectURL(url)
    ElMessage.success('📥 完整试卷 Word 文档已生成下载')
  }

  function questionTypeLabel(t?: string) {
    if (!t) return '通用题'
    const map: Record<string, string> = {
      single_choice: '单选题',
      multi_choice: '多选题',
      fill_blank: '填空题',
      true_false: '判断题',
      short_answer: '简答题',
    }
    return map[t] || t
  }

  function questionTypeTag(t?: string) {
    if (!t) return 'info'
    const map: Record<string, 'primary' | 'success' | 'warning' | 'danger' | 'info'> = {
      single_choice: 'primary',
      multi_choice: 'success',
      fill_blank: 'warning',
      true_false: 'info',
      short_answer: 'danger',
    }
    return map[t] || 'info'
  }

  function difficultyLabel(d?: string) {
    if (!d) return '中等'
    const map: Record<string, string> = {
      easy: '简单',
      medium: '中等',
      hard: '困难',
      challenge: '竞赛挑战级',
    }
    return map[d] || d
  }

  function difficultyTag(d?: string) {
    if (!d) return 'info'
    const map: Record<string, 'success' | 'warning' | 'danger' | 'info'> = {
      easy: 'success',
      medium: 'warning',
      hard: 'danger',
      challenge: 'danger',
    }
    return map[d] || 'info'
  }

  function formatAnswer(q: GeneratedQuestion): string {
    if (Array.isArray(q.answer)) return q.answer.join('、')
    return String(q.answer || '暂无')
  }

  function isCorrectOption(q: GeneratedQuestion, opt: string): boolean {
    if (!q.answer) return false
    const letter = opt.charAt(0).toUpperCase()
    if (Array.isArray(q.answer)) {
      return q.answer.some(a => String(a).toUpperCase() === letter)
    }
    return String(q.answer).toUpperCase() === letter
  }

  return {
    classes,
    courses,
    loadingClasses,
    selectedClassId,
    selectedCourseId,
    questionForm,
    generatedQuestions,
    parsedQuestions,
    isStructured,
    generating,
    currentHistoryId,
    historyList,
    historyLoading,
    inspirationPills,
    loadInitialData,
    onClassChange,
    applyInspiration,
    generateQuestions,
    loadHistory,
    selectHistoryItem,
    clearCanvas,
    exportToJson,
    exportToWord,
    questionTypeLabel,
    questionTypeTag,
    difficultyLabel,
    difficultyTag,
    formatAnswer,
    isCorrectOption,
  }
}
