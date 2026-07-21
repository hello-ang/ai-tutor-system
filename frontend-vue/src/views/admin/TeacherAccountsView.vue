<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import api from '@/utils/api'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Plus, Upload, UserFilled } from '@element-plus/icons-vue'
import type { User } from '@/types/api'

const teachers = ref<User[]>([])
const loading = ref(true)
const searchQuery = ref('')

// 创建单个教师
const createDialogVisible = ref(false)
const createLoading = ref(false)
const createForm = reactive({
  username: '',
  real_name: '',
  email: '',
  password: '',
})

// 批量导入
interface BatchImportResult {
  success_count: number
  failed_count: number
  errors?: Array<{ username?: string; error?: string }>
  skipped?: string[]
  message?: string
}
const batchDialogVisible = ref(false)
const batchLoading = ref(false)
const batchText = ref('')
const batchResult = ref<BatchImportResult | null>(null)

onMounted(async () => {
  await loadTeachers()
})

async function loadTeachers() {
  loading.value = true
  try {
    const res = await api.get<User[]>('/users/', { params: { role: 'teacher' } })
    teachers.value = res || []
  } catch {
    ElMessage.error('加载教师列表失败')
  } finally {
    loading.value = false
  }
}

const filteredTeachers = computed(() => {
  if (!searchQuery.value) return teachers.value
  const q = searchQuery.value.toLowerCase()
  return teachers.value.filter(
    (t: User) =>
      t.username?.toLowerCase().includes(q) ||
      t.real_name?.toLowerCase().includes(q)
  )
})

async function createTeacher() {
  if (!createForm.username.trim() || !createForm.real_name.trim()) {
    ElMessage.warning('请填写用户名和姓名')
    return
  }
  createLoading.value = true
  try {
    // 后端：password 留空时使用系统默认密码，并在响应中返回 default_password
    const res = await api.post<{ id: number; username: string; default_password?: string }>(
      '/users/create-teacher',
      { ...createForm }
    )
    const finalPwd = createForm.password || res.default_password || '系统默认密码'
    ElMessage.success(`教师 ${createForm.real_name} 创建成功，初始密码: ${finalPwd}`)
    createDialogVisible.value = false
    Object.assign(createForm, { username: '', real_name: '', email: '', password: '' })
    await loadTeachers()
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.detail || '创建失败')
  } finally {
    createLoading.value = false
  }
}

function openBatchImport() {
  batchText.value = ''
  batchResult.value = null
  batchDialogVisible.value = true
}

function downloadTemplate() {
  // 示例密码仅作格式演示，留空则后端使用系统默认密码
  const content = '\uFEFF用户名,真实姓名,邮箱(选填),初始密码(选填)\nt001,王老师,wang@example.com,MyPwd2024\nt002,李老师,,'
  const blob = new Blob([content], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = '教师账户导入模板.csv'
  link.click()
  URL.revokeObjectURL(url)
}

async function batchImport() {
  const lines = batchText.value.trim().split('\n').filter(l => l.trim())
  if (lines.length === 0) {
    ElMessage.warning('请输入教师信息')
    return
  }

  const teachersList: Array<{ username: string; real_name: string; email: string; password: string }> = []
  const parseErrors: string[] = []

  lines.forEach((line, idx) => {
    const parts = line.split(/[,，\t]/).map(s => s.trim())
    if (parts.length < 2) {
      parseErrors.push(`第 ${idx + 1} 行格式错误: "${line}"（需要：用户名,姓名）`)
      return
    }
    teachersList.push({
      username: parts[0] || '',
      real_name: parts[1] || '',
      email: parts[2] || '',
      password: parts[3] || '',
    })
  })

  if (parseErrors.length > 0) {
    ElMessage.warning(`有 ${parseErrors.length} 行格式错误，请检查`)
    return
  }

  batchLoading.value = true
  try {
    const res = await api.post<any>('/users/batch-create-teachers', { teachers: teachersList })
    batchResult.value = res
    ElMessage.success(res.message || '批量导入完成')
    await loadTeachers()
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.detail || '批量导入失败')
  } finally {
    batchLoading.value = false
  }
}

