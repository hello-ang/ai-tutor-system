<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { ElMessage } from 'element-plus'
import api from '@/utils/api'
import { User, Lock, Promotion, Cpu, MagicStick, DataAnalysis, Bell } from '@element-plus/icons-vue'

const router = useRouter()
const authStore = useAuthStore()

const username = ref('')
const password = ref('')
const loading = ref(false)
const rememberMe = ref(true)

const forgotPasswordNotice = ref('请联系实验中心管理员重置密码')
const barrageTexts = ref<string[]>([])

onMounted(async () => {
  try {
    const res = await api.get<any[]>('/settings/public')
    if (res && Array.isArray(res)) {
      res.forEach(setting => {
        if (setting.setting_key === 'FORGOT_PASSWORD_NOTICE' && setting.setting_value) {
          forgotPasswordNotice.value = setting.setting_value
        } else if (setting.setting_key === 'LOGIN_BARRAGE_TEXT' && setting.setting_value) {
          barrageTexts.value = setting.setting_value.split('|').filter((t: string) => t.trim())
        }
      })
    }
  } catch (e) {
    // Ignore errors for public settings
  }
})

const features = [
  {
    icon: MagicStick,
    title: '全天候智能启发式导学',
    desc: '深度定制数字媒体学院（计算机学院）人工智能相关方向知识库，苏格拉底式多模态交互答疑，拒绝机械灌输。',
  },
  {
    icon: Cpu,
    title: '自适应沙盒与编程演练',
    desc: '精准诊断短板，实时智能生成变式练习与算法题目，逐行 AI Code Review。',
  },
  {
    icon: DataAnalysis,
    title: '学情雷达与全维度画像',
    desc: '智能汇聚每日答题、错题攻克与对谈轨迹，构建多维度知识能力图谱。',
  },
]

async function handleLogin() {
  if (!username.value || !password.value) {
    ElMessage.warning('请检查并填写完整的账号与密码')
    return
  }

  loading.value = true
  try {
    await authStore.login(username.value, password.value)
    ElMessage.success({
      message: `欢迎回来，${authStore.user?.name || authStore.user?.username || '同学'}！开启今日 AI 导学之旅`,
      duration: 2500,
    })
    
    const role = authStore.user?.role
    if (role === 'teacher' || role === 'admin') {
      await router.push('/teacher/dashboard')
    } else {
      await router.push('/dashboard')
    }
  } catch (error: unknown) {
    console.error('Login failed:', error)
  } finally {
    loading.value = false
  }
}

</script>

