<script setup lang="ts">
import { useAuthStore } from '@/stores/auth'
import { useRouter } from 'vue-router'

const authStore = useAuthStore()
const router = useRouter()
</script>

<template>
  <div class="bento-welcome-header">
    <div class="welcome-content">
      <div class="header-badge">
        <span class="sparkle">✦</span>
        <span>数字媒体学院（计算机学院） · AI 智能导学与实践</span>
      </div>
      <h1 class="welcome-title">
        你好，<span class="highlight">{{ authStore.user?.name || authStore.user?.username || '同学' }}</span>！今天准备探索什么新知识？
      </h1>
      <p class="ai-recommendation">
        <span class="pulse-indicator"></span>
        <b>AI 助教建议：</b>检测到你在【在线编程与错题巩固】部分有较大提升空间，建议先完成智能错题自测。
      </p>
    </div>

    <div class="welcome-action">
      <button class="ai-start-btn" @click="router.push('/ai-chat')">
        <el-icon :size="18"><ChatDotRound /></el-icon>
        <span>立即与 AI 智学伴侣对话</span>
      </button>
    </div>
  </div>
</template>

<style scoped lang="scss">
.bento-welcome-header {
  background: var(--bg-surface-glass);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border: 1px solid var(--border-glass);
  border-radius: var(--radius-bento);
  padding: 28px 32px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  box-shadow: var(--shadow-bento);
  gap: 20px;
  position: relative;
  overflow: hidden;

  &::before {
    content: '';
    position: absolute;
    top: 0;
    right: 0;
    width: 380px;
    height: 100%;
    background: radial-gradient(circle at top right, rgba(255, 138, 0, 0.15) 0%, transparent 70%);
    pointer-events: none;
  }
}

.welcome-content {
  display: flex;
  flex-direction: column;
  gap: 10px;

  .header-badge {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    font-weight: 600;
    color: var(--color-primary-dark);
    background: var(--color-primary-tint);
    padding: 4px 12px;
    border-radius: 99px;
    width: fit-content;
    border: 1px solid rgba(255, 138, 0, 0.25);
  }

  .welcome-title {
    margin: 0;
    font-size: 26px;
    font-weight: 800;
    color: var(--text-main);
    letter-spacing: -0.5px;

    .highlight {
      color: var(--color-primary);
    }
  }

  .ai-recommendation {
    margin: 0;
    font-size: 13px;
    color: var(--text-regular);
    display: flex;
    align-items: center;
    gap: 8px;

    b {
      color: var(--color-primary-dark);
    }
  }
}

.pulse-indicator {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--color-primary);
  box-shadow: 0 0 0 rgba(255, 138, 0, 0.6);
  animation: pulse 2s infinite;
  flex-shrink: 0;
}

@keyframes pulse {
  0% { box-shadow: 0 0 0 0 rgba(255, 138, 0, 0.7); }
  70% { box-shadow: 0 0 0 8px rgba(255, 138, 0, 0); }
  100% { box-shadow: 0 0 0 0 rgba(255, 138, 0, 0); }
}

.ai-start-btn {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 24px;
  background: var(--gradient-primary);
  color: #fff;
  border: none;
  border-radius: var(--radius-md);
  font-size: 14px;
  font-weight: 700;
  cursor: pointer;
  box-shadow: 0 6px 20px var(--color-primary-glow);
  transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
  white-space: nowrap;

  &:hover {
    transform: translateY(-2px);
    box-shadow: 0 10px 28px rgba(255, 138, 0, 0.45);
  }
}
</style>
