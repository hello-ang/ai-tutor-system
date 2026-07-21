import { ref, computed } from 'vue'
import api from '@/utils/api'
import { ElMessage } from 'element-plus'
import type { User } from '@/types/api'

export interface RadarDimension {
  subject: string
  score: number
  fullMark: number
}

export interface StudentContextData {
  profile_summary?: string
  radar_dimensions?: RadarDimension[]
  streak_days?: number
  weak_points?: string
  assignment_history?: string
  [key: string]: any
}

export function useHolographicProfile() {
  const students = ref<User[]>([])
  const loading = ref(true)
  const searchQuery = ref('')

  const selectedStudent = ref<User | null>(null)
  const profileLoading = ref(false)
  const studentContext = ref<StudentContextData | null>(null)

  // 计算多维能力指标（从真实的AI接口返回中获取）
  const radarDimensions = computed<RadarDimension[]>(() => {
    if (studentContext.value && studentContext.value.radar_dimensions) {
      return studentContext.value.radar_dimensions
    }
    return []
  })

  const streakDays = computed(() => {
    if (studentContext.value && studentContext.value.streak_days !== undefined) {
      return studentContext.value.streak_days
    }
    return 0
  })

  const filteredStudents = computed(() => {
    if (!searchQuery.value.trim()) return students.value
    const q = searchQuery.value.toLowerCase().trim()
    return students.value.filter(s => {
      const name = (s.real_name || '').toLowerCase()
      const uname = (s.username || '').toLowerCase()
      const email = (s.email || '').toLowerCase()
      return name.includes(q) || uname.includes(q) || email.includes(q)
    })
  })

  async function loadStudents() {
    loading.value = true
    try {
      const res = await api.get<User[]>('/users/', { params: { role: 'student' } })
      students.value = res || []
    } catch {
      ElMessage.error('拉取学生名册失败')
    } finally {
      loading.value = false
    }
  }

  async function viewStudentProfile(student: User) {
    selectedStudent.value = student
    profileLoading.value = true
    studentContext.value = null

    try {
      const res = await api.get<StudentContextData>(`/ai-agent/student-context/${student.id}`)
      studentContext.value = res || {}
    } catch {
      ElMessage.error('加载学生画像上下文数据失败')
    } finally {
      profileLoading.value = false
    }
  }

  function textToList(text?: string | unknown): string[] {
    if (!text || typeof text !== 'string') return []
    return text.split('\n').filter(l => l.trim()).map(l => l.replace(/^[-\d.]+\s*/, '').trim())
  }

  function masteryColor(text?: string | unknown): string {
    if (!text || typeof text !== 'string') return '#94a3b8'
    const match = text.match(/掌握率(\d+)%/)
    if (!match) return '#94a3b8'
    const rate = parseInt(match[1] || '0')
    if (rate >= 80) return '#10b981'
    if (rate >= 60) return '#f59e0b'
    return '#ef4444'
  }

  function masteryRate(text?: string | unknown): number {
    if (!text || typeof text !== 'string') return 65
    const match = text.match(/掌握率(\d+)%/)
    if (!match) return 65
    return parseInt(match[1] || '65')
  }

  return {
    students,
    loading,
    searchQuery,
    filteredStudents,
    selectedStudent,
    profileLoading,
    studentContext,
    radarDimensions,
    streakDays,
    loadStudents,
    viewStudentProfile,
    textToList,
    masteryColor,
    masteryRate,
  }
}
