<script setup lang="ts">
import { onMounted } from 'vue'
import { useStudentAssignments } from '@/composables/useStudentAssignments'
import AssignmentBentoCard from '@/components/assignments/AssignmentBentoCard.vue'
import AssignmentDetailDrawer from '@/components/assignments/AssignmentDetailDrawer.vue'
import { MagicStick, Check, Clock, Collection } from '@element-plus/icons-vue'
import type { FileUploadResponse } from '@/types/api'

const {
  assignments,
  loading,
  activeTab,
  filteredAssignments,
  selectedAssignment,
  submitDialogVisible,
  submitContent,
  submitting,
  uploadedFiles,
  quizMode,
  quizAnswers,
  quizSubmitted,
  quizResult,
  detailDialogVisible,
  detailData,
  gradeDialogVisible,
  gradeData,
  hasTeacherGrade,
  teacherFeedback,
  loadAssignments,
  statusInfo,
  questionTypeMap,
  openSubmit,
  submitTextAssignment,
  submitQuiz,
  viewDetail,
  viewGrade,
  toggleMultiChoice
} = useStudentAssignments()

onMounted(() => {
  loadAssignments()
})

function handleAnswerChange(idx: number, val: string | string[]) {
  quizAnswers.value[idx] = val
}

function handleFileUploaded(file: FileUploadResponse) {
  uploadedFiles.value = [file]
}

function handleFileRemoved(fileId: number) {
  uploadedFiles.value = uploadedFiles.value.filter(f => f.file_id !== fileId)
}
</script>

<template>
  <div class="assignments-view-container">
    <!-- 头部横幅与状态筛选器 -->
    <div class="header-section">
      <div class="title-wrap">
        <div class="badge-tag">
          <el-icon><MagicStick /></el-icon>
          <span>多模态与苏格拉底式 AI 答疑评估</span>
        </div>
        <h1 class="page-title">作业任务与 <span class="accent-orange">智能互动批阅中心</span></h1>
        <p class="page-subtitle">实现在线做题、多模态附件提交以及 24 小时即时 AI 逐行评分与深度建议，让练习更有反馈价值。</p>
      </div>

      <!-- 选项卡分类筛选项 (采用便当盒胶囊切签) -->
      <div class="filter-pills">
        <button
          type="button"
          :class="['filter-pill', { active: activeTab === 'all' }]"
          @click="activeTab = 'all'"
        >
          <el-icon><Collection /></el-icon>
          <span>全部任务 ({{ assignments.length }})</span>
        </button>
        <button
          type="button"
          :class="['filter-pill', { active: activeTab === 'pending' }]"
          @click="activeTab = 'pending'"
        >
          <el-icon><Clock /></el-icon>
          <span>待完成任务</span>
        </button>
        <button
          type="button"
          :class="['filter-pill', { active: activeTab === 'graded' }]"
          @click="activeTab = 'graded'"
        >
          <el-icon><Check /></el-icon>
          <span>已出分报告</span>
        </button>
        <button
          type="button"
          :class="['filter-pill', { active: activeTab === 'practice' }]"
          @click="activeTab = 'practice'"
        >
          <el-icon><MagicStick /></el-icon>
          <span>在线模拟题库</span>
        </button>
      </div>
    </div>

    <!-- 便当盒网格作业卡片区 -->
    <div v-loading="loading" class="bento-grid">
      <div v-if="filteredAssignments.length === 0 && !loading" class="empty-box">
        <el-empty description="当前分类下暂无作业或演练任务，好好休息吧~" :image-size="120" />
      </div>

      <AssignmentBentoCard
        v-for="item in filteredAssignments"
        :key="item.id"
        :assignment="item"
        :status-info="statusInfo(item.status || 'pending')"
        @view-detail="viewDetail"
        @open-submit="openSubmit"
        @view-grade="viewGrade"
      />
    </div>

    <!-- 聚合抽屉/弹窗组件 (零业务代码冗余) -->
    <AssignmentDetailDrawer
      :detail-visible="detailDialogVisible"
      @update:detail-visible="detailDialogVisible = $event"
      :detail-data="detailData"
      :grade-visible="gradeDialogVisible"
      @update:grade-visible="gradeDialogVisible = $event"
      :grade-data="gradeData"
      :has-teacher-grade="hasTeacherGrade"
      :teacher-feedback="teacherFeedback"
      :submit-visible="submitDialogVisible"
      @update:submit-visible="submitDialogVisible = $event"
      :selected-assignment="selectedAssignment"
      :quiz-mode="quizMode"
      :quiz-submitted="quizSubmitted"
      :quiz-result="quizResult"
      :submitting="submitting"
      :submit-content="submitContent"
      :quiz-answers="quizAnswers"
      :question-type-map="questionTypeMap"
      @update:submit-content="submitContent = $event"
      @submit-text="submitTextAssignment"
      @submit-quiz="submitQuiz"
      @answer-change="handleAnswerChange"
      @toggle-multi="toggleMultiChoice"
      @file-uploaded="handleFileUploaded"
      @file-removed="handleFileRemoved"
    />
  </div>
</template>

<style scoped lang="scss">
.assignments-view-container {
  display: flex;
  flex-direction: column;
  gap: clamp(20px, 3.5vh, 32px);
  padding: clamp(16px, 3vw, 36px);
  max-width: 1560px;
  margin: 0 auto;
  width: 100%;
}

.header-section {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 20px;

  .title-wrap {
    .badge-tag {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 5px 14px;
      background: var(--color-primary-tint, #FFF3E6);
      color: var(--color-primary-dark, #E66A00);
      border: 1px solid rgba(255, 138, 0, 0.28);
      border-radius: 99px;
      font-size: 12px;
      font-weight: 700;
      margin-bottom: 12px;
    }

    .page-title {
      font-size: clamp(24px, 2.8vw, 36px);
      font-weight: 800;
      color: var(--text-main, #2C241B);
      margin: 0 0 8px;
      letter-spacing: -0.8px;

      .accent-orange {
        color: var(--color-primary, #FF8A00);
      }
    }

    .page-subtitle {
      font-size: clamp(13px, 1.1vw, 15px);
      color: var(--text-regular, #594D41);
      margin: 0;
      max-width: 680px;
      line-height: 1.6;
    }
  }
}

.filter-pills {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  background: var(--bg-surface-glass, rgba(255, 255, 255, 0.8));
  padding: 6px;
  border-radius: 99px;
  border: 1px solid var(--border-glass, rgba(255, 176, 58, 0.22));
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.03);
}

.filter-pill {
  padding: 8px 18px;
  border-radius: 99px;
  border: none;
  background: transparent;
  color: var(--text-regular, #594D41);
  font-size: 13px;
  font-weight: 600;
  display: flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);

  &:hover {
    color: var(--color-primary, #FF8A00);
  }

  &.active {
    background: var(--gradient-primary, linear-gradient(135deg, #FF8A00, #FFB03A));
    color: #ffffff;
    box-shadow: 0 4px 12px var(--color-primary-glow, rgba(255, 138, 0, 0.3));
  }
}

.bento-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(360px, 1fr));
  gap: clamp(16px, 2vw, 24px);
  min-height: 200px;
}

.empty-box {
  grid-column: 1 / -1;
  background: var(--bg-surface-glass, rgba(255, 255, 255, 0.8));
  border: 1px dashed var(--border-glass, rgba(255, 176, 58, 0.3));
  border-radius: var(--radius-lg, 20px);
  padding: 40px;
  display: flex;
  align-items: center;
  justify-content: center;
}
</style>
