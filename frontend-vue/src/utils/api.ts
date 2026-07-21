import axios, {
  type AxiosRequestConfig,
  type AxiosResponse,
  type AxiosError,
  type InternalAxiosRequestConfig,
} from 'axios'
import { useAuthStore } from '@/stores/auth'
import { ElMessage } from 'element-plus'
import router from '@/router'

/**
 * 带类型的 axios 实例接口
 *
 * 响应拦截器返回 response.data（而非整个 AxiosResponse），
 * 因此 get/post/put/delete 等方法直接返回 Promise<T>。
 *
 * 用法：
 *   const list = await api.get<Assignment[]>('/assignments')  // list: Assignment[]
 *   const res = await api.post<Token>('/auth/login', data)     // res: Token
 */
export interface TypedAxiosInstance {
  get<T = unknown>(url: string, config?: AxiosRequestConfig): Promise<T>
  post<T = unknown>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T>
  put<T = unknown>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T>
  delete<T = unknown>(url: string, config?: AxiosRequestConfig): Promise<T>
  patch<T = unknown>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T>
}

/** 创建带拦截器的 axios 实例 */
function createApiInstance(timeout: number) {
  const instance = axios.create({
    baseURL: '/api',
    timeout,
    headers: { 'Content-Type': 'application/json' },
  })

  // 公开接口白名单：未登录时也允许调用
  const PUBLIC_ENDPOINTS = ['/auth/login', '/auth/register', '/auth/verify', '/settings/public']

  // 请求拦截器：未登录直接拒绝非公开请求；已登录自动注入 Token
  instance.interceptors.request.use((config: InternalAxiosRequestConfig) => {
    const authStore = useAuthStore()
    const url = config.url || ''
    const isPublic = PUBLIC_ENDPOINTS.some((p) => url.includes(p))

    // 未登录且非公开接口 → 直接取消请求，不发到后端
    // 用 axios.Cancel 标识，响应拦截器会静默处理
    if (!authStore.token && !isPublic) {
      return Promise.reject(new axios.Cancel('未登录，请求已取消'))
    }

    if (authStore.token) {
      config.headers.Authorization = `Bearer ${authStore.token}`
    }
    return config
  })

  // 401 提示节流：登出时多个并发请求返回 401，只弹一次提示
  let last401NotifyAt = 0
  const NOTIFY_401_THROTTLE_MS = 800

  // 响应拦截器：返回 response.data，统一错误处理
  instance.interceptors.response.use(
    (response: AxiosResponse) => {
      const data = response.data
      // 兼容 ResponseModel 包装：{ success, message, data }
      if (data && typeof data.success === 'boolean') {
        if (!data.success) {
          ElMessage.error(data.message || '请求失败')
          return Promise.reject(new Error(data.message))
        }
      }
      return data
    },
    (error: AxiosError<{ detail?: unknown }>) => {
      // 请求被取消（未登录静默拦截）：不弹任何提示
      if (axios.isCancel(error)) {
        return Promise.reject(error)
      }

      const status = error.response?.status
      const detail = error.response?.data?.detail
      const reqUrl = error.config?.url || ''
      const isLoginReq = reqUrl.includes('/auth/login')

      let errorMessage = error.message || '请求失败'

      // 按状态码优先级处理：401 分登录/非登录两条路径，避免被 detail 分支提前吞掉
      if (status === 401) {
        if (isLoginReq) {
          // 登录接口的 401：账号或密码错误，不登出、不跳转
          errorMessage =
            typeof detail === 'string' && detail ? detail : '账号或密码错误'
          ElMessage.error(errorMessage)
        } else {
          // 其他接口的 401：登录过期，节流提示 + 登出 + 跳转登录页
          const authStore = useAuthStore()
          const now = Date.now()
          if (now - last401NotifyAt > NOTIFY_401_THROTTLE_MS) {
            last401NotifyAt = now
            errorMessage = '登录已过期，请重新登录'
            ElMessage.error(errorMessage)
          }
          authStore.logout()
          if (router.currentRoute.value.path !== '/login') {
            router.push('/login')
          }
        }
      } else if (status === 403) {
        errorMessage = '没有权限执行此操作'
        ElMessage.error(errorMessage)
      } else if (status === 422) {
        const msg = Array.isArray(detail)
          ? detail
              .map((e: { loc?: string[]; msg?: string }) => `${e.loc?.join('.')}: ${e.msg}`)
              .join('\n')
          : String(detail ?? '')
        errorMessage = `数据验证失败: ${msg}`
        ElMessage.error(errorMessage)
      } else if (detail) {
        errorMessage = String(detail)
        ElMessage.error(errorMessage)
      } else if (status === 0 || status === undefined) {
        errorMessage = '网络错误，请检查服务器是否运行'
        ElMessage.error(errorMessage)
      } else {
        errorMessage = `请求失败（${status}）`
        ElMessage.error(errorMessage)
      }

      return Promise.reject(new Error(errorMessage))
    }
  )

  return instance
}

// 默认 API（30s 超时）
const api = createApiInstance(30000) as unknown as TypedAxiosInstance
// 长时间操作专用 API（2 分钟超时，如 AI 生成题目、批改等）
const longApi = createApiInstance(120000) as unknown as TypedAxiosInstance

export { longApi }
export default api
