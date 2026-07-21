<script setup lang="ts">
import type { WrongQuestion } from '@/types/api'
import MdRender from '@/components/MdRender.vue'
import { MagicStick, Check, CircleClose, CollectionTag, ArrowDown, ArrowUp } from '@element-plus/icons-vue'
import { ref } from 'vue'

const props = defineProps<{
  question: WrongQuestion
  analyzing: boolean
  difficultyInfo: { text: string; color: string; bg: string }
}>()

const emit = defineEmits<{
  (e: 'analyze', item: WrongQuestion): void
  (e: 'toggle-mastered', item: WrongQuestion): void
}>()

const expandAI = ref(false)
</script>

<template>
  <div class="wrong-q-card" :class="{ 'is-mastered': question.mastered }">
    <!-- 头部：状态标与操作区 -->
    <div class="card-top-bar">
      <div class="top-tags">
        <span class="diff-badge" :style="{ backgroundColor: difficultyInfo.bg, color: difficultyInfo.color }">
          {{ difficultyInfo.text }}
        </span>
        <span class="kp-tag">
          <el-icon><CollectionTag /></el-icon>
          {{ question.knowledge_point || '系统默认知识点池' }}
        </span>
        <span v-if="question.mastered" class="master-tag is-yes">
          <el-icon><Check /></el-icon> 已标记掌握
        </span>
        <span v-else class="master-tag is-no">
          专项攻克重点
        </span>
      </div>

      <div class="top-actions">
        <button
          type="button"
          :class="['btn-master', { active: question.mastered }]"
          @click="emit('toggle-mastered', question)"
        >
          <el-icon><Check /></el-icon>
          <span>{{ question.mastered ? '重置攻克状态' : '标为已攻克' }}</span>
        </button>

        <button
          type="button"
          class="btn-ai-diag"
          :disabled="analyzing"
          @click="emit('analyze', question)"
        >
          <el-icon class="magic-icon" :class="{ 'is-spinning': analyzing }"><MagicStick /></el-icon>
          <span>{{ question.ai_analysis ? '重新 AI 诊断' : 'AI 苏格拉底诊断' }}</span>
        </button>
      </div>
    </div>

    <!-- 题目原文本与题目主区 -->
    <div class="question-main-box">
      <div class="q-content">{{ question.question_content }}</div>
    </div>

    <!-- 答案对比双色条 -->
    <div class="answers-compare-row">
      <div class="ans-pill wrong-ans">
        <el-icon><CircleClose /></el-icon>
        <span class="ans-label">你的作答 / 盲区：</span>
        <span class="ans-val">{{ question.student_answer || '未作答 (空白交卷)' }}</span>
      </div>
      <div class="ans-pill right-ans">
        <el-icon><Check /></el-icon>
        <span class="ans-label">参考正解：</span>
        <span class="ans-val">{{ question.correct_answer || '参阅课程标准答案' }}</span>
      </div>
    </div>

    <!-- AI 诊断结果折叠抽屉 -->
    <div v-if="question.ai_analysis" class="ai-analysis-drawer">
      <div class="drawer-header" @click="expandAI = !expandAI">
        <div class="header-title">
          <el-icon><MagicStick /></el-icon>
          <span>AI 错因深度归类与启发性引导点拨</span>
        </div>
        <el-icon class="arrow-icon"><component :is="expandAI ? ArrowUp : ArrowDown" /></el-icon>
      </div>

      <div v-show="expandAI || question.ai_analysis.length < 300" class="drawer-body">
        <MdRender :content="question.ai_analysis" />
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.wrong-q-card {
  background: var(--bg-surface-glass, rgba(255, 255, 255, 0.85));
  backdrop-filter: blur(20px);
  border: 1px solid var(--border-glass, rgba(255, 176, 58, 0.22));
  border-radius: var(--radius-lg, 20px);
  padding: clamp(16px, 2.2vw, 24px);
  display: flex;
  flex-direction: column;
  gap: 16px;
  box-shadow: var(--shadow-bento);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  position: relative;

  &:hover {
    transform: translateY(-4px);
    box-shadow: var(--shadow-hover);
    border-color: rgba(255, 138, 0, 0.45);
  }

  &.is-mastered {
    background: radial-gradient(circle at top right, rgba(0, 196, 159, 0.05) 0%, rgba(255, 255, 255, 0.9) 60%);
    opacity: 0.82;
  }
}

