<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import api from '@/utils/api'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { UploadFile } from 'element-plus'
import { Upload, Search, Download, Delete, Setting } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import type { FileListResponse, ResponseModel, Course, MaterialVisibilityResponse } from '@/types/api'

interface CategoryInfo {
  count: number
  name: string
}

interface MaterialListResponse {
  materials: FileListResponse[]
  pagination?: { total: number }
}

interface CategoriesResponse {
  categories: Record<string, CategoryInfo>
  total_count: number
}

interface UploadFileItem {
  raw: File
  name?: string
}

const authStore = useAuthStore()
const isTeacher = computed(() => authStore.user?.role === 'teacher' || authStore.user?.role === 'admin')

const loading = ref(true)
const materials = ref<FileListResponse[]>([])
const categories = ref<Record<string, CategoryInfo>>({})
const totalCount = ref(0)

// 筛选条件
const filterType = ref('')
const searchKeyword = ref('')
const sortBy = ref('newest')
const currentPage = ref(1)
const pageSize = ref(12)
const total = ref(0)

// 上传对话框
const uploadDialogVisible = ref(false)
const uploadLoading = ref(false)
const uploadForm = reactive({
  title: '',
  description: '',
  subject: '',
  tags: '',
  file: null as File | null,
  visible_course_ids: [] as number[]
})
const uploadFileRef = ref<{ clearFiles: () => void } | null>(null)

// 教师自己的课程列表（用于可见性多选；课程已关联班级，选课程即隐含选班级）
const teacherCourses = ref<Course[]>([])

// 可见性修改弹窗
const visibilityDialogVisible = ref(false)
const visibilityLoading = ref(false)
const visibilitySaving = ref(false)
const editingMaterial = ref<FileListResponse | null>(null)
const editingVisibleCourseIds = ref<number[]>([])

// 文件类型图标映射
const fileTypeMap: Record<string, { icon: string; color: string; label: string }> = {
  pdf: { icon: 'Document', color: '#f56c6c', label: 'PDF' },
  doc: { icon: 'Document', color: '#409eff', label: 'Word' },
  docx: { icon: 'Document', color: '#409eff', label: 'Word' },
  ppt: { icon: 'Document', color: '#e6a23c', label: 'PPT' },
  pptx: { icon: 'Document', color: '#e6a23c', label: 'PPT' },
  xls: { icon: 'Document', color: '#67c23a', label: 'Excel' },
  xlsx: { icon: 'Document', color: '#67c23a', label: 'Excel' },
  mp4: { icon: 'VideoCamera', color: '#909399', label: '视频' },
  avi: { icon: 'VideoCamera', color: '#909399', label: '视频' },
  mov: { icon: 'VideoCamera', color: '#909399', label: '视频' },
  jpg: { icon: 'Picture', color: '#909399', label: '图片' },
  jpeg: { icon: 'Picture', color: '#909399', label: '图片' },
  png: { icon: 'Picture', color: '#909399', label: '图片' },
  gif: { icon: 'Picture', color: '#909399', label: '图片' },
  mp3: { icon: 'Headset', color: '#909399', label: '音频' },
  wav: { icon: 'Headset', color: '#909399', label: '音频' },
  txt: { icon: 'Document', color: '#909399', label: '文本' },
  zip: { icon: 'Folder', color: '#909399', label: '压缩包' },
  rar: { icon: 'Folder', color: '#909399', label: '压缩包' },
}

function getFileTypeInfo(fileType: string) {
  return fileTypeMap[fileType?.toLowerCase()] || { icon: 'Document', color: '#909399', label: fileType?.toUpperCase() || '文件' }
}

function formatFileSize(bytes: number) {
  if (!bytes) return '0 B'
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
}

function formatDate(dateStr: string) {
  if (!dateStr) return ''
  const date = new Date(dateStr)
  return date.toLocaleDateString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit' })
}

onMounted(async () => {
  await Promise.all([
    loadMaterials(),
    loadCategories(),
    isTeacher.value ? loadTeacherCourses() : Promise.resolve()
  ])
})

async function loadMaterials() {
  loading.value = true
  try {
    const params: Record<string, unknown> = {
      page: currentPage.value,
      limit: pageSize.value,
      sort_by: sortBy.value
    }
    if (filterType.value) params.file_type = filterType.value
    if (searchKeyword.value) params.search = searchKeyword.value

    const res = await api.get('/materials/', { params }) as ResponseModel<MaterialListResponse> | MaterialListResponse
    const data = (res as ResponseModel<MaterialListResponse>).data || (res as MaterialListResponse)
    materials.value = data.materials || []
    total.value = data.pagination?.total || 0
  } catch (e) {
    ElMessage.error('加载资料列表失败')
    materials.value = []
  } finally {
    loading.value = false
  }
}

