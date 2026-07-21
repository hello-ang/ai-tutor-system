<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useRouter } from 'vue-router'
import api from '@/utils/api'
import { wsService, type WebSocketMessage } from '@/utils/websocket'
import { ElNotification, ElMessage } from 'element-plus'

const authStore = useAuthStore()
const router = useRouter()
const isCollapse = ref(false)
const unreadCount = ref(0)

async function loadUnreadCount() {
  try {
    const res = await api.get<{ success: boolean; data: { unread_count: number } }>('/notifications/unread-count')
    unreadCount.value = res.data?.unread_count || 0
  } catch {}
}

function goToNotifications() {
  wsService.markAsRead()
  router.push('/notifications')
}

function goToAiCompanion() {
  if (authStore.user?.role === 'student') {
    router.push('/ai-chat')
  } else {
    router.push('/teacher/ai-questions')
  }
}

onMounted(() => {
  loadUnreadCount()
  
  // 监听 WebSocket 实时通知
  watch(() => wsService.unreadCount.value, (count) => {
    unreadCount.value = count
  })
  
  // 监听新消息弹出通知及触发全站弹幕
  watch(() => wsService.notifications.value[0], (newMsg: WebSocketMessage | undefined) => {
    if (newMsg && newMsg.title) {
      // 弹出标准的右下角通知
      ElNotification({
        title: newMsg.title || '新通知',
        message: newMsg.content || newMsg.message || (newMsg.data ? JSON.stringify(newMsg.data) : ''),
        type: newMsg.priority === 'high' ? 'warning' : 'info',
        duration: 5000,
        onClick: () => {
          goToNotifications()
        }
      })

      // 触发全屏弹幕 (Broadcast Danmaku)
      fireGlobalBarrage(`📢 ${newMsg.title}: ${newMsg.content || ''}`)
    }
  }, { deep: true })
})

// 全局弹幕系统逻辑
interface BarrageItem {
  id: number
  text: string
  top: string
  duration: number
}
const globalBarrages = ref<BarrageItem[]>([])
let barrageIdCounter = 0

function fireGlobalBarrage(text: string) {
  const id = barrageIdCounter++
  const top = `${10 + Math.random() * 30}%` // 随机在顶部 10% - 40% 区域出现
  const duration = 12 + Math.random() * 4 // 12-16秒之间飞过
  
  globalBarrages.value.push({ id, text, top, duration })
  
  // 飞过后自动清理
  setTimeout(() => {
    globalBarrages.value = globalBarrages.value.filter(b => b.id !== id)
  }, duration * 1000)
}

const isAdmin = computed(() => authStore.user?.role === 'admin')
const isStudent = computed(() => authStore.user?.role === 'student')
const isTeacher = computed(() => authStore.user?.role === 'teacher' || isAdmin.value)

// 学生侧边栏菜单
const studentMenu = [
  { path: '/dashboard', icon: 'DataBoard', title: '学习仪表盘' },
  { path: '/ai-chat', icon: 'ChatDotRound', title: 'AI 助教对话' },
  { path: '/assignments', icon: 'Edit', title: '作业中心' },
  { path: '/practice', icon: 'Reading', title: '智能练习' },
  { path: '/wrong-questions', icon: 'Warning', title: '错题本' },
  { path: '/coding', icon: 'Monitor', title: '在线编程' },
  { path: '/materials', icon: 'Folder', title: '学习资料' },
  { path: '/learning-report', icon: 'DataAnalysis', title: '学习报告' },
]

