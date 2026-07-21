<script setup lang="ts">
import { onMounted } from 'vue'
import { useAiQuestionEngine } from '@/composables/useAiQuestionEngine'
import {
  MagicStick,
  Document,
  Download,
  Delete,
  Clock,
  Opportunity,
  Aim,
  Check,
  CircleCheckFilled,
  Reading,
} from '@element-plus/icons-vue'

const {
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
} = useAiQuestionEngine()

onMounted(async () => {
  await loadInitialData()
})
</script>

<template>
  <div class="ai-question-studio">
    <!-- 顶层便当盒网格布局 -->
    <div class="bento-container">
      <!-- ==================== 左侧控制与灵感舱 ==================== -->
      <div class="left-column">
        <!-- 参数与智能生成舱 -->
        <el-card class="bento-card config-card" shadow="hover">
          <template #header>
            <div class="card-header">
              <span class="card-title">
                <el-icon class="title-icon"><Opportunity /></el-icon>
                AI 多维出题工作台
              </span>
              <el-tag type="warning" effect="light" size="small" round>深度联动引擎</el-tag>
            </div>
          </template>

          <el-form :model="questionForm" label-position="top" class="studio-form">
            <!-- 目标班级联动 -->
            <div class="form-row">
              <el-form-item label="目标班级（联动定制学情）" class="flex-item">
                <el-select
                  :model-value="selectedClassId"
                  @update:model-value="onClassChange"
                  placeholder="全校通用或指定班级..."
                  clearable
                  v-loading="loadingClasses"
                  class="custom-select"
                >
                  <el-option v-for="c in classes" :key="c.id" :label="c.class_name" :value="c.id" />
                </el-select>
              </el-form-item>

              <el-form-item v-if="courses.length > 0" label="关连课程" class="flex-item">
                <el-select v-model="selectedCourseId" placeholder="选择具体课程段" clearable class="custom-select">
                  <el-option v-for="c in courses" :key="c.id" :label="c.course_name" :value="c.id" />
                </el-select>
              </el-form-item>
            </div>

            <!-- 主题关键词与打字引导 -->
            <el-form-item label="测评核心主题与考点描述" required>
              <el-input
                v-model="questionForm.topic"
                placeholder="例如：红黑树旋转机制、列表与生成器内存优化、TLS加密四次握手..."
                clearable
              />
            </el-form-item>

            <!-- 灵感快捷胶囊库 -->
            <div class="inspiration-section">
              <div class="section-label">
                <el-icon><Opportunity /></el-icon>
                <span>点击灵感胶囊（一键填充题干）：</span>
              </div>
              <div class="pill-grid">
                <div
                  v-for="(pill, idx) in inspirationPills"
                  :key="idx"
                  class="inspiration-pill"
                  @click="applyInspiration(pill)"
                >
                  <span class="pill-text">{{ pill.label }}</span>
                </div>
              </div>
            </div>

            <!-- 题型勾选矩阵 -->
            <el-form-item label="涵盖题型矩阵（多选）" style="margin-top: 14px">
              <el-checkbox-group v-model="questionForm.questionTypes" class="type-checkbox-group">
                <el-checkbox label="single_choice" border>单选题</el-checkbox>
                <el-checkbox label="multi_choice" border>多选题</el-checkbox>
                <el-checkbox label="fill_blank" border>填空题</el-checkbox>
              </el-checkbox-group>
            </el-form-item>

            <!-- 难度阶梯与数量配置 -->
            <div class="form-row" style="margin-top: 14px">
              <el-form-item label="难度梯度" class="flex-item">
                <el-radio-group v-model="questionForm.difficulty" class="difficulty-radio">
                  <el-radio-button value="easy">基础</el-radio-button>
                  <el-radio-button value="medium">中等</el-radio-button>
                  <el-radio-button value="hard">进阶</el-radio-button>
                  <el-radio-button value="challenge">竞赛级</el-radio-button>
                </el-radio-group>
              </el-form-item>

              <el-form-item label="题目数量" style="width: 130px">
                <el-input-number v-model="questionForm.count" :min="1" :max="20" style="width: 100%" />
              </el-form-item>
            </div>

            <!-- 启动核心引擎主按钮 -->
            <div class="action-section">
              <el-button
                type="primary"
                size="large"
                :loading="generating"
                class="generate-btn"
                @click="generateQuestions"
              >
                <el-icon v-if="!generating" class="btn-icon"><MagicStick /></el-icon>
                <span>{{ generating ? '🧠 正在构建多维度考点陷阱与深度解析...' : '✨ 启动智能多维出题引擎' }}</span>
              </el-button>
            </div>
          </el-form>
        </el-card>

        <!-- 左下内置便当历史快照 -->
        <el-card class="bento-card history-card" shadow="hover">
          <template #header>
            <div class="card-header">
              <span class="card-title">
                <el-icon class="title-icon"><Clock /></el-icon>
                近期出题历史快照池
              </span>
              <el-tag size="small" type="info" round>随点随看</el-tag>
            </div>
          </template>

          <div v-loading="historyLoading" class="history-list">
            <div
              v-for="item in historyList"
              :key="item.id"
              class="history-item"
              :class="{ active: currentHistoryId === item.id }"
              @click="selectHistoryItem(item)"
            >
              <div class="history-top">
                <span class="history-topic">{{ item.topic }}</span>
                <el-tag :type="difficultyTag(item.difficulty)" size="small" class="history-tag">
                  {{ difficultyLabel(item.difficulty) }}
                </el-tag>
              </div>
              <div class="history-bottom">
                <span class="history-count"><el-icon><Reading /></el-icon> 共 {{ item.question_count || 5 }} 题</span>
                <span class="history-time">{{ item.created_at?.replace('T', ' ').substring(0, 16) }}</span>
              </div>
            </div>

            <div v-if="!historyLoading && historyList.length === 0" class="history-empty">
              <el-icon class="empty-icon"><Clock /></el-icon>
              <span>暂无出题记录，快在上方尝试生成吧！</span>
            </div>
          </div>
        </el-card>
      </div>

      <!-- ==================== 右侧全量题目沙盒与互动试卷 ==================== -->
      <div class="right-column">
        <!-- 顶部沙盒状态与动作工具条 -->
        <div class="bento-top-bar">
          <div class="status-indicator" :class="{ generating: generating }">
            <span class="pulse-dot"></span>
            <span class="status-text">
              {{ generating ? '🧠 引擎全开：深度逻辑与干扰项构建中...' : isStructured || generatedQuestions ? '⚡ AI 多维试卷沙盒渲染完毕' : '⚡ AI 智能多维出题引擎就绪' }}
            </span>
          </div>

          <div class="action-buttons">
            <el-button
              type="primary"
              plain
              size="small"
              :disabled="!isStructured && !generatedQuestions"
              @click="exportToWord"
            >
              <el-icon><Document /></el-icon> 导出 Word 试卷
            </el-button>
            <el-button
              type="success"
              plain
              size="small"
              :disabled="!isStructured && !generatedQuestions"
              @click="exportToJson"
            >
              <el-icon><Download /></el-icon> 导出 JSON 结构
            </el-button>
            <el-button
              type="danger"
              plain
              size="small"
              :disabled="!isStructured && !generatedQuestions"
              @click="clearCanvas"
            >
              <el-icon><Delete /></el-icon> 清空沙盒
            </el-button>
          </div>
        </div>

        <!-- 主题目卡片区域 -->
        <div class="arena-viewport">
          <!-- 1. 生成中状态 -->
          <div v-if="generating" class="generating-state">
            <div class="loader-circle"></div>
            <h3 class="loader-title">正在为您量身定制高价值测评难题...</h3>
            <p class="loader-desc">整合布卢姆教育目标分类学，自动生成严谨陷阱与逐项解释</p>
          </div>

          <!-- 2. 未生成提示（便当空状态卡片） -->
          <div v-else-if="!isStructured && !generatedQuestions" class="empty-arena-card">
            <div class="empty-illustration">
              <el-icon class="glowing-icon"><Sparkles /></el-icon>
            </div>
            <h3 class="empty-title">智能出题交互沙盒已挂载就位</h3>
            <p class="empty-subtitle">请在左侧工作台填写测评主题，或直接点击预设的「⚡灵感快选胶囊」开启出题之旅</p>
            <div class="empty-features">
              <div class="feature-pill">⚡ 秒级产出单/多选与填空矩阵</div>
              <div class="feature-pill">🎯 正确选项高亮与易错陷阱标识</div>
              <div class="feature-pill">💡 AI 独家考点解析与解题思路</div>
              <div class="feature-pill">📥 一键下载 Word 试卷或排版 JSON</div>
            </div>
          </div>

          <!-- 3. 结构化题目便当卡片展示 -->
          <div v-else-if="isStructured && parsedQuestions.length > 0" class="questions-list">
            <div
              v-for="(q, idx) in parsedQuestions"
              :key="q.id || idx"
              class="question-bento-card"
            >
              <!-- 头部徽章条 -->
              <div class="question-top-meta">
                <div class="meta-left">
                  <span class="q-number">第 {{ idx + 1 }} 题</span>
                  <el-tag :type="questionTypeTag(q.type)" size="small" effect="dark" class="q-tag">
                    {{ questionTypeLabel(q.type) }}
                  </el-tag>
                  <el-tag :type="difficultyTag(q.difficulty)" size="small" effect="plain" class="q-tag">
                    {{ difficultyLabel(q.difficulty) }}
                  </el-tag>
                </div>
                <div v-if="q.knowledge_point" class="meta-right">
                  <span class="knowledge-tag"><el-icon><Aim /></el-icon> {{ q.knowledge_point }}</span>
                </div>
              </div>

              <!-- 题目题干 -->
              <div class="question-stem">{{ q.question || q.content || '' }}</div>

              <!-- 选择题选项网格 (双排自适应) -->
              <div v-if="q.type === 'single_choice' || q.type === 'multi_choice'" class="options-grid">
                <div
                  v-for="opt in q.options"
                  :key="opt"
                  class="option-pill"
                  :class="{ 'is-correct': isCorrectOption(q, opt) }"
                >
                  <span class="opt-text">{{ opt }}</span>
                  <el-icon v-if="isCorrectOption(q, opt)" class="correct-icon"><CircleCheckFilled /></el-icon>
                </div>
              </div>

              <!-- 填空题答案舱 -->
              <div v-else-if="q.type === 'fill_blank'" class="answer-box fill-blank-answer">
                <span class="answer-label">🎯 标准填空答案：</span>
                <div class="tags-wrapper">
                  <el-tag
                    v-for="(ans, i) in (Array.isArray(q.answer) ? q.answer : [q.answer])"
                    :key="i"
                    type="success"
                    effect="dark"
                    size="default"
                    class="answer-pill"
                  >
                    {{ ans }}
                  </el-tag>
                </div>
              </div>

              <!-- 简答题或其它类型答案 -->
              <div v-else class="answer-box">
                <span class="answer-label">🎯 参考答案：</span>
                <span class="answer-content">{{ formatAnswer(q) }}</span>
              </div>

              <!-- AI 深度解析与陷阱剖析舱 -->
              <div v-if="q.explanation" class="deep-analysis-box">
                <div class="analysis-header">
                  <el-icon class="analysis-icon"><Sparkles /></el-icon>
                  <span>AI 深度解析与陷阱剖析</span>
                </div>
                <div class="analysis-text">{{ q.explanation }}</div>
              </div>
            </div>
          </div>

          <!-- 4. 原始文本兜底沙盒 -->
          <div v-else class="raw-fallback-card">
            <div class="raw-header">
              <span class="raw-title">📄 原始生成响应流（非结构化排版）</span>
            </div>
            <pre class="raw-pre">{{ generatedQuestions }}</pre>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* ==================== 顶层布局容器 ==================== */
