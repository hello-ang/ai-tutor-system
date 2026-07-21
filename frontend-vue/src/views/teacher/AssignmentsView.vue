<script setup lang="ts">
import api, { longApi } from '@/utils/api'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Document, MagicStick, SwitchButton, View, Timer, User } from '@element-plus/icons-vue'
import type { Assignment, ClassInfo, Course, ResponseModel, Submission } from '@/types/api'

const assignments = ref<Assignment[]>([])
const classes = ref<ClassInfo[]>([])
const courses = ref<Course[]>([])
const loading = ref(true)

// 创建作业
const createDialogVisible = ref(false)
const createLoading = ref(false)
const createForm = reactive({
  title: '',
  description: '',
  class_id: null as number | null,
  course_id: null as number | null,
  due_date: '',
  total_score: 100,
  difficulty_level: 'medium',
})

// 查看提交 & 批改
const submissionsDialogVisible = ref(false)
const submissionsLoading = ref(false)
const currentAssignment = ref<Assignment | null>(null)
const submissions = ref<Submission[]>([])

// 批改对话框
const gradeDialogVisible = ref(false)
const gradeLoading = ref(false)
const currentSubmission = ref<Submission | null>(null)
const gradeForm = reactive({ score: 0, feedback: '' })

// AI批改状态
const aiGradingMap = ref<Record<number, boolean>>({})
const aiBatchGrading = ref(false)

onMounted(async () => {
  await Promise.all([loadAssignments(), loadClasses()])
})