// 教师侧边栏菜单
const teacherMenu = [
  { path: '/teacher/dashboard', icon: 'DataBoard', title: '教学仪表盘' },
  { path: '/teacher/classes', icon: 'User', title: '班级管理' },
  { path: '/teacher/courses', icon: 'Calendar', title: '课程管理' },
  { path: '/teacher/assignments', icon: 'Edit', title: '作业管理' },
  { path: '/teacher/materials', icon: 'Folder', title: '资料管理' },
  { path: '/teacher/student-accounts', icon: 'UserFilled', title: '学生账户' },
  { path: '/teacher/ai-questions', icon: 'MagicStick', title: 'AI 智能出题' },
  { path: '/teacher/ai-lesson', icon: 'Document', title: 'AI 教案生成' },
  { path: '/teacher/ai-analysis', icon: 'DataAnalysis', title: 'AI 学情分析' },
  { path: '/teacher/send-notification', icon: 'Bell', title: '发送通知' },
  { path: '/teacher/question-bank', icon: 'Notebook', title: '题库管理' },
  { path: '/teacher/lesson-plans', icon: 'Notebook', title: '教案库' },
  { path: '/teacher/analysis-reports', icon: 'Notebook', title: '分析报告' },
  { path: '/teacher/student-profile', icon: 'User', title: '学生画像' },
]

// 管理员专属侧边栏菜单
const adminMenu = [
  { path: '/admin/dashboard', icon: 'DataBoard', title: '全站监控中心' },
  { path: '/admin/teacher-accounts', icon: 'UserFilled', title: '教师账户管理' },
  { path: '/admin/settings', icon: 'Setting', title: 'API 秘钥配置' },
]

// 管理员视图菜单
const menuItems = computed(() => {
  if (isAdmin.value) {
    return [
      { path: '', icon: 'Separator', title: '── 全站管理端 ──' },
      ...adminMenu,
      { path: '', icon: 'Separator', title: '── 教师端体验 ──' },
      ...teacherMenu,
      { path: '', icon: 'Separator', title: '── 学生端体验 ──' },
      ...studentMenu,
    ]
  }
  return isTeacher.value ? teacherMenu : studentMenu
})

async function handleLogout(command: string) {
  if (command === 'logout') {
    // 先弹提示（logout 内部 window.location.href 会触发页面刷新，之后再弹看不到）
    ElMessage.success('已安全退出登录')
    await authStore.logout()
    // logout 内部已通过 window.location.href 跳转到 /login，下方代码不会执行
  } else if (command === 'profile') {
    router.push('/profile')
  }
}

// 页面顶栏直接显示的中文标题，替代路径/面包屑
const routeTitleMap: Record<string, string> = {
  '/dashboard': '学习仪表盘',
  '/ai-chat': 'AI 智学伴侣 · 智能启发对谈',
  '/assignments': '作业中心与协同挑战',
  '/practice': 'AI 智导自适应练习中心',
  '/wrong-questions': '苏格拉底式错题回溯中心',
  '/coding': 'AI 互动编程实战实验室',
  '/materials': '课程学习资料库',
  '/learning-report': '多维智能学情诊断报告',
  '/teacher/dashboard': '教学学情综合仪表盘',
  '/teacher/classes': '班级与学籍管理',
  '/teacher/courses': '课程日程与排课管理',
  '/teacher/assignments': '作业发布与智能批阅',
  '/teacher/materials': '教学资源库与课件管理',
  '/teacher/student-accounts': '学生账户权限与配置',
  '/teacher/ai-questions': 'AI 智能多维出题引擎',
  '/teacher/ai-lesson': 'AI 自动化教案生成中心',
  '/teacher/ai-analysis': 'AI 深度学情图谱分析',
  '/teacher/send-notification': '系统全站通知发布中心',
  '/teacher/question-bank': '校本经典题库系统',
  '/teacher/lesson-plans': '优质教案资源分享库',
  '/teacher/analysis-reports': '多维度评估报告库',
  '/teacher/student-profile': '全息多维学生画像',
  '/notifications': '系统实时通知中心',
  '/admin/dashboard': '全站宏观数据监控中心',
  '/admin/teacher-accounts': '全站教师权限账户分配与管理',
  '/admin/settings': '全站核心配置与接口调度'
}

const currentTitle = computed(() => {
  const path = router.currentRoute.value.path
  if (router.currentRoute.value.meta?.title) {
    return router.currentRoute.value.meta.title as string
  }
  if (routeTitleMap[path]) {
    return routeTitleMap[path]
  }
  const matchedMenu = menuItems.value.find(m => m.path === path)
  if (matchedMenu) return matchedMenu.title
  return 'AI 智学伴侣平台'
})
</script>

