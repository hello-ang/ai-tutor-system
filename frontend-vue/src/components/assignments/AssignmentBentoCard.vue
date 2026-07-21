<script setup lang="ts">
import { computed } from 'vue'
import type { Assignment } from '@/types/api'
import { Document, Timer, CollectionTag, MagicStick, TrophyBase, Right } from '@element-plus/icons-vue'

const props = defineProps<{
  assignment: Assignment
  statusInfo: { type: 'info' | 'warning' | 'success' | 'danger'; label: string; color: string }
}>()

const emit = defineEmits<{
  (e: 'view-detail', item: Assignment): void
  (e: 'open-submit', item: Assignment): void
  (e: 'view-grade', item: Assignment): void
}>()

const isOnlinePractice = computed(() => props.assignment.assignment_source === 'question_bank')
const isGraded = computed(() => props.assignment.status === 'graded')
const isPending = computed(() => props.assignment.status === 'pending')

const computedStatusLabel = computed(() => {
  if (props.assignment.status === 'graded') {
    const hasAi = !!props.assignment.ai_feedback
    const hasManual = !!props.assignment.feedback
    if (hasAi && hasManual) return 'AI/人工已批'
    if (hasAi) return 'AI已批阅'
    return '人工已批'
  }
  if (props.assignment.status === 'submitted') {
    return '已提交/待阅'
  }
  return props.statusInfo.label
})

const formattedDate = computed(() => {
  if (!props.assignment.due_date) return '长期开放'
  return new Date(props.assignment.due_date).toLocaleString('zh-CN', {
    month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'
  })
})
</script>