const pwdDialogVisible = ref(false)
const pwdTarget = ref<User | null>(null)
const pwdMode = ref<'random'|'manual'>('random')
const manualPwd = ref('')
const pwdLoading = ref(false)

const successDialogVisible = ref(false)
const resetResult = ref({ username: '', password: '' })

function openPwdDialog(user: User) {
  pwdTarget.value = user
  pwdMode.value = 'random'
  manualPwd.value = ''
  pwdDialogVisible.value = true
}

async function doResetPwd() {
  if (pwdMode.value === 'manual' && !manualPwd.value) {
    ElMessage.warning('请输入手动指定的密码')
    return
  }
  if (!pwdTarget.value) return
  
  pwdLoading.value = true
  try {
    const payload = pwdMode.value === 'manual' ? { new_password: manualPwd.value } : {}
    // 返回结构：{ success, message, data: { new_password } }
    const res: any = await api.post(`/users/${pwdTarget.value.id}/admin-reset-password`, payload)
    
    pwdDialogVisible.value = false
    resetResult.value = {
      username: pwdTarget.value.username,
      password: res.data?.new_password || manualPwd.value
    }
    successDialogVisible.value = true
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.detail || '重置失败')
  } finally {
    pwdLoading.value = false
  }
}

async function copyResetResult() {
  const text = `【AI智学系统】您的账户密码已重置\n账号: ${resetResult.value.username}\n新密码: ${resetResult.value.password}\n请尽快登录系统并修改密码，保障账户安全。`
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('账号信息已复制到剪贴板')
    successDialogVisible.value = false
  } catch (e) {
    ElMessage.error('复制失败，请手动选中复制')
  }
}

async function toggleActive(teacher: User) {
  try {
    const action = teacher.is_active ? '停用' : '启用'
    await ElMessageBox.confirm(`确定要${action}账号 ${teacher.real_name} 吗？`, '修改账号状态')
    await api.put(`/users/${teacher.id}`, { is_active: !teacher.is_active })
    ElMessage.success(`已${action}账号`)
    await loadTeachers()
  } catch {}
}
</script>