<template>
  <div class="sunlight-layout">
    <!-- 全站广播弹幕层 (Z-Index 最高，跨越整个屏幕) -->
    <div class="global-barrage-container" v-if="globalBarrages.length > 0">
      <div 
        v-for="barrage in globalBarrages" 
        :key="barrage.id" 
        class="global-barrage-item"
        :style="{ top: barrage.top, animationDuration: `${barrage.duration}s` }"
      >
        <span class="global-barrage-text">{{ barrage.text }}</span>
      </div>
    </div>

    <!-- 悬浮岛式毛玻璃侧边栏 (Floating Glass Sidebar) -->
    <aside :class="['floating-sidebar', { 'is-collapse': isCollapse }]">
      <!-- 学院品牌 Logo -->
      <div class="brand-logo" @click="router.push('/')">
        <div class="logo-icon-box">
          <el-icon :size="22"><Cpu /></el-icon>
        </div>
        <div v-show="!isCollapse" class="brand-text">
          <span class="title">AI 智学伴侣</span>
          <span class="subtitle">人工智能学院</span>
        </div>
      </div>

      <!-- 侧边菜单容器 -->
      <div class="menu-scroll">
        <el-menu
          :default-active="$route.path"
          :collapse="isCollapse"
          router
          class="custom-menu"
        >
          <template v-for="item in menuItems" :key="item.path">
            <!-- 分割线文字标题 -->
            <div v-if="item.path === ''" class="menu-divider" v-show="!isCollapse">
              {{ item.title }}
            </div>
            <!-- 正常导航菜单项 -->
            <el-menu-item v-else :index="item.path" class="menu-item">
              <el-icon><component :is="item.icon" /></el-icon>
              <template #title>
                <span>{{ item.title }}</span>
              </template>
            </el-menu-item>
          </template>
        </el-menu>
      </div>

      <!-- 底部折叠控制器 -->
      <div class="sidebar-footer">
        <div class="collapse-trigger" @click="isCollapse = !isCollapse">
          <el-icon :size="18">
            <Expand v-if="isCollapse" />
            <Fold v-else />
          </el-icon>
          <span v-show="!isCollapse" class="collapse-label">收起边栏</span>
        </div>
      </div>
    </aside>

    <!-- 右侧主空间 -->
    <div class="main-viewport">
      <!-- 悬浮顶栏 -->
      <header class="floating-header">
        <div class="header-left">
          <!-- 直接展示页面中文标题，不显示路径/面包屑 -->
          <div class="page-top-title">
            <span class="title-accent-dot"></span>
            <h2 class="title-text">{{ currentTitle }}</h2>
          </div>
        </div>

        <div class="header-right">
          <!-- 常驻 AI 伴侣灵动按键 (Pulse Orb Widget) -->
          <div class="ai-companion-btn" @click="goToAiCompanion" title="呼唤 AI 智学伴侣">
            <span class="pulse-orb"></span>
            <el-icon :size="16"><ChatDotRound /></el-icon>
            <span class="ai-label">AI 智学伴侣</span>
          </div>

          <!-- 通知中心铃铛 -->
          <el-badge :value="unreadCount" :hidden="unreadCount === 0" :max="99" class="notification-badge">
            <div class="header-icon-box" @click="goToNotifications">
              <el-icon :size="20"><Bell /></el-icon>
            </div>
          </el-badge>

          <!-- 角色标签 -->
          <span :class="['role-pill', isAdmin ? 'role-admin' : isTeacher ? 'role-teacher' : 'role-student']">
            {{ isAdmin ? '管理员' : isTeacher ? '教师端' : '学生端' }}
          </span>

          <!-- 用户头像与信息下拉菜单 -->
          <el-dropdown @command="handleLogout" trigger="click">
            <div class="user-profile-box">
              <el-avatar :size="34" class="user-avatar">
                {{ (authStore.user?.name || authStore.user?.username || 'U').charAt(0).toUpperCase() }}
              </el-avatar>
              <div class="user-meta">
                <span class="user-name">{{ authStore.user?.name || authStore.user?.username }}</span>
                <el-icon :size="12" class="arrow-icon"><CaretBottom /></el-icon>
              </div>
            </div>
            <template #dropdown>
              <el-dropdown-menu class="user-dropdown-menu">
                <el-dropdown-item icon="User" command="profile">个人中心</el-dropdown-item>
                <el-dropdown-item divided icon="SwitchButton" command="logout">安全退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </header>

      <!-- 路由内容展示区域 -->
      <main class="content-body">
        <RouterView v-slot="{ Component }">
          <transition name="fade-slide" mode="out-in">
            <component :is="Component" />
          </transition>
        </RouterView>
      </main>
    </div>
  </div>
