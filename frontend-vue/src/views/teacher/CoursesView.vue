<script setup lang="ts">
import api from '@/utils/api'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Calendar, Edit, Delete, Operation, Clock, Location } from '@element-plus/icons-vue'
import type { ClassInfo, Course } from '@/types/api'

const courses = ref<Course[]>([])
const classes = ref<ClassInfo[]>([])
const loading = ref(true)

// 创建课程
const createDialogVisible = ref(false)
const createLoading = ref(false)
const createForm = reactive({
  class_id: null as number | null,
  course_name: '',
  course_date: '',
  start_time: '',
  end_time: '',
  classroom: '',
  course_content: '',
})

// 编辑课程
const editDialogVisible = ref(false)
const editLoading = ref(false)
const editForm = reactive({
  id: 0,
  course_name: '',
  course_date: '',
  start_time: '',
  end_time: '',
  classroom: '',
  course_content: '',
  status: 'planned',
})

const statusMap: Record<string, { label: string; type: 'success' | 'info' | 'warning' | 'danger' | 'primary' }> = {
  planned: { label: '待上课', type: 'info' },
  ongoing: { label: '进行中', type: 'warning' },
  completed: { label: '已完成', type: 'success' },
  cancelled: { label: '已取消', type: 'danger' },
}

onMounted(async () => {
  await Promise.all([loadCourses(), loadClasses()])
})

async function loadCourses() {
  loading.value = true
  try {
    const res = await api.get<Course[]>('/courses/')
    courses.value = res || []
  } catch {
    ElMessage.error('加载课程失败')
  } finally {
    loading.value = false
  }
}

async function loadClasses() {
  try {
    const res = await api.get<ClassInfo[]>('/classes/')
    classes.value = res || []
  } catch { classes.value = [] }
}

async function createCourse() {
  if (!createForm.class_id || !createForm.course_name.trim()) {
    ElMessage.warning('请填写课程名称和选择班级')
    return
  }
  createLoading.value = true
  try {
    await api.post('/courses/', createForm)
    ElMessage.success('课程创建成功')
    createDialogVisible.value = false
    Object.assign(createForm, {
      class_id: null, course_name: '', course_date: '', start_time: '', end_time: '', classroom: '', course_content: '',
    })
    await loadCourses()
  } catch (err: unknown) {
    const e = err as { response?: { data?: { detail?: string } } }
    ElMessage.error(e?.response?.data?.detail || '创建失败')
  } finally {
    createLoading.value = false
  }
}

function openEdit(course: Course) {
  Object.assign(editForm, {
    id: course.id,
    course_name: course.course_name || '',
    course_date: course.course_date || '',
    start_time: course.start_time || '',
    end_time: course.end_time || '',
    classroom: course.classroom || '',
    course_content: course.course_content || '',
    status: course.status || 'planned',
  })
  editDialogVisible.value = true
}

async function saveEdit() {
  editLoading.value = true
  try {
    await api.put(`/courses/${editForm.id}`, {
      course_name: editForm.course_name,
      course_date: editForm.course_date,
      start_time: editForm.start_time,
      end_time: editForm.end_time,
      classroom: editForm.classroom,
      course_content: editForm.course_content,
      status: editForm.status,
    })
    ElMessage.success('课程更新成功')
    editDialogVisible.value = false
    await loadCourses()
  } catch (err: unknown) {
    const e = err as { response?: { data?: { detail?: string } } }
    ElMessage.error(e?.response?.data?.detail || '更新失败')
  } finally {
    editLoading.value = false
  }
}

async function deleteCourse(course: Course) {
  try {
    await ElMessageBox.confirm(`确定删除课程「${course.course_name}」吗？`, '删除确认')
    await api.delete(`/courses/${course.id}`)
    ElMessage.success('删除成功')
    await loadCourses()
  } catch {}
}

