<script setup lang="ts">
import api from '@/utils/api'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Switch, Plus } from '@element-plus/icons-vue'
import type { ClassInfo, ResponseModel, User } from '@/types/api'

const classes = ref<ClassInfo[]>([])
const loading = ref(true)

// 创建班级
const createDialogVisible = ref(false)
const createLoading = ref(false)
const createForm = reactive({ class_name: '', subject: '', grade_level: '' })

// 学生管理
const studentsDialogVisible = ref(false)
const studentsLoading = ref(false)
const currentClass = ref<ClassInfo | null>(null)
const students = ref<User[]>([]) // 已加入的学生
const allStudents = ref<User[]>([]) // 所有学生
const leftSearch = ref('')
const rightSearch = ref('')

// 批量导入
const batchDialogVisible = ref(false)
const batchText = ref('')
const batchLoading = ref(false)

onMounted(async () => {
  await loadClasses()
})

async function loadClasses() {
  loading.value = true
  try {
    const res = await api.get<ClassInfo[]>('/classes/')
    classes.value = res || []
  } finally {
    loading.value = false
  }
}

async function createClass() {
  if (!createForm.class_name.trim()) {
    ElMessage.warning('请输入班级名称')
    return
  }
  createLoading.value = true
  try {
    await api.post('/classes/', createForm)
    ElMessage.success('创建成功')
    createDialogVisible.value = false
    createForm.class_name = ''
    createForm.subject = ''
    createForm.grade_level = ''
    await loadClasses()
  } catch {
    ElMessage.error('创建失败')
  } finally {
    createLoading.value = false
  }
}

async function openStudents(cls: ClassInfo) {
  currentClass.value = cls
  studentsDialogVisible.value = true
  leftSearch.value = ''
  rightSearch.value = ''
  await Promise.all([loadStudents(), loadAllStudents()])
}

async function loadAllStudents() {
  try {
    const res = await api.get<User[]>('/users/', { params: { role: 'student' } })
    allStudents.value = res || []
  } catch {
    allStudents.value = []
  }
}

async function loadStudents() {
  if (!currentClass.value) return
  studentsLoading.value = true
  try {
    const res = await api.get<User[]>(`/classes/${currentClass.value.id}/students`)
    students.value = res || []
  } catch {
    students.value = []
  } finally {
    studentsLoading.value = false
  }
}

async function addStudent(student: User) {
  if (!currentClass.value) return
  try {
    const res = await api.post<ResponseModel>(`/classes/${currentClass.value.id}/students`, {
      username: student.username,
    })
    ElMessage.success(res.message || '添加成功')
    await loadStudents()
  } catch (err: unknown) {
    const e = err as { response?: { data?: { detail?: string } } }
    ElMessage.error(e?.response?.data?.detail || '添加失败')
  }
}

const availableStudents = computed(() => {
  const inClassIds = new Set(students.value.map(s => s.id))
  let list = allStudents.value.filter(s => !inClassIds.has(s.id) && s.is_active)
  if (leftSearch.value) {
    const q = leftSearch.value.toLowerCase()
    list = list.filter(s => s.username?.toLowerCase().includes(q) || s.real_name?.toLowerCase().includes(q))
  }
  return list
})

const filteredClassStudents = computed(() => {
  let list = students.value
  if (rightSearch.value) {
    const q = rightSearch.value.toLowerCase()
    list = list.filter(s => s.username?.toLowerCase().includes(q) || s.real_name?.toLowerCase().includes(q))
  }
  return list
})

async function removeStudent(student: User) {
  if (!currentClass.value) return
  try {
    await ElMessageBox.confirm(`确定移除 ${student.real_name || student.username}？`, '确认')
    await api.delete(`/classes/${currentClass.value.id}/students/${student.id}`)
    ElMessage.success('已移除')
    await loadStudents()
  } catch {}
}

function openBatchImport() {
  batchText.value = ''
  batchDialogVisible.value = true
}

