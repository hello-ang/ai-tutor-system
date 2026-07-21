<script setup lang="ts">
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import type { UploadRequestOptions, UploadFile } from 'element-plus'
import { Upload } from '@element-plus/icons-vue'
import api from '@/utils/api'
import type { FileUploadResponse } from '@/types/api'

const props = defineProps<{
  fileType: string
  relatedId?: number
  multiple?: boolean
  maxSize?: number
  accept?: string
  tip?: string
}>()

const emit = defineEmits<{
  uploaded: [fileInfo: FileUploadResponse]
}>()

interface FileListItem {
  name: string
  url: string
  file_id: number
}

type RemovableUploadFile = UploadFile & { file_id?: number }

const fileList = ref<FileListItem[]>([])
const uploading = ref(false)

function handleUpload(options: UploadRequestOptions): Promise<FileUploadResponse | void> {
  const formData = new FormData()
  formData.append('file', options.file)
  formData.append('file_type', props.fileType)
  if (props.relatedId) formData.append('related_id', String(props.relatedId))

  uploading.value = true
  return api.post<FileUploadResponse>('/files/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  }).then((res) => {
    const data = res
    fileList.value.push({
      name: options.file.name,
      url: data.file_path,
      file_id: data.file_id,
    })
    emit('uploaded', data)
    ElMessage.success('上传成功')
    return data
  }).catch(() => {
    ElMessage.error('上传失败')
  }).finally(() => {
    uploading.value = false
  })
}

function handleRemove(file: RemovableUploadFile) {
  if (file.file_id) {
    api.delete(`/files/${file.file_id}`).catch(() => {})
  }
  fileList.value = fileList.value.filter(f => f.file_id !== file.file_id)
}
function formatSize(bytes: number) {
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
  return (bytes / 1024 / 1024).toFixed(1) + ' MB'
}
</script>

<template>
  <div class="file-upload-wrapper">
    <el-upload
      :http-request="handleUpload"
      :file-list="fileList"
      :multiple="multiple ?? true"
      :limit="10"
      :on-remove="handleRemove"
      :accept="accept"
      :disabled="uploading"
    >
      <el-button type="primary" :loading="uploading" plain>
        <el-icon><Upload /></el-icon> 选择文件
      </el-button>
      <template #tip>
        <div class="upload-tip" v-if="tip">{{ tip }}</div>
        <div class="upload-tip" v-else>支持常见文档、图片、代码文件，单文件最大 {{ formatSize(maxSize || 20 * 1024 * 1024) }}</div>
      </template>
    </el-upload>
  </div>
</template>

<style scoped>
.file-upload-wrapper {
  width: 100%;
}
.upload-tip {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
}
</style>
