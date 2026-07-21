<script setup lang="ts">
import api from '@/utils/api'
import { ElMessage, ElMessageBox } from 'element-plus'
import MdRender from '@/components/MdRender.vue'
import type { ClassInfo } from '@/types/api'

interface ReportListItem {
  id: number
  created_at: string
  title?: string
  report_type?: string
  report_content?: string
  class_id?: number
  updated_at?: string
}

interface ReportListResponse {
  success: boolean
  data: ReportListItem[]
  total: number
  page: number
  page_size: number
}

interface ReportDetailResponse {
  success: boolean
  data: {
    id: number
    created_at: string
    title?: string
    report_type?: string
    report_content?: string
    class_id?: number
    input_params?: string
  }
}

const loading = ref(false)
const reports = ref<ReportListItem[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)

// 筛选
const filterClass = ref<number | null>(null)
const filterType = ref('')
const filterKeyword = ref('')
const classes = ref<ClassInfo[]>([])

// 详情
const detailVisible = ref(false)
const detailData = ref<ReportDetailResponse['data'] | null>(null)

onMounted(async () => {
  await Promise.all([loadReports(), loadClasses()])
})

async function loadClasses() {
  try {
    const res = await api.get<ClassInfo[]>('/classes/')
    classes.value = res || []
  } catch {}
}

async function loadReports() {
  loading.value = true
  try {
    const params: Record<string, unknown> = { page: page.value, page_size: pageSize.value }
    if (filterClass.value) params.class_id = filterClass.value
    if (filterType.value) params.report_type = filterType.value
    if (filterKeyword.value) params.keyword = filterKeyword.value

    const res = await api.get<ReportListResponse>('/teacher-tools/reports', { params })
    reports.value = res.data || []
    total.value = res.total || 0
  } catch {
    reports.value = []
  } finally {
    loading.value = false
  }
}

function handlePageChange(p: number) {
  page.value = p
  loadReports()
}

async function viewDetail(row: ReportListItem) {
  try {
    const res = await api.get<ReportDetailResponse>(`/teacher-tools/reports/${row.id}`)
    detailData.value = res.data
    detailVisible.value = true
  } catch {
    ElMessage.error('获取详情失败')
  }
}

async function deleteReport(row: ReportListItem) {
  try {
    await ElMessageBox.confirm(`确定删除「${row.title}」？`, '确认删除', { type: 'warning' })
    await api.delete(`/teacher-tools/reports/${row.id}`)
    ElMessage.success('已删除')
    await loadReports()
  } catch {}
}

async function exportReport(row: ReportListItem) {
  try {
    const res = await api.get<Blob>(`/teacher-tools/reports/${row.id}/export`, { responseType: 'blob' })
    const url = URL.createObjectURL(res)
    const a = document.createElement('a')
    a.href = url
    a.download = `${row.title || '报告'}.docx`
    a.click()
    URL.revokeObjectURL(url)
  } catch {
    ElMessage.error('导出失败')
  }
}

function typeLabel(type?: string) {
  if (!type) return '-'
  const map: Record<string, string> = {
    class_analysis: '班级学情分析',
    learning_report: '学习报告',
    diagnosis: '学习诊断',
  }
  return map[type] || type
}

function typeTag(type?: string) {
  if (!type) return 'info'
  const map: Record<string, 'warning' | 'success' | 'danger'> = {
    class_analysis: 'warning',
    learning_report: 'success',
    diagnosis: 'danger',
  }
  return map[type] || 'info'
}

function onFilter() {
  page.value = 1
  loadReports()
}
</script>

<template>
  <div>
    <div class="page-header">
      <h2>分析报告</h2>
      <el-tag type="info">共 {{ total }} 份</el-tag>
    </div>

    <!-- 筛选栏 -->
    <el-card style="margin-bottom: 16px">
      <div style="display: flex; gap: 12px; flex-wrap: wrap; align-items: center">
        <el-select v-model="filterClass" placeholder="班级" clearable @change="onFilter" style="width: 160px">
          <el-option v-for="c in classes" :key="c.id" :label="c.class_name" :value="c.id" />
        </el-select>
        <el-select v-model="filterType" placeholder="报告类型" clearable @change="onFilter" style="width: 160px">
          <el-option label="班级学情分析" value="class_analysis" />
          <el-option label="学习报告" value="learning_report" />
          <el-option label="学习诊断" value="diagnosis" />
        </el-select>
        <el-input v-model="filterKeyword" placeholder="搜索标题..." clearable @keyup.enter="onFilter" style="width: 200px" />
        <el-button @click="onFilter">搜索</el-button>
      </div>
    </el-card>

    <!-- 列表 -->
    <el-card>
      <el-table :data="reports" v-loading="loading" stripe>
        <el-table-column prop="title" label="报告标题" min-width="220" />
        <el-table-column label="类型" width="140">
          <template #default="{ row }">
            <el-tag :type="typeTag(row.report_type)" size="small">{{ typeLabel(row.report_type) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="创建时间" width="170">
          <template #default="{ row }">{{ row.created_at?.replace('T', ' ').substring(0, 19) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link size="small" @click="viewDetail(row as ReportListItem)">查看</el-button>
            <el-button type="success" link size="small" @click="exportReport(row as ReportListItem)">导出</el-button>
            <el-button type="danger" link size="small" @click="deleteReport(row as ReportListItem)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div style="display: flex; justify-content: center; margin-top: 16px">
        <el-pagination
          v-if="total > pageSize"
          :current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="prev, pager, next"
          @current-change="handlePageChange"
        />
      </div>
    </el-card>

    <!-- 详情抽屉 -->
    <el-drawer v-model="detailVisible" :title="detailData?.title" size="650px">
      <div v-if="detailData">
        <el-descriptions :column="2" border size="small" style="margin-bottom: 16px">
          <el-descriptions-item label="报告类型">
            <el-tag :type="typeTag(detailData.report_type)" size="small">{{ typeLabel(detailData.report_type) }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="创建时间">{{ detailData.created_at?.replace('T', ' ').substring(0, 19) }}</el-descriptions-item>
        </el-descriptions>
        <h4 style="margin: 0 0 8px; color: #409eff">报告内容</h4>
        <div class="content-box"><MdRender :content="detailData.report_content || ''" /></div>
      </div>
    </el-drawer>
  </div>
</template>

<style scoped>
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }
.page-header h2 { margin: 0; }
.content-box {
  padding: 16px;
  background: #f5f7fa;
  border-radius: 8px;
  font-size: 14px;
  line-height: 1.8;
  white-space: pre-wrap;
  color: #303133;
}
</style>
