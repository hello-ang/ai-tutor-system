import { ref } from 'vue'
import { useAuthStore } from '@/stores/auth'

export interface WebSocketMessage {
  type: string
  data?: Record<string, unknown>
  message?: string
  timestamp?: string
  // 通知相关字段（与后端 Notification 模型对应）
  title?: string
  content?: string
  priority?: 'high' | 'normal' | 'low' | string
}

class WebSocketService {
  private ws: WebSocket | null = null
  private reconnectAttempts = 0
  private maxReconnectAttempts = 5
  private reconnectDelay = 3000
  private heartbeatInterval: ReturnType<typeof setInterval> | null = null
  private manualClose = false

  public connected = ref(false)
  public notifications = ref<WebSocketMessage[]>([])
  public unreadCount = ref(0)

  connect() {
    if (this.ws?.readyState === WebSocket.OPEN) return

    const authStore = useAuthStore()
    if (!authStore.token) {
      console.warn('WebSocket: 未登录，不建立连接')
      return
    }

    this.manualClose = false
    
    let wsUrl: string
    if (import.meta.env.DEV) {
      wsUrl = `ws://${window.location.host}/ws/connect?token=${encodeURIComponent(authStore.token)}`
    } else {
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      wsUrl = `${protocol}//${window.location.host}/ws/connect?token=${encodeURIComponent(authStore.token)}`
    }

    try {
      this.ws = new WebSocket(wsUrl)

      this.ws.onopen = () => {
        if (import.meta.env.DEV) console.log('[WS] 连接成功')
        this.connected.value = true
        this.reconnectAttempts = 0
        this.startHeartbeat()
      }

      this.ws.onmessage = (event) => {
        try {
          const msg: WebSocketMessage = JSON.parse(event.data)

          if (msg.type === 'pong') return
          if (msg.type === 'connection_established') {
            if (import.meta.env.DEV) console.log('[WS] 握手成功:', msg.message)
            return
          }

          if (import.meta.env.DEV) console.log('[WS] 收到消息:', msg)
          // 保留后端原始 timestamp，缺省时才用本地时间
          this.notifications.value.unshift({
            ...msg,
            timestamp: msg.timestamp || new Date().toISOString(),
          })
          // 防止 notifications 数组无限增长（保留最近 50 条）
          if (this.notifications.value.length > 50) {
            this.notifications.value.length = 50
          }

          if (msg.type === 'notification') {
            this.unreadCount.value++
          }
        } catch (e) {
          console.error('WebSocket消息解析失败:', e)
        }
      }

      this.ws.onerror = (error) => {
        console.error('[WS] 连接错误:', error)
      }

      this.ws.onclose = () => {
        if (import.meta.env.DEV) console.log('[WS] 连接关闭')
        this.connected.value = false
        this.stopHeartbeat()

        if (!this.manualClose && this.reconnectAttempts < this.maxReconnectAttempts) {
          this.reconnectAttempts++
          if (import.meta.env.DEV) console.log(`[WS] 尝试重连 (${this.reconnectAttempts}/${this.maxReconnectAttempts})...`)
          setTimeout(() => this.connect(), this.reconnectDelay)
        }
      }
    } catch (error) {
      console.error('WebSocket 创建失败:', error)
    }
  }

  disconnect() {
    this.manualClose = true
    this.stopHeartbeat()
    if (this.ws) {
      // 关闭前移除回调，避免 onclose 触发自动重连逻辑
      this.ws.onopen = null
      this.ws.onmessage = null
      this.ws.onerror = null
      this.ws.onclose = null
      try {
        this.ws.close()
      } catch {
        // ignore
      }
      this.ws = null
    }
    this.connected.value = false
    // 清空状态：避免下个账号登录后看到上个账号的通知 / 错误的未读数
    this.notifications.value = []
    this.unreadCount.value = 0
    this.reconnectAttempts = 0
  }

  private startHeartbeat() {
    this.heartbeatInterval = setInterval(() => {
      if (this.ws?.readyState === WebSocket.OPEN) {
        this.ws.send(JSON.stringify({ type: 'ping' }))
      }
    }, 30000)
  }

  private stopHeartbeat() {
    if (this.heartbeatInterval) {
      clearInterval(this.heartbeatInterval)
      this.heartbeatInterval = null
    }
  }

  send(data: Record<string, unknown>) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(data))
    }
  }

  markAsRead() {
    this.unreadCount.value = 0
  }

  clearNotifications() {
    this.notifications.value = []
    this.unreadCount.value = 0
  }
}

export const wsService = new WebSocketService()
