import { ref, reactive, onMounted } from 'vue'
import api from '@/utils/api'
import type { Assignment, WrongQuestion } from '@/types/api'

/** 学习进度数据（仪表盘） */
interface DashboardData {
  weekly_trends?: WeeklyTrend[]
  knowledge_mastery?: KnowledgeMastery[]
  total_submissions?: number
  successful_submissions?: number
  [key: string]: unknown
}

/** 周趋势 */
interface WeeklyTrend {
  week_start: string
  assignments_submitted: number
  wrong_questions_added: number
  ai_interactions: number
}

/** 知识点掌握率 */
interface KnowledgeMastery {
  knowledge_point: string
  mastery_rate: number
}

export function useStudentDashboard() {
  const loading = ref(true)

  const stats = reactive({
    assignments: { total: 0, pending: 0, submitted: 0 },
    practice: { total: 0, correct: 0 },
    wrongQuestions: { total: 0, mastered: 0 },
  })

  const upcomingAssignments = ref<Assignment[]>([])
  const trendOption = ref<Record<string, unknown> | null>(null)
  const radarOption = ref<Record<string, unknown> | null>(null)

  function buildTrendChart(data: DashboardData) {
    const weekly = data.weekly_trends || []
    if (weekly.length === 0) return

    trendOption.value = {
      tooltip: { 
        trigger: 'axis',
        backgroundColor: 'rgba(255, 255, 255, 0.95)',
        borderColor: '#FF8A00',
        textStyle: { color: '#2C241B' }
      },
      legend: { 
        data: ['作业完成', '错题录入', 'AI 辅导互动'], 
        bottom: 0,
        textStyle: { color: '#594D41' }
      },
      grid: { left: 40, right: 20, top: 20, bottom: 44 },
      xAxis: {
        type: 'category',
        data: weekly.map((w: WeeklyTrend) => w.week_start.substring(5)),
        axisLine: { lineStyle: { color: 'rgba(255, 176, 58, 0.4)' } },
        axisLabel: { color: '#594D41' }
      },
      yAxis: { 
        type: 'value', 
        minInterval: 1,
        splitLine: { lineStyle: { color: 'rgba(255, 176, 58, 0.15)', type: 'dashed' } },
        axisLabel: { color: '#594D41' }
      },
      series: [
        { 
          name: '作业完成', 
          type: 'line', 
          data: weekly.map((w: WeeklyTrend) => w.assignments_submitted),
          smooth: true,
          itemStyle: { color: '#FF8A00' },
          areaStyle: {
            color: {
              type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
              colorStops: [
                { offset: 0, color: 'rgba(255, 138, 0, 0.35)' },
                { offset: 1, color: 'rgba(255, 138, 0, 0)' }
              ]
            }
          }
        },
        { 
          name: '错题录入', 
          type: 'line', 
          data: weekly.map((w: WeeklyTrend) => w.wrong_questions_added),
          smooth: true,
          itemStyle: { color: '#FFB03A' }
        },
        { 
          name: 'AI 辅导互动', 
          type: 'line', 
          data: weekly.map((w: WeeklyTrend) => w.ai_interactions),
          smooth: true,
          itemStyle: { color: '#00C49F' }
        },
      ],
    }
  }

  function buildRadarChart(data: DashboardData) {
    const km = data.knowledge_mastery || []
    if (km.length === 0) return

    const top = km.slice(0, 6)
    radarOption.value = {
      tooltip: {
        backgroundColor: 'rgba(255, 255, 255, 0.95)',
        borderColor: '#FF8A00',
        textStyle: { color: '#2C241B' }
      },
      radar: {
        indicator: top.map((k: KnowledgeMastery) => ({ name: k.knowledge_point, max: 100 })),
        radius: '62%',
        splitArea: {
          areaStyle: {
            color: ['rgba(255, 243, 230, 0.4)', 'rgba(255, 251, 247, 0.8)']
          }
        },
        axisLine: { lineStyle: { color: 'rgba(255, 176, 58, 0.4)' } },
        splitLine: { lineStyle: { color: 'rgba(255, 176, 58, 0.4)' } }
      },
      series: [
        {
          type: 'radar',
          data: [
            {
              value: top.map((k: KnowledgeMastery) => k.mastery_rate),
              name: '知识掌握率 (%)',
              itemStyle: { color: '#FF8A00' },
              areaStyle: { color: 'rgba(255, 138, 0, 0.28)' },
              lineStyle: { width: 2, color: '#FF8A00' }
            },
          ],
        },
      ],
    }
  }

  async function refreshDashboard() {
    loading.value = true
    try {
      const [assignmentsRes, wrongRes, codingRes, progressRes] = await Promise.allSettled([
        api.get<Assignment[] | { data: Assignment[] } | { data?: Assignment[] }>('/assignments/my-assignments'),
        api.get<WrongQuestion[] | { data: WrongQuestion[] } | { data?: WrongQuestion[] }>('/wrong-questions/'),
        api.get<{ total_submissions?: number; successful_submissions?: number } | { data?: { total_submissions?: number; successful_submissions?: number } }>('/coding/stats'),
        api.get<DashboardData | { data: DashboardData } | { data?: DashboardData }>('/learning-analytics/student-progress', { params: { days: 30 } }),
      ])

      if (assignmentsRes.status === 'fulfilled') {
        const value = assignmentsRes.value as { data?: Assignment[] } | Assignment[]
        const list: Assignment[] = Array.isArray(value) ? value : (value?.data || [])
        stats.assignments.total = list.length
        stats.assignments.pending = list.filter((a: Assignment) => a.status === 'pending').length
        stats.assignments.submitted = list.filter((a: Assignment) => a.status === 'submitted' || a.status === 'graded').length

        // 计算即将到期的作业（3天内）
        const now = new Date()
        const threeDays = new Date(now.getTime() + 3 * 24 * 60 * 60 * 1000)
        upcomingAssignments.value = list
          .filter((a: Assignment) => a.status === 'pending' && a.due_date && new Date(a.due_date) <= threeDays)
          .sort((a: Assignment, b: Assignment) => new Date(a.due_date as string).getTime() - new Date(b.due_date as string).getTime())
          .slice(0, 5)
      }

      if (wrongRes.status === 'fulfilled') {
        const value = wrongRes.value as { data?: WrongQuestion[] } | WrongQuestion[]
        const list: WrongQuestion[] = Array.isArray(value) ? value : (value?.data || [])
        stats.wrongQuestions.total = list.length
        stats.wrongQuestions.mastered = list.filter((q: WrongQuestion) => q.mastered).length
      }

      if (codingRes.status === 'fulfilled') {
        type CodingStats = { total_submissions?: number; successful_submissions?: number }
        const value = codingRes.value as any
        const data: CodingStats = (value && typeof value === 'object' && 'data' in value && value.data) ? value.data : (value as CodingStats || {})
        stats.practice.total = data?.total_submissions || 0
        stats.practice.correct = data?.successful_submissions || 0
      }

      if (progressRes.status === 'fulfilled') {
        const value = progressRes.value as any
        const data: DashboardData = (value && typeof value === 'object' && 'data' in value && value.data) ? value.data : (value as DashboardData || {} as DashboardData)
        buildTrendChart(data)
        buildRadarChart(data)
      }
    } finally {
      loading.value = false
    }
  }

  onMounted(() => {
    refreshDashboard()
  })

  return {
    loading,
    stats,
    upcomingAssignments,
    trendOption,
    radarOption,
    refreshDashboard
  }
}
