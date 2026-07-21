<script setup lang="ts">
import api from '@/utils/api'
import { ElMessage, ElMessageBox } from 'element-plus'
import MdRender from '@/components/MdRender.vue'
import type { ClassInfo, LessonPlan } from '@/types/api'

interface LessonListResponse {
  success: boolean
  data: LessonPlan[]
  total: number
  page: number
  page_size: number
}

interface LessonDetailResponse {
  success: boolean
  data: LessonPlan
}

const loading = ref(false)
const lessons = ref<LessonPlan[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)

// 筛选
const filterClass = ref<number | null>(null)
const filterSubject = ref('')
const filterKeyword = ref('')
const classes = ref<ClassInfo[]>([])

// 详情/编辑
const detailVisible = ref(false)
const detailData = ref<LessonPlan | null>(null)
const editVisible = ref(false)
const editForm = reactive({ title: '', subject: '', grade_level: '', lesson_objectives: '', lesson_content: '' })

onMounted(async () => {
  await Promise.all([loadLessons(), loadClasses()])
})

async function loadClasses() {
  try {
    const res = await api.get<ClassInfo[]>('/classes/')
    classes.value = res || []
  } catch {}
}

async function loadLessons() {
  loading.value = true
  try {
    const params: Record<string, unknown> = { page: page.value, page_size: pageSize.value }
    if (filterClass.value) params.class_id = filterClass.value
    if (filterSubject.value) params.subject = filterSubject.value
    if (filterKeyword.value) params.keyword = filterKeyword.value

    const res = await api.get<LessonListResponse>('/teacher-tools/lessons', { params })
    lessons.value = res.data || []
    total.value = res.total || 0
  } catch {
    lessons.value = []
  } finally {
    loading.value = false
  }
}

function handlePageChange(p: number) {
  page.value = p
  loadLessons()
}

async function viewDetail(row: LessonPlan) {
  try {
    const res = await api.get<LessonDetailResponse>(`/teacher-tools/lessons/${row.id}`)
    detailData.value = res.data
    detailVisible.value = true
  } catch {
    ElMessage.error('获取详情失败')
  }
}

function openEdit(row: LessonPlan) {
  Object.assign(editForm, {
    title: row.title,
    subject: row.subject,
    grade_level: row.grade_level,
    lesson_objectives: row.lesson_objectives,
    lesson_content: row.lesson_content,
  })
  detailData.value = row
  editVisible.value = true
}

async function saveEdit() {
  if (!detailData.value) return
  try {
    await api.put(`/teacher-tools/lessons/${detailData.value.id}`, editForm)
    ElMessage.success('保存成功')
    editVisible.value = false
    detailVisible.value = false
    await loadLessons()
  } catch {
    ElMessage.error('保存失败')
  }
}

async function deleteLesson(row: LessonPlan) {
  try {
    await ElMessageBox.confirm(`确定删除「${row.title}」？`, '确认删除', { type: 'warning' })
    await api.delete(`/teacher-tools/lessons/${row.id}`)
    ElMessage.success('已删除')
    await loadLessons()
  } catch {}
}

async function exportLesson(row: LessonPlan) {
  try {
    const res = await api.get<Blob>(`/teacher-tools/lessons/${row.id}/export`, { responseType: 'blob' })
    const url = URL.createObjectURL(res)
    const a = document.createElement('a')
    a.href = url
    a.download = `${row.title}_教案.docx`
    a.click()
    URL.revokeObjectURL(url)
  } catch {
    ElMessage.error('导出失败')
  }
}

function onFilter() {
  page.value = 1
  loadLessons()
}
</script>

