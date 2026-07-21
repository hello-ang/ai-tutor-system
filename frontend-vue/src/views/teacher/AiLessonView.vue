<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useTeacherAiTools } from '@/composables/useTeacherAiTools'
import MdRender from '@/components/MdRender.vue'
import { ElMessage } from 'element-plus'
import { Clock, Document, MagicStick, CopyDocument, Download, Check } from '@element-plus/icons-vue'
import type { LessonPlan } from '@/types/api'

const {
  classes,
  courses,
  lessonLoading,
  generatedLesson,
  lessonHistory,
  lessonHistoryLoading,
  lessonForm,
  inspirationTags,
  loadInitialData,
  loadCoursesByClass,
  applyInspiration,
  generateLesson,
  loadLessonHistory,
} = useTeacherAiTools()

const historyDrawerVisible = ref(false)

onMounted(async () => {
  await loadInitialData()
})

async function handleOpenHistory() {
  historyDrawerVisible.value = true
  await loadLessonHistory()
}

function handleSelectHistoryItem(item: LessonPlan) {
  generatedLesson.value = item.lesson_content || ''
  historyDrawerVisible.value = false
  ElMessage.success(`已载入历史教案：${item.title}`)
}

function copyLessonToClipboard() {
  if (!generatedLesson.value) return
  navigator.clipboard.writeText(generatedLesson.value).then(() => {
    ElMessage.success('教案内容已复制到剪贴板')
  })
}

function exportLessonAsDoc() {
  if (!generatedLesson.value) return
  const blob = new Blob([generatedLesson.value], { type: 'text/markdown;charset=utf-8' })
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `${lessonForm.topic || '智能教案'}_${new Date().toLocaleDateString('zh-CN').replace(/\//g, '-')}.md`
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  window.URL.revokeObjectURL(url)
  ElMessage.success('教案已开始导出')
}
</script>