async function loadCategories() {
  try {
    const res = await api.get('/materials/categories') as ResponseModel<CategoriesResponse> | CategoriesResponse
    const data = (res as ResponseModel<CategoriesResponse>).data || (res as CategoriesResponse)
    categories.value = data.categories || {}
    totalCount.value = data.total_count || 0
  } catch (e) {
    categories.value = {}
  }
}

async function loadTeacherCourses() {
  try {
    const res = await api.get<Course[]>('/courses/')
    const all = res || []
    // courses_table 按课节存（同一门课有多节），按 (class_id, course_name) 去重，
    // 每组取一条代表"某班的某门课"，避免下拉列表重复冗长
    const seen = new Map<string, Course>()
    for (const c of all) {
      const key = `${c.class_id}-${c.course_name}`
      if (!seen.has(key)) {
        seen.set(key, c)
      }
    }
    teacherCourses.value = Array.from(seen.values())
  } catch {
    teacherCourses.value = []
  }
}

// 格式化课程选项标签：班级名 - 课程名
function formatCourseLabel(c: Course): string {
  return `${c.class_name || ''} - ${c.course_name}`.trim()
}

function handleFilterType(type: string) {
  filterType.value = filterType.value === type ? '' : type
  currentPage.value = 1
  loadMaterials()
}

function handleSearch() {
  currentPage.value = 1
  loadMaterials()
}

function handleSortChange() {
  currentPage.value = 1
  loadMaterials()
}

function handlePageChange(page: number) {
  currentPage.value = page
  loadMaterials()
}

function handleFileChange(file: UploadFile) {
  uploadForm.file = file.raw ?? null
  if (!uploadForm.title && file.raw) {
    uploadForm.title = file.raw.name.replace(/\.[^/.]+$/, '')
  }
}