<template>
  <div class="split-login-container">
    <!-- 左侧：品牌展示与特性介绍 (高度自适应 + clamp弹性缩放 + 可滚动防止溢出截断) -->
    <aside class="login-left-hero">
      <div class="hero-bg-image"></div>
      <div class="hero-overlay"></div>

      <div class="hero-content">
        <div class="hero-header">
          <div class="brand-badge">
            <span class="sparkle">✦</span>
            <span>数字媒体学院（计算机学院） · AI 智能导学平台</span>
          </div>
          <h1 class="hero-title">
            构建多模态与启发式 <br />
            <span class="highlight">AI 智学新生态</span>
          </h1>
          <p class="hero-subtitle">
            打破静态课堂边界，为数字媒体学院（计算机学院）人工智能及计算机专业师生分配 24 小时在线的专属智能导师。
          </p>
        </div>

        <!-- 特性介绍卡片组 (自适应弹性间距) -->
        <div class="hero-features">
          <div v-for="(item, idx) in features" :key="idx" class="feature-card">
            <div class="feature-icon">
              <el-icon :size="20"><component :is="item.icon" /></el-icon>
            </div>
            <div class="feature-info">
              <h3>{{ item.title }}</h3>
              <p>{{ item.desc }}</p>
            </div>
          </div>
        </div>

        <div class="hero-footer">
          <span>© 2026 数字媒体学院（计算机学院） AI Lab · 为大模型与高阶编程实战赋能</span>
        </div>
      </div>
    </aside>

    <!-- 右侧：登录窗口交互区 (自动上下滚动 + 弹性缩放兼容任意非全屏或缩放窗口) -->
    <main class="login-right-window">
      <div class="login-content-wrapper">
        <!-- 优雅的顶部系统公告横幅 -->
        <div class="login-notice-banner" v-if="barrageTexts.length > 0">
          <div class="notice-icon-box">
            <el-icon><Bell /></el-icon>
          </div>
          <el-carousel 
            height="24px" 
            direction="vertical" 
            :autoplay="true" 
            indicator-position="none" 
            :interval="3500" 
            class="notice-carousel"
          >
            <el-carousel-item v-for="(text, idx) in barrageTexts" :key="idx">
              <div class="notice-text-wrap" :title="text">{{ text }}</div>
            </el-carousel-item>
          </el-carousel>
        </div>

        <div class="login-card">
        <div class="card-top">
          <div class="logo-orb">
            <el-icon :size="26"><Cpu /></el-icon>
          </div>
          <h2 class="card-title">登录 AI 伴侣系统</h2>
          <p class="card-desc">数字媒体学院（计算机学院）师生统一身份认证登录</p>
        </div>

        <form class="login-form" @submit.prevent="handleLogin">
          <div class="form-item">
            <label>统一账号 (Username)</label>
            <div class="input-wrapper">
              <el-icon class="input-icon"><User /></el-icon>
              <input
                v-model="username"
                type="text"
                placeholder="学号/教工号/用户名"
                autocomplete="username"
                required
              />
            </div>
          </div>

          <div class="form-item">
            <label>访问密码 (Password)</label>
            <div class="input-wrapper">
              <el-icon class="input-icon"><Lock /></el-icon>
              <input
                v-model="password"
                type="password"
                placeholder="请输入登录密码"
                autocomplete="current-password"
                required
              />
            </div>
          </div>

          <div class="form-options">
            <label class="checkbox-wrap">
              <input type="checkbox" v-model="rememberMe" />
              <span>记住登录状态</span>
            </label>
            <a href="#" class="forgot-link" @click.prevent="ElMessage.info(forgotPasswordNotice)">忘记密码？</a>
          </div>

          <button
            type="submit"
            :class="['submit-btn', { 'is-loading': loading }]"
            :disabled="loading"
          >
            <el-icon v-if="!loading" :size="18"><Promotion /></el-icon>
            <span class="spinner" v-else></span>
            <span>{{ loading ? '身份验证中...' : '立即登录 · 开启 AI 智学' }}</span>
          </button>
        </form>
      </div>
      </div>
    </main>
  </div>
</template>