.card-top-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.top-tags {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.diff-badge {
  padding: 4px 12px;
  border-radius: 99px;
  font-size: 12px;
  font-weight: 700;
}

.kp-tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 12px;
  background: #F4EFEA;
  color: var(--text-regular, #594D41);
  border-radius: 99px;
  font-size: 12px;
}

.master-tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 12px;
  border-radius: 99px;
  font-size: 12px;
  font-weight: 600;

  &.is-yes {
    background: #E6F8F3;
    color: #008B70;
  }
  &.is-no {
    background: #FFF3E6;
    color: #E66A00;
  }
}

.top-actions {
  display: flex;
  align-items: center;
  gap: 8px;

  button {
    height: 36px;
    padding: 0 14px;
    border-radius: 12px;
    font-size: 13px;
    font-weight: 600;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    cursor: pointer;
    transition: all 0.2s ease;
  }

  .btn-master {
    background: #ffffff;
    border: 1px solid var(--border-glass, rgba(255, 176, 58, 0.3));
    color: var(--text-regular, #594D41);

    &:hover, &.active {
      background: #E6F8F3;
      border-color: #00C49F;
      color: #008B70;
    }
  }

  .btn-ai-diag {
    background: var(--gradient-primary, linear-gradient(135deg, #FF8A00, #FFB03A));
    border: none;
    color: #ffffff;
    box-shadow: 0 4px 12px var(--color-primary-glow, rgba(255, 138, 0, 0.25));

    &:hover:not(:disabled) {
      transform: translateY(-2px);
      box-shadow: 0 6px 16px rgba(255, 138, 0, 0.45);
    }
    &:disabled {
      opacity: 0.6;
      cursor: not-allowed;
    }
  }
}

.question-main-box {
  background: var(--bg-canvas, #FFFBF7);
  border: 1px solid rgba(255, 176, 58, 0.15);
  border-radius: 16px;
  padding: 16px 18px;

  .q-content {
    font-size: 15px;
    line-height: 1.65;
    color: var(--text-main, #2C241B);
  }
}

.answers-compare-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 12px;
}

.ans-pill {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 16px;
  border-radius: 14px;
  font-size: 13.5px;
  line-height: 1.4;

  .ans-label {
    font-weight: 700;
  }
  .ans-val {
    font-weight: 600;
    flex: 1;
    word-break: break-all;
  }
}

.wrong-ans {
  background: #FFEBEE;
  color: #D32F2F;
  border: 1px solid rgba(211, 47, 47, 0.2);
}

.right-ans {
  background: #E6F8F3;
  color: #008B70;
  border: 1px solid rgba(0, 196, 159, 0.25);
}

.ai-analysis-drawer {
  background: linear-gradient(135deg, #FFF3E6, #FFE6CC);
  border: 1px solid rgba(255, 138, 0, 0.35);
  border-radius: 16px;
  overflow: hidden;

  .drawer-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 14px 18px;
    cursor: pointer;
    background: rgba(255, 255, 255, 0.4);

    .header-title {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 14px;
      font-weight: 700;
      color: var(--color-primary-dark, #E66A00);
    }
  }

  .drawer-body {
    padding: 16px 18px;
    font-size: 14px;
    line-height: 1.65;
    color: var(--text-main, #2C241B);
    border-top: 1px dashed rgba(255, 138, 0, 0.25);
  }
}

.is-spinning {
  animation: spin 1.5s linear infinite;
}

@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}
</style>
