<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Key, Delete } from '@element-plus/icons-vue'
import api from '@/utils/api'

interface SettingItem {
  setting_key: string
  setting_value: string
  description: string
}

const settings = ref<SettingItem[]>([])
const loading = ref(false)
const savingApiKeys = ref(false)
const savingNotices = ref(false)

async function loadSettings() {
  loading.value = true
  try {
    const res = await api.get('/settings/')
    if (Array.isArray(res)) {
      settings.value = res
    }
  } catch (err) {
    ElMessage.error('加载系统配置失败')
  } finally {
    loading.value = false
  }
}

async function saveApiKeys() {
  savingApiKeys.value = true
  try {
    await api.put('/settings/', { settings: apiKeysSettings.value })
    ElMessage.success('API 密钥已成功保存并即时生效')
  } catch (err) {
    ElMessage.error('保存 API 密钥失败')
  } finally {
    savingApiKeys.value = false
  }
}

async function saveNotices() {
  savingNotices.value = true
  try {
    await api.put('/settings/', { settings: noticeSettings.value })
    ElMessage.success('系统通知配置已成功保存并即时生效')
  } catch (err) {
    ElMessage.error('保存系统通知失败')
  } finally {
    savingNotices.value = false
  }
}

async function deleteSetting(key: string) {
  try {
    await ElMessageBox.confirm(
      `确定要从数据库中彻底删除 "${formatKeyName(key)}" 吗？删除后将立即生效。`,
      '删除确认',
      { type: 'warning', confirmButtonText: '确定删除', cancelButtonText: '取消' }
    )
    await api.delete(`/settings/${key}`)
    ElMessage.success('已成功彻底删除')
    await loadSettings()
  } catch (err: any) {
    if (err !== 'cancel') {
      ElMessage.error(err?.response?.data?.detail || '删除失败')
    }
  }
}

onMounted(() => {
  loadSettings()
})

function formatKeyName(key: string): string {
  if (key === 'DEEPSEEK_API_KEY') return 'DeepSeek API Key'
  if (key === 'OPENROUTER_API_KEY') return 'OpenRouter API Key'
  if (key === 'LOGIN_BARRAGE_TEXT') return '登录页滚动弹幕公告 (用 | 分割多条)'
  if (key === 'STUDENT_BLOCKED_NOTICE') return '学生账号锁定提示语'
  if (key === 'TEACHER_BLOCKED_NOTICE') return '教师账号锁定提示语'
  if (key === 'FORGOT_PASSWORD_NOTICE') return '忘记密码点击提示语'
  return key
}

function isSecretKey(key: string): boolean {
  return key.includes('API_KEY') || key.includes('SECRET')
}

function isMultiline(key: string): boolean {
  return key.includes('NOTICE') || key.includes('TEXT') || key.includes('BARRAGE')
}

const apiKeysSettings = computed(() => {
  return settings.value.filter(s => isSecretKey(s.setting_key))
})

const noticeSettings = computed(() => {
  return settings.value.filter(s => !isSecretKey(s.setting_key))
})
</script>

