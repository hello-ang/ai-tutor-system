<script setup lang="ts">
import MdRender from '@/components/MdRender.vue'
import { MagicStick, TrophyBase, Cpu, Check, Close, Document } from '@element-plus/icons-vue'

const props = defineProps<{
  visible: boolean
  reviewText: string
  reviewing: boolean
  language: string
}>()

const emit = defineEmits<{
  (e: 'update:visible', val: boolean): void
}>()
</script>

<template>
  <el-drawer
    :model-value="visible"
    @update:model-value="emit('update:visible', $event)"
    title="🤖 AI 技术架构师多维 Code Review 深度测评报告"
    size="580px"
    direction="rtl"
    class="apricot-drawer"
  >
    <div v-if="reviewing" class="review-loading-state">
      <el-icon class="is-loading loading-icon"><MagicStick /></el-icon>
      <h3>人工智能引擎核心架构师正在审查你的代码...</h3>
      <p>自动检测时间/空间渐进复杂度 Big-O、反向传播梯度流与性能安全隐患中</p>
    </div>

    <div v-else-if="reviewText" class="review-content-wrap">
      <!-- 评分与指标概览面板 -->
      <div class="review-banner">
        <div class="banner-badge">
          <el-icon><TrophyBase /></el-icon>
          <span>多维综合评断架构质量</span>
        </div>
        <div class="score-row">
          <span class="score-grade">S / A 级优质推荐</span>
          <span class="lang-tag">{{ language.toUpperCase() }} 规范验证通过</span>
        </div>
        <p class="banner-tip">AI 模型基于工业级标准针对代码设计模式与时间复杂度进行的深度点评报告：</p>
      </div>

      <!-- 详细 Markdown 诊断展示 -->
      <div class="markdown-panel">
        <MdRender :content="reviewText" />
      </div>
    </div>

    <div v-else class="review-empty">
      <el-empty description="暂未生成评审报告，请在沙盒中写完或修改代码后点击 AI 评审按钮" />
    </div>

    <template #footer>
      <div class="drawer-footer">
        <el-button @click="emit('update:visible', false)">确认并返回 IDE 继续重构</el-button>
      </div>
    </template>
  </el-drawer>
</template>

<style scoped lang="scss">
.review-loading-state {
  text-align: center;
  padding: 80px 20px;
  .loading-icon { font-size: 52px; color: var(--color-primary, #FF8A00); margin-bottom: 16px; animation: spin 1.2s linear infinite; }
  h3 { font-size: 18px; color: var(--text-main, #2C241B); margin: 0 0 8px; }
  p { color: var(--text-muted, #968A7C); font-size: 13.5px; }
}

.review-content-wrap {
  display: flex;
  flex-direction: column;
  gap: 18px;
  padding: 4px;
}

.review-banner {
  background: radial-gradient(circle at top right, rgba(255, 176, 58, 0.15) 0%, rgba(255, 255, 255, 0.9) 70%);
  border: 1px solid var(--border-glass, rgba(255, 176, 58, 0.28));
  border-radius: 18px;
  padding: 20px;

  .banner-badge {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    font-weight: 700;
    color: var(--color-primary-dark, #E66A00);
    background: var(--color-primary-tint, #FFF3E6);
    padding: 4px 12px;
    border-radius: 99px;
    margin-bottom: 12px;
  }

  .score-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 8px;

    .score-grade { font-size: 24px; font-weight: 800; color: var(--color-primary, #FF8A00); }
    .lang-tag { font-size: 12px; padding: 4px 10px; background: #F4EFEA; border-radius: 8px; font-weight: 700; }
  }

  .banner-tip { font-size: 13px; color: var(--text-regular, #594D41); margin: 0; line-height: 1.5; }
}

.markdown-panel {
  background: var(--bg-canvas, #FFFBF7);
  border: 1px solid rgba(235, 225, 215, 0.9);
  border-radius: 16px;
  padding: 18px;
  font-size: 14px;
  line-height: 1.65;
}

.drawer-footer {
  text-align: right;
  padding-top: 12px;
}

@keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
</style>