.ai-question-studio {
  width: 100%;
  box-sizing: border-box;
}

.bento-container {
  display: grid;
  grid-template-columns: minmax(360px, 1fr) minmax(540px, 1.7fr);
  gap: 20px;
  align-items: start;
}

@media (max-width: 1100px) {
  .bento-container {
    grid-template-columns: 1fr;
  }
}

/* ==================== 左侧控制舱与快照 ==================== */
.left-column {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.bento-card {
  border-radius: 16px;
  border: 1px solid var(--el-border-color-lighter);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.bento-card:hover {
  border-color: rgba(255, 159, 67, 0.3);
  box-shadow: 0 12px 28px rgba(0, 0, 0, 0.05);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.card-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 16px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.title-icon {
  color: #ff9f43;
  font-size: 18px;
}

.studio-form {
  display: flex;
  flex-direction: column;
}

.form-row {
  display: flex;
  gap: 14px;
  align-items: center;
}

.flex-item {
  flex: 1;
  margin-bottom: 0;
}

.custom-select {
  width: 100%;
}

/* 灵感胶囊样式 */
.inspiration-section {
  margin-top: 4px;
  padding: 12px;
  background: rgba(255, 159, 67, 0.05);
  border-radius: 10px;
  border: 1px dashed rgba(255, 159, 67, 0.25);
}

.section-label {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 600;
  color: #d97706;
  margin-bottom: 8px;
}

.pill-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.inspiration-pill {
  padding: 5px 12px;
  background: var(--el-bg-color);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 20px;
  font-size: 12px;
  color: var(--el-text-color-regular);
  cursor: pointer;
  transition: all 0.2s ease;
  user-select: none;
}

.inspiration-pill:hover {
  background: #ff9f43;
  color: #fff;
  border-color: #ff9f43;
  transform: translateY(-2px);
  box-shadow: 0 4px 10px rgba(255, 159, 67, 0.25);
}

/* 题型多选与难度单选 */
.type-checkbox-group {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.type-checkbox-group :deep(.el-checkbox) {
  margin-right: 0;
  border-radius: 8px;
}

.type-checkbox-group :deep(.el-checkbox.is-checked) {
  border-color: #ff9f43;
}

.type-checkbox-group :deep(.el-checkbox__input.is-checked .el-checkbox__inner) {
  background-color: #ff9f43;
  border-color: #ff9f43;
}

.type-checkbox-group :deep(.el-checkbox__input.is-checked + .el-checkbox__label) {
  color: #ff9f43;
}

.difficulty-radio :deep(.el-radio-button__inner) {
  padding: 8px 12px;
}

.difficulty-radio :deep(.el-radio-button__original-radio:checked + .el-radio-button__inner) {
  background-color: #ff9f43;
  border-color: #ff9f43;
  box-shadow: -1px 0 0 0 #ff9f43;
}

/* 主操作按钮 */
.action-section {
  margin-top: 20px;
}

.generate-btn {
  width: 100%;
  height: 48px;
  border-radius: 12px;
  font-size: 15px;
  font-weight: 600;
  background: linear-gradient(135deg, #ff9f43 0%, #ff7a00 100%);
  border: none;
  box-shadow: 0 6px 16px rgba(255, 159, 67, 0.3);
  transition: all 0.3s ease;
}

.generate-btn:hover {
  transform: translateY(-2px);
  box-shadow: 0 10px 24px rgba(255, 159, 67, 0.45);
}

.btn-icon {
  font-size: 18px;
  margin-right: 6px;
}

/* 历史快照 */
.history-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 320px;
  overflow-y: auto;
  padding-right: 4px;
}

.history-item {
  padding: 12px 14px;
  background: var(--el-fill-color-light);
  border-radius: 10px;
  border: 1px solid transparent;
  cursor: pointer;
  transition: all 0.2s ease;
}

.history-item:hover {
  background: var(--el-bg-color);
  border-color: rgba(255, 159, 67, 0.4);
  transform: translateX(4px);
}

.history-item.active {
  background: rgba(255, 159, 67, 0.08);
  border-color: #ff9f43;
}

.history-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 6px;
}

.history-topic {
  font-size: 14px;
  font-weight: 500;
  color: var(--el-text-color-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 220px;
}

.history-bottom {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.history-count {
  display: flex;
  align-items: center;
  gap: 4px;
}

.history-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 30px 0;
  color: var(--el-text-color-secondary);
  font-size: 13px;
  gap: 8px;
}

.empty-icon {
  font-size: 28px;
  color: #dcdfe6;
}

/* ==================== 右侧全量多维沙盒 ==================== */
.right-column {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.bento-top-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 20px;
  background: var(--el-bg-color);
  border-radius: 14px;
  border: 1px solid var(--el-border-color-lighter);
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.02);
  flex-wrap: wrap;
  gap: 12px;
}

.status-indicator {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  font-weight: 600;
  color: #10b981;
}

.status-indicator.generating {
  color: #ff9f43;
}

.pulse-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background-color: currentColor;
  box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.2);
  animation: pulse 1.8s infinite;
}

.status-indicator.generating .pulse-dot {
  box-shadow: 0 0 0 3px rgba(255, 159, 67, 0.2);
}

@keyframes pulse {
  0% {
    transform: scale(0.95);
    opacity: 0.8;
  }
  50% {
    transform: scale(1.15);
    opacity: 1;
  }
  100% {
    transform: scale(0.95);
    opacity: 0.8;
  }
}

.action-buttons {
  display: flex;
  gap: 8px;
}

/* 沙盒主视口 */
.arena-viewport {
  min-height: 580px;
  display: flex;
  flex-direction: column;
}

/* 正在生成中 */
.generating-state {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 80px 20px;
  background: var(--el-bg-color);
  border-radius: 16px;
  border: 1px dashed var(--el-border-color);
  text-align: center;
}

.loader-circle {
  width: 54px;
  height: 54px;
  border: 4px solid rgba(255, 159, 67, 0.15);
  border-top-color: #ff9f43;
  border-radius: 50%;
  animation: spin 1s linear infinite;
  margin-bottom: 20px;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.loader-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--el-text-color-primary);
  margin: 0 0 8px;
}