async function handleUpload() {
  if (!uploadForm.file) {
    ElMessage.warning('请选择要上传的文件')
    return
  }
  uploadLoading.value = true
  try {
    const formData = new FormData()
    formData.append('file', uploadForm.file)
    if (uploadForm.title) formData.append('title', uploadForm.title)
    if (uploadForm.description) formData.append('description', uploadForm.description)
    if (uploadForm.subject) formData.append('subject', uploadForm.subject)
    if (uploadForm.tags) formData.append('tags', uploadForm.tags)
    uploadForm.visible_course_ids.forEach(id => {
      formData.append('visible_course_ids', String(id))
    })

    await api.post('/materials/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
    ElMessage.success('资料上传成功')
    uploadDialogVisible.value = false
    resetUploadForm()
    await Promise.all([loadMaterials(), loadCategories()])
  } catch (err: unknown) {
    const e = err as { response?: { data?: { detail?: string } } }
    ElMessage.error(e?.response?.data?.detail || '上传失败')
  } finally {
    uploadLoading.value = false
  }
}

function resetUploadForm() {
  uploadForm.title = ''
  uploadForm.description = ''
  uploadForm.subject = ''
  uploadForm.tags = ''
  uploadForm.file = null
  uploadForm.visible_course_ids = []
  if (uploadFileRef.value) {
    uploadFileRef.value.clearFiles()
  }
}

async function handleDelete(material: FileListResponse) {
  try {
    await ElMessageBox.confirm(`确定要删除资料「${material.file_name}」吗？`, '提示', {
      type: 'warning'
    })
    await api.delete(`/materials/${material.id}`)
    ElMessage.success('删除成功')
    await Promise.all([loadMaterials(), loadCategories()])
  } catch (e: unknown) {
    if (e !== 'cancel') {
      const err = e as { response?: { data?: { detail?: string } } }
      ElMessage.error(err?.response?.data?.detail || '删除失败')
    }
  }
}

async function handleDownload(material: FileListResponse) {
  try {
    const response = await api.get<Blob>(`/files/download/${material.id}`, {
      responseType: 'blob'
    })
    const blob = new Blob([response])
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = material.file_name
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
    ElMessage.success('开始下载')
  } catch (e) {
    ElMessage.error('下载失败')
  }
}

async function openVisibilityDialog(material: FileListResponse) {
  editingMaterial.value = material
  editingVisibleCourseIds.value = []
  visibilityDialogVisible.value = true
  visibilityLoading.value = true
  try {
    const res = await api.get(`/materials/${material.id}/visibility`) as ResponseModel<MaterialVisibilityResponse> | MaterialVisibilityResponse
    const data = (res as ResponseModel<MaterialVisibilityResponse>).data || (res as MaterialVisibilityResponse)
    editingVisibleCourseIds.value = (data.visible_courses || []).map(c => c.course_id)
  } catch {
    ElMessage.error('加载可见性设置失败')
  } finally {
    visibilityLoading.value = false
  }
}

async function handleSaveVisibility() {
  if (!editingMaterial.value) return
  visibilitySaving.value = true
  try {
    const formData = new FormData()
    editingVisibleCourseIds.value.forEach(id => {
      formData.append('visible_course_ids', String(id))
    })
    await api.put(`/materials/${editingMaterial.value.id}/visibility`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
    ElMessage.success('可见性设置已更新')
    visibilityDialogVisible.value = false
    await loadMaterials()
  } catch (err: unknown) {
    const e = err as { response?: { data?: { detail?: string } } }
    ElMessage.error(e?.response?.data?.detail || '保存失败')
  } finally {
    visibilitySaving.value = false
  }
}
</script>

<template>
  <div class="materials-page">
    <!-- 页面标题 -->
    <div class="page-header">
      <div>
        <h2>{{ isTeacher ? '教学资料管理' : '学习资料' }}</h2>
        <p class="text-gray-500 text-sm mt-1">
          共 {{ totalCount }} 份资料，{{ isTeacher ? '上传和管理教学资料' : '浏览和下载课程资料' }}
        </p>
      </div>
      <el-button v-if="isTeacher" type="primary" :icon="Upload" @click="uploadDialogVisible = true">
        上传资料
      </el-button>
    </div>

    <!-- 分类卡片 -->
    <el-row :gutter="16" class="category-cards">
      <el-col :xs="12" :sm="8" :md="4" v-for="(cat, key) in categories" :key="key">
        <div 
          class="category-card" 
          :class="{ active: filterType === key }"
          @click="handleFilterType(key)"
        >
          <div class="cat-count">{{ cat.count }}</div>
          <div class="cat-name">{{ cat.name }}</div>
        </div>
      </el-col>
    </el-row>

    <!-- 搜索和筛选栏 -->
    <div class="filter-bar">
      <div class="filter-left">
        <el-input
          v-model="searchKeyword"
          placeholder="搜索资料名称..."
          :prefix-icon="Search"
          clearable
          style="width: 280px"
          @keyup.enter="handleSearch"
          @clear="handleSearch"
        />
        <el-select v-model="sortBy" placeholder="排序方式" style="width: 140px" @change="handleSortChange">
          <el-option label="最新上传" value="newest" />
          <el-option label="最早上传" value="oldest" />
          <el-option label="按名称" value="name" />
        </el-select>
      </div>
      <el-button v-if="filterType" @click="handleFilterType(filterType)">
        清除筛选
      </el-button>
    </div>

    <!-- 资料列表 -->
    <div v-loading="loading" class="materials-grid">
      <div v-if="!loading && materials.length === 0" class="empty-state">
        <el-empty description="暂无资料" />
      </div>
      <div v-for="material in materials" :key="material.id" class="bento-file-card">
        <div class="card-header">
          <div class="file-icon" :style="{ color: getFileTypeInfo(material.file_type).color, background: `${getFileTypeInfo(material.file_type).color}15` }">
            <el-icon :size="32"><component :is="getFileTypeInfo(material.file_type).icon" /></el-icon>
          </div>
          <div class="file-actions">
            <el-button class="action-btn download-btn" circle :icon="Download" @click="handleDownload(material)" title="下载"></el-button>
            <el-button
              v-if="isTeacher && (authStore.user?.id === material.uploader_id || authStore.user?.role === 'admin')"
              class="action-btn visibility-btn"
              circle
              :icon="Setting"
              @click="openVisibilityDialog(material)"
              title="权限设置"
            ></el-button>
            <el-button
              v-if="isTeacher && (authStore.user?.id === material.uploader_id || authStore.user?.role === 'admin')"
              class="action-btn delete-btn"
              circle
              :icon="Delete"
              @click="handleDelete(material)"
              title="删除"
            ></el-button>
          </div>
        </div>
        
        <div class="file-content">
          <h4 class="file-name" :title="material.file_name">{{ material.file_name }}</h4>
          
          <div class="file-tags-row">
            <el-tag size="small" effect="light" class="type-tag" :style="{ color: getFileTypeInfo(material.file_type).color, borderColor: `${getFileTypeInfo(material.file_type).color}40`, backgroundColor: `${getFileTypeInfo(material.file_type).color}10` }">
              {{ getFileTypeInfo(material.file_type).label }}
            </el-tag>
            <span class="file-size">{{ formatFileSize(material.file_size) }}</span>
            <el-tag v-if="material.subject && material.subject !== '通用'" size="small" type="primary" effect="plain" class="subject-tag">
              {{ material.subject }}
            </el-tag>
            <el-tag v-if="isTeacher && material.is_public === false" size="small" type="warning" effect="plain" class="visibility-tag">
              限 {{ material.visible_course_count }} 个课程
            </el-tag>
            <el-tag v-else-if="isTeacher" size="small" type="success" effect="plain" class="visibility-tag">
              公开
            </el-tag>
            <el-tag
              v-if="material.course_names && material.course_names.length > 0"
              v-for="cn in material.course_names"
              :key="cn"
              size="small"
              type="info"
              effect="plain"
              class="course-tag"
            >{{ cn }}</el-tag>
          </div>
        </div>
        
        <div class="card-footer">
          <div class="uploader-info">
            <div class="uploader-avatar">
              {{ material.uploader_name?.charAt(0) || 'U' }}
            </div>
            <span class="uploader-name" :title="material.uploader_name">{{ material.uploader_name }}</span>
          </div>
          <span class="upload-date">{{ formatDate(material.created_at) }}</span>
        </div>
      </div>
    </div>

    <!-- 分页 -->
    <div v-if="total > pageSize" class="pagination-container">
      <el-pagination
        v-model:current-page="currentPage"
        :page-size="pageSize"
        :total="total"
        layout="prev, pager, next"
        @current-change="handlePageChange"
      />
    </div>

    <!-- 上传对话框 -->
    <el-dialog
      v-model="uploadDialogVisible"
      title="上传教学资料"
      width="500px"
      @closed="resetUploadForm"
    >
      <el-form :model="uploadForm" label-width="80px">
        <el-form-item label="选择文件">
          <el-upload
            ref="uploadFileRef"
            :auto-upload="false"
            :limit="1"
            :on-change="handleFileChange"
            accept=".pdf,.doc,.docx,.ppt,.pptx,.xls,.xlsx,.txt,.jpg,.jpeg,.png,.gif,.mp3,.mp4,.zip,.rar"
          >
            <el-button type="primary" :icon="Upload">点击选择文件</el-button>
            <template #tip>
              <div class="el-upload__tip text-xs text-gray-400 mt-1">
                支持 PDF、Word、PPT、Excel、图片、视频、音频、压缩包等格式
              </div>
            </template>
          </el-upload>
        </el-form-item>
        <el-form-item label="资料标题">
          <el-input v-model="uploadForm.title" placeholder="留空则使用文件名" />
        </el-form-item>
        <el-form-item label="资料描述">
          <el-input v-model="uploadForm.description" type="textarea" :rows="2" placeholder="可选" />
        </el-form-item>
        <el-form-item label="所属科目">
          <el-input v-model="uploadForm.subject" placeholder="例如：计算机基础" />
        </el-form-item>
        <el-form-item label="标签">
          <el-input v-model="uploadForm.tags" placeholder="多个标签用逗号分隔" />
        </el-form-item>
        <el-form-item label="可见课程">
          <el-select
            v-model="uploadForm.visible_course_ids"
            multiple
            collapse-tags
            collapse-tags-tooltip
            placeholder="留空 = 全员公开；选择 = 仅指定课程所在班级学生可见"
            style="width: 100%"
          >
            <el-option
              v-for="c in teacherCourses"
              :key="c.id"
              :label="formatCourseLabel(c)"
              :value="c.id"
            />
          </el-select>
          <div class="text-xs text-gray-400 mt-1">不选=公开；选了=仅所选课程所在班级学生可见</div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="uploadDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="uploadLoading" @click="handleUpload">
          确认上传
        </el-button>
      </template>
    </el-dialog>

    <!-- 修改可见性对话框 -->
    <el-dialog
      v-model="visibilityDialogVisible"
      title="修改资料可见性"
      width="500px"
    >
      <div v-loading="visibilityLoading">
        <p class="text-sm text-gray-500 mb-3" v-if="editingMaterial">
          资料：{{ editingMaterial.file_name }}
        </p>
        <el-select
          v-model="editingVisibleCourseIds"
          multiple
          collapse-tags
          collapse-tags-tooltip
          placeholder="留空 = 全员公开；选择 = 仅指定课程所在班级学生可见"
          style="width: 100%"
        >
          <el-option
            v-for="c in teacherCourses"
            :key="c.id"
            :label="formatCourseLabel(c)"
            :value="c.id"
          />
        </el-select>
        <div class="text-xs text-gray-400 mt-2">
          不选=全员公开；选了=仅所选课程所在班级学生可见
        </div>
      </div>
      <template #footer>
        <el-button @click="visibilityDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="visibilitySaving" @click="handleSaveVisibility">
          保存
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped lang="scss">
.materials-page {
  padding: 20px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 20px;

  h2 {
    margin: 0;
    font-size: 22px;
    font-weight: 600;
  }
}

.category-cards {
  margin-bottom: 20px;
}

.category-card {
  background: #fff;
  border-radius: 8px;
  padding: 16px;
  text-align: center;
  cursor: pointer;
  transition: all 0.2s;
  border: 2px solid transparent;
  margin-bottom: 12px;

  &:hover {
    transform: translateY(-2px);
    box-shadow: 0 4px 12px rgba(0,0,0,0.1);
  }

  &.active {
    border-color: var(--el-color-primary);
    background: var(--el-color-primary-light-9);
  }

  .cat-count {
    font-size: 28px;
    font-weight: 700;
    color: var(--el-color-primary);
    margin-bottom: 4px;
  }

  .cat-name {
    font-size: 13px;
    color: #666;
  }
}

.filter-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
  padding: 16px;
  background: #fff;
  border-radius: 8px;
}

.filter-left {
  display: flex;
  gap: 12px;
}

.materials-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 20px;
  margin-bottom: 24px;
}

