import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import api from '@/utils/api'
import { wsService } from '@/utils/websocket'
import type { Token, User } from '@/types/api'

/** 前端使用的用户信息（继承后端 User，增加 name 兼容字段） */
interface UserInfo extends User {
  name?: string
}

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string>(localStorage.getItem('token') || '')
  const user = ref<UserInfo | null>(null)
  const isLoggedIn = computed(() => !!token.value)
  // 用户信息是否已加载完毕（路由守卫据此判断能否进行角色校验）
  const userLoaded = ref(false)

  // 启动时拉取用户信息的 Promise，路由守卫可 await，避免刷新后 user 还没拿到就被错误重定向
  // 用 definite assignment assertion：Promise executor 同步执行，resolve 必被赋值
  let userReadyResolve!: (ok: boolean) => void
  const userReadyPromise = new Promise<boolean>((resolve) => {
    userReadyResolve = resolve
  })

  function setToken(t: string) {
    token.value = t
    localStorage.setItem('token', t)
  }

  function setUser(u: User | UserInfo) {
    const info = u as UserInfo
    // 映射 real_name 到 name，确保兼容性
    if (info.real_name && !info.name) {
      info.name = info.real_name
    }
    user.value = info
  }

  async function logout() {
    // 调后端把当前 token 加入黑名单；即使失败也清本地状态，避免阻塞用户
    try {
      if (token.value) {
        await api.post('/auth/logout')
      }
    } catch {
      // 后端不可达或 token 已失效：忽略，继续清本地
    } finally {
      // 先断开 WebSocket，避免用失效 token 触发重连
      try {
        wsService.disconnect()
      } catch {
        // ignore
      }
      token.value = ''
      user.value = null
      userLoaded.value = false
      localStorage.removeItem('token')
      // 强制跳转登录页并完整刷新：清除所有内存状态（Pinia / 组件 / 定时器）
      // 用 window.location 替代 router.replace：绕过路由守卫异步等待，
      // 确保无论从哪里触发 logout（退出按钮 / 401 拦截 / fetchUserInfo 失败）都跳转
      // 依赖后端 SpaStaticFiles 的 history fallback 支持 /login 刷新
      window.location.href = '/login'
    }
  }

  async function login(username: string, password: string) {
    const res = await api.post<Token>('/auth/login', { username, password })

    setToken(res.access_token)

    // 获取用户信息
    const userInfo = await api.get<User>('/auth/me')
    setUser(userInfo)
    userLoaded.value = true

    return res
  }

  async function fetchUserInfo() {
    try {
      const userInfo = await api.get<User>('/auth/me')
      setUser(userInfo)
      userLoaded.value = true
    } catch {
      await logout()
    }
  }

  /** 供路由守卫调用：等待启动时的 fetchUserInfo 完成 */
  async function waitForUserReady() {
    return userReadyPromise
  }

  // 启动时如果有 token 就获取用户信息；无 token 立即 resolve，让守卫放行到登录页
  if (token.value) {
    fetchUserInfo().finally(() => {
      userReadyResolve(userLoaded.value)
    })
  } else {
    userReadyResolve(false)
  }

  return {
    token,
    user,
    isLoggedIn,
    userLoaded,
    login,
    logout,
    fetchUserInfo,
    setToken,
    setUser,
    waitForUserReady,
  }
})
