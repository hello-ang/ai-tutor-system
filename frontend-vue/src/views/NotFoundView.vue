<script setup lang="ts">
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { ElMessage } from 'element-plus'

const router = useRouter()
const authStore = useAuthStore()

onMounted(() => {
  // 未登录 → 登录页；已登录 → 对应角色首页
  const target = authStore.isLoggedIn
    ? (authStore.user?.role === 'teacher' || authStore.user?.role === 'admin'
        ? '/teacher/dashboard'
        : '/dashboard')
    : '/login'
  ElMessage.warning('页面不存在，已为你跳转')
  router.replace(target)
})
</script>

<template>
  <div class="not-found">
    <el-icon :size="64"><Warning /></el-icon>
    <p>页面不存在，正在跳转…</p>
  </div>
</template>

<style scoped lang="scss">
.not-found {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100vh;
  gap: 16px;
  color: var(--text-muted, #909399);
  font-size: 16px;
}
</style>
