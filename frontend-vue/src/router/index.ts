import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/LoginView.vue'),
      meta: { guest: true },
    },
    {
      path: '/',
      component: () => import('@/layouts/MainLayout.vue'),
      meta: { requiresAuth: true },
      children: [
        {
          path: '',
          redirect: '/dashboard',
        },
        // === 个人中心（公共） ===
        {
          path: 'profile',
          name: 'profile',
          component: () => import('@/views/ProfileView.vue'),
          meta: { title: '个人中心' },
        },
        // === 学生端 ===
        {
          path: 'dashboard',
          name: 'student-dashboard',
          component: () => import('@/views/student/DashboardView.vue'),
          meta: { role: 'student', title: '学习仪表盘' },
        },
        {
          path: 'ai-chat',
          name: 'ai-chat',
          component: () => import('@/views/student/AiChatView.vue'),
          meta: { role: 'student', title: 'AI 智学伴侣 · 智能启发对谈' },
        },
        {
          path: 'assignments',
          name: 'assignments',
          component: () => import('@/views/student/AssignmentsView.vue'),
          meta: { role: 'student', title: '作业中心与协同挑战' },
        },
        {
          path: 'wrong-questions',
          name: 'wrong-questions',
          component: () => import('@/views/student/WrongQuestionsView.vue'),
          meta: { role: 'student', title: '苏格拉底式错题回溯中心' },
        },
        {
          path: 'practice',
          name: 'practice',
          component: () => import('@/views/student/PracticeView.vue'),
          meta: { role: 'student', title: 'AI 智导自适应练习中心' },
        },
        {
          path: 'coding',
          name: 'coding',
          component: () => import('@/views/student/CodingView.vue'),
          meta: { role: 'student', title: 'AI 互动编程实战实验室' },
        },
        {
          path: 'materials',
          name: 'materials',
          component: () => import('@/views/MaterialsView.vue'),
          meta: { role: 'student', title: '课程学习资料库' },
        },
        {
          path: 'learning-report',
          name: 'learning-report',
          component: () => import('@/views/student/LearningReportView.vue'),
          meta: { role: 'student', title: '多维智能学情诊断报告' },
        },
        // === 教师端与管理员端 ===
        {
          path: 'teacher',
          redirect: '/teacher/dashboard',
        },
        {
          path: 'teacher/dashboard',
          name: 'teacher-dashboard',
          component: () => import('@/views/teacher/DashboardView.vue'),
          meta: { role: 'teacher', title: '教学学情综合仪表盘' },
        },
        {
          path: 'teacher/classes',
          name: 'teacher-classes',
          component: () => import('@/views/teacher/ClassesView.vue'),
          meta: { role: 'teacher', title: '班级与学籍管理' },
        },
        {
          path: 'teacher/assignments',
          name: 'teacher-assignments',
          component: () => import('@/views/teacher/AssignmentsView.vue'),
          meta: { role: 'teacher', title: '作业发布与智能批阅' },
        },
        {
          path: 'teacher/ai-questions',
          name: 'teacher-ai-questions',
          component: () => import('@/views/teacher/AiQuestionView.vue'),
          meta: { role: 'teacher', title: 'AI 智能多维出题引擎' },
        },
        {
          path: 'teacher/ai-lesson',
          name: 'teacher-ai-lesson',
          component: () => import('@/views/teacher/AiLessonView.vue'),
          meta: { role: 'teacher', title: 'AI 自动化教案生成中心' },
        },
        {
          path: 'teacher/ai-analysis',
          name: 'teacher-ai-analysis',
          component: () => import('@/views/teacher/AiAnalysisView.vue'),
          meta: { role: 'teacher', title: 'AI 深度学情图谱分析' },
        },
        {
          path: 'teacher/student-profile',
          name: 'teacher-student-profile',
          component: () => import('@/views/teacher/StudentProfileView.vue'),
          meta: { role: 'teacher', title: '全息多维学生画像' },
        },
        {
          path: 'teacher/student-accounts',
          name: 'teacher-student-accounts',
          component: () => import('@/views/teacher/StudentAccountsView.vue'),
          meta: { role: 'teacher', title: '学生账户权限与配置' },
        },
        {
          path: 'teacher/courses',
          name: 'teacher-courses',
          component: () => import('@/views/teacher/CoursesView.vue'),
          meta: { role: 'teacher', title: '课程日程与排课管理' },
        },
        {
          path: 'teacher/question-bank',
          name: 'teacher-question-bank',
          component: () => import('@/views/teacher/QuestionBankView.vue'),
          meta: { role: 'teacher', title: '校本经典题库系统' },
        },
        {
          path: 'teacher/lesson-plans',
          name: 'teacher-lesson-plans',
          component: () => import('@/views/teacher/LessonPlansView.vue'),
          meta: { role: 'teacher', title: '优质教案资源分享库' },
        },
        {
          path: 'teacher/materials',
          name: 'teacher-materials',
          component: () => import('@/views/MaterialsView.vue'),
          meta: { role: 'teacher', title: '教学资源库与课件管理' },
        },
        {
          path: 'teacher/analysis-reports',
          name: 'teacher-analysis-reports',
          component: () => import('@/views/teacher/AnalysisReportsView.vue'),
          meta: { role: 'teacher', title: '多维度评估报告库' },
        },
        {
          path: 'teacher/send-notification',
          name: 'teacher-send-notification',
          component: () => import('@/views/teacher/SendNotificationView.vue'),
          meta: { role: 'teacher', title: '系统全站通知发布中心' },
        },
        {
          path: 'notifications',
          name: 'notifications',
          component: () => import('@/views/NotificationsView.vue'),
          meta: { title: '系统实时通知中心' },
        },
        {
          path: 'admin/dashboard',
          name: 'admin-dashboard',
          component: () => import('@/views/admin/AdminDashboardView.vue'),
          meta: { role: 'admin', title: '全站宏观数据监控中心' },
        },
        {
          path: 'admin/teacher-accounts',
          name: 'admin-teacher-accounts',
          component: () => import('@/views/admin/TeacherAccountsView.vue'),
          meta: { role: 'admin', title: '全站教师权限账户分配与管理' },
        },
        {
          path: 'admin/settings',
          name: 'admin-settings',
          component: () => import('@/views/admin/SettingsView.vue'),
          meta: { role: 'admin', title: '全站核心配置与接口调度' },
        },
      ],
    },
    {
      path: '/:pathMatch(.*)*',
      name: 'not-found',
      component: () => import('@/views/NotFoundView.vue'),
    },
  ],
})

