<script setup lang="ts">
defineProps<{
  stats: {
    assignments: { total: number; pending: number; submitted: number }
    practice: { total: number; correct: number }
    wrongQuestions: { total: number; mastered: number }
  }
}>()
</script>

<template>
  <div class="bento-stats-grid">
    <!-- 作业进度卡 -->
    <div class="bento-stat-card card-orange" @click="$router.push('/assignments')">
      <div class="card-icon-wrap">
        <el-icon :size="26"><Edit /></el-icon>
      </div>
      <div class="card-main">
        <span class="stat-number">{{ stats.assignments.total }}</span>
        <span class="stat-title">作业任务总数</span>
      </div>
      <div class="stat-sub">
        <div class="sub-pill pending">待办 <b>{{ stats.assignments.pending }}</b></div>
        <div class="sub-pill done">已交 <b>{{ stats.assignments.submitted }}</b></div>
      </div>
    </div>

    <!-- 智能练习卡 -->
    <div class="bento-stat-card card-apricot" @click="$router.push('/practice')">
      <div class="card-icon-wrap">
        <el-icon :size="26"><Reading /></el-icon>
      </div>
      <div class="card-main">
        <span class="stat-number">{{ stats.practice.total }}</span>
        <span class="stat-title">练习答题总次数</span>
      </div>
      <div class="stat-sub">
        <div class="sub-pill correct">正确率 <b>{{ stats.practice.total ? Math.round((stats.practice.correct / stats.practice.total) * 100) : 0 }}%</b></div>
        <div class="sub-pill total">正确 <b>{{ stats.practice.correct }}</b></div>
      </div>
    </div>

    <!-- 错题掌握卡 -->
    <div class="bento-stat-card card-amber" @click="$router.push('/wrong-questions')">
      <div class="card-icon-wrap">
        <el-icon :size="26"><Warning /></el-icon>
      </div>
      <div class="card-main">
        <span class="stat-number">{{ stats.wrongQuestions.total }}</span>
        <span class="stat-title">错题收录总数</span>
      </div>
      <div class="stat-sub">
        <div class="sub-pill mastered">掌握率 <b>{{ stats.wrongQuestions.total ? Math.round((stats.wrongQuestions.mastered / stats.wrongQuestions.total) * 100) : 0 }}%</b></div>
        <div class="sub-pill done">已攻克 <b>{{ stats.wrongQuestions.mastered }}</b></div>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.bento-stats-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 20px;
}

.bento-stat-card {
  background: var(--bg-surface-glass);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  border: 1px solid var(--border-glass);
  border-radius: var(--radius-bento);
  padding: 22px 24px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  box-shadow: var(--shadow-bento);
  cursor: pointer;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  position: relative;
  overflow: hidden;

  &:hover {
    transform: translateY(-4px);
    box-shadow: var(--shadow-hover);
    border-color: var(--color-primary);
  }

  &::before {
    content: '';
    position: absolute;
    top: -40px;
    right: -40px;
    width: 120px;
    height: 120px;
    border-radius: 50%;
    filter: blur(30px);
    pointer-events: none;
  }

  &.card-orange::before { background: rgba(255, 138, 0, 0.22); }
  &.card-apricot::before { background: rgba(255, 176, 58, 0.22); }
  &.card-amber::before { background: rgba(255, 193, 7, 0.22); }
}

.card-icon-wrap {
  width: 52px;
  height: 52px;
  border-radius: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 16px;
  background: var(--color-primary-tint);
  color: var(--color-primary);
  box-shadow: 0 4px 12px var(--color-primary-glow);
}

.card-main {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: 16px;

  .stat-number {
    font-size: 32px;
    font-weight: 800;
    color: var(--text-main);
    line-height: 1;
    letter-spacing: -1px;
  }

  .stat-title {
    font-size: 13px;
    color: var(--text-regular);
    font-weight: 500;
  }
}

.stat-sub {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding-top: 14px;
  border-top: 1px dashed rgba(255, 176, 58, 0.2);

  .sub-pill {
    font-size: 12px;
    padding: 3px 10px;
    border-radius: 6px;
    background: rgba(255, 255, 255, 0.9);
    color: var(--text-regular);

    b {
      color: var(--text-main);
      margin-left: 2px;
    }

    &.pending b { color: #FF8A00; }
    &.correct b { color: #00C49F; }
    &.mastered b { color: #00C49F; }
  }
}
</style>
