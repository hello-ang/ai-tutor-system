<script setup lang="ts">
import api from '@/utils/api'
import { ElMessage } from 'element-plus'
import MdRender from '@/components/MdRender.vue'
import type { ResponseModel } from '@/types/api'

interface ReportHistoryItem {
  id?: number
  title: string
  report_content: string
  created_at: string
}

interface ReportGenerateResult {
  report: string
}

const loading = ref(false)
const report = ref('')
const reportType = ref('weekly')

// 历史记录
const historyVisible = ref(false)
const historyLoading = ref(false)
const historyList = ref<ReportHistoryItem[]>([])

async function generateReport() {
  loading.value = true
  report.value = ''
  try {
    const res = await api.post('/ai-agent/report', {
      report_type: reportType.value,
    }) as ResponseModel<ReportGenerateResult> | ReportGenerateResult
    const data = (res as ResponseModel<ReportGenerateResult>).data || (res as ReportGenerateResult)
    report.value = data.report || '生成失败'
    ElMessage.success('报告已保存')
  } catch {
    ElMessage.error('报告生成失败')
  } finally {
    loading.value = false
  }
}

async function loadHistory() {
  historyVisible.value = true
  historyLoading.value = true
  try {
    const res = await api.get('/ai-agent/report-history') as ResponseModel<ReportHistoryItem[]>
    historyList.value = res.data || []
  } catch {
    historyList.value = []
  } finally {
    historyLoading.value = false
  }
}

function viewHistory(item: ReportHistoryItem) {
  report.value = item.report_content
  historyVisible.value = false
}
</script>

<template>
  <div>
    <div class="page-header">
      <h2>学习报告</h2>
      <el-button @click="loadHistory"><el-icon><Clock /></el-icon> 历史报告</el-button>
    </div>

    <el-card>
      <div class="report-config">
        <el-radio-group v-model="reportType">
          <el-radio-button value="weekly">周报</el-radio-button>
          <el-radio-button value="monthly">月报</el-radio-button>
        </el-radio-group>
        <el-button type="primary" :loading="loading" @click="generateReport" style="margin-left: 16px">
          <el-icon><Document /></el-icon> 生成报告
        </el-button>
      </div>

      <el-divider />

      <div v-if="report">
        <el-tag type="success" size="small" style="margin-bottom: 12px">已保存到历史</el-tag>
        <div class="report-content">
          <MdRender :content="report" />
        </div>
      </div>
      <el-empty v-else description="点击上方按钮生成学习报告" />
    </el-card>

    <!-- 历史记录抽屉 -->
    <el-drawer v-model="historyVisible" title="历史报告" size="500px">
      <el-table :data="historyList" v-loading="historyLoading" @row-click="viewHistory" highlight-current-row>
        <el-table-column prop="title" label="报告标题" min-width="180" />
        <el-table-column label="时间" width="120">
          <template #default="{ row }">
            {{ row.created_at?.substring(0, 10) }}
          </template>
        </el-table-column>
      </el-table>
      <div v-if="!historyLoading && historyList.length === 0" style="text-align: center; padding: 40px; color: #909399">
        暂无历史报告
      </div>
    </el-drawer>
  </div>
</template>

<style scoped>
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.page-header h2 { margin: 0; }
.report-config { display: flex; align-items: center; }
.report-content { padding: 16px; }
.report-text { font-size: 14px; line-height: 1.8; white-space: pre-wrap; color: #303133; }
</style>