// 角色对应默认首页
function getDefaultPathForRole(role?: string): string {
  if (role === 'teacher' || role === 'admin') return '/teacher/dashboard'
  if (role === 'student') return '/dashboard'
  return '/login'
}

// 路由守卫：采用 Vue Router 4 规范直接 return 路由路径，解决 next() 弃用警告并杜绝死循环
// async 守卫：刷新页面时 token 存在但 user 还在异步拉取，必须等待 userReady 才能做角色校验，
// 否则 user 为 null 会导致已登录用户被错误地重定向到登录页
router.beforeEach(async (to) => {
  const authStore = useAuthStore()

  // 有 token 但 user 还没拉到 → 等待拉取完成（仅一次有效等待，不会阻塞后续导航）
  if (authStore.isLoggedIn && !authStore.userLoaded) {
    await authStore.waitForUserReady()
  }

  // 1. 需要登录但未登录，重定向至 /login
  if (to.meta.requiresAuth && !authStore.isLoggedIn) {
    return '/login'
  }

  // 2. 访客页（如登录页），如果已经登录，直接跳转到对应的 dashboard
  if (to.meta.guest && authStore.isLoggedIn) {
    return getDefaultPathForRole(authStore.user?.role)
  }

  // 3. 角色权限校验
  if (to.meta.role && authStore.user) {
    const userRole = authStore.user.role
    const targetRole = to.meta.role as string
    if (userRole !== targetRole && userRole !== 'admin') {
      return getDefaultPathForRole(userRole)
    }
  }

  return true
})

export default router