<style scoped lang="scss">
/* 根容器：弹性满屏，允许容器根据窗口调整，并在窗口极小时提供滚动兜底 */
.split-login-container {
  display: flex;
  min-height: 100vh;
  width: 100%;
  background: var(--bg-canvas, #FFFBF7);
  overflow-x: hidden;
  position: relative;
}

/* 系统公告横幅样式 (替代原有的全屏弹幕) */
.login-content-wrapper {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 24px;
  width: 100%;
  max-width: 440px;
}

.login-notice-banner {
  width: 100%;
  background: rgba(255, 138, 0, 0.08);
  border: 1px solid rgba(255, 138, 0, 0.2);
  border-radius: 12px;
  padding: 12px 16px;
  display: flex;
  align-items: center;
  gap: 12px;
  box-shadow: 0 4px 12px rgba(255, 138, 0, 0.03);
  backdrop-filter: blur(8px);
  
  .notice-icon-box {
    color: #FF8A00;
    font-size: 18px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: rgba(255, 138, 0, 0.15);
    padding: 6px;
    border-radius: 50%;
  }

  .notice-carousel {
    flex: 1;
    overflow: hidden;
  }
  
  .notice-text-wrap {
    color: var(--text-main, #2C241B);
    font-size: 14px;
    font-weight: 500;
    line-height: 24px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
}

/* 左侧品牌英雄区：利用 clamp 弹性字体与自适应间距，支持局部滚动滚动条防止截断 */
.login-left-hero {
  flex: 1.35;
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  padding: clamp(24px, 4vh, 56px) clamp(24px, 4vw, 64px);
  overflow-y: auto;
  color: #fff;

  /* 自定义滚动条隐形或细长 */
  &::-webkit-scrollbar {
    width: 6px;
  }
  &::-webkit-scrollbar-thumb {
    background: rgba(255, 255, 255, 0.2);
    border-radius: 3px;
  }

  .hero-bg-image {
    position: absolute;
    inset: 0;
    background-image: url('/login-hero.png');
    background-size: cover;
    background-position: center;
    transform: scale(1.02);
    transition: transform 10s ease;
  }

  &:hover .hero-bg-image {
    transform: scale(1.05);
  }

  .hero-overlay {
    position: absolute;
    inset: 0;
    background: linear-gradient(
      135deg,
      rgba(255, 138, 0, 0.90) 0%,
      rgba(230, 106, 0, 0.80) 45%,
      rgba(44, 36, 27, 0.88) 100%
    );
    backdrop-filter: blur(2px);
  }
}

.hero-content {
  position: relative;
  z-index: 2;
  display: flex;
  flex-direction: column;
  min-height: 100%;
  justify-content: space-between;
  gap: clamp(16px, 3vh, 32px);
}

.hero-header {
  .brand-badge {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 6px 16px;
    background: rgba(255, 255, 255, 0.22);
    backdrop-filter: blur(12px);
    border: 1px solid rgba(255, 255, 255, 0.35);
    border-radius: 99px;
    font-size: clamp(11px, 1.1vw, 13px);
    font-weight: 600;
    margin-bottom: clamp(12px, 2vh, 24px);
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.1);
  }

  .hero-title {
    font-size: clamp(28px, 3.2vw, 42px);
    font-weight: 800;
    line-height: 1.25;
    letter-spacing: -1px;
    margin: 0 0 clamp(8px, 1.5vh, 16px);
    text-shadow: 0 4px 16px rgba(0, 0, 0, 0.15);

    .highlight {
      color: #FFF3E6;
      text-decoration: underline;
      text-decoration-color: rgba(255, 255, 255, 0.6);
      text-underline-offset: 6px;
    }
  }

  .hero-subtitle {
    font-size: clamp(13px, 1.2vw, 15px);
    line-height: 1.6;
    color: rgba(255, 255, 255, 0.9);
    max-width: 520px;
    margin: 0;
  }
}

.hero-features {
  display: flex;
  flex-direction: column;
  gap: clamp(10px, 1.8vh, 16px);
  max-width: 560px;
  margin: clamp(12px, 2vh, 24px) 0;
}

.feature-card {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  padding: clamp(12px, 1.8vh, 16px) clamp(16px, 2vw, 20px);
  background: rgba(255, 255, 255, 0.14);
  backdrop-filter: blur(16px);
  border: 1px solid rgba(255, 255, 255, 0.24);
  border-radius: var(--radius-lg);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);

  &:hover {
    background: rgba(255, 255, 255, 0.22);
    transform: translateX(6px);
  }

  .feature-icon {
    width: clamp(36px, 3.5vh, 42px);
    height: clamp(36px, 3.5vh, 42px);
    border-radius: 10px;
    background: #ffffff;
    color: var(--color-primary, #FF8A00);
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
  }

  .feature-info {
    h3 {
      margin: 0 0 4px;
      font-size: clamp(14px, 1.2vw, 15px);
      font-weight: 700;
      color: #ffffff;
    }
    p {
      margin: 0;
      font-size: clamp(12px, 1vw, 13px);
      line-height: 1.45;
      color: rgba(255, 255, 255, 0.85);
    }
  }
}

.hero-footer {
  font-size: clamp(11px, 0.9vw, 12px);
  color: rgba(255, 255, 255, 0.78);
  letter-spacing: 0.5px;
  padding-top: 8px;
}

/* 右侧登录交互窗口区：弹性缩放 + 可滚动以防止任何小屏幕/半屏模式下内容截断 */
.login-right-window {
  flex: 1;
  min-width: 380px;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: clamp(16px, 3vw, 40px);
  background: radial-gradient(circle at top right, rgba(255, 176, 58, 0.16) 0%, transparent 65%);
  overflow-y: auto;
}

.login-card {
  width: 100%;
  max-width: 420px;
  background: rgba(255, 255, 255, 0.88);
  backdrop-filter: blur(24px);
  -webkit-backdrop-filter: blur(24px);
  border: 1px solid var(--border-glass, rgba(255, 176, 58, 0.3));
  border-radius: 24px;
  padding: clamp(24px, 3.5vh, 38px) clamp(24px, 3vw, 34px);
  box-shadow: var(--shadow-bento);
  display: flex;
  flex-direction: column;
  margin: auto;
}

.card-top {
  text-align: center;
  margin-bottom: clamp(16px, 3vh, 28px);

  .logo-orb {
    width: clamp(48px, 5vh, 56px);
    height: clamp(48px, 5vh, 56px);
    border-radius: 16px;
    background: var(--gradient-primary, linear-gradient(135deg, #FF8A00, #FFB03A));
    color: #fff;
    display: flex;
    align-items: center;
    justify-content: center;
    margin: 0 auto clamp(8px, 1.5vh, 14px);
    box-shadow: 0 8px 24px var(--color-primary-glow, rgba(255, 138, 0, 0.35));
  }

  .card-title {
    font-size: clamp(20px, 2.2vw, 24px);
    font-weight: 800;
    color: var(--text-main, #2C241B);
    margin: 0 0 4px;
    letter-spacing: -0.5px;
  }

  .card-desc {
    font-size: 13px;
    color: var(--text-muted, #8C7A6B);
    margin: 0;
  }
}

.login-form {
  display: flex;
  flex-direction: column;
  gap: clamp(14px, 2.2vh, 18px);
}

.form-item {
  display: flex;
  flex-direction: column;
  gap: 6px;

  label {
    font-size: 13px;
    font-weight: 600;
    color: var(--text-main, #2C241B);
  }
}

.input-wrapper {
  display: flex;
  align-items: center;
  background: #ffffff;
  border: 1px solid var(--border-subtle, rgba(255, 176, 58, 0.25));
  border-radius: var(--radius-md, 12px);
  padding: 0 14px;
  height: clamp(42px, 5vh, 48px);
  transition: all 0.25s ease;

  &:focus-within {
    border-color: var(--color-primary, #FF8A00);
    box-shadow: 0 0 0 3px rgba(255, 138, 0, 0.16);
  }

  .input-icon {
    font-size: 18px;
    color: var(--text-light, #B3A394);
    margin-right: 12px;
  }

  input {
    flex: 1;
    border: none;
    outline: none;
    background: transparent;
    font-size: 14px;
    color: var(--text-main, #2C241B);

    &::placeholder {
      color: var(--text-light, #B3A394);
    }
  }
}

.form-options {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;

  .checkbox-wrap {
    display: flex;
    align-items: center;
    gap: 6px;
    cursor: pointer;
    color: var(--text-regular, #594D41);
    user-select: none;

    input[type='checkbox'] {
      accent-color: var(--color-primary, #FF8A00);
      width: 15px;
      height: 15px;
      cursor: pointer;
    }
  }

  .forgot-link {
    color: var(--color-primary, #FF8A00);
    text-decoration: none;
    font-weight: 600;

    &:hover {
      text-decoration: underline;
    }
  }
}

.submit-btn {
  height: clamp(44px, 5.5vh, 50px);
  margin-top: 4px;
  background: var(--gradient-primary, linear-gradient(135deg, #FF8A00, #FFB03A));
  color: #fff;
  border: none;
  border-radius: var(--radius-md, 12px);
  font-size: 15px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  cursor: pointer;
  box-shadow: 0 6px 20px var(--color-primary-glow, rgba(255, 138, 0, 0.35));
  transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);

  &:hover:not(:disabled) {
    transform: translateY(-2px);
    box-shadow: 0 10px 28px rgba(255, 138, 0, 0.45);
  }

  &:active:not(:disabled) {
    transform: translateY(0);
  }

  &:disabled {
    opacity: 0.7;
    cursor: not-allowed;
  }
}

.spinner {
  width: 18px;
  height: 18px;
  border: 2px solid rgba(255, 255, 255, 0.4);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.demo-section {
  margin-top: clamp(18px, 3vh, 28px);
  padding-top: clamp(14px, 2vh, 20px);
  border-top: 1px dashed rgba(255, 176, 58, 0.3);
}

.demo-divider {
  text-align: center;
  margin-bottom: 12px;

  span {
    font-size: 12px;
    font-weight: 600;
    color: var(--text-muted, #8C7A6B);
  }
}

.demo-pills {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
}

.demo-pill {
  padding: 8px 6px;
  background: #fff;
  border: 1px solid var(--border-subtle, rgba(255, 176, 58, 0.25));
  border-radius: var(--radius-sm, 8px);
  font-size: 12px;
  font-weight: 600;
  color: var(--text-regular, #594D41);
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  cursor: pointer;
  transition: all 0.2s ease;

  &:hover {
    border-color: var(--color-primary, #FF8A00);
    background: var(--color-primary-tint, #FFF3E6);
    color: var(--color-primary-dark, #E66A00);
    transform: translateY(-2px);
  }
}

/* 响应式断点：当屏幕小于 1024px（平板/分屏显示/小笔电）时自动转为纵向弹性排版，或优雅隐藏侧边，确保右侧登录窗始终居中且完整可见 */
@media (max-width: 1024px) {
  .split-login-container {
    flex-direction: column;
  }
  .login-left-hero {
    flex: none;
    padding: 32px 24px;
    
    .hero-features {
      display: none; /* 小屏或不全屏模式下自动收起繁杂卡片，保证精简透气 */
    }
  }
  .login-right-window {
    flex: 1;
    min-width: 100%;
    padding: 24px 16px;
  }
}
</style>
