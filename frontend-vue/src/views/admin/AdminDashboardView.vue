<script setup lang="ts">
import { ref, onMounted } from 'vue'
import api from '@/utils/api'
import { ElMessage } from 'element-plus'
import { DataBoard, User, UserFilled, TrendCharts, Setting, Bell } from '@element-plus/icons-vue'

interface SystemStats {
  total_users: number
  teacher_count: number
  student_count: number
  active_ratio: number
  system_version?: string
  core_engine?: string
  backend_status?: string
  db_connection?: string
  api_latency?: string
  cpu_percent?: number
  mem_percent?: number
}

const stats = ref<SystemStats>({
  total_users: 0,
  teacher_count: 0,
  student_count: 0,
  active_ratio: 0,
  system_version: 'v2.0 (Loading...)',
  core_engine: 'DeepSeek / OpenRouter',
  backend_status: '...',
  db_connection: '...',
  api_latency: '...',
  cpu_percent: 0,
  mem_percent: 0
})
const loading = ref(true)

// 广播通知相关
const broadcastDialogVisible = ref(false)
const broadcastForm = ref({ title: '', content: '' })
const sendingBroadcast = ref(false)

async function handleSendBroadcast() {
  if (!broadcastForm.value.title || !broadcastForm.value.content) {
    ElMessage.warning('请输入标题和内容')
    return
  }
  
  sendingBroadcast.value = true
  try {
    const formData = new FormData()
    formData.append('title', broadcastForm.value.title)
    formData.append('content', broadcastForm.value.content)
    formData.append('notification_type', 'system')
    // Not sending receiver_ids or target_role means it broadcasts to all users
    
    await api.post('/notifications/', formData)
    
    ElMessage.success('全站广播已成功发送！')
    broadcastDialogVisible.value = false
    broadcastForm.value = { title: '', content: '' }
  } catch (error: any) {
    ElMessage.error(error.message || '发送失败')
  } finally {
    sendingBroadcast.value = false
  }
}

onMounted(async () => {
  await loadStats()
})

