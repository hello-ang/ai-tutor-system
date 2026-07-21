<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useTeacherAiTools } from '@/composables/useTeacherAiTools'
import MdRender from '@/components/MdRender.vue'
import { ElMessage } from 'element-plus'
import { DataAnalysis, TrendCharts, WarningFilled, MagicStick, DocumentCopy, Download, Clock } from '@element-plus/icons-vue'
import type { ReportHistoryItem } from '@/composables/useTeacherAiTools'

const {
  classes,
  loadingClasses,
  analyzing,
  selectedAnalysisClassId,
  analysisResult,
  reportHistory,
  reportHistoryLoading,
  analysisDimensions,
  loadInitialData,
  generateClassAnalysis,
  loadReportHistory,
} = useTeacherAiTools()

const historyDrawerVisible = ref(false)

// 顶部 KPI：当前后端暂无对应聚合接口，先以占位符呈现，避免硬编码假数据误导教师
// TODO: 第二波接入真实学情聚合 API 后填充
const kpiInteraction = ref('—')      // 全院教学互动活跃度
const kpiPassRate = ref('—')         // 班级作业/实训平均达标率
const kpiWarningCount = ref('—')     // AI 智能预警待关注学生数

onMounted(async () => {
  await loadInitialData()
  if (classes.value.length > 0 && !selectedAnalysisClassId.value) {
    const first = classes.value[0]
    if (first && first.id) selectedAnalysisClassId.value = first.id
  }
})

async function handleOpenHistory() {
  historyDrawerVisible.value = true
  await loadReportHistory()
}

function handleSelectHistoryItem(item: ReportHistoryItem) {
  analysisResult.value = item.report_content || ''
  historyDrawerVisible.value = false
  ElMessage.success(`已载入历史诊断记录：${item.title || item.created_at}`)
}

function copyAnalysisResult() {
  if (!analysisResult.value) return
  navigator.clipboard.writeText(analysisResult.value).then(() => {
    ElMessage.success('学情图谱诊断结果已复制')
  })
}

function exportAnalysisReport() {
  if (!analysisResult.value) return
  const blob = new Blob([analysisResult.value], { type: 'text/markdown;charset=utf-8' })
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `学情全息分析图谱_${new Date().toLocaleDateString('zh-CN').replace(/\//g, '-')}.md`
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  window.URL.revokeObjectURL(url)
  ElMessage.success('学情诊断报告开始导出')
}
</script>