.loader-desc {
  font-size: 14px;
  color: var(--el-text-color-secondary);
  margin: 0;
}

/* 空沙盒便当引导 */
.empty-arena-card {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60px 30px;
  background: var(--el-bg-color);
  border-radius: 16px;
  border: 1px solid var(--el-border-color-lighter);
  text-align: center;
}

.empty-illustration {
  width: 80px;
  height: 80px;
  border-radius: 20px;
  background: rgba(255, 159, 67, 0.1);
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 24px;
}

.glowing-icon {
  font-size: 42px;
  color: #ff9f43;
}

.empty-title {
  font-size: 20px;
  font-weight: 600;
  color: var(--el-text-color-primary);
  margin: 0 0 10px;
}

.empty-subtitle {
  font-size: 14px;
  color: var(--el-text-color-secondary);
  max-width: 440px;
  line-height: 1.6;
  margin: 0 0 28px;
}

.empty-features {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  justify-content: center;
  max-width: 520px;
}

.feature-pill {
  padding: 8px 16px;
  background: var(--el-fill-color-light);
  border-radius: 20px;
  font-size: 13px;
  color: var(--el-text-color-regular);
  border: 1px solid var(--el-border-color-lighter);
}

/* 题目便当列表 */
.questions-list {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.question-bento-card {
  padding: 22px;
  background: var(--el-bg-color);
  border-radius: 16px;
  border: 1px solid var(--el-border-color-lighter);
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.02);
  transition: all 0.3s ease;
}