async function loadStats() {
  loading.value = true
  try {
    const res = await api.get<SystemStats>('/users/stats/summary')
    if (res) {
      stats.value = res
    }
  } catch (e) {
    ElMessage.error('加载统计数据失败')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="admin-dashboard">
    <div class="page-header">
      <div class="header-left">
        <h2><el-icon><DataBoard /></el-icon> 全站宏观数据监控中心</h2>
        <p class="subtitle">超级管理员专属，全景把控平台级账号、活跃度与资源运转情况</p>
      </div>
      <div class="header-actions">
        <el-button type="primary" @click="loadStats" :loading="loading" plain>
          刷新数据
        </el-button>
      </div>
    </div>

    <!-- 顶部统计卡片（Bento 风格） -->
    <div class="bento-grid">
      <div class="stat-card" v-loading="loading">
        <div class="stat-icon-wrapper blue">
          <el-icon><User /></el-icon>
        </div>
        <div class="stat-content">
          <span class="stat-title">全站注册用户总数</span>
          <div class="stat-value">{{ stats.total_users }} <span class="unit">人</span></div>
        </div>
      </div>
      
      <div class="stat-card" v-loading="loading">
        <div class="stat-icon-wrapper orange">
          <el-icon><UserFilled /></el-icon>
        </div>
        <div class="stat-content">
          <span class="stat-title">注册教师账号</span>
          <div class="stat-value">{{ stats.teacher_count }} <span class="unit">人</span></div>
        </div>
      </div>

      <div class="stat-card" v-loading="loading">
        <div class="stat-icon-wrapper green">
          <el-icon><TrendCharts /></el-icon>
        </div>
        <div class="stat-content">
          <span class="stat-title">注册学生账号</span>
          <div class="stat-value">{{ stats.student_count }} <span class="unit">人</span></div>
        </div>
      </div>

      <div class="stat-card" v-loading="loading">
        <div class="stat-icon-wrapper purple">
          <el-icon><DataBoard /></el-icon>
        </div>
        <div class="stat-content">
          <span class="stat-title">全站健康度估算</span>
          <div class="stat-value">{{ stats.active_ratio }} <span class="unit">%</span></div>
        </div>
      </div>
    </div>

    <!-- 下方趋势图或详细信息占位区 -->
    <div class="dashboard-details">
      <div class="detail-card system-info" v-loading="loading">
        <div class="card-header">
          <h3>系统运行状态</h3>
        </div>
        <div class="card-body">
          <el-descriptions :column="2" border class="sys-desc">
            <el-descriptions-item label="系统版本">{{ stats.system_version }}</el-descriptions-item>
            <el-descriptions-item label="核心引擎">{{ stats.core_engine }}</el-descriptions-item>
            <el-descriptions-item label="后端状态">
              <el-tag type="success" size="small">{{ stats.backend_status }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="数据库连接">
              <el-tag type="success" size="small">{{ stats.db_connection }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="API 服务质量">
              {{ stats.api_latency }}
            </el-descriptions-item>
            <el-descriptions-item label="资源负载">
              CPU: {{ stats.cpu_percent }}% | 内存: {{ stats.mem_percent }}%
            </el-descriptions-item>
          </el-descriptions>
        </div>
      </div>
      
      <div class="detail-card quick-links">
        <div class="card-header">
          <h3>管理快捷操作</h3>
        </div>
        <div class="card-body action-grid">
          <div class="action-btn" @click="$router.push('/admin/teacher-accounts')">
            <el-icon class="a-icon"><UserFilled /></el-icon>
            <span>配置教师权限</span>
          </div>
          <div class="action-btn" @click="$router.push('/admin/settings')">
            <el-icon class="a-icon"><Setting /></el-icon>
            <span>修改 API 秘钥</span>
          </div>
          <div class="action-btn" @click="broadcastDialogVisible = true">
            <el-icon class="a-icon"><Bell /></el-icon>
            <span>发送全站广播</span>
          </div>
        </div>
      </div>
    </div>
    
    <!-- 发送广播弹窗 -->
    <el-dialog v-model="broadcastDialogVisible" title="发送全站强制广播" width="500px" custom-class="glass-dialog">
      <el-form label-position="top">
        <el-form-item label="广播标题">
          <el-input v-model="broadcastForm.title" placeholder="例如：平台今晚停机维护通知" maxlength="50" show-word-limit />
        </el-form-item>
        <el-form-item label="广播内容">
          <el-input 
            v-model="broadcastForm.content" 
            type="textarea" 
            :rows="4" 
            placeholder="请输入详细的广播内容，系统将立即推送到所有在线用户的屏幕上..." 
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="broadcastDialogVisible = false">取消</el-button>
          <el-button type="primary" :loading="sendingBroadcast" @click="handleSendBroadcast">
            确认发送
          </el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped lang="scss">
.admin-dashboard {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  
  .header-left {
    h2 {
      margin: 0;
      font-size: 24px;
      font-weight: 800;
      color: #1e293b;
      display: flex;
      align-items: center;
      gap: 10px;
      
      .el-icon {
        color: #ff9f43;
      }
    }
    .subtitle {
      margin: 6px 0 0 0;
      font-size: 14px;
      color: #64748b;
    }
  }
}

.bento-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 20px;
}

.stat-card {
  background: #fff;
  border-radius: 16px;
  padding: 24px;
  border: 1px solid #ffeedb;
  box-shadow: 0 4px 16px rgba(255, 159, 67, 0.05);
  display: flex;
  align-items: center;
  gap: 20px;
  transition: transform 0.2s, box-shadow 0.2s;
  
  &:hover {
    transform: translateY(-2px);
    box-shadow: 0 8px 24px rgba(255, 159, 67, 0.1);
  }

  .stat-icon-wrapper {
    width: 60px;
    height: 60px;
    border-radius: 14px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 28px;
    
    &.blue { background: #e0f2fe; color: #0284c7; }
    &.orange { background: #ffedd5; color: #ea580c; }
    &.green { background: #dcfce7; color: #16a34a; }
    &.purple { background: #f3e8ff; color: #9333ea; }
  }

  .stat-content {
    display: flex;
    flex-direction: column;
    
    .stat-title {
      font-size: 14px;
      color: #64748b;
      font-weight: 500;
      margin-bottom: 4px;
    }
    
    .stat-value {
      font-size: 28px;
      font-weight: 800;
      color: #1e293b;
      line-height: 1;
      
      .unit {
        font-size: 14px;
        color: #94a3b8;
        font-weight: 500;
      }
    }
  }
}

.dashboard-details {
  display: grid;
  grid-template-columns: 2fr 1fr;
  gap: 20px;
  
  .detail-card {
    background: #fff;
    border-radius: 16px;
    border: 1px solid #ffeedb;
    box-shadow: 0 4px 16px rgba(255, 159, 67, 0.05);
    overflow: hidden;
    
    .card-header {
      padding: 20px 24px;
      border-bottom: 1px solid #f1f5f9;
      
      h3 {
        margin: 0;
        font-size: 16px;
        font-weight: 700;
        color: #1e293b;
      }
    }
    
    .card-body {
      padding: 24px;
    }
  }
}

.sys-desc {
  :deep(.el-descriptions__label) {
    width: 140px;
    font-weight: 600;
    color: #475569;
    background: #f8fafc;
  }
}

.action-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 16px;
  
  .action-btn {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 16px;
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    cursor: pointer;
    transition: all 0.2s;
    
    &:hover:not(.disabled) {
      background: #fff5eb;
      border-color: #ff9f43;
      color: #d35400;
      
      .a-icon {
        background: #ff9f43;
        color: white;
      }
    }
    
    &.disabled {
      opacity: 0.5;
      cursor: not-allowed;
      background: #f1f5f9;
    }
    
    .a-icon {
      width: 40px;
      height: 40px;
      border-radius: 10px;
      background: #e2e8f0;
      color: #64748b;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 20px;
      transition: all 0.2s;
    }
    
    span {
      font-weight: 600;
      font-size: 15px;
    }
  }
}
</style>
