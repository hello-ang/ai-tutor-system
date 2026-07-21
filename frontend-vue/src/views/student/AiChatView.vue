<script setup lang="ts">
import api from '@/utils/api'
import { nextTick, ref, computed } from 'vue'
import MdRender from '@/components/MdRender.vue'
import type { ResponseModel } from '@/types/api'

interface Message {
  role: 'user' | 'assistant'
  content: string
  timestamp: Date
  intent?: string
}

interface AIChatResponse {
  response: string
  intent?: string
}

const messages = ref<Message[]>([])
const inputText = ref('')
const loading = ref(false)
const chatContainer = ref<HTMLElement>()
const currentIntent = ref('')

const intentLabel = computed(() => {
  const map: Record<string, string> = {
    chat: '深度启思对谈',
    question: '重点知识攻坚',
    diagnose: '学情精细诊断',
    recommend: '自适应智能推题',
    homework: '作业疑难启发',
  }
  return map[currentIntent.value] || currentIntent.value
})

// 预设启发式提问
const presetQuestions = [
  '✦ 帮我结合近期学情，梳理当前的深度学习薄弱知识链条',
  '✦ 这道复杂神经网络与张量维度变换编程题应该如何构建思路？',
  '✦ 根据数字媒体学院（计算机学院）人工智能及算法要求，给我推荐几道实战题',
  '✦ 深入浅出地为我解释一下 Transformer 自注意力机制与缩放公式',
]

async function sendMessage(text?: string) {
  const content = text || inputText.value.trim()
  if (!content || loading.value) return

  messages.value.push({ role: 'user', content, timestamp: new Date() })
  inputText.value = ''
  loading.value = true
  nextTick(() => scrollToBottom())

  try {
    const res = await api.post('/ai-agent/chat', {
      message: content,
      conversation_id: 'default',
    }) as ResponseModel<AIChatResponse> | AIChatResponse

    const data = (res as ResponseModel<AIChatResponse>).data || (res as AIChatResponse)
    const reply = data.response || '抱歉，当前 AI 大脑思考过载，请稍后再次向我提问。'
    currentIntent.value = data.intent || ''
    messages.value.push({
      role: 'assistant',
      content: reply,
      timestamp: new Date(),
      intent: data.intent,
    })
  } catch {
    messages.value.push({
      role: 'assistant',
      content: '网络或 AI 节点通信异常，请检查后端连接后重试。',
      timestamp: new Date(),
    })
  } finally {
    loading.value = false
    nextTick(() => scrollToBottom())
  }
}

function scrollToBottom() {
  if (chatContainer.value) {
    chatContainer.value.scrollTop = chatContainer.value.scrollHeight
  }
}

function clearChat() {
  messages.value = []
  currentIntent.value = ''
}
</script>