.question-bento-card:hover {
  border-color: rgba(255, 159, 67, 0.35);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.06);
}

.question-top-meta {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 14px;
  flex-wrap: wrap;
  gap: 10px;
}

.meta-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.q-number {
  font-size: 15px;
  font-weight: 700;
  color: var(--el-text-color-primary);
  padding-right: 4px;
}

.q-tag {
  border-radius: 6px;
}

.knowledge-tag {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: #ff9f43;
  background: rgba(255, 159, 67, 0.1);
  padding: 4px 10px;
  border-radius: 6px;
  font-weight: 500;
}

.question-stem {
  font-size: 16px;
  font-weight: 500;
  color: var(--el-text-color-primary);
  line-height: 1.6;
  margin-bottom: 16px;
}

/* 选项双排自适应网格 */
.options-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 12px;
  margin-bottom: 18px;
}

.option-pill {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  background: var(--el-fill-color-light);
  border: 1px solid transparent;
  border-radius: 10px;
  font-size: 14px;
  color: var(--el-text-color-regular);
  transition: all 0.2s ease;
}

.option-pill:hover {
  background: var(--el-bg-color);
  border-color: var(--el-border-color);
  transform: translateY(-1px);
}

.option-pill.is-correct {
  background: #e6f4ea;
  border-color: #34a853;
  color: #137333;
  font-weight: 600;
}