async function batchImport() {
  if (!currentClass.value) return
  const lines = batchText.value
    .split(/[\n,;]+/)
    .map(s => s.trim())
    .filter(Boolean)
  if (lines.length === 0) {
    ElMessage.warning('请输入至少一个用户名')
    return
  }
  batchLoading.value = true
  try {
    const res = await api.post<{ success_count: number; failed_count: number; message?: string }>(`/classes/${currentClass.value.id}/batch-invite`, lines)
    ElMessage.success(res.message || `成功导入 ${lines.length} 人`)
    batchDialogVisible.value = false
    await loadStudents()
  } catch (err: unknown) {
    const e = err as { response?: { data?: { detail?: string } } }
    ElMessage.error(e?.response?.data?.detail || '批量导入失败')
  } finally {
    batchLoading.value = false
  }
}

async function deleteClass(cls: ClassInfo) {
  try {
    await ElMessageBox.confirm(`确定删除班级「${cls.class_name}」？此操作不可撤销。`, '警告', { type: 'warning' })
    await api.delete(`/classes/${cls.id}`)
    ElMessage.success('已删除')
    await loadClasses()
  } catch {}
}
</script>

<template>
  <div>
    <div class="page-header">
      <h2>班级管理</h2>
      <el-button type="primary" @click="createDialogVisible = true"><el-icon><Plus /></el-icon> 创建班级</el-button>
    </div>

    <el-row :gutter="16">
      <el-col :span="8" v-for="cls in classes" :key="cls.id">
        <el-card shadow="hover" class="class-card">
          <div class="class-name">{{ cls.class_name }}</div>
          <div class="class-info">
            <span>{{ cls.subject || '未设置学科' }}</span>
            <span>{{ cls.student_count || 0 }} 名学生</span>
          </div>
          <div v-if="cls.grade_level" class="class-grade">{{ cls.grade_level }}</div>
          <el-divider />
          <div class="class-actions">
            <el-button type="primary" link @click="openStudents(cls)">学生管理</el-button>
            <el-button type="danger" link @click="deleteClass(cls)">删除</el-button>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-empty v-if="!loading && classes.length === 0" description="暂无班级，点击上方按钮创建" />

    <!-- 创建班级对话框 -->
    <el-dialog v-model="createDialogVisible" title="创建班级" width="450px">
      <el-form label-width="80px">
        <el-form-item label="班级名称" required>
          <el-input v-model="createForm.class_name" placeholder="如：2024级计算机1班" />
        </el-form-item>
        <el-form-item label="学科">
          <el-input v-model="createForm.subject" placeholder="如：Python程序设计" />
        </el-form-item>
        <el-form-item label="年级">
          <el-input v-model="createForm.grade_level" placeholder="如：大二" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="createLoading" @click="createClass">创建</el-button>
      </template>
    </el-dialog>

    <!-- 学生管理对话框 (双栏穿梭框设计) -->
    <el-dialog 
      v-model="studentsDialogVisible" 
      :title="`${currentClass?.class_name} — 成员管理`" 
      width="900px"
      custom-class="students-manager-dialog"
    >
      <div class="transfer-panel">
        <!-- 左侧：未加入学生 -->
        <div class="transfer-box">
          <div class="box-header">
            <span>可选学生 ({{ availableStudents.length }})</span>
            <el-button link type="primary" @click="openBatchImport" class="batch-btn">批量导入</el-button>
          </div>
          <div class="box-search">
            <el-input v-model="leftSearch" placeholder="搜索未加入的学生..." clearable :prefix-icon="Search" />
          </div>
          <div class="box-body">
            <el-table :data="availableStudents" height="380" stripe size="small" :show-header="false">
              <el-table-column>
                <template #default="{ row }">
                  <div class="student-item">
                    <div class="s-info">
                      <div class="s-name">{{ row.real_name }}</div>
                      <div class="s-username">@{{ row.username }}</div>
                    </div>
                    <el-button type="primary" size="small" plain @click="addStudent(row as User)">移入</el-button>
                  </div>
                </template>
              </el-table-column>
              <template #empty>
                <el-empty description="暂无可选学生" :image-size="60" />
              </template>
            </el-table>
          </div>
        </div>

        <!-- 中间：交换图标 -->
        <div class="transfer-center">
          <el-icon :size="24" color="#ccc"><Switch /></el-icon>
        </div>

        <!-- 右侧：已加入学生 -->
        <div class="transfer-box">
          <div class="box-header">
            <span>班级成员 ({{ filteredClassStudents.length }})</span>
          </div>
          <div class="box-search">
            <el-input v-model="rightSearch" placeholder="搜索班内学生..." clearable :prefix-icon="Search" />
          </div>
          <div class="box-body" v-loading="studentsLoading">
            <el-table :data="filteredClassStudents" height="380" stripe size="small" :show-header="false">
              <el-table-column>
                <template #default="{ row }">
                  <div class="student-item">
                    <div class="s-info">
                      <div class="s-name">{{ row.real_name }}</div>
                      <div class="s-username">@{{ row.username }}</div>
                    </div>
                    <el-button type="danger" size="small" link @click="removeStudent(row as User)">移除</el-button>
                  </div>
                </template>
              </el-table-column>
              <template #empty>
                <el-empty description="班级暂无成员" :image-size="60" />
              </template>
            </el-table>
          </div>
        </div>
      </div>
    </el-dialog>

    <!-- 批量导入对话框 -->
    <el-dialog v-model="batchDialogVisible" title="批量导入学生" width="500px">
      <p style="color: #606266; margin-bottom: 12px">
        输入学生用户名，每行一个，或用逗号/分号分隔。
      </p>
      <el-input
        v-model="batchText"
        type="textarea"
        :rows="8"
        placeholder="例如：&#10;student001&#10;student002&#10;student003"
      />
      <div style="margin-top: 8px; font-size: 12px; color: #909399">
        已识别 {{ batchText.split(/[\n,;]+/).filter(s => s.trim()).length }} 个用户名
      </div>
      <template #footer>
        <el-button @click="batchDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="batchLoading" @click="batchImport">导入</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}