</template>

<style scoped lang="scss">
.sunlight-layout {
  display: flex;
  height: 100vh;
  width: 100vw;
  overflow: hidden;
  background: var(--bg-canvas);
}

/* =========================================
   1. 悬浮岛侧边栏 (Floating Glass Sidebar)
   ========================================= */
.floating-sidebar {
  width: 240px;
  height: calc(100vh - 32px);
  margin: 16px 0 16px 16px;
  background: var(--bg-sidebar-glass);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border: 1px solid var(--border-glass);
  border-radius: var(--radius-bento);
  box-shadow: var(--shadow-bento);
  display: flex;
  flex-direction: column;
  transition: all 0.35s cubic-bezier(0.4, 0, 0.2, 1);
  z-index: 100;
  overflow: hidden;

  &.is-collapse {
    width: 76px;
    margin: 16px 0 16px 16px;
  }
}

.brand-logo {
  height: 72px;
  padding: 0 16px;
  display: flex;
  align-items: center;
  gap: 12px;
  cursor: pointer;
  border-bottom: 1px solid rgba(255, 176, 58, 0.15);

  .logo-icon-box {
    width: 40px;
    height: 40px;
    border-radius: 12px;
    background: var(--gradient-primary);
    color: #fff;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 6px 16px var(--color-primary-glow);
    flex-shrink: 0;
  }

  .brand-text {
    display: flex;
    flex-direction: column;
    overflow: hidden;
    white-space: nowrap;

    .title {
      font-size: 16px;
      font-weight: 700;
      color: var(--text-main);
      letter-spacing: 0.5px;
    }
    .subtitle {
      font-size: 11px;
      color: var(--color-primary);
      font-weight: 600;
    }
  }
}

.menu-scroll {
  flex: 1;
  overflow-y: auto;
  overflow-x: hidden;
  padding: 12px 8px;

  &::-webkit-scrollbar {
    width: 3px;
  }
}

.custom-menu {
  border: none !important;
  background: transparent !important;
}

.menu-divider {
  font-size: 11px;
  font-weight: 600;
  color: var(--text-muted);
  padding: 14px 12px 6px;
  letter-spacing: 1px;
  text-transform: uppercase;
}

:deep(.el-menu-item.menu-item) {
  height: 46px;
  line-height: 46px;
  margin-bottom: 6px;
  border-radius: var(--radius-md);
  color: var(--text-regular) !important;
  font-weight: 500;
  transition: all 0.25s ease;

  &:hover {
    background: var(--color-primary-tint) !important;
    color: var(--color-primary) !important;
  }

  &.is-active {
    background: var(--gradient-primary) !important;
    color: #ffffff !important;
    box-shadow: 0 6px 18px var(--color-primary-glow);
    font-weight: 600;

    .el-icon {
      color: #ffffff !important;
    }
  }
}

.sidebar-footer {
  padding: 12px;
  border-top: 1px solid rgba(255, 176, 58, 0.15);
}

