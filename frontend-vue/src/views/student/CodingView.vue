<script setup lang="ts">
import { useCodingSandbox } from '@/composables/useCodingSandbox'
import CodingPanel from '@/components/coding/CodingPanel.vue'
import CodingReviewDrawer from '@/components/coding/CodingReviewDrawer.vue'
import { Cpu, MagicStick } from '@element-plus/icons-vue'

const {
  language,
  code,
  output,
  running,
  reviewing,
  aiReview,
  reviewDrawerVisible,
  executionStatus,
  executionTimeMs,
  presetTemplates,
  changeLanguage,
  applyPreset,
  runCode,
  aiReviewCode
} = useCodingSandbox()
</script>

<template>
  <div class="coding-view-container">
    <!-- 头部横幅与沙盒导言 -->
    <div class="page-banner">
      <div class="banner-info">
        <div class="tag-pill"><el-icon><Cpu /></el-icon> 实时极客云沙盒执行引擎</div>
        <h1 class="page-title">AI 互动编程实验室与 <span class="accent-orange">多模态创意验证</span></h1>
        <p class="page-subtitle">支持 Python / JavaScript / C++ 等 5 大编程语言即时在线编译调试，配合 AI 导师全维度架构审查与复杂度剖析。</p>
      </div>
    </div>

    <!-- 便当盒架构的编程双屏控制器 -->
    <CodingPanel
      v-model:code="code"
      :language="language"
      :output="output"
      :running="running"
      :reviewing="reviewing"
      :execution-status="executionStatus"
      :execution-time-ms="executionTimeMs"
      :preset-templates="presetTemplates"
      @change-language="changeLanguage"
      @apply-preset="applyPreset"
      @run-code="runCode"
      @review-code="aiReviewCode"
    />

    <!-- AI 多维代码评审报告抽屉 -->
    <CodingReviewDrawer
      v-model:visible="reviewDrawerVisible"
      :review-text="aiReview"
      :reviewing="reviewing"
      :language="language"
    />
  </div>
</template>

<style scoped lang="scss">
.coding-view-container {
  display: flex;
  flex-direction: column;
  gap: clamp(20px, 3vh, 28px);
  padding: clamp(16px, 3vw, 36px);
  max-width: 1560px;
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
      max-width: 720px;
      line-height: 1.6;
    }
  }
}
</style>