async function updateStatus(course: Course, newStatus: string) {
  try {
    await api.put(`/courses/${course.id}`, { status: newStatus })
    course.status = newStatus
    ElMessage.success('状态已更新')
  } catch {
    ElMessage.error('更新失败')
  }
}
</script>

<template>
  <div class="courses-page">
    <div class="page-header">
      <div class="header-left">
        <h2><el-icon><Calendar /></el-icon> 课程日程与排课管理</h2>
        <p class="subtitle">统筹安排全院系各班级的教学计划、授课时间与教室分配</p>
      </div>
      <div class="header-actions">
        <el-button type="primary" class="btn-create" @click="createDialogVisible = true">
          <el-icon><Plus /></el-icon> 创建课程
        </el-button>
      </div>
    </div>

    <div class="content-card">
      <el-table 
        :data="courses" 
        v-loading="loading" 
        class="custom-table"
        :header-cell-style="{ background: '#f8f9fb', color: '#666', fontWeight: '600' }"
      >
        <el-table-column prop="course_name" label="课程名称" min-width="220">
          <template #default="{ row }">
            <span class="course-name-text">{{ row.course_name }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="class_name" label="所属班级" width="160">
          <template #default="{ row }">
            <el-tag type="info" effect="plain" class="class-tag">{{ row.class_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="上课时间" width="200">
          <template #default="{ row }">
            <div class="time-cell">
              <div class="date"><el-icon><Calendar /></el-icon> {{ row.course_date }}</div>
              <div class="time"><el-icon><Clock /></el-icon> {{ row.start_time || '-' }} ~ {{ row.end_time || '-' }}</div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="教室" width="120">
          <template #default="{ row }">
            <div class="room-cell" v-if="row.classroom">
              <el-icon><Location /></el-icon> {{ row.classroom }}
            </div>
            <span v-else class="empty-text">未分配</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="120">
          <template #default="{ row }">
            <el-tag :type="statusMap[row.status]?.type || 'info'" size="small" effect="light" class="status-tag">
              <span class="status-dot"></span> {{ statusMap[row.status]?.label || row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="220" align="right">
          <template #default="{ row }">
            <div class="action-buttons">
              <el-button class="action-btn" size="small" @click="openEdit(row as Course)">
                <el-icon><Edit /></el-icon> 编辑
              </el-button>

              <el-dropdown trigger="click" @command="(cmd: string) => updateStatus(row as Course, cmd)">
                <el-button class="action-btn warning" size="small">
                  <el-icon><Operation /></el-icon> 状态
                </el-button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item command="planned">待上课</el-dropdown-item>
                    <el-dropdown-item command="ongoing">进行中</el-dropdown-item>
                    <el-dropdown-item command="completed">已完成</el-dropdown-item>
                    <el-dropdown-item command="cancelled">已取消</el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
              
              <el-button class="action-btn danger" size="small" @click="deleteCourse(row as Course)">
                <el-icon><Delete /></el-icon> 删除
              </el-button>
            </div>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="暂无课程，点击右上角创建" :image-size="100" />
        </template>
      </el-table>
      <div class="table-footer" v-if="courses.length > 0">
        <span class="total-text">当前显示 {{ courses.length }} 节课程</span>
      </div>
    </div>

    <!-- 创建课程对话框 -->
    <el-dialog v-model="createDialogVisible" title="创建课程" width="550px">
      <el-form label-width="90px">
        <el-form-item label="所属班级" required>
          <el-select v-model="createForm.class_id" placeholder="选择班级" style="width: 100%">
            <el-option v-for="c in classes" :key="c.id" :label="c.class_name" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="课程名称" required>
          <el-input v-model="createForm.course_name" placeholder="如：第三周 CNN卷积神经网络" />
        </el-form-item>
        <el-form-item label="上课日期">
          <el-date-picker v-model="createForm.course_date" type="date" placeholder="选择日期" style="width: 100%" value-format="YYYY-MM-DD" />
        </el-form-item>
        <el-form-item label="上课时间">
          <div style="display: flex; gap: 12px; width: 100%">
            <el-time-picker v-model="createForm.start_time" placeholder="开始时间" style="flex: 1" format="HH:mm" value-format="HH:mm" />
            <el-time-picker v-model="createForm.end_time" placeholder="结束时间" style="flex: 1" format="HH:mm" value-format="HH:mm" />
          </div>
        </el-form-item>
        <el-form-item label="教室">
          <el-input v-model="createForm.classroom" placeholder="如：A301" />
        </el-form-item>
        <el-form-item label="教学内容">
          <el-input v-model="createForm.course_content" type="textarea" :rows="3" placeholder="本次课的教学内容概要" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="createLoading" @click="createCourse">创建</el-button>
      </template>
    </el-dialog>

    <!-- 编辑课程对话框 -->
    <el-dialog v-model="editDialogVisible" title="编辑课程" width="550px">
      <el-form label-width="90px">
        <el-form-item label="课程名称">
          <el-input v-model="editForm.course_name" />
        </el-form-item>
        <el-form-item label="上课日期">
          <el-date-picker v-model="editForm.course_date" type="date" style="width: 100%" value-format="YYYY-MM-DD" />
        </el-form-item>
        <el-form-item label="上课时间">
          <div style="display: flex; gap: 12px; width: 100%">
            <el-time-picker v-model="editForm.start_time" placeholder="开始" style="flex: 1" format="HH:mm" value-format="HH:mm" />
            <el-time-picker v-model="editForm.end_time" placeholder="结束" style="flex: 1" format="HH:mm" value-format="HH:mm" />
          </div>
        </el-form-item>
        <el-form-item label="教室">
          <el-input v-model="editForm.classroom" />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="editForm.status" style="width: 100%">
            <el-option label="待上课" value="planned" />
            <el-option label="进行中" value="ongoing" />
            <el-option label="已完成" value="completed" />
            <el-option label="已取消" value="cancelled" />
          </el-select>
        </el-form-item>
        <el-form-item label="教学内容">
          <el-input v-model="editForm.course_content" type="textarea" :rows="3" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="editLoading" @click="saveEdit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped lang="scss">
.courses-page {
  padding: 24px;
  max-width: 1300px;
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

  .course-name-text {
    font-weight: 600;
    color: var(--text-main, #2C241B);
    font-size: 15px;
  }

  .class-tag {
    border-radius: 6px;
    border: none;
    background: #f4f5f7;
    color: #555;
  }

  .time-cell {
    display: flex;
    flex-direction: column;
    gap: 4px;
    font-size: 13px;
    color: var(--text-muted, #968A7C);
    
    .date, .time {
      display: flex;
      align-items: center;
      gap: 4px;
    }
    .date {
      color: var(--text-main, #2C241B);
      font-weight: 500;
    }
  }

  .room-cell {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    color: var(--text-main, #2C241B);
    font-size: 14px;
  }
  
  .empty-text {
    color: #ccc;
    font-size: 13px;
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

  .action-buttons {
    display: flex;
    justify-content: flex-end;
    gap: 8px;

    .action-btn {
      border-radius: 14px;
      color: var(--text-muted, #968A7C);
      background: #f8f9fb;
      border: none;
      padding: 5px 12px;
      
      &:hover {
        color: var(--el-color-primary);
        background: var(--el-color-primary-light-9);
      }
      
      &.warning:hover {
        color: var(--el-color-warning);
        background: var(--el-color-warning-light-9);
      }
      
      &.danger:hover {
        color: var(--el-color-danger);
        background: var(--el-color-danger-light-9);
      }
    }
  }
}

.table-footer {
  margin-top: 20px;
  padding-top: 20px;
  border-top: 1px solid var(--border-subtle, #EBE1D7);
  text-align: right;
  
  .total-text {
    color: var(--text-muted, #968A7C);
    font-size: 14px;
  }
}
</style>