.correct-icon {
  color: #34a853;
  font-size: 18px;
}

/* 答案提示盒 */
.answer-box {
  padding: 10px 14px;
  background: rgba(16, 185, 129, 0.06);
  border-radius: 8px;
  margin-bottom: 14px;
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.fill-blank-answer {
  background: rgba(255, 159, 67, 0.06);
}

.answer-label {
  font-size: 14px;
  font-weight: 600;
  color: #10b981;
}

.fill-blank-answer .answer-label {
  color: #d97706;
}

.answer-content {
  font-size: 14px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.tags-wrapper {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.answer-pill {
  border-radius: 6px;
  font-weight: 600;
}

/* AI 深度解析舱 */
.deep-analysis-box {
  padding: 16px;
  background: linear-gradient(135deg, rgba(255, 159, 67, 0.08) 0%, rgba(59, 130, 246, 0.05) 100%);
  border-radius: 12px;
  border-left: 4px solid #ff9f43;
}

.analysis-header {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
  color: #d97706;
  margin-bottom: 8px;
}

.analysis-icon {
  font-size: 16px;
}

.analysis-text {
  font-size: 13.5px;
  color: var(--el-text-color-regular);
  line-height: 1.7;
}

/* 原始文本兜底 */
.raw-fallback-card {
  padding: 24px;
  background: var(--el-bg-color);
  border-radius: 16px;
  border: 1px solid var(--el-border-color-lighter);
}

.raw-header {
  margin-bottom: 16px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.raw-title {
  font-size: 16px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.raw-pre {
  white-space: pre-wrap;
  font-size: 14px;
  line-height: 1.8;
  color: var(--el-text-color-regular);
  margin: 0;
  font-family: inherit;
}
</style>