.page-header h2 { margin: 0; }
.class-card { margin-bottom: 16px; }
.class-name { font-size: 18px; font-weight: 600; color: #303133; margin-bottom: 8px; }
.class-info { display: flex; justify-content: space-between; font-size: 13px; color: #909399; }
.class-grade { font-size: 12px; color: #67c23a; margin-top: 4px; }
.class-actions { display: flex; justify-content: flex-end; gap: 8px; }

/* 穿梭框双栏设计 */
.transfer-panel {
  display: flex;
  align-items: center;
  gap: 16px;
  background: #fcfaf8;
  padding: 16px;
  border-radius: 12px;
}

.transfer-center {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}

.transfer-box {
  flex: 1;
  background: #ffffff;
  border: 1px solid var(--border-glass, #ebe1d7);
  border-radius: 8px;
  display: flex;
  flex-direction: column;
  overflow: hidden;

  .box-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 12px 16px;
    background: #f8f9fa;
    border-bottom: 1px solid var(--border-glass, #ebe1d7);
    font-weight: 600;
    color: var(--text-main, #2c241b);
    font-size: 14px;
    
    .batch-btn {
      font-size: 12px;
      padding: 0;
    }
  }

  .box-search {
    padding: 12px;
    border-bottom: 1px solid var(--border-glass, #ebe1d7);
  }

  .box-body {
    flex: 1;
    .student-item {
      display: flex;
      justify-content: space-between;
      align-items: center;
      width: 100%;
      padding: 4px 0;

      .s-info {
        display: flex;
        flex-direction: column;
        
        .s-name {
          font-weight: 600;
          color: var(--text-main, #2c241b);
          font-size: 14px;
        }
        
        .s-username {
          color: var(--text-muted, #968a7c);
          font-size: 12px;
          font-family: monospace;
        }
      }
    }
  }
}
</style>
