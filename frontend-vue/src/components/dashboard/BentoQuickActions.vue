<script setup lang="ts">
import { useRouter } from 'vue-router'
import type { Assignment } from '@/types/api'

defineProps<{
  upcomingAssignments: Assignment[]
}>()

const router = useRouter()

const quickLinks = [
  { path: '/ai-chat', icon: 'ChatDotRound', title: 'AI 智学伴侣', desc: '全天候智能启发式答疑', badge: '热门' },
  { path: '/practice', icon: 'Reading', title: '自适应题库练习', desc: '根据能力短板精准出题' },
  { path: '/wrong-questions', icon: 'Warning', title: '智能错题攻克', desc: '深度错因归纳与变式训练' },
  { path: '/coding', icon: 'Monitor', title: '在线编程沙盒', desc: '五种语言实时 AI Code Review' },
]
</script>

<template>
  <div class="bento-bottom-row">
    <!-- 左侧：快捷智能学习入口 (7 col) -->
    <div class="quick-actions-card">
      <div class="section-title">
        <span>🚀 高频智能学习工具</span>
      </div>
      <div class="quick-links-grid">
        <div
          v-for="item in quickLinks"
          :key="item.path"
          class="quick-tile"
          @click="router.push(item.path)"
        >
          <div class="tile-top">
            <div class="tile-icon">
              <el-icon :size="22"><component :is="item.icon" /></el-icon>
            </div>
            <span v-if="item.badge" class="hot-badge">{{ item.badge }}</span>
          </div>
          <div class="tile-title">{{ item.title }}</div>
          <div class="tile-desc">{{ item.desc }}</div>
        </div>
      </div>
    </div>

    <!-- 右侧：紧急到期作业便当栏 (5 col) -->
    <div class="upcoming-card">
      <div class="section-title">
        <span>⚠️ 待办作业提醒（近3天）</span>
        <span v-if="upcomingAssignments.length > 0" class="task-count-pill">{{ upcomingAssignments.length }}</span>
      </div>

      <div class="tasks-list" v-if="upcomingAssignments.length > 0">
        <div
          v-for="task in upcomingAssignments"
          :key="task.id"
          class="task-item"
          @click="router.push('/assignments')"
        >
          <div class="task-info">
            <span class="task-name">{{ task.title }}</span>
            <span class="task-course">{{ task.course_name || '课程作业' }}</span>
          </div>
          <div class="task-due">
            <el-icon><Clock /></el-icon>
            <span>{{ task.due_date ? new Date(task.due_date).toLocaleDateString('zh-CN') : '近期到期' }}</span>
          </div>
        </div>
      </div>

      <div v-else class="empty-tasks">
        <div class="success-icon">🎉</div>
        <div class="empty-title">太棒了！近期无到期作业积压</div>
        <div class="empty-sub">去进行一轮智能练习或和 AI 聊聊天吧</div>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.bento-bottom-row {
  display: grid;
  grid-template-columns: 7fr 5fr;
  gap: 20px;
}

.quick-actions-card,
.upcoming-card {
  background: var(--bg-surface-glass);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border: 1px solid var(--border-glass);
  border-radius: var(--radius-bento);
  padding: 22px 24px;
  display: flex;
  flex-direction: column;
  box-shadow: var(--shadow-bento);
}

.section-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 15px;
  font-weight: 700;
  color: var(--text-main);
  margin-bottom: 16px;

  .task-count-pill {
    background: #FFEDD5;
    color: #EA580C;
    font-size: 12px;
    padding: 2px 8px;
    border-radius: 99px;
  }
}

.quick-links-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 14px;
  flex: 1;
}

.quick-tile {
  background: #ffffff;
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-lg);
  padding: 16px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  cursor: pointer;
  transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);

  &:hover {
    transform: translateY(-3px);
    border-color: var(--color-primary);
    box-shadow: 0 10px 24px -6px var(--color-primary-glow);
    background: var(--color-primary-tint);

    .tile-icon {
      background: var(--gradient-primary);
      color: #fff;
    }
  }

  .tile-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 12px;

    .tile-icon {
      width: 40px;
      height: 40px;
      border-radius: 12px;
      background: var(--color-primary-tint);
      color: var(--color-primary);
      display: flex;
      align-items: center;
      justify-content: center;
      transition: all 0.2s;
    }

    .hot-badge {
      font-size: 10px;
      font-weight: 700;
      color: #fff;
      background: var(--color-primary);
      padding: 2px 6px;
      border-radius: 6px;
    }
  }

  .tile-title {
    font-size: 14px;
    font-weight: 700;
    color: var(--text-main);
    margin-bottom: 4px;
  }

  .tile-desc {
    font-size: 11px;
    color: var(--text-muted);
    line-height: 1.4;
  }
}

.tasks-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.task-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 14px;
  background: #ffffff;
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-md);
  cursor: pointer;
  transition: all 0.2s;

  &:hover {
    border-color: var(--color-primary);
    background: var(--color-primary-tint);
    transform: translateX(4px);
  }

  .task-info {
    display: flex;
    flex-direction: column;
    gap: 4px;

    .task-name {
      font-size: 13px;
      font-weight: 600;
      color: var(--text-main);
    }
    .task-course {
      font-size: 11px;
      color: var(--text-muted);
    }
  }

  .task-due {
    display: flex;
    align-items: center;
    gap: 4px;
    font-size: 12px;
    color: #EA580C;
    font-weight: 600;
  }
}

.empty-tasks {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 30px 10px;
  text-align: center;
  background: rgba(255, 255, 255, 0.5);
  border-radius: var(--radius-lg);

  .success-icon { font-size: 36px; margin-bottom: 8px; }
  .empty-title { font-size: 14px; font-weight: 700; color: var(--text-main); }
  .empty-sub { font-size: 12px; color: var(--text-muted); margin-top: 4px; }
}
</style>
