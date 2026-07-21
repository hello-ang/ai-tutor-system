<script setup lang="ts">
import { useAuthStore } from '@/stores/auth'
import api from '@/utils/api'
import type { Assignment, ClassInfo } from '@/types/api'

const authStore = useAuthStore()

const stats = reactive({
  classes: 0,
  students: 0,
  assignments: 0,
  pendingGrading: 0,
})

const aiTools = [
  { path: '/teacher/ai-questions', icon: 'MagicStick', color: '#409eff', title: 'AI 出题', desc: '根据学情智能生成题目' },
  { path: '/teacher/ai-analysis', icon: 'DataAnalysis', color: '#67c23a', title: '学情分析', desc: 'AI 自动分析班级薄弱点' },
  { path: '/teacher/assignments', icon: 'Edit', color: '#e6a23c', title: '智能批改', desc: 'AI 批改 + 个性化反馈' },
  { path: '/teacher/ai-lesson', icon: 'Document', color: '#909399', title: '教案生成', desc: 'AI 根据学情生成教案' },
]

const loading = ref(true)
const alerts = ref<Array<{ message: string; level?: string; [key: string]: any }>>([])
const alertsLoading = ref(false)

onMounted(async () => {
  loadAlerts()
  loadStats()
})

async function loadAlerts() {
  alertsLoading.value = true
  try {
    const res = await api.get<Array<{ message: string; level?: string; [key: string]: any }>>('/ai-agent/alerts')
    alerts.value = res || []
  } catch {
    alerts.value = []
  } finally {
    alertsLoading.value = false
  }
}

async function loadStats() {
  loading.value = true
  try {
    const [classesRes, assignmentsRes, statsRes] = await Promise.allSettled([
      api.get<ClassInfo[]>('/classes/'),
      api.get<Assignment[]>('/assignments/'),
      api.get<{ total_submissions?: number; graded_submissions?: number }>('/assignments/statistics'),
    ])

    if (classesRes.status === 'fulfilled') {
      const list = classesRes.value || []
      stats.classes = list.length
      stats.students = list.reduce((sum: number, c: ClassInfo) => sum + (c.student_count || 0), 0)
    }

    if (assignmentsRes.status === 'fulfilled') {
      const list = assignmentsRes.value || []
      stats.assignments = list.length
    }

    if (statsRes.status === 'fulfilled') {
      const data = statsRes.value || {}
      stats.pendingGrading = (data.total_submissions || 0) - (data.graded_submissions || 0)
    }
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="dashboard">
    <h2>教师工作台</h2>

    <el-row :gutter="20" class="stat-cards">
      <el-col :span="6">
        <el-card shadow="hover">
          <el-statistic title="我的班级" :value="stats.classes">
            <template #prefix><el-icon color="#409eff"><User /></el-icon></template>
          </el-statistic>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover">
          <el-statistic title="学生总数" :value="stats.students">
            <template #prefix><el-icon color="#67c23a"><UserFilled /></el-icon></template>
          </el-statistic>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover">
          <el-statistic title="作业总数" :value="stats.assignments">
            <template #prefix><el-icon color="#e6a23c"><Edit /></el-icon></template>
          </el-statistic>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover">
          <el-statistic title="待批改" :value="stats.pendingGrading">
            <template #prefix><el-icon color="#f56c6c"><Clock /></el-icon></template>
          </el-statistic>
        </el-card>
      </el-col>
    </el-row>

    <h3 style="margin: 24px 0 16px">智能提醒</h3>
    <el-card v-loading="alertsLoading" style="margin-bottom: 20px">
      <div v-if="alerts.length === 0 && !alertsLoading" style="color: #909399; text-align: center; padding: 16px">
        暂无提醒，一切正常
      </div>
      <div v-for="(alert, i) in alerts" :key="i" class="alert-item">
        <el-alert
          :type="alert.level === 'danger' ? 'error' : 'warning'"
          :title="alert.message"
          show-icon
          :closable="false"
          style="margin-bottom: 8px"
        />
      </div>
    </el-card>

    <h3 style="margin: 24px 0 16px">AI 教学助手</h3>
    <el-row :gutter="16">
      <el-col :span="6" v-for="item in aiTools" :key="item.path">
        <el-card shadow="hover" class="quick-card" @click="$router.push(item.path)">
          <el-icon :size="36" :color="item.color"><component :is="item.icon" /></el-icon>
          <div class="quick-title">{{ item.title }}</div>
          <div class="quick-desc">{{ item.desc }}</div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<style scoped lang="scss">
.dashboard {
  h2 { margin: 0 0 20px; color: #303133; }
}

.stat-cards { margin-bottom: 20px; }

.quick-card {
  text-align: center;
  cursor: pointer;
  transition: transform 0.2s;
  &:hover { transform: translateY(-4px); }
  .quick-title { font-size: 16px; font-weight: 600; margin: 12px 0 4px; color: #303133; }
  .quick-desc { font-size: 12px; color: #909399; }
}
</style>