<template>
  <div class="teacher-accounts-page">
    <div class="page-header">
      <div class="header-left">
        <h2><el-icon><UserFilled /></el-icon> 全站教师账户分配与管理</h2>
        <p class="subtitle">管理系统内所有教师账号、权限配置与密码重置</p>
      </div>
      <div class="header-actions">
        <el-input
          v-model="searchQuery"
          placeholder="搜索姓名 / 用户名"
          clearable
          class="search-input"
          :prefix-icon="Search"
        />
        <el-button type="primary" @click="createDialogVisible = true" class="btn-create">
          <el-icon><Plus /></el-icon> 开通单个教师
        </el-button>
        <el-button type="success" @click="openBatchImport" class="btn-create">
          <el-icon><Upload /></el-icon> 批量导入教师
        </el-button>
      </div>
    </div>

    <div class="content-card">
      <el-table
        :data="filteredTeachers"
        v-loading="loading"
        class="custom-table"
        :header-cell-style="{ background: '#f8f9fb', color: '#666', fontWeight: '600' }"
      >
        <el-table-column prop="real_name" label="姓名" width="150">
          <template #default="{ row }">
            <div class="name-cell">
              <el-avatar :size="32" class="t-avatar">{{ (row.real_name || row.username || 'T').charAt(0) }}</el-avatar>
              <span class="t-name">{{ row.real_name }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="username" label="登录用户名" width="160">
          <template #default="{ row }">
            <el-tag type="info" effect="plain">{{ row.username }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="email" label="邮箱" min-width="180">
          <template #default="{ row }">
            <span class="text-gray-500">{{ row.email || '-' }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="开通时间" width="180">
          <template #default="{ row }">
            <span class="text-gray-500">{{ row.created_at ? new Date(row.created_at).toLocaleString() : '-' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'danger'" size="small">
              {{ row.is_active ? '正常' : '已停用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="220" align="right" fixed="right">
          <template #default="{ row }">
            <div class="action-buttons">
              <el-button type="warning" size="small" plain @click="openPwdDialog(row as User)">
                密码管理
              </el-button>
              <el-button :type="row.is_active ? 'danger' : 'success'" size="small" plain @click="toggleActive(row as User)">
                {{ row.is_active ? '停用' : '启用' }}
              </el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>
      <div class="table-footer" v-if="filteredTeachers.length > 0">
        <span class="total-text">当前显示 {{ filteredTeachers.length }} 名教师</span>
      </div>
    </div>

    <!-- 创建教师对话框 -->
    <el-dialog v-model="createDialogVisible" title="开通教师账户" width="480px">
      <el-form label-width="90px">
        <el-form-item label="用户名" required>
          <el-input v-model="createForm.username" placeholder="如: t001" />
        </el-form-item>
        <el-form-item label="真实姓名" required>
          <el-input v-model="createForm.real_name" placeholder="如: 王老师" />
        </el-form-item>
        <el-form-item label="邮箱绑定">
          <el-input v-model="createForm.email" placeholder="如: wang@example.com" />
        </el-form-item>
        <el-form-item label="初始密码">
          <el-input v-model="createForm.password" placeholder="留空则使用系统默认密码" />
          <div style="color: #909399; font-size: 12px; margin-top: 4px">留空将使用系统默认密码，创建后请在弹窗中查看实际密码并通知教师</div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="createTeacher" :loading="createLoading">开通账号</el-button>
      </template>
    </el-dialog>

    <!-- 批量导入对话框 -->
    <el-dialog v-model="batchDialogVisible" title="批量导入教师" width="600px">
      <div class="batch-import-tip">
        <div class="tip-header">
          <p>请按如下格式每行输入一名教师的信息，使用英文逗号或制表符分隔：</p>
          <el-button type="primary" link @click="downloadTemplate" class="download-link">
            下载 CSV 模板
          </el-button>
        </div>
        <code>用户名,真实姓名,邮箱(选填),初始密码(选填)</code>
        <p class="text-xs text-gray-500 mt-2">示例：<br>t001,张老师<br>t002,李老师,li@test.com,Pwd1234</p>
      </div>
      
      <el-input
        v-model="batchText"
        type="textarea"
        :rows="10"
        placeholder="T001,张三&#10;T002,李四,MyPwd2024"
        class="mt-4"
      />

      <div v-if="batchResult" class="batch-result mt-4">
        <el-alert
          :title="`导入完成：成功 ${batchResult.success_count} 人，跳过 ${batchResult.skipped?.length || 0} 人，失败 ${batchResult.failed_count} 人`"
          type="info"
          show-icon
          :closable="false"
        />
        <div v-if="batchResult.errors && batchResult.errors.length > 0" class="error-list mt-2">
          <p class="text-sm text-red-500 font-bold">失败明细：</p>
          <ul class="text-xs text-red-500 list-disc pl-4">
            <li v-for="err in batchResult.errors" :key="err.username">
              {{ err.username }}: {{ err.error }}
            </li>
          </ul>
        </div>
      </div>

      <template #footer>
        <el-button @click="batchDialogVisible = false">关闭</el-button>
        <el-button type="success" @click="batchImport" :loading="batchLoading">开始导入</el-button>
      </template>
    </el-dialog>

    <!-- 密码管理对话框 -->
    <el-dialog v-model="pwdDialogVisible" title="账户密码管理" width="460px">
      <div v-if="pwdTarget" class="pwd-dialog-content">
        <p class="pwd-target-info">
          正在为教师 <strong>{{ pwdTarget.real_name }} (@{{ pwdTarget.username }})</strong> 管理密码。
        </p>
        <el-form label-position="top">
          <el-form-item label="修改方式">
            <el-radio-group v-model="pwdMode">
              <el-radio-button label="random">随机生成安全密码</el-radio-button>
              <el-radio-button label="manual">手动指定密码</el-radio-button>
            </el-radio-group>
          </el-form-item>
          
          <el-form-item v-if="pwdMode === 'manual'" label="新密码" required>
            <el-input v-model="manualPwd" placeholder="请输入至少8位包含字母数字的密码" />
          </el-form-item>
          <div v-else class="pwd-tip">
            系统将自动生成一个8位的安全随机密码（包含字母和数字）。
          </div>
        </el-form>
      </div>
      <template #footer>
        <el-button @click="pwdDialogVisible = false">取消</el-button>
        <el-button type="warning" @click="doResetPwd" :loading="pwdLoading">确定修改</el-button>
      </template>
    </el-dialog>

    <!-- 重置成功交付对话框 -->
    <el-dialog v-model="successDialogVisible" title="密码修改成功" width="400px" :close-on-click-modal="false">
      <div class="reset-success-box">
        <el-alert title="请妥善保管或发送给该教师" type="success" show-icon :closable="false" />
        <div class="credential-card">
          <div class="cred-row">
            <span class="cred-label">登录账号：</span>
            <span class="cred-value">{{ resetResult.username }}</span>
          </div>
          <div class="cred-row">
            <span class="cred-label">新密码：</span>
            <span class="cred-value pwd-highlight">{{ resetResult.password }}</span>
          </div>
        </div>
        <p class="cred-tip">系统建议：通知该用户在下次登录后立即修改此初始密码以保障安全。</p>
      </div>
      <template #footer>
        <el-button @click="successDialogVisible = false">关闭</el-button>
        <el-button type="primary" @click="copyResetResult">一键复制并关闭</el-button>
      </template>
    </el-dialog>

  </div>
</template>

<style scoped lang="scss">
.teacher-accounts-page {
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

  .header-actions {
    display: flex;
    gap: 12px;
    
    .search-input {
      width: 260px;
    }
    
    .btn-create {
      border-radius: 8px;
    }
  }
}

.content-card {
  background: #fff;
  border-radius: 16px;
  border: 1px solid #ffeedb;
  box-shadow: 0 4px 16px rgba(255, 159, 67, 0.05);
  overflow: hidden;
}

.custom-table {
  width: 100%;
  
  :deep(.el-table__inner-wrapper::before) {
    display: none;
  }
}

.name-cell {
  display: flex;
  align-items: center;
  gap: 10px;
  
  .t-avatar {
    background: linear-gradient(135deg, #10b981 0%, #059669 100%);
    color: white;
    font-weight: bold;
  }
  
  .t-name {
    font-weight: 600;
    color: #1e293b;
  }
}

.action-buttons {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

.table-footer {
  padding: 16px 20px;
  border-top: 1px solid #f1f5f9;
  text-align: right;
  
  .total-text {
    font-size: 13px;
    color: #64748b;
  }
}

.batch-import-tip {
  background: #f8fafc;
  padding: 16px;
  border-radius: 8px;
  border: 1px dashed #cbd5e1;
  
  p {
    margin: 0;
    font-size: 14px;
    color: #475569;
  }
  
  .tip-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;
    
    p { margin: 0; }
    .download-link { font-size: 13px; font-weight: bold; }
  }
  
  code {
    display: inline-block;
    padding: 4px 8px;
    background: #f1f5f9;
    border-radius: 4px;
    color: #0f172a;
    font-weight: 600;
  }
}

.batch-result {
  background: #f8fafc;
  padding: 12px;
  border-radius: 8px;
}

.pwd-dialog-content {
  .pwd-target-info {
    font-size: 14px;
    margin-bottom: 20px;
    color: #475569;
    strong { color: #1e293b; }
  }
  .pwd-tip {
    font-size: 13px;
    color: #8C7A6B;
    background: #FFFBF7;
    padding: 12px;
    border-radius: 8px;
    border: 1px solid #ffeedb;
  }
}

.reset-success-box {
  .credential-card {
    margin-top: 16px;
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 16px;
    
    .cred-row {
      display: flex;
      margin-bottom: 8px;
      font-size: 15px;
      &:last-child { margin-bottom: 0; }
      
      .cred-label {
        width: 80px;
        color: #64748b;
      }
      .cred-value {
        font-weight: bold;
        color: #0f172a;
      }
      .pwd-highlight {
        color: #f59e0b;
        font-family: monospace;
        font-size: 18px;
        letter-spacing: 1px;
      }
    }
  }
  .cred-tip {
    margin-top: 12px;
    font-size: 12px;
    color: #94a3b8;
  }
}
</style>