<template>
  <div class="settings-view-container">
    <div class="page-header">
      <h2><el-icon><Key /></el-icon> 全站核心配置与系统通知</h2>
      <p class="subtitle">管理大语言模型 API Keys 及前台动态弹幕与锁定提示公告</p>
    </div>

    <div v-loading="loading" class="settings-container">
      
      <!-- API Keys Section -->
      <div class="settings-section">
        <div class="section-info">
          <h3>大模型 API 密钥</h3>
          <p>用于驱动平台 AI 导学、诊断和自动批改出题等底层核心功能。</p>
        </div>
        <div class="section-content">
          <el-form label-position="top" size="large">
            <el-row :gutter="24">
              <el-col :span="24" v-for="(item, index) in apiKeysSettings" :key="index">
                <el-form-item>
                  <template #label>
                    <div class="setting-label" style="display: flex; justify-content: space-between; align-items: center; width: 100%;">
                      <div>
                        <span class="key-name">{{ formatKeyName(item.setting_key) }}</span>
                        <span class="key-desc" v-if="item.description"> - {{ item.description }}</span>
                      </div>
                      <el-button type="danger" link @click="deleteSetting(item.setting_key)">
                        <el-icon><Delete /></el-icon> 彻底删除
                      </el-button>
                    </div>
                  </template>
                  <el-input 
                    v-model="item.setting_value" 
                    placeholder="在此填入对应的 API Key 或敏感配置项值"
                    type="password"
                    show-password
                    clearable
                  />
                </el-form-item>
              </el-col>
            </el-row>
            <div class="section-footer">
              <el-button type="primary" :loading="savingApiKeys" @click="saveApiKeys" size="large" class="btn-save">
                保存 API 密钥
              </el-button>
            </div>
          </el-form>
        </div>
      </div>

      <el-divider border-style="dashed" class="section-divider" />

      <!-- Notices Section -->
      <div class="settings-section">
        <div class="section-info">
          <h3>系统公告与防阻断提示语</h3>
          <p>无需重新部署，修改后在前台页面热更新生效，登录页的欢迎语支持使用 "|" 分割多条轮播。</p>
        </div>
        <div class="section-content">
          <el-form label-position="top" size="large">
            <el-row :gutter="24">
              <el-col :span="24" v-for="(item, index) in noticeSettings" :key="index">
                <el-form-item>
                  <template #label>
                    <div class="setting-label" style="display: flex; justify-content: space-between; align-items: center; width: 100%;">
                      <div>
                        <span class="key-name">{{ formatKeyName(item.setting_key) }}</span>
                        <span class="key-desc" v-if="item.description"> - {{ item.description }}</span>
                      </div>
                      <el-button type="danger" link @click="deleteSetting(item.setting_key)">
                        <el-icon><Delete /></el-icon> 彻底删除
                      </el-button>
                    </div>
                  </template>
                  <el-input 
                    v-if="isMultiline(item.setting_key)"
                    v-model="item.setting_value" 
                    placeholder="在此填入公告或提示内容..."
                    type="textarea"
                    :rows="3"
                  />
                  <el-input 
                    v-else
                    v-model="item.setting_value" 
                    placeholder="在此填入配置项值"
                    clearable
                  />
                </el-form-item>
              </el-col>
            </el-row>
            <div class="section-footer">
              <el-button type="primary" :loading="savingNotices" @click="saveNotices" size="large" class="btn-save">
                保存通知配置
              </el-button>
            </div>
          </el-form>
        </div>
      </div>

    </div>
  </div>
</template>

<style scoped lang="scss">
.settings-view-container {
  padding: 24px;
  max-width: 800px;
  margin: 0 auto;
}

.page-header {
  margin-bottom: 24px;
  h2 {
    font-size: 24px;
    font-weight: 700;
    color: var(--text-main, #2C241B);
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 0 0 8px;
  }
  .subtitle {
    font-size: 14px;
    color: var(--text-muted, #968A7C);
    margin: 0;
  }
}

.settings-container {
  display: flex;
  flex-direction: column;
  gap: 32px;
}

.settings-section {
  display: flex;
  gap: 40px;
  align-items: flex-start;
  
  @media (max-width: 900px) {
    flex-direction: column;
    gap: 20px;
  }
}

.section-info {
  flex: 0 0 280px;
  
  h3 {
    margin: 0 0 12px;
    font-size: 18px;
    font-weight: 700;
    color: var(--text-main, #2C241B);
  }
  
  p {
    margin: 0;
    font-size: 14px;
    line-height: 1.6;
    color: var(--text-muted, #968A7C);
  }
}

.section-content {
  flex: 1;
  background: #ffffff;
  border-radius: 16px;
  padding: 32px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.03);
  border: 1px solid var(--border-glass, rgba(235, 225, 215, 0.8));
  width: 100%;
}

.section-divider {
  margin: 10px 0;
  border-color: #f1f5f9;
}

.setting-label {
  display: flex;
  align-items: baseline;
  gap: 8px;
  .key-name {
    font-weight: 600;
    color: var(--text-main, #2C241B);
    font-size: 15px;
  }
  .key-desc {
    color: var(--text-muted, #968A7C);
    font-size: 13px;
  }
}

.section-footer {
  margin-top: 24px;
  display: flex;
  justify-content: flex-end;
  border-top: 1px solid var(--border-subtle, #f1f5f9);
  padding-top: 20px;
}

.btn-save {
  background: var(--gradient-primary, linear-gradient(135deg, #FF8A00, #FFB03A));
  border: none;
  border-radius: 12px;
  padding: 0 28px;
  font-weight: 600;
  transition: transform 0.2s ease, box-shadow 0.2s ease;

  &:hover {
    transform: translateY(-2px);
    box-shadow: 0 6px 20px rgba(255, 138, 0, 0.35);
  }
}
</style>
