<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import api from '@/utils/api'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Plus, Upload } from '@element-plus/icons-vue'
import type { User } from '@/types/api'

const students = ref<User[]>([])
const loading = ref(true)
const searchQuery = ref('')

// 创建单个学生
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
  await loadStudents()
})

async function loadStudents() {
  loading.value = true
  try {
    const res = await api.get<User[]>('/users/', { params: { role: 'student' } })
    students.value = res || []
  } catch {
    ElMessage.error('加载学生列表失败')
  } finally {
    loading.value = false
  }
}

const filteredStudents = computed(() => {
  if (!searchQuery.value) return students.value
  const q = searchQuery.value.toLowerCase()
  return students.value.filter(
    (s: User) =>
      s.username?.toLowerCase().includes(q) ||
      s.real_name?.toLowerCase().includes(q)
  )
})

async function createStudent() {
  if (!createForm.username.trim() || !createForm.real_name.trim()) {
    ElMessage.warning('请填写用户名和姓名')
    return
  }
  createLoading.value = true
  try {
    // 后端：password 留空时使用系统默认密码，并在响应中返回 default_password
    const res = await api.post<{ id: number; username: string; default_password?: string }>(
      '/users/create-student',
      { ...createForm }
    )
    const finalPwd = createForm.password || res.default_password || '系统默认密码'
    ElMessage.success(`学生 ${createForm.real_name} 创建成功，初始密码: ${finalPwd}`)
    createDialogVisible.value = false
    Object.assign(createForm, { username: '', real_name: '', email: '', password: '' })
    await loadStudents()
  } catch (err: unknown) {
    const e = err as { response?: { data?: { detail?: string } } }
    ElMessage.error(e?.response?.data?.detail || '创建失败')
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
  const content = '\uFEFF用户名,真实姓名,邮箱(选填),初始密码(选填)\nstu001,张三,zhang@example.com,MyPwd2024\nstu002,李四,,'
  const blob = new Blob([content], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = '学生账户导入模板.csv'
  link.click()
  URL.revokeObjectURL(url)
}

async function batchImport() {
  const lines = batchText.value.trim().split('\n').filter(l => l.trim())
  if (lines.length === 0) {
    ElMessage.warning('请输入学生信息')
    return
  }

  const studentsList: Array<{ username: string; real_name: string; email: string; password: string }> = []
  const parseErrors: string[] = []

  lines.forEach((line, idx) => {
    const parts = line.split(/[,，\t]/).map(s => s.trim())
    if (parts.length < 2) {
      parseErrors.push(`第 ${idx + 1} 行格式错误: "${line}"（需要：用户名,姓名）`)
      return
    }
    studentsList.push({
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
    const res = await api.post<{
      success_count: number
      failed_count: number
      errors?: Array<{ username?: string; error?: string }>
      skipped?: string[]
      message?: string
    }>('/users/batch-create-students', { students: studentsList })
    batchResult.value = res
    ElMessage.success(res.message || '批量导入完成')
    await loadStudents()
  } catch (err: unknown) {
    const e = err as { response?: { data?: { detail?: string } } }
    ElMessage.error(e?.response?.data?.detail || '批量导入失败')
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
</script>

<template>
  <div class="student-accounts-page">
    <div class="page-header">
      <div class="header-left">
        <h2><el-icon><User /></el-icon> 学生账户管理</h2>
        <p class="subtitle">管理本院系学生的系统登录账户及初始权限配置</p>
      </div>
      <div class="header-actions">
        <el-input
          v-model="searchQuery"
          placeholder="搜索用户名或姓名..."
          clearable
          class="search-input"
        >
          <template #prefix><el-icon><Search /></el-icon></template>
        </el-input>
        <el-button type="primary" class="btn-create" @click="createDialogVisible = true">
          <el-icon><Plus /></el-icon> 单个创建
        </el-button>
        <el-button class="btn-import" @click="openBatchImport">
          <el-icon><Upload /></el-icon> 批量导入
        </el-button>
      </div>
    </div>

    <div class="content-card">
      <el-table 
        :data="filteredStudents" 
        v-loading="loading" 
        class="custom-table"
        :header-cell-style="{ background: '#f8f9fb', color: '#666', fontWeight: '600' }"
      >
        <el-table-column label="学生信息" min-width="250">
          <template #default="{ row }">
            <div class="user-info-cell">
              <div class="avatar">{{ row.real_name?.charAt(0) || 'U' }}</div>
              <div class="info-text">
                <div class="real-name">{{ row.real_name }}</div>
                <div class="username">@{{ row.username }}</div>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="email" label="邮箱绑定" min-width="200">
          <template #default="{ row }">
            <span class="email-text">{{ row.email || '未绑定邮箱' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="账户状态" width="120">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'danger'" size="small" effect="light" class="status-tag">
              <span class="status-dot"></span> {{ row.is_active ? '正常运行' : '已禁用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="140" align="right">
          <template #default="{ row }">
            <div class="table-actions">
              <el-button type="primary" link @click="openPwdDialog(row as User)">
                <el-icon><Key /></el-icon> 密码管理
              </el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>
      <div class="table-footer">
        <span class="total-text">当前显示 {{ filteredStudents.length }} 名学生账户</span>
      </div>
    </div>

    <!-- 创建学生对话框 -->
    <el-dialog v-model="createDialogVisible" title="创建学生账户" width="450px">
      <el-form label-width="80px">
        <el-form-item label="用户名" required>
          <el-input v-model="createForm.username" placeholder="如: stu001" />
        </el-form-item>
        <el-form-item label="真实姓名" required>
          <el-input v-model="createForm.real_name" placeholder="如: 张三" />
        </el-form-item>
        <el-form-item label="邮箱绑定">
          <el-input v-model="createForm.email" placeholder="如: zhang@example.com" />
        </el-form-item>
        <el-form-item label="初始密码">
          <el-input v-model="createForm.password" placeholder="留空则使用系统默认密码" />
          <div style="color: #909399; font-size: 12px; margin-top: 4px">留空将使用系统默认密码，创建后请在弹窗中查看实际密码并通知学生</div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="createLoading" @click="createStudent">创建</el-button>
      </template>
    </el-dialog>

    <!-- 批量导入对话框 -->
    <el-dialog v-model="batchDialogVisible" title="批量导入学生" width="600px">
      <div class="batch-import-tip">
        <div class="tip-header">
          <p>请按如下格式每行输入一名学生的信息，使用英文逗号或制表符分隔：</p>
          <el-button type="primary" link @click="downloadTemplate" class="download-link">
            下载 CSV 模板
          </el-button>
        </div>
        <code>用户名,真实姓名,邮箱(选填),初始密码(选填)</code>
        <p class="text-xs text-gray-500 mt-2">示例：<br>stu001,张三<br>stu002,李四,li@test.com,Pwd1234</p>
      </div>
      <el-input
        v-model="batchText"
        type="textarea"
        :rows="10"
        placeholder="stu001,张三
stu002,李四,abc123
stu003,王五"
      />
      <div v-if="batchResult" style="margin-top: 16px">
        <el-alert
          :title="batchResult.message"
          type="success"
          show-icon
          :closable="false"
          style="margin-bottom: 8px"
        />
        <div v-if="batchResult.skipped?.length" style="color: #e6a23c; font-size: 13px">
          跳过（已存在）：{{ batchResult.skipped.join(', ') }}
        </div>
        <div v-if="batchResult.errors?.length" style="color: #f56c6c; font-size: 13px">
          失败：{{ batchResult.errors.map((e: { username?: string }) => e.username).join(', ') }}
        </div>
      </div>
      <template #footer>
        <el-button @click="batchDialogVisible = false">关闭</el-button>
        <el-button type="success" @click="batchImport" :loading="batchLoading">开始导入</el-button>
      </template>
    </el-dialog>

    <!-- 密码管理对话框 -->
    <el-dialog v-model="pwdDialogVisible" title="学生密码管理" width="460px">
      <div v-if="pwdTarget" class="pwd-dialog-content">
        <p class="pwd-target-info">
          正在为学生 <strong>{{ pwdTarget.real_name }} (@{{ pwdTarget.username }})</strong> 管理密码。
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
        <el-alert title="请妥善保管或发送给该学生" type="success" show-icon :closable="false" />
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
.student-accounts-page {
  padding: 24px;
  max-width: 1200px;
  margin: 0 auto;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  margin-bottom: 24px;

  .header-left {
    h2 {
      font-size: 24px;
      font-weight: 700;
      color: var(--text-main, #2C241B);
      margin: 0 0 8px;
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .subtitle {
      font-size: 14px;
      color: var(--text-muted, #968A7C);
      margin: 0;
    }
  }

  .header-actions {
    display: flex;
    align-items: center;
    gap: 12px;

    .search-input {
      width: 260px;
      :deep(.el-input__wrapper) {
        border-radius: 20px;
        box-shadow: 0 0 0 1px var(--border-subtle, #EBE1D7) inset;
        background: #fff;
        &.is-focus {
          box-shadow: 0 0 0 1px var(--el-color-primary) inset;
        }
      }
    }

    .btn-create {
      background: var(--gradient-primary, linear-gradient(135deg, #FF8A00, #FFB03A));
      border: none;
      border-radius: 20px;
      padding: 8px 20px;
      font-weight: 600;
      &:hover {
        transform: translateY(-1px);
        box-shadow: 0 4px 12px rgba(255, 138, 0, 0.3);
      }
    }

    .btn-import {
      border-radius: 20px;
      padding: 8px 20px;
      border-color: var(--el-color-success);
      color: var(--el-color-success);
      font-weight: 600;
      &:hover {
        background: var(--el-color-success-light-9);
      }
    }
  }
}

.batch-import-tip {
  margin-bottom: 16px;
  padding: 12px;
  background: #fdfaf6;
  border: 1px solid #fae8d0;
  border-radius: 8px;
  font-size: 13px;
  color: #606266;
  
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
    color: #475569;
    font-family: monospace;
  }
}

.content-card {
  background: #ffffff;
  border-radius: 16px;
  padding: 24px;
  box-shadow: 0 8px 30px rgba(0, 0, 0, 0.04);
  border: 1px solid var(--border-glass, rgba(235, 225, 215, 0.8));
}

.custom-table {
  border-radius: 8px;
  overflow: hidden;
  
  :deep(.el-table__inner-wrapper::before) {
    display: none;
  }
  
  :deep(.el-table__row) {
    transition: background-color 0.2s;
    &:hover > td {
      background-color: #fcfaf8 !important;
    }
  }

  .user-info-cell {
    display: flex;
    align-items: center;
    gap: 12px;

    .avatar {
      width: 40px;
      height: 40px;
      border-radius: 12px;
      background: var(--el-color-primary-light-8);
      color: var(--el-color-primary);
      display: flex;
      align-items: center;
      justify-content: center;
      font-weight: bold;
      font-size: 16px;
    }

    .info-text {
      display: flex;
      flex-direction: column;
      gap: 2px;
      .real-name {
        font-weight: 600;
        color: var(--text-main, #2C241B);
        font-size: 15px;
      }
      .username {
        font-size: 13px;
        color: var(--text-muted, #968A7C);
        font-family: monospace;
      }
    }
  }

  .email-text {
    color: var(--text-muted, #968A7C);
    font-size: 14px;
  }

  .status-tag {
    border-radius: 6px;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 0 10px;
    
    .status-dot {
      width: 6px;
      height: 6px;
      border-radius: 50%;
      background: currentColor;
    }
  }

  .action-btn {
    border-radius: 14px;
    color: var(--text-muted, #968A7C);
    background: #f8f9fb;
    border: none;
    &:hover {
      color: var(--el-color-warning);
      background: var(--el-color-warning-light-9);
    }
  }
}

.table-footer {
  margin-top: 20px;
  padding-top: 20px;
  border-top: 1px solid var(--border-subtle, #EBE1D7);
  
  .total-text {
    color: var(--text-muted, #968A7C);
    font-size: 14px;
  }
}
</style>