<template>
  <div class="sunlight-ai-chat">
    <div class="chat-glass-container">
      <!-- 聊天头部顶栏 -->
      <header class="chat-header">
        <div class="header-left">
          <div class="ai-avatar-badge">
            <el-icon :size="20"><Cpu /></el-icon>
          </div>
          <div class="ai-title-meta">
            <span class="title">AI 智学伴侣 · 智能启发对谈</span>
            <span class="subtitle">数字媒体学院（计算机学院）专属多模态 AI 导学导师</span>
          </div>
        </div>

        <div class="header-right">
          <span v-if="currentIntent" class="intent-pill">
            <span class="sparkle">✦</span> {{ intentLabel }}
          </span>
          <span class="status-pill online">
            <span class="dot"></span> 实时思考在线
          </span>
          <button class="clean-btn" @click="clearChat" title="清空会话记忆">
            <el-icon><Delete /></el-icon>
            <span>清空对谈</span>
          </button>
        </div>
      </header>

      <!-- 消息流体区域 -->
      <div ref="chatContainer" class="chat-messages">
        <!-- 欢迎页占位引导 -->
        <div v-if="messages.length === 0" class="welcome-box">
          <div class="welcome-orb">
            <el-icon :size="40"><Cpu /></el-icon>
          </div>
          <h3>有什么我可以启发和辅助你的吗？</h3>
          <p>作为人工智能专业 AI 伴侣，我可以解答算法推导、梳理深度学习架构、为你量身推题</p>
          
          <div class="preset-grid">
            <div
              v-for="q in presetQuestions"
              :key="q"
              class="preset-card"
              @click="sendMessage(q)"
            >
              <span>{{ q }}</span>
              <el-icon class="arrow"><Right /></el-icon>
            </div>
          </div>
        </div>

        <!-- 历史会话气泡区 -->
        <div v-for="(msg, i) in messages" :key="i" :class="['message-row', msg.role]">
          <div v-if="msg.role === 'assistant'" class="msg-avatar assistant-avatar">
            <el-icon :size="18"><Cpu /></el-icon>
          </div>

          <div class="bubble-wrap">
            <div :class="['bubble', msg.role]">
              <MdRender v-if="msg.role === 'assistant'" :content="msg.content" />
              <span v-else>{{ msg.content }}</span>
            </div>
            <div v-if="msg.intent" class="msg-meta">
              <span>✦ {{ msg.intent }}</span>
            </div>
          </div>

          <div v-if="msg.role === 'user'" class="msg-avatar user-avatar">
            <el-icon :size="18"><User /></el-icon>
          </div>
        </div>

        <!-- 正在加载思考中 -->
        <div v-if="loading" class="message-row assistant">
          <div class="msg-avatar assistant-avatar pulse-glow">
            <el-icon :size="18"><Cpu /></el-icon>
          </div>
          <div class="bubble-wrap">
            <div class="bubble assistant loading">
              <span class="dot-typing"></span>
              <span class="loading-text">AI 智学伴侣正在深度检索与推理...</span>
            </div>
          </div>
        </div>
      </div>

      <!-- 底部输入框 -->
      <footer class="chat-footer">
        <div class="input-container">
          <el-input
            v-model="inputText"
            type="textarea"
            :rows="2"
            placeholder="与 AI 智学伴侣探讨难题、请求启发或分析代码... (Enter 快速提问，Shift+Enter 换行)"
            resize="none"
            :disabled="loading"
            class="chat-input"
            @keydown.enter.exact.prevent="sendMessage()"
          />
          <button
            :class="['send-btn', { 'is-loading': loading, 'has-text': inputText.trim() }]"
            :disabled="loading || !inputText.trim()"
            @click="sendMessage()"
          >
            <el-icon :size="18"><Promotion /></el-icon>
            <span>发送提问</span>
          </button>
        </div>
      </footer>
    </div>
  </div>
</template>

<style scoped lang="scss">
.sunlight-ai-chat {
  height: calc(100vh - 100px);
  display: flex;
  flex-direction: column;
}

