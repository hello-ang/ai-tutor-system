<script setup lang="ts">
import api from '@/utils/api'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { Notification, ResponseModel } from '@/types/api'
import { wsService } from '@/utils/websocket'

const loading = ref(false)
const notifications = ref<Notification[]>([])
const filterType = ref('')
const filterRead = ref<string>('')

async function loadNotifications() {
  loading.value = true
  try {
    const params: Record<string, unknown> = { limit: 100 }
    if (filterType.value) params.notification_type = filterType.value
    if (filterRead.value !== '') params.is_read = filterRead.value === 'true'
    // 后端返回 { success, data: { notifications: [...], total } }，需取 data.notifications
    const res = await api.get<ResponseModel<{ notifications: Notification[]; total: number }>>('/notifications/', { params })
    notifications.value = res.data?.notifications || []
    // 进入通知页后，用后端真实未读数纠正铃铛（避免被 goToNotifications 提前清零）
    await refreshUnreadCount()
  } catch {
    notifications.value = []
  } finally {
    loading.value = false
  }
}

// 从后端获取真实未读数并同步到铃铛（不受当前列表筛选影响）
async function refreshUnreadCount() {
  try {
    const res = await api.get<{ success: boolean; data: { unread_count: number } }>('/notifications/unread-count')
    wsService.unreadCount.value = res.data?.unread_count || 0
  } catch {}
}

async function markRead(id: number) {
  try {
    await api.put(`/notifications/${id}/read`)
    const item = notifications.value.find(n => n.id === id)
    if (item && !item.is_read) {
      item.is_read = true
      await refreshUnreadCount()
    }
  } catch {
    ElMessage.error('标记已读失败')
  }
}

async function markAllRead() {
  try {
    await api.put('/notifications/read-all')
    notifications.value.forEach(n => n.is_read = true)
    await refreshUnreadCount()
    ElMessage.success('全部已读')
  } catch {
    ElMessage.error('操作失败')
  }
}

async function deleteNotification(id: number) {
  try {
    await ElMessageBox.confirm('确定删除该通知？', '提示', { type: 'warning' })
    await api.delete(`/notifications/${id}`)
    notifications.value = notifications.value.filter(n => n.id !== id)
    await refreshUnreadCount()
    ElMessage.success('已删除')
  } catch {}
}

function typeLabel(type: string) {
  const map: Record<string, string> = {
    system: '系统通知',
    assignment: '作业通知',
    grade: '成绩通知',
    reminder: '提醒',
  }
  return map[type] || type
}

function typeTag(type: string) {
  const map: Record<string, 'info' | 'success' | 'warning' | 'danger'> = {
    system: 'info',
    assignment: 'warning',
    grade: 'success',
    reminder: 'danger',
  }
  return map[type] || 'info'
}

onMounted(loadNotifications)
</script>

<template>
  <div>
    <div class="page-header">
      <h2>消息通知</h2>
      <div style="display: flex; gap: 8px">
        <el-button @click="markAllRead" :disabled="notifications.every(n => n.is_read)">
          全部已读
        </el-button>
        <el-button @click="loadNotifications">刷新</el-button>
      </div>
    </div>

    <el-card>
      <div style="display: flex; gap: 12px; margin-bottom: 16px">
        <el-select v-model="filterType" placeholder="通知类型" clearable @change="loadNotifications" style="width: 150px">
          <el-option label="系统通知" value="system" />
          <el-option label="作业通知" value="assignment" />
          <el-option label="成绩通知" value="grade" />
          <el-option label="提醒" value="reminder" />
        </el-select>
        <el-select v-model="filterRead" placeholder="已读状态" clearable @change="loadNotifications" style="width: 130px">
          <el-option label="未读" value="false" />
          <el-option label="已读" value="true" />
        </el-select>
      </div>

      <el-table :data="notifications" v-loading="loading" stripe>
        <el-table-column width="50">
          <template #default="{ row }">
            <el-badge :is-dot="!row.is_read" :hidden="row.is_read" class="unread-dot" />
          </template>
        </el-table-column>
        <el-table-column label="类型" width="100">
          <template #default="{ row }">
            <el-tag :type="typeTag(row.notification_type)" size="small">{{ typeLabel(row.notification_type) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="title" label="标题" min-width="160" />
        <el-table-column prop="content" label="内容" min-width="250" show-overflow-tooltip />
        <el-table-column label="发送者" width="100" prop="sender_name" />
        <el-table-column label="时间" width="160">
          <template #default="{ row }">
            {{ row.created_at?.replace('T', ' ').substring(0, 19) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="140" fixed="right">
          <template #default="{ row }">
            <el-button v-if="!row.is_read" type="primary" link size="small" @click="markRead(row.id)">已读</el-button>
            <el-button type="danger" link size="small" @click="deleteNotification(row.id)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div v-if="!loading && notifications.length === 0" style="text-align: center; padding: 60px; color: #909399">
        暂无通知
      </div>
    </el-card>
  </div>
</template>

<style scoped>
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.page-header h2 { margin: 0; }
.unread-dot { margin-right: 0; }
</style>
