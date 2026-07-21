<script setup lang="ts">
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { LineChart, RadarChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, LegendComponent, RadarComponent } from 'echarts/components'

use([CanvasRenderer, LineChart, RadarChart, GridComponent, TooltipComponent, LegendComponent, RadarComponent])

defineProps<{
  trendOption: Record<string, unknown> | null
  radarOption: Record<string, unknown> | null
}>()
</script>

<template>
  <div class="bento-charts-row">
    <!-- 学习趋势图便当卡 (7 col) -->
    <div class="bento-chart-card chart-left">
      <div class="card-header">
        <div class="header-title">
          <span class="dot orange"></span>
          <span>近期学习互动趋势（30天）</span>
        </div>
      </div>
      <div class="chart-container">
        <v-chart v-if="trendOption" :option="trendOption" class="vchart-box" autoresize />
        <div v-else class="empty-chart">暂无近30天足迹，快去 AI 助教和作业中心打卡吧</div>
      </div>
    </div>

    <!-- 雷达图便当卡 (5 col) -->
    <div class="bento-chart-card chart-right">
      <div class="card-header">
        <div class="header-title">
          <span class="dot apricot"></span>
          <span>多维度知识点掌握雷达</span>
        </div>
      </div>
      <div class="chart-container">
        <v-chart v-if="radarOption" :option="radarOption" class="vchart-box" autoresize />
        <div v-else class="empty-chart">完成智能错题及作业练习后自动分析</div>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.bento-charts-row {
  display: grid;
  grid-template-columns: 7fr 5fr;
  gap: 20px;
}

.bento-chart-card {
  background: var(--bg-surface-glass);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border: 1px solid var(--border-glass);
  border-radius: var(--radius-bento);
  padding: 22px 24px;
  display: flex;
  flex-direction: column;
  box-shadow: var(--shadow-bento);
  transition: all 0.3s ease;

  &:hover {
    box-shadow: var(--shadow-hover);
  }
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;

  .header-title {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 15px;
    font-weight: 700;
    color: var(--text-main);

    .dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      &.orange { background: var(--color-primary); }
      &.apricot { background: #FFB03A; }
    }
  }
}

.chart-container {
  flex: 1;
  min-height: 280px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.vchart-box {
  width: 100%;
  height: 280px;
}

.empty-chart {
  color: var(--text-muted);
  font-size: 13px;
  background: var(--color-primary-tint);
  padding: 24px;
  border-radius: var(--radius-md);
  text-align: center;
  width: 80%;
}
</style>