<template>
  <div class="ai-lesson-container">
    <!-- 顶栏快速工具带 -->
    <div class="top-action-bar">
      <div class="banner-hint">
        <span class="pulse-dot"></span>
        <span class="text-sm text-gray-600 font-medium">数字媒体学院（计算机学院） AI 智能导学实验室 · 结合人工智能及计算机导学大纲自动生成</span>
      </div>
      <el-button type="warning" plain round :icon="Clock" @click="handleOpenHistory">
        历史教案档案库
      </el-button>
    </div>

    <!-- 核心便当盒容器 -->
    <div class="bento-grid">
      <!-- 左侧：AI 智导创作引擎区 -->
      <div class="bento-card studio-form-card">
        <div class="card-header">
          <div class="header-title">
            <el-icon class="text-orange-500 text-xl"><MagicStick /></el-icon>
            <h3>教案创作与参数控制</h3>
          </div>
          <el-tag type="warning" effect="dark" round size="small">AI 驱动</el-tag>
        </div>

        <div class="form-body">
          <div class="form-item-row">
            <label class="form-label">授课班级 <span>(可选定制化)</span></label>
            <el-select
              :model-value="lessonForm.classId"
              @update:model-value="loadCoursesByClass"
              placeholder="选择目标班级，自动适配专业及年级深度"
              clearable
              class="w-full custom-select"
            >
              <el-option v-for="c in classes" :key="c.id" :label="`${c.class_name} (${c.subject || '人工智能专业'})`" :value="c.id" />
            </el-select>
          </div>

          <div v-if="courses.length > 0" class="form-item-row animate-fade">
            <label class="form-label">所属课程模块</label>
            <el-select v-model="lessonForm.courseId" placeholder="选择关联具体大纲课程模块" clearable class="w-full">
              <el-option v-for="c in courses" :key="c.id" :label="c.course_name" :value="c.id" />
            </el-select>
          </div>

          <!-- 快速灵感胶囊预设 -->
          <div class="inspiration-section">
            <label class="form-label">💡 快速灵感预设 <span>(点击一键填充)</span></label>
            <div class="tags-wrapper">
              <div
                v-for="(tag, idx) in inspirationTags"
                :key="idx"
                class="inspiration-pill"
                @click="applyInspiration(tag)"
              >
                {{ tag.label }}
              </div>
            </div>
          </div>

          <div class="form-item-row">
            <label class="form-label">教案核心主题 <span>*</span></label>
            <el-input
              v-model="lessonForm.topic"
              placeholder="例如：实时 3D 渲染管线与光照计算基础..."
              clearable
              size="large"
            />
          </div>

          <div class="form-item-row">
            <label class="form-label">核心教学目标与重难点 <span>(可选)</span></label>
            <el-input
              v-model="lessonForm.objectives"
              type="textarea"
              :rows="4"
              placeholder="每行一个目标，例如：&#10;1. 掌握矩阵变换原理&#10;2. 理解 PBR 物理材质光照模型公式&#10;3. 完成节点材质连线实践"
            />
          </div>

          <div class="action-submit-row">
            <el-button
              type="warning"
              size="large"
              :loading="lessonLoading"
              class="generate-btn"
              @click="generateLesson"
            >
              <el-icon class="mr-1"><MagicStick /></el-icon>
              {{ lessonLoading ? 'AI 深度推理教案中...' : '✨ 一键智能创造结构化教案' }}
            </el-button>
          </div>
        </div>
      </div>

      <!-- 右侧：教案实时结构化预览区 -->
      <div class="bento-card preview-card">
        <div class="card-header">
          <div class="header-title">
            <el-icon class="text-orange-500 text-xl"><Document /></el-icon>
            <h3>结构化教案实时沙盒</h3>
          </div>
          <div v-if="generatedLesson" class="header-actions">
            <el-button size="small" type="primary" plain :icon="CopyDocument" @click="copyLessonToClipboard">
              复制
            </el-button>
            <el-button size="small" type="success" plain :icon="Download" @click="exportLessonAsDoc">
              导出为 MD/Word
            </el-button>
          </div>
        </div>

        <div class="preview-content-box">
          <div v-if="!generatedLesson && !lessonLoading" class="empty-studio">
            <div class="empty-icon-circle">
              <el-icon><Document /></el-icon>
            </div>
            <h4>暂无创造的教案内容</h4>
            <p>请在左侧填入您的课题主题，或者点击「快速灵感胶囊」，AI 引擎将自动为您创作结构严谨、重点突出的大学人工智能相关专业标准教案。</p>
          </div>

          <div v-else-if="lessonLoading" class="loading-studio">
            <div class="spinner-pulse"></div>
            <p class="mt-4 text-orange-600 font-medium">AI 教学算法正在推导大纲、重难点与随堂练习思考题，请稍候...</p>
          </div>

          <div v-else class="markdown-preview-area">
            <div class="success-banner">
              <el-icon class="text-green-500 mr-2"><Check /></el-icon>
              <span>教案已由 AI 创作完成，并自动归档至您的云端教案库</span>
            </div>
            <MdRender :content="generatedLesson" class="md-render-custom" />
          </div>
        </div>
      </div>
    </div>

    <!-- 历史教案抽屉 -->
    <el-drawer
      v-model="historyDrawerVisible"
      title="📂 云端教案档案库 (自动归档)"
      size="550px"
      append-to-body
    >
      <div v-loading="lessonHistoryLoading" class="history-list-wrapper">
        <div v-if="!lessonHistoryLoading && lessonHistory.length === 0" class="empty-history">
          <el-empty description="暂无历史教案归档记录" />
        </div>
        <div
          v-for="item in lessonHistory"
          :key="item.id"
          class="history-item-card"
          @click="handleSelectHistoryItem(item)"
        >
          <div class="history-top">
            <h4 class="history-title">{{ item.title || item.subject || '人工智能与深度学习教案' }}</h4>
            <el-tag size="small" type="warning" effect="light">{{ item.created_at?.substring(0, 10) }}</el-tag>
          </div>
          <p class="history-preview-text">
            {{ (item.lesson_content || '').replace(/#/g, '').substring(0, 90) }}...
          </p>
          <div class="history-footer">
            <span class="text-xs text-gray-400">点击自动载入右侧沙盒预览</span>
            <el-button type="warning" link size="small">查看内容 &rarr;</el-button>
          </div>
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<style scoped lang="scss">
.ai-lesson-container {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.top-action-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: rgba(255, 255, 255, 0.85);
  backdrop-filter: blur(10px);
  padding: 12px 20px;
  border-radius: 14px;
  border: 1px solid #ffe8cc;
  box-shadow: 0 4px 14px rgba(255, 159, 67, 0.06);

  .banner-hint {
    display: flex;
    align-items: center;
    gap: 10px;
  }

  .pulse-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #ff9f43;
    box-shadow: 0 0 0 4px rgba(255, 159, 67, 0.2);
    animation: pulse 2s infinite;
  }
}

@keyframes pulse {
  0% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(255, 159, 67, 0.5); }
  70% { transform: scale(1); box-shadow: 0 0 0 8px rgba(255, 159, 67, 0); }
  100% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(255, 159, 67, 0); }
}

/* Bento 网格布局，支持全屏流体自适应与半宽缩放重排 */
.bento-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(380px, 1fr));
  gap: 20px;
  align-items: stretch;
}

