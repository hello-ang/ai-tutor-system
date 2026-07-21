<script setup lang="ts">
import { useStudentDashboard } from '@/composables/useStudentDashboard'
import BentoWelcomeHeader from '@/components/dashboard/BentoWelcomeHeader.vue'
import BentoStatCards from '@/components/dashboard/BentoStatCards.vue'
import BentoChartsRow from '@/components/dashboard/BentoChartsRow.vue'
import BentoQuickActions from '@/components/dashboard/BentoQuickActions.vue'

const { loading, stats, upcomingAssignments, trendOption, radarOption } = useStudentDashboard()
</script>

<template>
  <div class="sunlight-dashboard" v-loading="loading">
    <!-- 头部早安导学卡片 -->
    <BentoWelcomeHeader />

    <!-- 核心指标卡片组 -->
    <BentoStatCards :stats="stats" />

    <!-- 趋势与雷达图表层 -->
    <BentoChartsRow :trend-option="trendOption" :radar-option="radarOption" />

    <!-- 快捷工具栏与到期作业提醒卡 -->
    <BentoQuickActions :upcoming-assignments="upcomingAssignments" />
  </div>
</template>

<style scoped lang="scss">
.sunlight-dashboard {
  display: flex;
  flex-direction: column;
  gap: 20px;
  min-height: 100%;
  padding-bottom: 24px;
}
</style>
