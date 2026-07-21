<script setup lang="ts">
import api from '@/utils/api'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { ClassInfo, ResponseModel } from '@/types/api'

interface QuestionListItem {
  id: number
  topic: string
  difficulty?: string
  subject?: string
  question_count?: number
  questions_content?: string
  class_id?: number
  created_at: string
  updated_at?: string
}

interface QuestionListResponse {
  success: boolean
  data: QuestionListItem[]
  total: number
  page: number
  page_size: number
}

/** 题库中结构化题目（用于详情展示） */
interface QuestionItem {
  id?: string | number
  question?: string
  type?: string
  content?: string
  options?: string[]
  answer?: string | string[]
  explanation?: string
  difficulty?: string
  knowledge_point?: string
}

const loading = ref(false)
const questions = ref<QuestionListItem[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)

// 筛选
const filterClass = ref<number | null>(null)
const filterSubject = ref('')
const filterDifficulty = ref('')
const filterKeyword = ref('')
const classes = ref<ClassInfo[]>([])

// 详情/编辑
const detailVisible = ref(false)
const detailData = ref<QuestionListItem | null>(null)
const parsedQuestions = ref<QuestionItem[]>([])
const editVisible = ref(false)
const editForm = reactive({ topic: '', difficulty: '', subject: '', questions_content: '', question_count: 0 })

// 发送练习
const sendVisible = ref(false)
const sendLoading = ref(false)
const sendForm = reactive({
  question_bank_id: 0,
  class_id: null as number | null,
  title: '',
  due_date: '',
  total_score: 100,
})
const sendTopic = ref('')

onMounted(async () => {
  await Promise.all([loadQuestions(), loadClasses()])
})

async function loadClasses() {
  try {
    const res = await api.get<ClassInfo[]>('/classes/')
    classes.value = res || []
  } catch {}
}

async function loadQuestions() {
  loading.value = true
  try {
    const params: Record<string, unknown> = { page: page.value, page_size: pageSize.value }
    if (filterClass.value) params.class_id = filterClass.value
    if (filterSubject.value) params.subject = filterSubject.value
    if (filterDifficulty.value) params.difficulty = filterDifficulty.value
    if (filterKeyword.value) params.keyword = filterKeyword.value

    const res = await api.get<QuestionListResponse>('/teacher-tools/questions', { params })
    questions.value = res.data || []
    total.value = res.total || 0
  } catch {
    questions.value = []
  } finally {
    loading.value = false
  }
}

function handlePageChange(p: number) {
  page.value = p
  loadQuestions()
}

function parseStructured(content: string): QuestionItem[] {
  try {
    const data = JSON.parse(content) as { questions?: QuestionItem[] }
    return data.questions || []
  } catch {
    return []
  }
}

async function viewDetail(row: QuestionListItem) {
  detailData.value = row
  parsedQuestions.value = parseStructured(row.questions_content || '')
  detailVisible.value = true
}

function openEdit(row: QuestionListItem) {
  Object.assign(editForm, {
    topic: row.topic,
    difficulty: row.difficulty,
    subject: row.subject,
    questions_content: row.questions_content,
    question_count: row.question_count,
  })
  detailData.value = row
  editVisible.value = true
}

async function saveEdit() {
  if (!detailData.value) return
  try {
    await api.put(`/teacher-tools/questions/${detailData.value.id}`, editForm)
    ElMessage.success('保存成功')
    editVisible.value = false
    detailVisible.value = false
    await loadQuestions()
  } catch {
    ElMessage.error('保存失败')
  }
}

async function deleteQuestion(row: QuestionListItem) {
  try {
    await ElMessageBox.confirm(`确定删除「${row.topic}」？`, '确认删除', { type: 'warning' })
    await api.delete(`/teacher-tools/questions/${row.id}`)
    ElMessage.success('已删除')
    await loadQuestions()
  } catch {}
}

async function exportQuestion(row: QuestionListItem) {
  try {
    const res = await api.get<Blob>(`/teacher-tools/questions/${row.id}/export`, { responseType: 'blob' })
    const url = URL.createObjectURL(res)
    const a = document.createElement('a')
    a.href = url
    a.download = `${row.topic}_题目.docx`
    a.click()
    URL.revokeObjectURL(url)
  } catch {
    ElMessage.error('导出失败')
  }
}

function difficultyLabel(d?: string) {
  if (!d) return '-'
  const map: Record<string, string> = { easy: '简单', medium: '中等', hard: '困难' }
  return map[d] || d
}

function difficultyType(d?: string) {
  if (!d) return 'info'
  const map: Record<string, 'success' | 'warning' | 'danger'> = { easy: 'success', medium: 'warning', hard: 'danger' }
  return map[d] || 'info'
}

function questionTypeLabel(t?: string) {
  if (!t) return '-'
  const map: Record<string, string> = {
    single_choice: '单选题', multi_choice: '多选题',
    fill_blank: '填空题', true_false: '判断题', short_answer: '简答题',
  }
  return map[t] || t
}

