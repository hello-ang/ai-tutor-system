<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useAuthStore } from '@/stores/auth'
import api from '@/utils/api'
import { ElMessage } from 'element-plus'
import { User, Lock, Key } from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'

const authStore = useAuthStore()
const router = useRouter()

// 基础信息表单
const basicFormRef = ref()
const basicForm = reactive({
  real_name: '',
})
const loadingBasic = ref(false)

// 密码修改表单
const pwdFormRef = ref()
const pwdForm = reactive({
  old_password: '',
  new_password: '',
  confirm_password: ''
})
const loadingPwd = ref(false)

// 密码校验规则
const validatePass2 = (rule: any, value: string, callback: any) => {
  if (value === '') {
    callback(new Error('请再次输入密码'))
  } else if (value !== pwdForm.new_password) {
    callback(new Error('两次输入密码不一致!'))
  } else {
    callback()
  }
}

const pwdRules = {
  old_password: [{ required: true, message: '请输入当前密码', trigger: 'blur' }],
  new_password: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 8, message: '密码长度至少为8个字符', trigger: 'blur' }
  ],
  confirm_password: [
    { required: true, validator: validatePass2, trigger: 'blur' }
  ]
}

onMounted(() => {
  if (authStore.user) {
    basicForm.real_name = authStore.user.real_name || ''
  }
})

// 更新基础信息
async function handleUpdateBasic() {
  if (!basicForm.real_name.trim()) {
    ElMessage.warning('姓名不能为空')
    return
  }
  
  if (!authStore.user) return
  
  loadingBasic.value = true
  try {
    const res = await api.put(`/users/${authStore.user.id}`, {
      real_name: basicForm.real_name.trim()
    })
    
    // 更新本地 Store
    if (res && typeof res === 'object') {
      authStore.user.real_name = basicForm.real_name.trim()
      // 强制刷新持久化状态，可以调用一个小技巧或者重新拉取用户信息
      // 这里如果后端接口有 /users/me 也可以调一次，目前直接覆盖即可
    }
    
    ElMessage.success('个人信息更新成功')
  } catch (error) {
    // 错误在全局拦截器处理
  } finally {
    loadingBasic.value = false
  }
}

// 修改密码
async function handleUpdatePassword() {
  if (!pwdFormRef.value) return
  
  await pwdFormRef.value.validate(async (valid: boolean) => {
    if (valid) {
      loadingPwd.value = true
      try {
        await api.post('/auth/change-password', {
          old_password: pwdForm.old_password,
          new_password: pwdForm.new_password
        })
        
        ElMessage.success('密码修改成功，请重新登录')
        
        // 修改密码后需重新登录
        setTimeout(() => {
          authStore.logout()
          router.push('/login')
        }, 1500)
      } catch (error) {
        // 错误在全局拦截器处理
      } finally {
        loadingPwd.value = false
      }
    }
  })
}
</script>