.chat-glass-container {
  flex: 1;
  background: var(--bg-surface-glass);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border: 1px solid var(--border-glass);
  border-radius: var(--radius-bento);
  box-shadow: var(--shadow-bento);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.chat-header {
  height: 68px;
  padding: 0 24px;
  border-bottom: 1px solid rgba(255, 176, 58, 0.2);
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: rgba(255, 255, 255, 0.5);

  .header-left {
    display: flex;
    align-items: center;
    gap: 12px;

    .ai-avatar-badge {
      width: 42px;
      height: 42px;
      border-radius: 12px;
      background: var(--gradient-primary);
      color: #fff;
      display: flex;
      align-items: center;
      justify-content: center;
      box-shadow: 0 4px 12px var(--color-primary-glow);
    }

    .ai-title-meta {
      display: flex;
      flex-direction: column;
      .title { font-size: 16px; font-weight: 700; color: var(--text-main); }
      .subtitle { font-size: 11px; color: var(--color-primary-dark); font-weight: 600; }
    }
  }

  .header-right {
    display: flex;
    align-items: center;
    gap: 12px;

    .intent-pill {
      font-size: 12px;
      font-weight: 600;
      color: #EA580C;
      background: #FFEDD5;
      padding: 4px 12px;
      border-radius: 99px;
    }

    .status-pill.online {
      font-size: 12px;
      font-weight: 600;
      color: #00C49F;
      background: rgba(0, 196, 159, 0.12);
      padding: 4px 12px;
      border-radius: 99px;
      display: flex;
      align-items: center;
      gap: 6px;

      .dot {
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background: #00C49F;
      }
    }

    .clean-btn {
      display: flex;
      align-items: center;
      gap: 4px;
      padding: 6px 14px;
      border: 1px solid var(--border-subtle);
      border-radius: var(--radius-sm);
      background: #fff;
      color: var(--text-muted);
      font-size: 12px;
      cursor: pointer;
      transition: all 0.2s;

      &:hover {
        border-color: #FF5252;
        color: #FF5252;
        background: #FFEBEE;
      }
    }
  }
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 24px 32px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.welcome-box {
  margin: auto 0;
  text-align: center;
  max-width: 680px;
  align-self: center;
  padding: 20px 0;

  .welcome-orb {
    width: 76px;
    height: 76px;
    margin: 0 auto 16px;
    border-radius: 22px;
    background: var(--gradient-primary);
    color: #fff;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 12px 30px var(--color-primary-glow);
  }

  h3 { font-size: 22px; font-weight: 800; color: var(--text-main); margin: 0 0 8px; }
  p { font-size: 13px; color: var(--text-muted); margin: 0 0 28px; }
}

.preset-grid {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.preset-card {
  padding: 14px 18px;
  background: #fff;
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-md);
  font-size: 13px;
  font-weight: 600;
  color: var(--text-regular);
  display: flex;
  align-items: center;
  justify-content: space-between;
  cursor: pointer;
  transition: all 0.2s;

  &:hover {
    border-color: var(--color-primary);
    background: var(--color-primary-tint);
    color: var(--color-primary-dark);
    transform: translateX(4px);

    .arrow { color: var(--color-primary); transform: translateX(2px); }
  }

  .arrow { color: var(--text-light); transition: all 0.2s; }
}

.message-row {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  max-width: 85%;

  &.user {
    align-self: flex-end;
    flex-direction: row-reverse;

    .bubble {
      background: var(--gradient-primary);
      color: #fff;
      border-radius: 18px 4px 18px 18px;
      box-shadow: 0 6px 18px var(--color-primary-glow);
    }
  }

  &.assistant {
    align-self: flex-start;

    .bubble {
      background: #ffffff;
      border: 1px solid var(--border-subtle);
      color: var(--text-main);
      border-radius: 4px 18px 18px 18px;
      box-shadow: 0 4px 16px rgba(44, 36, 27, 0.04);
    }
  }
}

.msg-avatar {
  width: 38px;
  height: 38px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;

  &.assistant-avatar {
    background: var(--color-primary-tint);
    color: var(--color-primary);
    border: 1px solid rgba(255, 138, 0, 0.2);
  }

  &.user-avatar {
    background: #2C241B;
    color: #fff;
  }
}

.bubble-wrap {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.bubble {
  padding: 14px 18px;
  font-size: 14px;
  line-height: 1.65;
  word-break: break-word;

  &.loading {
    display: flex;
    align-items: center;
    gap: 12px;
    color: var(--text-muted);
    font-size: 13px;
  }
}

.msg-meta {
  font-size: 11px;
  color: var(--color-primary-dark);
  font-weight: 600;
}

.chat-footer {
  padding: 16px 24px;
  border-top: 1px solid rgba(255, 176, 58, 0.2);
  background: rgba(255, 255, 255, 0.6);
}

.input-container {
  display: flex;
  align-items: flex-end;
  gap: 12px;
  background: #fff;
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-lg);
  padding: 8px 12px 8px 16px;
  box-shadow: 0 4px 12px rgba(44, 36, 27, 0.03);
  transition: all 0.2s;

  &:focus-within {
    border-color: var(--color-primary);
    box-shadow: 0 0 0 3px rgba(255, 138, 0, 0.15);
  }

  .chat-input {
    flex: 1;
    :deep(.el-textarea__inner) {
      border: none !important;
      box-shadow: none !important;
      padding: 6px 0;
      font-size: 14px;
      color: var(--text-main);
      background: transparent;

      &::placeholder { color: var(--text-light); }
    }
  }
}

.send-btn {
  height: 42px;
  padding: 0 20px;
  border: none;
  border-radius: var(--radius-md);
  background: var(--color-primary-tint);
  color: var(--color-primary-dark);
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 6px;
  transition: all 0.25s;
  flex-shrink: 0;

  &.has-text {
    background: var(--gradient-primary);
    color: #fff;
    box-shadow: 0 4px 14px var(--color-primary-glow);

    &:hover {
      transform: translateY(-2px);
      box-shadow: 0 6px 18px rgba(255, 138, 0, 0.45);
    }
  }

  &:disabled {
    opacity: 0.6;
    cursor: not-allowed;
  }
}

.dot-typing {
  display: inline-block;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--color-primary);
  animation: dotTyping 1.4s infinite both;
  position: relative;

  &::before, &::after {
    content: '';
    position: absolute;
    top: 0;
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--color-primary);
  }
  &::before { left: -10px; animation: dotTyping 1.4s infinite -0.2s both; }
  &::after { left: 10px; animation: dotTyping 1.4s infinite 0.2s both; }
}

@keyframes dotTyping {
  0%, 60%, 100% { transform: scale(0.6); opacity: 0.4; }
  30% { transform: scale(1); opacity: 1; }
}
</style>