function questionTypeTag(t?: string) {
  if (!t) return 'info'
  const map: Record<string, 'primary' | 'success' | 'warning' | 'danger' | 'info'> = {
    single_choice: 'primary', multi_choice: 'success',
    fill_blank: 'warning', true_false: 'info', short_answer: 'danger',
  }
  return map[t] || 'info'
}

function formatAnswer(q: QuestionItem): string {
  if (Array.isArray(q.answer)) return q.answer.join('、')
  return String(q.answer)
}

function isCorrectOption(q: QuestionItem, opt: string): boolean {
  const letter = opt.charAt(0)
  if (Array.isArray(q.answer)) return q.answer.includes(letter)
  return q.answer === letter
}

function onFilter() {
  page.value = 1
  loadQuestions()
}

function openSend(row: QuestionListItem) {
  sendForm.question_bank_id = row.id
  sendForm.class_id = null
  sendForm.title = `练习：${row.topic}`
  sendForm.due_date = ''
  sendForm.total_score = 100
  sendTopic.value = row.topic
  sendVisible.value = true
}

async function confirmSend() {
  if (!sendForm.class_id) {
    ElMessage.warning('请选择班级')
    return
  }
  sendLoading.value = true
  try {
    const res = await api.post<ResponseModel>('/teacher-tools/send-as-assignment', sendForm)
    ElMessage.success(res.message || '发送成功')
    sendVisible.value = false
  } catch {
    ElMessage.error('发送失败')
  } finally {
    sendLoading.value = false
  }
}
</script>