.bento-card {
  background: #ffffff;
  border-radius: 18px;
  border: 1px solid #ffeedb;
  box-shadow: 0 6px 24px rgba(255, 159, 67, 0.07);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  transition: box-shadow 0.3s ease;

  &:hover {
    box-shadow: 0 10px 30px rgba(255, 159, 67, 0.12);
  }
}

.card-header {
  padding: 18px 22px;
  background: linear-gradient(135deg, #fffaf5 0%, #fff4e6 100%);
  border-bottom: 1px solid #ffe8cc;
  display: flex;
  justify-content: space-between;
  align-items: center;

  .header-title {
    display: flex;
    align-items: center;
    gap: 10px;

    h3 {
      margin: 0;
      font-size: 16px;
      font-weight: 700;
      color: #2c3e50;
    }
  }

  .header-actions {
    display: flex;
    gap: 8px;
  }
}

.form-body {
  padding: 22px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.form-item-row {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.form-label {
  font-size: 14px;
  font-weight: 600;
  color: #34495e;

  span {
    font-weight: 400;
    font-size: 12px;
    color: #95a5a6;
    margin-left: 4px;
  }
}

.inspiration-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
  background: #fffcf8;
  padding: 14px;
  border-radius: 12px;
  border: 1px dashed #ffd8a8;
}

.tags-wrapper {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.inspiration-pill {
  padding: 6px 12px;
  background: #ffffff;
  border: 1px solid #ffcc80;
  color: #d35400;
  font-size: 13px;
  font-weight: 500;
  border-radius: 20px;
  cursor: pointer;
  transition: all 0.2s ease;
  user-select: none;

  &:hover {
    background: #ff9f43;
    border-color: #ff9f43;
    color: #ffffff;
    transform: translateY(-2px);
    box-shadow: 0 3px 8px rgba(255, 159, 67, 0.25);
  }
}

.action-submit-row {
  margin-top: 6px;
}

.generate-btn {
  width: 100%;
  height: 48px;
  border-radius: 12px;
  font-size: 16px;
  font-weight: 700;
  background: linear-gradient(135deg, #ff9f43 0%, #ff7a18 100%);
  border: none;
  color: #fff;
  box-shadow: 0 6px 16px rgba(255, 122, 24, 0.3);
  transition: all 0.3s;

  &:hover {
    transform: translateY(-2px);
    box-shadow: 0 8px 22px rgba(255, 122, 24, 0.4);
    background: linear-gradient(135deg, #ffa853 0%, #ff8328 100%);
  }

  &:active {
    transform: translateY(0);
  }
}

/* 预览卡片内部样式 */
.preview-card {
  min-height: 520px;
}

.preview-content-box {
  padding: 22px;
  flex: 1;
  display: flex;
  flex-direction: column;
}

.empty-studio {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 40px 20px;
  color: #95a5a6;

  .empty-icon-circle {
    width: 72px;
    height: 72px;
    border-radius: 50%;
    background: #fff5eb;
    color: #ff9f43;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 32px;
    margin-bottom: 16px;
  }

  h4 {
    font-size: 17px;
    font-weight: 600;
    color: #576574;
    margin: 0 0 8px 0;
  }

  p {
    font-size: 13.5px;
    max-width: 380px;
    line-height: 1.6;
    margin: 0;
  }
}

.loading-studio {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60px 0;

  .spinner-pulse {
    width: 50px;
    height: 50px;
    border: 4px solid #ffe8cc;
    border-top-color: #ff9f43;
    border-radius: 50%;
    animation: spin 1s linear infinite;
  }
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.markdown-preview-area {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.success-banner {
  display: flex;
  align-items: center;
  background: #f0fdf4;
  border: 1px solid #bbf7d0;
  color: #166534;
  padding: 10px 14px;
  border-radius: 8px;
  font-size: 13.5px;
  font-weight: 500;
}

.md-render-custom {
  background: #fffaf5;
  padding: 18px;
  border-radius: 12px;
  border: 1px solid #ffe8cc;
  font-size: 14px;
  line-height: 1.8;
}

/* 历史列表样式 */
.history-list-wrapper {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.history-item-card {
  padding: 16px;
  background: #ffffff;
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

    .history-title {
      margin: 0;
      font-size: 15px;
      font-weight: 600;
      color: #2c3e50;
    }
  }

  .history-preview-text {
    font-size: 13px;
    color: #7f8c8d;
    line-height: 1.5;
    margin: 0 0 12px 0;
  }

  .history-footer {
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-top: 1px dashed #f1f2f6;
    padding-top: 8px;
  }
}
</style>