.collapse-trigger {
  height: 40px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  border-radius: var(--radius-sm);
  color: var(--text-muted);
  cursor: pointer;
  transition: all 0.2s;

  &:hover {
    background: var(--color-primary-tint);
    color: var(--color-primary);
  }

  .collapse-label {
    font-size: 13px;
    font-weight: 500;
  }
}

/* =========================================
   2. 右侧主空间与悬浮顶栏 (Header & Viewport)
   ========================================= */
.main-viewport {
  flex: 1;
  display: flex;
  flex-direction: column;
  height: 100vh;
  overflow: hidden;
  padding: 16px 20px 16px 12px;
}

.floating-header {
  height: 64px;
  background: var(--bg-surface-glass);
  backdrop-filter: blur(16px);
  border: 1px solid var(--border-glass);
  border-radius: var(--radius-lg);
  padding: 0 20px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  box-shadow: 0 4px 20px rgba(255, 138, 0, 0.06);
  flex-shrink: 0;
}

.page-top-title {
  display: flex;
  align-items: center;
  gap: 10px;

  .title-accent-dot {
    width: 6px;
    height: 20px;
    border-radius: 99px;
    background: var(--gradient-primary, linear-gradient(135deg, #FF8A00, #FFB03A));
    box-shadow: 0 2px 8px var(--color-primary-glow, rgba(255, 138, 0, 0.35));
  }

  .title-text {
    font-size: 18px;
    font-weight: 800;
    margin: 0;
    color: var(--text-main, #2C241B);
    letter-spacing: -0.4px;
  }
}

.header-right {
  display: flex;
  align-items: center;
  gap: 16px;
}

/* AI 智学伴侣呼吸呼叫钮 */
.ai-companion-btn {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 14px;
  background: var(--color-primary-tint);
  border: 1px solid rgba(255, 138, 0, 0.3);
  border-radius: 99px;
  color: var(--color-primary-dark);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);

  &:hover {
    background: var(--gradient-primary);
    color: #fff;
    transform: translateY(-1px);
    box-shadow: 0 4px 16px var(--color-primary-glow);
  }

  .pulse-orb {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--color-primary);
    box-shadow: 0 0 0 rgba(255, 138, 0, 0.6);
    animation: pulseGlow 2s infinite;
  }
}

@keyframes pulseGlow {
  0% { box-shadow: 0 0 0 0 rgba(255, 138, 0, 0.7); }
  70% { box-shadow: 0 0 0 8px rgba(255, 138, 0, 0); }
  100% { box-shadow: 0 0 0 0 rgba(255, 138, 0, 0); }
}

.header-icon-box {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-regular);
  cursor: pointer;
  transition: all 0.2s;

  &:hover {
    background: var(--color-primary-tint);
    color: var(--color-primary);
  }
}

.role-pill {
  font-size: 11px;
  font-weight: 600;
  padding: 4px 10px;
  border-radius: 6px;
  letter-spacing: 0.5px;
}

.role-student { background: #E8F5E9; color: #2E7D32; }
.role-teacher { background: #FFF3E0; color: #E65100; }
.role-admin   { background: #FFEBEE; color: #C62828; }

.user-profile-box {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 4px 8px;
  border-radius: var(--radius-md);
  cursor: pointer;
  transition: all 0.2s;

  &:hover {
    background: rgba(255, 176, 58, 0.12);
  }

  .user-avatar {
    background: var(--gradient-primary);
    color: #fff;
    font-weight: 700;
  }

  .user-meta {
    display: flex;
    align-items: center;
    gap: 4px;

    .user-name {
      font-size: 13px;
      font-weight: 600;
      color: var(--text-main);
    }
  }
}

.content-body {
  flex: 1;
  overflow-y: auto;
  overflow-x: hidden;
  padding: 20px 4px;
}

/* 页面切换动画 */
.fade-slide-enter-active,
.fade-slide-leave-active {
  transition: opacity 0.25s ease, transform 0.25s ease;
}
.fade-slide-enter-from {
  opacity: 0;
  transform: translateY(8px);
}
.fade-slide-leave-to {
  opacity: 0;
  transform: translateY(-8px);
}
</style>