<template>
  <div>
    <div class="page-header">
      <h2>教案库</h2>
      <el-tag type="info">共 {{ total }} 份</el-tag>
    </div>

    <!-- 筛选栏 -->
    <el-card style="margin-bottom: 16px">
      <div style="display: flex; gap: 12px; flex-wrap: wrap; align-items: center">
        <el-select v-model="filterClass" placeholder="班级" clearable @change="onFilter" style="width: 160px">
          <el-option v-for="c in classes" :key="c.id" :label="c.class_name" :value="c.id" />
        </el-select>
        <el-input v-model="filterSubject" placeholder="学科" clearable @change="onFilter" style="width: 120px" />
        <el-input v-model="filterKeyword" placeholder="搜索主题..." clearable @keyup.enter="onFilter" style="width: 200px" />
        <el-button @click="onFilter">搜索</el-button>
      </div>
    </el-card>

    <!-- 列表 -->
    <el-card>
      <el-table :data="lessons" v-loading="loading" stripe>
        <el-table-column prop="title" label="教案主题" min-width="200" />
        <el-table-column prop="subject" label="学科" width="120" />
        <el-table-column prop="grade_level" label="年级" width="90" />
        <el-table-column label="AI 生成" width="90" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.ai_generated" type="success" size="small">AI</el-tag>
            <el-tag v-else size="small">手动</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="创建时间" width="170">
          <template #default="{ row }">{{ row.created_at?.replace('T', ' ').substring(0, 19) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="240" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link size="small" @click="viewDetail(row as LessonPlan)">查看</el-button>
            <el-button type="warning" link size="small" @click="openEdit(row as LessonPlan)">编辑</el-button>
            <el-button type="success" link size="small" @click="exportLesson(row as LessonPlan)">导出</el-button>
            <el-button type="danger" link size="small" @click="deleteLesson(row as LessonPlan)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div style="display: flex; justify-content: center; margin-top: 16px">
        <el-pagination
          v-if="total > pageSize"
          :current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="prev, pager, next"
          @current-change="handlePageChange"
        />
      </div>
    </el-card>

    <!-- 详情抽屉 -->
    <el-drawer v-model="detailVisible" :title="detailData?.title" size="650px">
      <div v-if="detailData">
        <el-descriptions :column="2" border size="small" style="margin-bottom: 16px">
          <el-descriptions-item label="学科">{{ detailData.subject || '-' }}</el-descriptions-item>
          <el-descriptions-item label="年级">{{ detailData.grade_level || '-' }}</el-descriptions-item>
          <el-descriptions-item label="AI 生成">{{ detailData.ai_generated ? '是' : '否' }}</el-descriptions-item>
          <el-descriptions-item label="创建时间">{{ detailData.created_at?.replace('T', ' ').substring(0, 19) }}</el-descriptions-item>
        </el-descriptions>

        <div v-if="detailData.lesson_objectives" style="margin-bottom: 16px">
          <h4 style="margin: 0 0 8px; color: #409eff">教学目标</h4>
          <div class="content-box"><MdRender :content="detailData.lesson_objectives || ''" /></div>
        </div>

        <h4 style="margin: 0 0 8px; color: #409eff">教学内容</h4>
        <div class="content-box"><MdRender :content="detailData.lesson_content || ''" /></div>
      </div>
    </el-drawer>

    <!-- 编辑对话框 -->
    <el-dialog v-model="editVisible" title="编辑教案" width="700px">
      <el-form label-width="80px">
        <el-form-item label="主题">
          <el-input v-model="editForm.title" />
        </el-form-item>
        <div style="display: flex; gap: 16px">
          <el-form-item label="学科" style="flex: 1">
            <el-input v-model="editForm.subject" />
          </el-form-item>
          <el-form-item label="年级" style="flex: 1">
            <el-input v-model="editForm.grade_level" />
          </el-form-item>
        </div>
        <el-form-item label="教学目标">
          <el-input v-model="editForm.lesson_objectives" type="textarea" :rows="3" />
        </el-form-item>
        <el-form-item label="教学内容">
          <el-input v-model="editForm.lesson_content" type="textarea" :rows="12" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" @click="saveEdit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }
.page-header h2 { margin: 0; }
.content-box {
  padding: 16px;
  background: #f5f7fa;
  border-radius: 8px;
  font-size: 14px;
  line-height: 1.8;
  white-space: pre-wrap;
  color: #303133;
}
</style>