<template>
  <div class="ai-analysis-container">
    <!-- 顶部核心 KPI 导航与统计雷达 (流体自适应便当盒) -->
    <div class="kpi-bento-grid">
      <div class="kpi-card orange-glow">
        <div class="kpi-icon-box">
          <el-icon><TrendCharts /></el-icon>
        </div>
        <div class="kpi-info">
          <span class="kpi-label">全院教学互动活跃度</span>
          <div class="kpi-num-row">
            <span class="kpi-value">{{ kpiInteraction }}</span>
            <span class="kpi-badge text-gray-400 font-normal text-xs">数据接入中</span>
          </div>
        </div>
      </div>

      <div class="kpi-card apricot-glow">
        <div class="kpi-icon-box">
          <el-icon><DataAnalysis /></el-icon>
        </div>
        <div class="kpi-info">
          <span class="kpi-label">班级作业/实训平均达标率</span>
          <div class="kpi-num-row">
            <span class="kpi-value">{{ kpiPassRate }}</span>
            <span class="kpi-badge text-gray-400 font-normal text-xs">数据接入中</span>
          </div>
        </div>
      </div>

      <div class="kpi-card alert-glow">
        <div class="kpi-icon-box alert-icon">
          <el-icon><WarningFilled /></el-icon>
        </div>
        <div class="kpi-info">
          <span class="kpi-label">AI 智能预警待关注学生</span>
          <div class="kpi-num-row">
            <span class="kpi-value text-gray-400">{{ kpiWarningCount }}</span>
            <span class="kpi-badge text-gray-400 font-normal text-xs">数据接入中</span>
          </div>
        </div>
      </div>
    </div>

    <!-- 中部：多维学情诊断控制台卡片 -->
    <div class="bento-card control-panel">
      <div class="panel-top">
        <div class="title-row">
          <el-icon class="text-orange-500 text-2xl"><MagicStick /></el-icon>
          <div>
            <h3>AI 全息多维诊断控制台</h3>
            <p class="text-xs text-gray-400 mt-1">深度聚合班级作业提交、实训测评与高频错题数据，构建立体的学情图谱</p>
          </div>
        </div>
        <el-button type="warning" plain round :icon="Clock" @click="handleOpenHistory">
          历史诊断档案库
        </el-button>
      </div>

      <div class="panel-form-bar">
        <div class="form-col">
          <label class="form-label">选择诊断目标班级</label>
          <el-select
            v-model="selectedAnalysisClassId"
            :loading="loadingClasses"
            placeholder="选择目标班级（不选则综合分析全院）"
            clearable
            size="large"
            class="class-select"
          >
            <el-option v-for="c in classes" :key="c.id" :label="`${c.class_name} (${c.student_count || 0}名学生)`" :value="c.id" />
          </el-select>
        </div>

        <div class="form-col flex-1">
          <label class="form-label">AI 深度分析维度勾选 <span>(自适应归因算法)</span></label>
          <div class="dimensions-pills">
            <el-checkbox v-model="analysisDimensions.knowledge" label="知识点掌握全景度" border size="large" />
            <el-checkbox v-model="analysisDimensions.errorBreakdown" label="高频易错归因分析" border size="large" />
            <el-checkbox v-model="analysisDimensions.teachingStrategy" label="智能排课与改进建议" border size="large" />
            <el-checkbox v-model="analysisDimensions.studentWarning" label="学困生精准追踪提示" border size="large" />
          </div>
        </div>

        <div class="form-col justify-end">
          <el-button
            type="warning"
            size="large"
            :loading="analyzing"
            class="analyze-btn"
            @click="generateClassAnalysis"
          >
            <el-icon class="mr-1"><MagicStick /></el-icon>
            {{ analyzing ? 'AI 正在推理学情图谱...' : '✨ 立即启动 AI 班级学情全息分析' }}
          </el-button>
        </div>
      </div>
    </div>

    <!-- 底部：全息诊断报告呈现卡片 -->
    <div class="bento-card report-panel">
      <div class="report-header">
        <div class="header-left">
          <span class="report-tag">AI DIAGNOSTICS REPORT</span>
          <h4>智能学情多维深度诊断与策略建议</h4>
        </div>
        <div v-if="analysisResult" class="header-actions">
          <el-button size="small" type="primary" plain :icon="DocumentCopy" @click="copyAnalysisResult">
            复制报告
          </el-button>
          <el-button size="small" type="success" plain :icon="Download" @click="exportAnalysisReport">
            导出 MD / 打印
          </el-button>
        </div>
      </div>

      <div class="report-body">
        <div v-if="!analysisResult && !analyzing" class="empty-report">
          <div class="empty-icon-circle">
            <el-icon><DataAnalysis /></el-icon>
          </div>
          <h4>准备开始诊断班级学情</h4>
          <p>请在上方选择您感兴趣的班级与分析维度，点击启动分析后，AI 将基于学生日常互动、编程测评及错题分布给出一份专业级全息教学评估建议。</p>
        </div>

        <div v-else-if="analyzing" class="loading-report">
          <div class="spinner-radar"></div>
          <p class="mt-4 text-orange-600 font-bold text-base">正在扫描班级测评数据库，生成多维指标雷达分析报告...</p>
        </div>

        <div v-else class="markdown-report-area animate-fade">
          <MdRender :content="analysisResult" class="custom-report-render" />
        </div>
      </div>
    </div>

    <!-- 历史报告抽屉 -->
    <el-drawer
      v-model="historyDrawerVisible"
      title="📊 历史学情全息诊断库"
      size="520px"
      append-to-body
    >
      <div v-loading="reportHistoryLoading" class="history-list-box">
        <div v-if="!reportHistoryLoading && reportHistory.length === 0" class="empty-history">
          <el-empty description="暂无历史分析记录归档" />
        </div>
        <div
          v-for="item in reportHistory"
          :key="item.id"
          class="history-card"
          @click="handleSelectHistoryItem(item)"
        >
          <div class="history-top">
            <h5 class="font-bold text-slate-700">{{ item.title || '班级全能学情评估' }}</h5>
            <el-tag size="small" type="warning" effect="plain">{{ item.created_at?.substring(0, 10) }}</el-tag>
          </div>
          <p class="history-excerpt">
            {{ (item.report_content || '').replace(/#/g, '').substring(0, 100) }}...
          </p>
          <div class="history-bottom">
            <span class="text-xs text-orange-500 font-medium">点击自动载入报告沙盒 &rarr;</span>
          </div>
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<style scoped lang="scss">
.ai-analysis-container {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

/* 顶部便当 KPI 区域 */
.kpi-bento-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 16px;
}

.kpi-card {
  background: #ffffff;
  padding: 18px 22px;
  border-radius: 16px;
  border: 1px solid #ffeedb;
  display: flex;
  align-items: center;
  gap: 16px;
  box-shadow: 0 4px 14px rgba(255, 159, 67, 0.05);
  transition: all 0.3s ease;

  &:hover {
    transform: translateY(-3px);
    box-shadow: 0 8px 24px rgba(255, 159, 67, 0.12);
  }

  .kpi-icon-box {
    width: 54px;
    height: 54px;
    border-radius: 14px;
    background: #fff5eb;
    color: #ff9f43;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 26px;

    &.alert-icon {
      background: #fef2f2;
      color: #ef4444;
    }
  }

  .kpi-info {
    display: flex;
    flex-direction: column;
    gap: 4px;

    .kpi-label {
      font-size: 13.5px;
      color: #64748b;
      font-weight: 500;
    }

    .kpi-num-row {
      display: flex;
      align-items: baseline;
      gap: 10px;

      .kpi-value {
        font-size: 24px;
        font-weight: 800;
        color: #1e293b;
      }
    }
  }
}

.bento-card {
  background: #ffffff;
  border-radius: 18px;
  border: 1px solid #ffeedb;
  box-shadow: 0 6px 20px rgba(255, 159, 67, 0.06);
  overflow: hidden;
}

/* 控制台卡片 */
.control-panel {
  padding: 22px 26px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.panel-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  border-bottom: 1px dashed #ffe8cc;
  padding-bottom: 16px;

  .title-row {
    display: flex;
    align-items: center;
    gap: 12px;

    h3 {
      margin: 0;
      font-size: 18px;
      font-weight: 700;
      color: #1e293b;
    }
  }
}

.panel-form-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 20px;
  align-items: flex-end;
}

.form-col {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.form-label {
  font-size: 14px;
  font-weight: 600;
  color: #334155;

  span {
    font-weight: 400;
    font-size: 12px;
    color: #94a3b8;
  }
}

.class-select {
  width: 280px;
}

.dimensions-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.analyze-btn {
  height: 48px;
  padding: 0 28px;
  border-radius: 12px;
  font-size: 15px;
  font-weight: 700;
  background: linear-gradient(135deg, #ff9f43 0%, #ff7a18 100%);
  border: none;
  color: #fff;
  box-shadow: 0 6px 16px rgba(255, 122, 24, 0.28);
  transition: all 0.3s;

  &:hover {
    transform: translateY(-2px);
    box-shadow: 0 8px 22px rgba(255, 122, 24, 0.38);
    background: linear-gradient(135deg, #ffa853 0%, #ff8328 100%);
  }
}

/* 底部报告区 */
.report-panel {
  min-height: 480px;
  display: flex;
  flex-direction: column;
}

.report-header {
  padding: 18px 26px;
  background: linear-gradient(135deg, #fffaf5 0%, #fff4e6 100%);
  border-bottom: 1px solid #ffe8cc;
  display: flex;
  justify-content: space-between;
  align-items: center;

  .header-left {
    display: flex;
    flex-direction: column;
    gap: 4px;

    .report-tag {
      font-size: 11px;
      font-weight: 800;
      letter-spacing: 1px;
      color: #ff9f43;
    }

    h4 {
      margin: 0;
      font-size: 16px;
      font-weight: 700;
      color: #1e293b;
    }
  }
}

.report-body {
  padding: 26px;
  flex: 1;
  display: flex;
  flex-direction: column;
}

.empty-report {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 40px 20px;
  color: #94a3b8;

  .empty-icon-circle {
    width: 76px;
    height: 76px;
    border-radius: 50%;
    background: #fff5eb;
    color: #ff9f43;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 36px;
    margin-bottom: 18px;
  }

  h4 {
    font-size: 18px;
    font-weight: 600;
    color: #475569;
    margin: 0 0 10px 0;
  }

  p {
    font-size: 14px;
    max-width: 440px;
    line-height: 1.6;
    margin: 0;
  }
}

.loading-report {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 70px 0;

  .spinner-radar {
    width: 54px;
    height: 54px;
    border: 4px solid #ffe8cc;
    border-top-color: #ff9f43;
    border-radius: 50%;
    animation: spin 0.9s linear infinite;
  }
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.custom-report-render {
  background: #fffcf8;
  padding: 24px;
  border-radius: 14px;
  border: 1px solid #ffeedb;
  font-size: 14.5px;
  line-height: 1.8;
}

/* 历史列表 */
.history-list-box {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.history-card {
  padding: 16px;
  background: #fff;
  border: 1px solid #ffeedb;
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.2s;

  &:hover {
    border-color: #ff9f43;
    background: #fffcf8;
    transform: translateX(4px);
  }

  .history-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;
  }

  .history-excerpt {
    font-size: 13px;
    color: #64748b;
    line-height: 1.5;
    margin: 0 0 10px 0;
  }
}
</style>