<template>
  <div class="assignment-bento-card" :class="{ 'is-graded': isGraded, 'is-pending': isPending }">
    <!-- 顶部状态栏与类型微标 -->
    <div class="card-header">
      <div class="header-tags">
        <span class="status-badge" :style="{ backgroundColor: statusInfo.color + '22', color: statusInfo.color, borderColor: statusInfo.color + '55' }">
          <span class="status-dot" :style="{ backgroundColor: statusInfo.color }"></span>
          {{ computedStatusLabel }}
        </span>
        <span v-if="isOnlinePractice" class="practice-tag">
          <el-icon><MagicStick /></el-icon> AI 在线演练
        </span>
      </div>

      <!-- 已出分时高亮展示得分 -->
      <div v-if="assignment.score != null" class="score-pill">
        <el-icon><TrophyBase /></el-icon>
        <span class="score-number">{{ assignment.score }}</span>
        <span class="score-total">/{{ assignment.total_score }}</span>
      </div>
    </div>

    <!-- 题目主标题与说明 -->
    <div class="card-body">
      <h3 class="assignment-title" @click="emit('view-detail', assignment)">
        {{ assignment.title }}
      </h3>
      <p class="assignment-desc">{{ assignment.description || '由数字媒体学院（计算机学院）AI 智能导学平台分发，请及时查阅完成。' }}</p>
    </div>

    <!-- 元信息：课程归属与截止倒计时 -->
    <div class="card-meta">
      <div class="meta-item">
        <el-icon><CollectionTag /></el-icon>
        <span>{{ assignment.course_name || assignment.class_name || '公共基础练习' }}</span>
      </div>
      <div class="meta-item">
        <el-icon><Timer /></el-icon>
        <span>截止时间：{{ formattedDate }}</span>
      </div>
    </div>

    <!-- 底部操作与通道按钮 (使用 clamp 弹性排版) -->
    <div class="card-actions">
      <button type="button" class="btn-detail" @click="emit('view-detail', assignment)">
        <el-icon><Document /></el-icon>
        <span>要求详情</span>
      </button>

      <button
        v-if="isPending"
        type="button"
        class="btn-action primary-glow"
        @click="emit('open-submit', assignment)"
      >
        <span>{{ isOnlinePractice ? '立即答题 · 智能测评' : '撰写提交 · AI Code/预评' }}</span>
        <el-icon><Right /></el-icon>
      </button>

      <button
        v-else-if="isGraded"
        type="button"
        class="btn-action graded-view"
        @click="emit('view-grade', assignment)"
      >
        <el-icon><TrophyBase /></el-icon>
        <span>查看 AI 维度评分与批阅反馈</span>
      </button>

      <div v-else class="status-locked">
        <span>作业流程已流转</span>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.assignment-bento-card {
  background: var(--bg-surface-glass, rgba(255, 255, 255, 0.82));
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border: 1px solid var(--border-glass, rgba(255, 176, 58, 0.22));
  border-radius: var(--radius-lg, 20px);
  padding: clamp(16px, 2.5vw, 24px);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 16px;
  box-shadow: var(--shadow-bento);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  position: relative;
  overflow: hidden;

  &::before {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 4px;
    background: transparent;
    transition: background 0.3s ease;
  }

  &:hover {
    transform: translateY(-5px);
    box-shadow: var(--shadow-hover);
    border-color: rgba(255, 138, 0, 0.45);

    &::before {
      background: var(--gradient-primary, linear-gradient(135deg, #FF8A00, #FFB03A));
    }
  }

  &.is-pending {
    background: radial-gradient(circle at top right, rgba(255, 176, 58, 0.08) 0%, rgba(255, 255, 255, 0.88) 60%);
  }

  &.is-graded {
    background: radial-gradient(circle at top right, rgba(0, 196, 159, 0.06) 0%, rgba(255, 255, 255, 0.88) 60%);
  }
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.header-tags {
  display: flex;
  align-items: center;
  gap: 8px;
}

.status-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: 99px;
  font-size: 12px;
  font-weight: 700;
  border: 1px solid transparent;

  .status-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
  }
}

.practice-tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  background: var(--color-primary-tint, #FFF3E6);
  color: var(--color-primary-dark, #E66A00);
  border: 1px solid rgba(255, 138, 0, 0.28);
  border-radius: 99px;
  font-size: 11px;
  font-weight: 600;
}

.score-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 12px;
  background: linear-gradient(135deg, #FFF3E6, #FFE6CC);
  border: 1px solid #FFB03A;
  border-radius: 99px;
  color: var(--color-primary-dark, #E66A00);
  font-weight: 800;

  .score-number {
    font-size: 16px;
  }
  .score-total {
    font-size: 11px;
    color: var(--text-muted, #968A7C);
  }
}

.card-body {
  .assignment-title {
    font-size: clamp(16px, 1.4vw, 19px);
    font-weight: 700;
    color: var(--text-main, #2C241B);
    margin: 0 0 6px;
    cursor: pointer;
    line-height: 1.35;
    transition: color 0.2s ease;

    &:hover {
      color: var(--color-primary, #FF8A00);
    }
  }

  .assignment-desc {
    font-size: 13px;
    color: var(--text-regular, #594D41);
    line-height: 1.55;
    margin: 0;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }
}

.card-meta {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
  padding-top: 8px;
  border-top: 1px dashed var(--border-subtle, rgba(235, 225, 215, 0.7));

  .meta-item {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    color: var(--text-muted, #968A7C);
  }
}

.card-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;

  button {
    height: 38px;
    border-radius: var(--radius-md, 14px);
    font-size: 13px;
    font-weight: 600;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    cursor: pointer;
    transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
  }

  .btn-detail {
    padding: 0 14px;
    background: #ffffff;
    border: 1px solid var(--border-glass, rgba(255, 176, 58, 0.28));
    color: var(--text-regular, #594D41);

    &:hover {
      background: var(--color-primary-tint, #FFF3E6);
      border-color: var(--color-primary, #FF8A00);
      color: var(--color-primary-dark, #E66A00);
    }
  }

  .btn-action {
    flex: 1;
    min-width: 180px;
    padding: 0 18px;
    border: none;
  }

  .primary-glow {
    background: var(--gradient-primary, linear-gradient(135deg, #FF8A00, #FFB03A));
    color: #ffffff;
    box-shadow: 0 4px 16px var(--color-primary-glow, rgba(255, 138, 0, 0.28));

    &:hover {
      transform: translateY(-2px);
      box-shadow: 0 6px 20px rgba(255, 138, 0, 0.45);
    }
  }

  .graded-view {
    background: linear-gradient(135deg, #E6F8F3, #D1F2EA);
    color: #008B70;
    border: 1px solid rgba(0, 196, 159, 0.35);

    &:hover {
      background: #00C49F;
      color: #ffffff;
      transform: translateY(-2px);
    }
  }

  .status-locked {
    flex: 1;
    text-align: center;
    font-size: 12px;
    color: var(--text-light, #C8BFA8);
    padding: 8px;
  }
}
</style>