.bento-file-card {
  background: #ffffff;
  border-radius: 16px;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 16px;
  border: 1px solid var(--border-glass, rgba(235, 225, 215, 0.8));
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.02);
  transition: all 0.3s cubic-bezier(0.25, 0.8, 0.25, 1);
  position: relative;
  overflow: hidden;

  &:hover {
    transform: translateY(-4px);
    box-shadow: 0 12px 30px rgba(0, 0, 0, 0.08);
    border-color: var(--el-color-primary-light-5);
  }
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;

  .file-icon {
    width: 56px;
    height: 56px;
    border-radius: 14px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: #f8f9fa;
  }

  .file-actions {
    display: flex;
    gap: 8px;
    opacity: 0;
    transform: translateX(10px);
    transition: all 0.3s ease;

    .action-btn {
      width: 32px;
      height: 32px;
      border: none;
      background: rgba(0,0,0,0.04);
      color: #666;

      &:hover {
        background: var(--el-color-primary-light-9);
        color: var(--el-color-primary);
        transform: scale(1.1);
      }

      &.delete-btn:hover {
        background: var(--el-color-danger-light-9);
        color: var(--el-color-danger);
      }

      &.visibility-btn:hover {
        background: var(--el-color-warning-light-9);
        color: var(--el-color-warning);
      }
    }
  }
}