async function loadAssignments() {
  loading.value = true
  try {
    const res = await api.get<Assignment[]>('/assignments/')
    assignments.value = res || []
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

async function loadCourses(classId: number) {
  try {
    const res = await api.get<Course[]>('/courses/')
    courses.value = (res || []).filter((c: Course) => c.class_id === classId)
  } catch { courses.value = [] }
}

watch(() => createForm.class_id, (newVal) => {
  createForm.course_id = null
  courses.value = []
  if (newVal) loadCourses(newVal)
})

async function createAssignment() {
  if (!createForm.title.trim() || !createForm.class_id) {
    ElMessage.warning('请填写标题和选择班级')
    return
  }
  createLoading.value = true
  try {
    await api.post('/assignments/', createForm)
    ElMessage.success('创建成功')
    createDialogVisible.value = false
    Object.assign(createForm, { title: '', description: '', class_id: null, course_id: null, due_date: '', total_score: 100, difficulty_level: 'medium' })
    await loadAssignments()
  } catch {
    ElMessage.error('创建失败')
  } finally {
    createLoading.value = false
  }
}

async function viewSubmissions(assignment: Assignment) {
  currentAssignment.value = assignment
  submissionsDialogVisible.value = true
  submissionsLoading.value = true
  try {
    const res = await api.get<Submission[]>(`/assignments/${assignment.id}/submissions`)
    submissions.value = res || []
  } catch {
    submissions.value = []
  } finally {
    submissionsLoading.value = false
  }
}

function openGrade(submission: Submission) {
  currentSubmission.value = submission
  gradeForm.score = submission.score || 0
  gradeForm.feedback = submission.feedback || ''
  gradeDialogVisible.value = true
}

async function submitGrade() {
  if (!currentAssignment.value || !currentSubmission.value) return
  gradeLoading.value = true
  try {
    await api.put(
      `/assignments/${currentAssignment.value.id}/submissions/${currentSubmission.value.id}/grade`,
      { score: gradeForm.score, feedback: gradeForm.feedback }
    )
    ElMessage.success('批改成功')
    gradeDialogVisible.value = false
    await viewSubmissions(currentAssignment.value)
    await loadAssignments()
  } catch {
    ElMessage.error('批改失败')
  } finally {
    gradeLoading.value = false
  }
}

async function togglePublish(assignment: Assignment) {
  const newStatus = !assignment.is_published
  const label = newStatus ? '发布' : '取消发布'
  try {
    await ElMessageBox.confirm(`确定要${label}该作业吗？`, '提示')
    await api.put(`/assignments/${assignment.id}`, { is_published: newStatus })
    ElMessage.success(`${label}成功`)
    await loadAssignments()
  } catch {}
}

async function aiAutoGrade(assignment: Assignment) {
  try {
    await ElMessageBox.confirm('将使用 AI 自动批改所有未批改的提交，是否继续？', 'AI 批改')
    aiBatchGrading.value = true
    const res = await longApi.post<ResponseModel>(`/assignments/${assignment.id}/auto-grade`)
    ElMessage.success(res.message || 'AI 批改完成')
    await loadAssignments()
    if (submissionsDialogVisible.value && currentAssignment.value?.id === assignment.id) {
      await viewSubmissions(assignment)
    }
  } catch {
    ElMessage.error('AI 批改失败')
  } finally {
    aiBatchGrading.value = false
  }
}

async function aiGradeOne(submission: Submission) {
  if (!currentAssignment.value) return
  aiGradingMap.value[submission.id] = true
  try {
    const res = await longApi.post<ResponseModel>(`/assignments/${currentAssignment.value.id}/submissions/${submission.id}/ai-grade`)
    ElMessage.success('AI 批改完成')
    await viewSubmissions(currentAssignment.value)
    await loadAssignments()
  } catch {
    ElMessage.error('AI 批改失败')
  } finally {
    aiGradingMap.value[submission.id] = false
  }
}

function getGradeStatus(submission: Submission) {
  const hasScore = submission.score !== null && submission.score !== undefined
  if (!hasScore) {
    return 'ungraded'
  }
  const hasAi = !!submission.ai_feedback
  const hasManual = !!submission.feedback && !submission.feedback.startsWith('AI自动批改')
  
  if (hasAi && hasManual) {
    return 'ai_and_manual'
  } else if (hasAi) {
    return 'ai_graded'
  } else {
    return 'manual_graded'
  }
}
</script>

<template>
  <div class="assignments-page">
    <div class="page-header">
      <div class="header-left">
        <h2><el-icon><Document /></el-icon> 作业发布与智能批阅</h2>
        <p class="subtitle">管理各班级作业任务，支持学生提交查看及 AI 辅助快速批阅</p>
      </div>
      <div class="header-actions">
        <el-button type="primary" class="btn-create" @click="createDialogVisible = true">
          <el-icon><Plus /></el-icon> 创建作业
        </el-button>
      </div>
    </div>

    <div class="content-card">
      <el-table 
        :data="assignments" 
        v-loading="loading" 
        class="custom-table"
        :header-cell-style="{ background: '#f8f9fb', color: '#666', fontWeight: '600' }"
      >
        <el-table-column prop="title" label="作业标题" min-width="240">
          <template #default="{ row }">
            <span class="assignment-title-text">{{ row.title }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="class_name" label="班级" min-width="200">
          <template #default="{ row }">
            <el-tag type="info" effect="plain" class="class-tag">{{ row.class_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="course_name" label="课程" min-width="180">
          <template #default="{ row }">
            <span class="course-text" v-if="row.course_name">{{ row.course_name }}</span>
            <span class="empty-text" v-else>未绑定</span>
          </template>
        </el-table-column>
        <el-table-column prop="due_date" label="截止时间" width="200">
          <template #default="{ row }">
            <div class="date-cell" v-if="row.due_date">
              <el-icon><Timer /></el-icon> {{ new Date(row.due_date).toLocaleString('zh-CN', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }) }}
            </div>
            <span class="empty-text" v-else>无期限</span>
          </template>
        </el-table-column>
        <el-table-column label="提交情况" width="120">
          <template #default="{ row }">
            <div class="submission-cell">
              <el-icon><User /></el-icon> <span class="num">{{ row.submission_count || 0 }}</span> 人已交
            </div>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.is_published ? 'success' : 'info'" size="small" effect="light" class="status-tag">
              <span class="status-dot"></span> {{ row.is_published ? '已发布' : '未发布' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="280" align="right">
          <template #default="{ row }">
            <div class="action-buttons">
              <el-button
                class="action-btn"
                :class="row.is_published ? 'warning' : 'success'"
                size="small"
                @click="togglePublish(row as Assignment)"
              >
                <el-icon><SwitchButton /></el-icon> {{ row.is_published ? '取消发布' : '发布' }}
              </el-button>
              
              <el-button class="action-btn primary" size="small" @click="viewSubmissions(row as Assignment)">
                <el-icon><View /></el-icon> 查看提交
              </el-button>

              <el-button class="action-btn ai-btn" size="small" :loading="aiBatchGrading" @click="aiAutoGrade(row as Assignment)">
                <el-icon v-if="!aiBatchGrading"><MagicStick /></el-icon> AI 批阅
              </el-button>
            </div>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="暂无作业，点击右上角创建" :image-size="100" />
        </template>
      </el-table>
      <div class="table-footer" v-if="assignments.length > 0">
        <span class="total-text">当前显示 {{ assignments.length }} 份作业</span>
      </div>
    </div>

    <!-- 创建作业对话框 -->
    <el-dialog v-model="createDialogVisible" title="创建作业" width="550px">
      <el-form label-width="90px">
        <el-form-item label="作业标题" required>
          <el-input v-model="createForm.title" placeholder="如：第三周编程作业" />
        </el-form-item>
        <el-form-item label="所属班级" required>
          <el-select v-model="createForm.class_id" placeholder="选择班级" style="width: 100%">
            <el-option v-for="c in classes" :key="c.id" :label="c.class_name" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="关联课程">
          <el-select v-model="createForm.course_id" placeholder="选择课程（可选）" style="width: 100%" clearable>
            <el-option v-for="c in courses" :key="c.id" :label="c.course_name" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="作业描述">
          <el-input v-model="createForm.description" type="textarea" :rows="3" placeholder="作业要求..." />
        </el-form-item>
        <el-form-item label="截止时间">
          <el-date-picker v-model="createForm.due_date" type="datetime" placeholder="选择截止时间" style="width: 100%" />
        </el-form-item>
        <el-form-item label="总分">
          <el-input-number v-model="createForm.total_score" :min="1" :max="200" />
        </el-form-item>
        <el-form-item label="难度">
          <el-radio-group v-model="createForm.difficulty_level">
            <el-radio value="easy">简单</el-radio>
            <el-radio value="medium">中等</el-radio>
            <el-radio value="hard">困难</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="createLoading" @click="createAssignment">创建</el-button>
      </template>
    </el-dialog>

    <!-- 提交列表对话框 -->
    <el-dialog v-model="submissionsDialogVisible" :title="`${currentAssignment?.title} — 提交列表`" width="800px">
      <div v-loading="submissionsLoading">
        <!-- 统计信息 -->
        <div v-if="submissions.length > 0" class="submission-stats">
          <el-tag type="info">共 {{ submissions.length }} 份</el-tag>
          <el-tag type="success">已批改 {{ submissions.filter(s => s.score !== null && s.score !== undefined).length }} 份</el-tag>
          <el-tag type="warning">待批改 {{ submissions.filter(s => s.score === null || s.score === undefined).length }} 份</el-tag>
        </div>

        <el-table :data="submissions" stripe size="small">
          <el-table-column type="expand">
            <template #default="{ row }">
              <div class="expanded-feedback-box">
                <div class="feedback-item">
                  <span class="feedback-label">学生提交内容：</span>
                  <div class="feedback-val text-content">{{ row.submission_content || '(无文字内容)' }}</div>
                </div>
                <div v-if="row.ai_feedback" class="feedback-item ai-item">
                  <span class="feedback-label"><el-icon><MagicStick /></el-icon> AI 批阅诊断意见：</span>
                  <div class="feedback-val">{{ row.ai_feedback }}</div>
                </div>
                <div v-if="row.feedback" class="feedback-item teacher-item">
                  <span class="feedback-label"><el-icon><Edit /></el-icon> 教师人工批改意见：</span>
                  <div class="feedback-val">{{ row.feedback }}</div>
                </div>
                <div v-if="!row.ai_feedback && !row.feedback" class="feedback-item empty-item">
                  <span class="feedback-val text-muted">暂无任何 AI 或人工批改意见，请在操作中进行批改。</span>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="student_name" label="学生" width="100" />
          <el-table-column prop="submission_content" label="提交内容" min-width="180">
            <template #default="{ row }">
              <div class="content-preview">{{ row.submission_content?.substring(0, 80) }}{{ row.submission_content?.length > 80 ? '...' : '' }}</div>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="130">
            <template #default="{ row }">
              <el-tag v-if="getGradeStatus(row as Submission) === 'ai_and_manual'" type="success" effect="dark" size="small">
                <el-icon><MagicStick /></el-icon> AI/人工已批
              </el-tag>
              <el-tag v-else-if="getGradeStatus(row as Submission) === 'ai_graded'" type="success" size="small">
                <el-icon><MagicStick /></el-icon> AI已批阅
              </el-tag>
              <el-tag v-else-if="getGradeStatus(row as Submission) === 'manual_graded'" type="primary" size="small">人工已批</el-tag>
              <el-tag v-else type="warning" size="small">未批阅</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="分数" width="80">
            <template #default="{ row }">
              <span v-if="row.score !== null && row.score !== undefined" style="font-weight: bold; color: #409eff">
                {{ row.score }}/{{ currentAssignment?.total_score || 100 }}
              </span>
              <span v-else style="color: #909399">-</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="200">
            <template #default="{ row }">
              <template v-if="getGradeStatus(row as Submission) === 'ungraded'">
                <el-button type="primary" link size="small" @click="openGrade(row as Submission)">
                  <el-icon><Edit /></el-icon> 手动批改
                </el-button>
                <el-button type="warning" link size="small" :loading="aiGradingMap[row.id]" @click="aiGradeOne(row as Submission)">
                  <el-icon><MagicStick /></el-icon> AI批改
                </el-button>
              </template>
              <template v-else>
                <el-button type="primary" link size="small" @click="openGrade(row as Submission)">
                  <el-icon><Edit /></el-icon> 人工批改
                </el-button>
                <el-button type="warning" link size="small" :loading="aiGradingMap[row.id]" @click="aiGradeOne(row as Submission)">
                  <el-icon><Refresh /></el-icon> AI重新批改
                </el-button>
              </template>
            </template>
          </el-table-column>
        </el-table>

        <el-empty v-if="!submissionsLoading && submissions.length === 0" description="暂无提交" :image-size="60" />
      </div>
    </el-dialog>

    <!-- 批改对话框 -->
    <el-dialog v-model="gradeDialogVisible" :title="`批改作业 — ${currentSubmission?.student_name}`" width="650px">
      <div v-if="currentSubmission">
        <!-- 提交内容 -->
        <div class="section-title">学生提交内容</div>
        <div class="submission-content">{{ currentSubmission.submission_content }}</div>

        <!-- AI批改建议 -->
        <template v-if="currentSubmission.ai_feedback">
          <div class="section-title" style="margin-top: 16px">
            <el-icon><MagicStick /></el-icon> AI 批改建议
          </div>
          <div class="ai-feedback">
            <div class="ai-feedback-text">{{ currentSubmission.ai_feedback }}</div>
            <div v-if="currentSubmission.ai_score !== null && currentSubmission.ai_score !== undefined" class="ai-score">
              AI 建议分数：<span style="color: #409eff; font-weight: bold">{{ currentSubmission.ai_score }}</span>
            </div>
          </div>
        </template>

        <el-divider />

        <!-- 批改表单 -->
        <el-form label-width="80px">
          <el-form-item label="批改分数">
            <el-input-number v-model="gradeForm.score" :min="0" :max="currentAssignment?.total_score || 100" />
            <span style="margin-left: 8px; color: #909399">/ {{ currentAssignment?.total_score || 100 }}</span>
          </el-form-item>
          <el-form-item label="批改反馈">
            <el-input v-model="gradeForm.feedback" type="textarea" :rows="4" placeholder="请输入批改反馈和建议..." />
          </el-form-item>
        </el-form>
      </div>
      <template #footer>
        <el-button @click="gradeDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="gradeLoading" @click="submitGrade">提交批改</el-button>
      </template>
    </el-dialog>
  </div>
</template>



<style scoped lang="scss">
.assignments-page {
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

  .assignment-title-text {
    font-weight: 600;
    color: var(--text-main, #2C241B);
    font-size: 15px;
    display: block;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .class-tag {
    border-radius: 6px;
    border: none;
    background: #f4f5f7;
    color: #555;
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    display: inline-block;
    vertical-align: middle;
  }
  
  .course-text {
    color: #666;
    font-size: 14px;
    display: block;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .date-cell {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    color: var(--text-main, #2C241B);
    font-size: 13px;
  }
  
  .submission-cell {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    color: var(--text-muted, #968A7C);
    font-size: 13px;
    .num {
      font-weight: bold;
      color: var(--el-color-primary);
    }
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
        background: #f0f2f5;
        color: #555;
      }
      
      &.primary:hover {
        color: var(--el-color-primary);
        background: var(--el-color-primary-light-9);
      }
      
      &.success:hover {
        color: var(--el-color-success);
        background: var(--el-color-success-light-9);
      }
      
      &.warning:hover {
        color: var(--el-color-warning);
        background: var(--el-color-warning-light-9);
      }
      
      &.ai-btn {
        color: #ff8a00;
        background: rgba(255, 138, 0, 0.08);
        &:hover {
          background: rgba(255, 138, 0, 0.15);
        }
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

.flex-between {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}
.content-preview { font-size: 13px; color: #606266; max-height: 60px; overflow: hidden; }
.submission-detail h4 { margin: 0 0 8px; color: #303133; }
.submission-content {
  padding: 12px;
  background: #f5f7fa;
  border-radius: 8px;
  white-space: pre-wrap;
  font-size: 14px;
  color: #303133;
  max-height: 200px;
  overflow-y: auto;
  border: 1px solid #ebeef5;
}
.submission-stats {
  display: flex;
  gap: 8px;
  margin-bottom: 16px;
}
.section-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 8px;
}
.ai-feedback {
  padding: 12px;
  background: linear-gradient(135deg, #f0f9ff 0%, #e8f4fd 100%);
  border-radius: 8px;
  border: 1px solid #b3d8ff;
}
.ai-feedback-text {
  font-size: 14px;
  color: #303133;
  white-space: pre-wrap;
  line-height: 1.6;
}
.ai-score {
  margin-top: 8px;
  font-size: 14px;
  color: #606266;
}
.expanded-feedback-box {
  padding: 16px 24px;
  background: #fdfaf7;
  border-radius: 12px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  border: 1px dashed rgba(255, 176, 58, 0.4);
}
.feedback-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.feedback-label {
  font-size: 13px;
  font-weight: bold;
  color: #594d41;
  display: flex;
  align-items: center;
  gap: 4px;
}
.feedback-val {
  font-size: 13px;
  color: #2c241b;
  line-height: 1.6;
  white-space: pre-wrap;
  background: #ffffff;
  padding: 10px 14px;
  border-radius: 8px;
  border: 1px solid #ffeedb;
  box-shadow: 0 1px 3px rgba(0,0,0,0.02);
}
.feedback-item.ai-item .feedback-label {
  color: #ff8a00;
}
.feedback-item.ai-item .feedback-val {
  background: #fffbf5;
  border-color: #ffd8a8;
}
.feedback-item.teacher-item .feedback-label {
  color: #409eff;
}
.feedback-item.teacher-item .feedback-val {
  background: #f4f9ff;
  border-color: #c6e2ff;
}
.text-muted {
  color: #968a7c;
}
</style>
