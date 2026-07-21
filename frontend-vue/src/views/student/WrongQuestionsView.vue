<script setup lang="ts">
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useWrongQuestions } from '@/composables/useWrongQuestions'
import WrongQuestionCard from '@/components/practice/WrongQuestionCard.vue'
import { Warning, MagicStick, Check, Filter, Reading } from '@element-plus/icons-vue'

const router = useRouter()
const {
  questions,
  loading,
  analyzingId,
  activeFilter,
  selectedSubject,
  subjectsList,
  filteredQuestions,
  loadQuestions,
  difficultyBadge,
  analyzeQuestion,
  toggleMastered
} = useWrongQuestions()

onMounted(() => {
  loadQuestions()
})
</script>

<template>
  <div class="wrong-questions-view-container">
    <!-- 顶栏介绍横幅与跳转练题引导 -->
    <div class="page-banner">
      <div class="banner-info">
        <div class="tag-pill"><el-icon><Warning /></el-icon> AI 苏格拉底错因回溯中心</div>
        <h1 class="page-title">全维度错题池与 <span class="accent-orange">苏格拉底式自省</span></h1>
        <p class="page-subtitle">汇总每一次作业与演练中的认知误区，经由 AI 导师分析核心错因归类，助力专项突破。</p>
      </div>

      <div class="banner-action">
        <button type="button" class="btn-to-practice" @click="router.push('/practice')">
          <el-icon><Reading /></el-icon>
          <span>进入错题智能变式练与自适应模拟</span>
        </button>
      </div>
    </div>

    <!-- 筛选切签与分类过滤栏 -->
    <div class="filter-controls">
      <div class="tabs-group">
        <button
          type="button"
          :class="['tab-pill', { active: activeFilter === 'unmastered' }]"
          @click="activeFilter = 'unmastered'"
        >
          <span>攻克重点区 ({{ questions.filter(q => !q.mastered).length }})</span>
        </button>
        <button
          type="button"
          :class="['tab-pill', { active: activeFilter === 'mastered' }]"
          @click="activeFilter = 'mastered'"
        >
          <span>已攻克存档 ({{ questions.filter(q => q.mastered).length }})</span>
        </button>
        <button
          type="button"
          :class="['tab-pill', { active: activeFilter === 'all' }]"
          @click="activeFilter = 'all'"
        >
          <span>全量错题池 ({{ questions.length }})</span>
        </button>
      </div>

      <div class="subject-filter">
        <el-icon><Filter /></el-icon>
        <span class="label">知识点划分：</span>
        <el-select v-model="selectedSubject" size="default" style="width: 200px">
          <el-option label="全部知识模块" value="all" />
          <el-option
            v-for="sub in subjectsList.filter(s => s !== 'all')"
            :key="sub"
            :label="sub"
            :value="sub"
          />
        </el-select>
      </div>
    </div>

    <!-- 错题卡片流展示区 -->
    <div v-loading="loading" class="questions-list">
      <div v-if="filteredQuestions.length === 0 && !loading" class="empty-box">
        <el-empty description="当前分类下暂无错题记录，太棒了，继续保持高分水准！" :image-size="130" />
      </div>

      <WrongQuestionCard
        v-for="q in filteredQuestions"
        :key="q.id"
        :question="q"
        :analyzing="analyzingId === q.id"
        :difficulty-info="difficultyBadge(q.difficulty_level)"
        @analyze="analyzeQuestion"
        @toggle-mastered="toggleMastered"
      />
    </div>
  </div>
</template>

<style scoped lang="scss">
.wrong-questions-view-container {
  display: flex;
  flex-direction: column;
  gap: clamp(20px, 3vh, 28px);
  padding: clamp(16px, 3vw, 36px);
  max-width: 1400px;
  margin: 0 auto;
  width: 100%;
}

.page-banner {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 20px;

  .banner-info {
    .tag-pill {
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
      font-size: clamp(24px, 2.6vw, 34px);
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
      max-width: 660px;
      line-height: 1.6;
    }
  }

  .banner-action {
    .btn-to-practice {
      height: 46px;
      padding: 0 24px;
      border-radius: 14px;
      background: var(--gradient-primary, linear-gradient(135deg, #FF8A00, #FFB03A));
      border: none;
      color: #ffffff;
      font-size: 14px;
      font-weight: 700;
      display: inline-flex;
      align-items: center;
      gap: 8px;
      cursor: pointer;
      box-shadow: 0 6px 18px var(--color-primary-glow, rgba(255, 138, 0, 0.3));
      transition: all 0.25s ease;

      &:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 24px rgba(255, 138, 0, 0.45);
      }
    }
  }
}

.filter-controls {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 16px;
  background: var(--bg-surface-glass, rgba(255, 255, 255, 0.8));
  padding: 12px 18px;
  border-radius: 20px;
  border: 1px solid var(--border-glass, rgba(255, 176, 58, 0.22));
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.02);
}

.tabs-group {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.tab-pill {
  padding: 8px 18px;
  border-radius: 99px;
  border: none;
  background: transparent;
  color: var(--text-regular, #594D41);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.25s ease;

  &:hover {
    color: var(--color-primary, #FF8A00);
  }

  &.active {
    background: var(--color-primary-tint, #FFF3E6);
    color: var(--color-primary-dark, #E66A00);
    font-weight: 700;
  }
}

.subject-filter {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: var(--text-regular, #594D41);
}

.questions-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-height: 200px;
}

.empty-box {
  background: var(--bg-surface-glass, rgba(255, 255, 255, 0.8));
  border: 1px dashed var(--border-glass, rgba(255, 176, 58, 0.3));
  border-radius: var(--radius-lg, 20px);
  padding: 48px;
  display: flex;
  align-items: center;
  justify-content: center;
}
</style>