<template>
  <div>
    <div class="page-header">
      <h2>题库管理</h2>
      <el-tag type="info">共 {{ total }} 条</el-tag>
    </div>

    <!-- 筛选栏 -->
    <el-card style="margin-bottom: 16px">
      <div style="display: flex; gap: 12px; flex-wrap: wrap; align-items: center">
        <el-select v-model="filterClass" placeholder="班级" clearable @change="onFilter" style="width: 160px">
          <el-option v-for="c in classes" :key="c.id" :label="c.class_name" :value="c.id" />
        </el-select>
        <el-input v-model="filterSubject" placeholder="学科" clearable @change="onFilter" style="width: 120px" />
        <el-select v-model="filterDifficulty" placeholder="难度" clearable @change="onFilter" style="width: 120px">
          <el-option label="简单" value="easy" />
          <el-option label="中等" value="medium" />
          <el-option label="困难" value="hard" />
        </el-select>
        <el-input v-model="filterKeyword" placeholder="搜索主题..." clearable @keyup.enter="onFilter" style="width: 200px" />
        <el-button @click="onFilter">搜索</el-button>
      </div>
    </el-card>

    <!-- 列表 -->
    <el-card>
      <el-table :data="questions" v-loading="loading" stripe>
        <el-table-column prop="topic" label="主题" min-width="180" />
        <el-table-column label="难度" width="90">
          <template #default="{ row }">
            <el-tag :type="difficultyType(row.difficulty)" size="small">{{ difficultyLabel(row.difficulty) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="subject" label="学科" width="120" />
        <el-table-column prop="question_count" label="题数" width="70" align="center" />
        <el-table-column label="创建时间" width="170">
          <template #default="{ row }">{{ row.created_at?.replace('T', ' ').substring(0, 19) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="300" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link size="small" @click="viewDetail(row as QuestionListItem)">查看</el-button>
            <el-button type="warning" link size="small" @click="openEdit(row as QuestionListItem)">编辑</el-button>
            <el-button type="success" link size="small" @click="openSend(row as QuestionListItem)">
              <el-icon><Promotion /></el-icon> 发送练习
            </el-button>
            <el-button type="info" link size="small" @click="exportQuestion(row as QuestionListItem)">导出</el-button>
            <el-button type="danger" link size="small" @click="deleteQuestion(row as QuestionListItem)">删除</el-button>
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
    <el-drawer v-model="detailVisible" :title="detailData?.topic" size="700px">
      <div v-if="detailData">
        <el-descriptions :column="2" border size="small" style="margin-bottom: 16px">
          <el-descriptions-item label="学科">{{ detailData.subject || '-' }}</el-descriptions-item>
          <el-descriptions-item label="难度">
            <el-tag :type="difficultyType(detailData.difficulty)" size="small">{{ difficultyLabel(detailData.difficulty) }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="题数">{{ detailData.question_count }}</el-descriptions-item>
          <el-descriptions-item label="创建时间">{{ detailData.created_at?.replace('T', ' ').substring(0, 19) }}</el-descriptions-item>
        </el-descriptions>

        <!-- 结构化题目展示 -->
        <div v-if="parsedQuestions.length > 0">
          <div v-for="(q, idx) in parsedQuestions" :key="q.id || idx" class="question-card">
            <div class="question-header">
              <el-tag size="small" :type="questionTypeTag(q.type)">{{ questionTypeLabel(q.type) }}</el-tag>
              <el-tag v-if="q.knowledge_point" size="small" type="info">{{ q.knowledge_point }}</el-tag>
              <el-tag size="small" :type="difficultyType(q.difficulty)">{{ difficultyLabel(q.difficulty) }}</el-tag>
            </div>
            <div class="question-text">{{ idx + 1 }}. {{ q.question }}</div>

            <div v-if="q.type === 'single_choice' || q.type === 'multi_choice'" class="question-options">
              <div v-for="opt in q.options" :key="opt" class="option-item" :class="{ 'correct-answer': isCorrectOption(q, opt) }">
                {{ opt }}
              </div>
            </div>

            <div v-if="q.type === 'fill_blank'" class="question-answer">
              <strong>答案：</strong>
              <el-tag v-for="(ans, i) in (Array.isArray(q.answer) ? q.answer : [q.answer])" :key="i" size="small" type="success" style="margin: 2px">{{ ans }}</el-tag>
            </div>

            <div v-if="q.type !== 'fill_blank'" class="question-answer">
              <strong>答案：</strong>{{ formatAnswer(q) }}
            </div>

            <div v-if="q.explanation" class="question-explanation">
              <strong>解析：</strong>{{ q.explanation }}
            </div>
          </div>
        </div>

        <!-- 原始文本展示（兜底） -->
        <div v-else class="content-box">{{ detailData.questions_content }}</div>
      </div>
    </el-drawer>

    <!-- 编辑对话框 -->
    <el-dialog v-model="editVisible" title="编辑题目" width="650px">
      <el-form label-width="80px">
        <el-form-item label="主题">
          <el-input v-model="editForm.topic" />
        </el-form-item>
        <div style="display: flex; gap: 16px">
          <el-form-item label="难度" style="flex: 1">
            <el-select v-model="editForm.difficulty" style="width: 100%">
              <el-option label="简单" value="easy" />
              <el-option label="中等" value="medium" />
              <el-option label="困难" value="hard" />
            </el-select>
          </el-form-item>
          <el-form-item label="学科" style="flex: 1">
            <el-input v-model="editForm.subject" />
          </el-form-item>
          <el-form-item label="题数" style="flex: 1">
            <el-input-number v-model="editForm.question_count" :min="1" />
          </el-form-item>
        </div>
        <el-form-item label="题目内容">
          <el-input v-model="editForm.questions_content" type="textarea" :rows="12" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" @click="saveEdit">保存</el-button>
      </template>
    </el-dialog>

    <!-- 发送练习对话框 -->
    <el-dialog v-model="sendVisible" title="发送练习给学生" width="500px">
      <el-alert type="info" :closable="false" style="margin-bottom: 16px">
        将题库「{{ sendTopic }}」作为练习发送给学生，学生将在作业列表中看到并作答。
      </el-alert>
      <el-form label-width="90px">
        <el-form-item label="目标班级" required>
          <el-select v-model="sendForm.class_id" placeholder="选择班级" style="width: 100%">
            <el-option v-for="c in classes" :key="c.id" :label="c.class_name" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="练习标题">
          <el-input v-model="sendForm.title" />
        </el-form-item>
        <div style="display: flex; gap: 16px">
          <el-form-item label="截止时间" style="flex: 1">
            <el-date-picker v-model="sendForm.due_date" type="datetime" placeholder="选填" style="width: 100%" value-format="YYYY-MM-DDTHH:mm:ss" />
          </el-form-item>
          <el-form-item label="总分" style="flex: 1">
            <el-input-number v-model="sendForm.total_score" :min="1" :max="1000" style="width: 100%" />
          </el-form-item>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="sendVisible = false">取消</el-button>
        <el-button type="primary" :loading="sendLoading" @click="confirmSend">
          <el-icon><Promotion /></el-icon> 确认发送
        </el-button>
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
.question-card {
  padding: 16px;
  margin-bottom: 16px;
  background: #fafafa;
  border: 1px solid #ebeef5;
  border-radius: 8px;
}
.question-header {
  display: flex;
  gap: 8px;
  margin-bottom: 8px;
}
.question-text {
  font-size: 15px;
  font-weight: 500;
  color: #303133;
  margin-bottom: 10px;
  line-height: 1.6;
}
.question-options {
  margin-bottom: 10px;
}
.option-item {
  padding: 6px 12px;
  margin: 4px 0;
  border-radius: 4px;
  font-size: 14px;
  color: #606266;
}
.option-item.correct-answer {
  background: #f0f9eb;
  color: #67c23a;
  font-weight: 500;
}
.question-answer {
  font-size: 14px;
  color: #409eff;
  margin-bottom: 6px;
}
.question-explanation {
  font-size: 13px;
  color: #909399;
  line-height: 1.6;
}
</style>
