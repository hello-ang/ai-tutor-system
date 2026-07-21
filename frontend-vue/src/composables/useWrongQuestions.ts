import { ref, computed } from 'vue'
import api from '@/utils/api'
import { ElMessage } from 'element-plus'
import type { WrongQuestion, ResponseModel } from '@/types/api'

export interface AIChatResponse {
  response: string
}

export function useWrongQuestions() {
  const questions = ref<WrongQuestion[]>([])
  const loading = ref(true)
  const analyzingId = ref<number | string | null>(null)
  const activeFilter = ref<'all' | 'unmastered' | 'mastered'>('unmastered')
  const selectedSubject = ref<string>('all')

  const subjectsList = computed(() => {
    const list = questions.value.map(q => q.knowledge_point || '未归类中心').filter(Boolean)
    return ['all', ...Array.from(new Set(list))]
  })

  const filteredQuestions = computed(() => {
    return questions.value.filter(q => {
      if (activeFilter.value === 'unmastered' && q.mastered) return false
      if (activeFilter.value === 'mastered' && !q.mastered) return false
      if (selectedSubject.value !== 'all' && (q.knowledge_point || '未归类中心') !== selectedSubject.value) return false
      return true
    })
  })

  async function loadQuestions() {
    loading.value = true
    try {
      const res = await api.get('/wrong-questions/') as ResponseModel<WrongQuestion[]> | WrongQuestion[]
      questions.value = (res as ResponseModel<WrongQuestion[]>).data || (res as WrongQuestion[]) || []
    } catch {
      ElMessage.error('获取错题记录异常，请确认网络连接')
    } finally {
      loading.value = false
    }
  }

  function difficultyBadge(level?: string | null) {
    if (!level) return { text: '标准评估', color: '#968A7C', bg: '#F4EFEA' }
    const map: Record<string, { text: string; color: string; bg: string }> = {
      easy: { text: '基础适应级', color: '#00C49F', bg: '#E6F8F3' },
      medium: { text: '进阶特训级', color: '#FF8A00', bg: '#FFF3E6' },
      hard: { text: '高阶重难级', color: '#FF5252', bg: '#FFEBEE' }
    }
    return map[level] || { text: level, color: '#968A7C', bg: '#F4EFEA' }
  }

  async function analyzeQuestion(question: WrongQuestion) {
    if (!question.id) return
    analyzingId.value = question.id
    try {
      const res = await api.post('/ai-agent/chat', {
        message: `请作为数字媒体学院（计算机学院） AI 智能导师，严格苏格拉底式剖析这道错题的【核心错因归类】（概念混淆/反向传播计算疏漏/逻辑理解偏差/边界条件缺失等）并给出循序渐进的启发点拨：\n题目：${question.question_content || ''}\n学生原本作答：${question.student_answer || '未作答/空白'}\n正确答案：${question.correct_answer || ''}\n所属知识图谱：${question.knowledge_point || '通用大纲'}`,
        conversation_id: `wrong-diag-${question.id}`,
      }) as ResponseModel<AIChatResponse> | AIChatResponse
      const data = (res as ResponseModel<AIChatResponse>).data || (res as AIChatResponse)
      question.ai_analysis = data.response || '智能诊断模型当前响应延迟'
      ElMessage.success('苏格拉底错因 AI 诊断剖析已生成！')
    } catch {
      ElMessage.error('AI 错题推导调用遇到阻碍')
    } finally {
      analyzingId.value = null
    }
  }

  async function toggleMastered(question: WrongQuestion) {
    if (!question.id) return
    try {
      await api.put(`/wrong-questions/${question.id}/master`, { mastered: !question.mastered })
      question.mastered = !question.mastered
      ElMessage.success(question.mastered ? '该错题已点亮为【已攻克掌握】✨' : '该错题已重置回【专项突破强化区】')
    } catch {
      ElMessage.error('错题状态转换失败')
    }
  }

  return {
    questions,
    loading,
    analyzingId,
    activeFilter,
    selectedSubject,
    subjectsList,
    filteredQuestions,
    loadQuestions,
    difficultyBadge,
    analyzeQuestion,
    toggleMastered
  }
}