.bento-file-card:hover .file-actions {
  opacity: 1;
  transform: translateX(0);
}

.file-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 10px;

  .file-name {
    margin: 0;
    font-size: 16px;
    font-weight: 600;
    color: var(--text-main, #2C241B);
    line-height: 1.4;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
    text-overflow: ellipsis;
    word-break: break-all;
  }

  .file-tags-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;

    .type-tag {
      font-weight: 600;
      border-radius: 6px;
    }
    
    .subject-tag {
      border-radius: 6px;
    }

    .visibility-tag {
      border-radius: 6px;
    }

    .course-tag {
      border-radius: 6px;
    }

    .file-size {
      font-size: 13px;
      color: var(--text-muted, #968A7C);
      font-weight: 500;
      background: #f5f5f5;
      padding: 2px 8px;
      border-radius: 6px;
    }
  }
}

.card-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-top: 16px;
  border-top: 1px dashed var(--border-subtle, #EBE1D7);

  .uploader-info {
    display: flex;
    align-items: center;
    gap: 8px;
    max-width: 65%;

    .uploader-avatar {
      width: 24px;
      height: 24px;
      border-radius: 50%;
      background: var(--gradient-primary, linear-gradient(135deg, #FF8A00, #FFB03A));
      color: #fff;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 12px;
      font-weight: bold;
      flex-shrink: 0;
    }

    .uploader-name {
      font-size: 13px;
      color: var(--text-main, #2C241B);
      font-weight: 500;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
  }

  .upload-date {
    font-size: 12px;
    color: var(--text-muted, #968A7C);
    flex-shrink: 0;
  }
}

.empty-state {
  grid-column: 1 / -1;
  padding: 60px 0;
}

.pagination-container {
  display: flex;
  justify-content: center;
  padding: 20px 0;
}
</style>