<template>
  <div class="profile-container page-container">
    <div class="page-header">
      <div class="title-with-icon">
        <el-icon class="title-icon"><User /></el-icon>
        <div class="title-text">
          <h1 class="page-title">个人中心</h1>
          <p class="page-subtitle">管理您的个人资料与账户安全设置</p>
        </div>
      </div>
    </div>

    <div class="settings-layout">
      <!-- 基础信息设置卡片 -->
      <div class="settings-card">
        <div class="card-header">
          <el-icon class="header-icon"><User /></el-icon>
          <div>
            <h3>基础资料</h3>
            <p>管理您在平台上的展示信息</p>
          </div>
        </div>
        
        <el-form label-position="top" size="large" class="profile-form">
          <el-form-item label="登录账号 (Username)">
            <el-input :model-value="authStore.user?.username" disabled />
            <div class="form-tip">账号用于唯一登录身份验证，不可修改。</div>
          </el-form-item>
          
          <el-form-item label="您的身份 (Role)">
            <el-input :model-value="authStore.user?.role === 'student' ? '学生' : authStore.user?.role === 'teacher' ? '教师' : '管理员'" disabled />
          </el-form-item>
          
          <el-form-item label="真实姓名 (Real Name)">
            <el-input v-model="basicForm.real_name" placeholder="请输入您的真实姓名" clearable />
          </el-form-item>

          <div class="form-actions">
            <el-button type="primary" :loading="loadingBasic" @click="handleUpdateBasic" class="save-btn">
              保存资料
            </el-button>
          </div>
        </el-form>
      </div>

      <!-- 账号安全设置卡片 -->
      <div class="settings-card">
        <div class="card-header">
          <el-icon class="header-icon"><Lock /></el-icon>
          <div>
            <h3>安全设置</h3>
            <p>修改您的访问密码以保障账户安全</p>
          </div>
        </div>
        
        <el-form 
          ref="pwdFormRef"
          :model="pwdForm"
          :rules="pwdRules"
          label-position="top" 
          size="large" 
          class="profile-form"
        >
          <el-form-item label="当前密码" prop="old_password">
            <el-input 
              v-model="pwdForm.old_password" 
              type="password" 
              show-password 
              placeholder="请输入您当前的登录密码" 
            />
          </el-form-item>
          
          <el-form-item label="新密码" prop="new_password">
            <el-input 
              v-model="pwdForm.new_password" 
              type="password" 
              show-password 
              placeholder="至少8个字符，需包含大小写字母与数字" 
            />
          </el-form-item>
          
          <el-form-item label="确认新密码" prop="confirm_password">
            <el-input 
              v-model="pwdForm.confirm_password" 
              type="password" 
              show-password 
              placeholder="请再次输入新密码" 
            />
          </el-form-item>

          <div class="form-actions">
            <el-button type="warning" :loading="loadingPwd" @click="handleUpdatePassword" class="save-btn">
              <el-icon><Key /></el-icon> 确认修改密码
            </el-button>
          </div>
        </el-form>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.profile-container {
  max-width: 900px;
  margin: 0 auto;
}

.page-header {
  margin-bottom: 32px;
  
  .title-with-icon {
    display: flex;
    align-items: center;
    gap: 16px;
    
    .title-icon {
      font-size: 32px;
      color: var(--el-color-primary);
      background: var(--el-color-primary-light-9);
      padding: 12px;
      border-radius: 16px;
    }
    
    .page-title {
      margin: 0 0 4px;
      font-size: 24px;
      font-weight: 700;
      color: var(--text-main);
    }
    
    .page-subtitle {
      margin: 0;
      font-size: 14px;
      color: var(--text-muted);
    }
  }
}

.settings-layout {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.settings-card {
  background: #ffffff;
  border-radius: 16px;
  padding: 32px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.03);
  border: 1px solid var(--border-glass, rgba(235, 225, 215, 0.8));

  .card-header {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-bottom: 24px;
    padding-bottom: 16px;
    border-bottom: 1px solid var(--border-subtle, #f1f5f9);
    
    .header-icon {
      font-size: 24px;
      color: var(--text-muted);
    }
    
    h3 {
      margin: 0 0 4px;
      font-size: 18px;
      font-weight: 700;
      color: var(--text-main, #2C241B);
    }
    
    p {
      margin: 0;
      font-size: 13px;
      color: var(--text-muted, #968A7C);
    }
  }
}

.profile-form {
  max-width: 500px;
  
  .form-tip {
    font-size: 12px;
    color: var(--text-muted);
    margin-top: 6px;
    line-height: 1.4;
  }
}

.form-actions {
  margin-top: 32px;
  display: flex;
  justify-content: flex-start;
  
  .save-btn {
    border-radius: 10px;
    padding: 0 28px;
    font-weight: 600;
    
    .el-icon {
      margin-right: 6px;
    }
  }
}
</style>
