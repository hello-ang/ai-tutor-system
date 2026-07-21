<script setup lang="ts">
import { onMounted, ref, computed } from 'vue'
import { useNotificationsCenter } from '@/composables/useNotificationsCenter'
import { Bell, ChatDotRound, Delete, Refresh, Check, Promotion } from '@element-plus/icons-vue'

const {
  classes,
  loadingClasses,
  sendForm,
  quickTemplates,
  sentList,
  sentLoading,
  sending,
  loadClasses,
  applyTemplate,
  loadSentList,
  submitNotification,
  deleteSentNotification,
  typeLabel,
  typeTagColor,
} = useNotificationsCenter()

const filterType = ref('all')

const filteredSentList = computed(() => {
  if (filterType.value === 'all') return sentList.value
  return sentList.value.filter(item => item.notification_type === filterType.value)
})

onMounted(async () => {
  await loadClasses()
  await loadSentList()
})
</script>

<template>
  <div class="notification-hub-container">
    <!-- 顶部状态与快速提示带 -->
    <div class="top-hint-bar">
      <div class="left-badge">
        <span class="live-pulse"></span>
        <span class="font-medium text-slate-700">全网实时广播链路畅通 · 支持定向班级推送与全系所有学生群发</span>
      </div>
      <div class="right-stats">
        <span class="stat-item">历史发布：<strong>{{ sentList.length }}</strong> 条</span>
        <el-button type="warning" link size="small" :icon="Refresh" @click="loadSentList">刷新动态</el-button>
      </div>
    </div>

    <!-- 便当盒核心网格 -->
    <div class="bento-grid">
      <!-- 左侧卡片：新建通知工作区 -->
      <div class="bento-card composer-card">
        <div class="card-header">
          <div class="title-wrap">
            <el-icon class="text-orange-500 text-xl"><Promotion /></el-icon>
            <h3>广播通知发布控制台</h3>
          </div>
          <el-tag type="warning" effect="dark" round size="small">实时广播</el-tag>
        </div>

        <div class="form-body">
          <div class="form-row">
            <label class="form-label">受众推送范围</label>
            <el-radio-group v-model="sendForm.target" size="large" class="target-radio">
              <el-radio-button value="class">🎯 定向班级推送</el-radio-button>
              <el-radio-button value="role">🌐 全系所有学生</el-radio-button>
            </el-radio-group>
          </div>

          <div v-if="sendForm.target === 'class'" class="form-row animate-fade">
            <label class="form-label">选择接收班级</label>
            <el-select
              v-model="sendForm.class_id"
              :loading="loadingClasses"
              placeholder="选择目标班级"
              size="large"
              class="w-full"
            >
              <el-option
                v-for="c in classes"
                :key="c.id"
                :label="`${c.class_name} (在读 ${c.student_count || 0} 人 - ${c.subject || '人工智能与深度学习'})`"
                :value="c.id"
              />
            </el-select>
          </div>

          <!-- 快捷通知预设模板胶囊 -->
          <div class="template-section">
            <label class="form-label">💡 快捷通知模板预设 <span>(点击一键载入)</span></label>
            <div class="template-pills">
              <div
                v-for="(tpl, idx) in quickTemplates"
                :key="idx"
                class="tpl-pill"
                @click="applyTemplate(tpl)"
              >
                {{ tpl.label }}
              </div>
            </div>
          </div>

          <div class="form-row">
            <label class="form-label">广播类型</label>
            <el-select v-model="sendForm.notification_type" size="large" class="w-full">
              <el-option label="📢 系统重要通知" value="system" />
              <el-option label="📝 作业布置与排期提醒" value="assignment" />
              <el-option label="🎉 实训测定与成绩发布" value="grade" />
              <el-option label="⚠️ AI 重点学情复习指引" value="reminder" />
            </el-select>
          </div>

          <div class="form-row">
            <label class="form-label">通知核心标题 <span>*</span></label>
            <el-input
              v-model="sendForm.title"
              placeholder="例如：关于【数字交互渲染】期中大作业最后截止时间的提醒"
              size="large"
              clearable
            />
          </div>

          <div class="form-row">
            <label class="form-label">正文详情与指引内容 <span>*</span></label>
            <el-input
              v-model="sendForm.content"
              type="textarea"
              :rows="5"
              placeholder="详细写明具体要求、截止时间或注意事项..."
            />
          </div>

          <div class="submit-row">
            <el-button
              type="warning"
              size="large"
              :loading="sending"
              class="publish-btn"
              @click="submitNotification"
            >
              <el-icon class="mr-1"><Promotion /></el-icon>
              {{ sending ? '全网高速分发中...' : '✨ 立即发布并实时推送全站' }}
            </el-button>
          </div>
        </div>
      </div>

      <!-- 右侧卡片：已发送广播 Feed 动态流 -->
      <div class="bento-card feed-card">
        <div class="card-header">
          <div class="title-wrap">
            <el-icon class="text-orange-500 text-xl"><Bell /></el-icon>
            <h3>全站已发通知广播时间轴</h3>
          </div>
          <el-radio-group v-model="filterType" size="small">
            <el-radio-button value="all">全部</el-radio-button>
            <el-radio-button value="system">系统</el-radio-button>
            <el-radio-button value="assignment">作业</el-radio-button>
            <el-radio-button value="grade">成绩</el-radio-button>
          </el-radio-group>
        </div>

        <div class="feed-body">
          <div v-if="sentLoading" class="loading-feed">
            <div class="spinner-ring"></div>
            <p class="mt-4 text-orange-600 font-medium">加载实时通知记录流中...</p>
          </div>

          <div v-else-if="filteredSentList.length === 0" class="empty-feed">
            <div class="empty-icon-circle">
              <el-icon><ChatDotRound /></el-icon>
            </div>
            <h4>暂无历史发布的通知记录</h4>
            <p>通过左侧控制台发布的任何班级通知与全系公告，都将实时以时间轴形态展示在这里，并可监测送达状态。</p>
          </div>

          <div v-else class="timeline-box">
            <div
              v-for="item in filteredSentList"
              :key="item.id"
              class="feed-item-card animate-fade"
            >
              <div class="feed-item-header">
                <div class="type-and-time">
                  <el-tag :type="typeTagColor(item.notification_type)" size="small" effect="dark">
                    {{ typeLabel(item.notification_type) }}
                  </el-tag>
                  <span class="time-text">{{ item.created_at?.replace('T', ' ').substring(0, 16) }}</span>
                </div>
                <div class="delivery-status">
                  <span class="read-badge"><el-icon><Check /></el-icon> 已全网推送</span>
                  <el-button
                    type="danger"
                    link
                    size="small"
                    :icon="Delete"
                    title="撤回该通知"
                    @click="deleteSentNotification(item.id)"
                  />
                </div>
              </div>

              <h4 class="feed-title">{{ item.title }}</h4>
              <p class="feed-content">{{ item.content }}</p>

              <div class="feed-footer">
                <span class="target-info">
                  📍 推送目标：{{ item.class_id ? `班级 ID #${item.class_id}` : '全系所有学生' }}
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.notification-hub-container {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.top-hint-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: rgba(255, 255, 255, 0.85);
  backdrop-filter: blur(10px);
  padding: 12px 20px;
  border-radius: 14px;
  border: 1px solid #ffe8cc;
  box-shadow: 0 4px 14px rgba(255, 159, 67, 0.05);

  .left-badge {
    display: flex;
    align-items: center;
    gap: 10px;
    font-size: 14px;
  }

  .live-pulse {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #10b981;
    box-shadow: 0 0 0 4px rgba(16, 185, 129, 0.2);
    animation: pulse-green 2s infinite;
  }

  .right-stats {
    display: flex;
    align-items: center;
    gap: 14px;
    font-size: 13.5px;
    color: #64748b;
  }
}

@keyframes pulse-green {
  0% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.5); }
  70% { transform: scale(1); box-shadow: 0 0 0 8px rgba(16, 185, 129, 0); }
  100% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(16, 185, 129, 0); }
}

.bento-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(380px, 1fr));
  gap: 20px;
  align-items: stretch;
}

.bento-card {
  background: #ffffff;
  border-radius: 18px;
  border: 1px solid #ffeedb;
  box-shadow: 0 6px 22px rgba(255, 159, 67, 0.06);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.card-header {
  padding: 18px 22px;
  background: linear-gradient(135deg, #fffaf5 0%, #fff4e6 100%);
  border-bottom: 1px solid #ffe8cc;
  display: flex;
  justify-content: space-between;
  align-items: center;

  .title-wrap {
    display: flex;
    align-items: center;
    gap: 10px;

    h3 {
      margin: 0;
      font-size: 16px;
      font-weight: 700;
      color: #1e293b;
    }
  }
}

.form-body {
  padding: 22px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.form-row {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.form-label {
  font-size: 14px;
  font-weight: 600;
  color: #334155;

  span {
    font-weight: 400;
    font-size: 12px;
    color: #94a3b8;
  }
}

.template-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
  background: #fffcf8;
  padding: 14px;
  border-radius: 12px;
  border: 1px dashed #ffd8a8;
}

.template-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.tpl-pill {
  padding: 6px 12px;
  background: #fff;
  border: 1px solid #ffcc80;
  color: #d35400;
  font-size: 13px;
  font-weight: 500;
  border-radius: 20px;
  cursor: pointer;
  transition: all 0.2s ease;
  user-select: none;

  &:hover {
    background: #ff9f43;
    border-color: #ff9f43;
    color: #fff;
    transform: translateY(-2px);
    box-shadow: 0 3px 8px rgba(255, 159, 67, 0.24);
  }
}

.publish-btn {
  width: 100%;
  height: 48px;
  border-radius: 12px;
  font-size: 16px;
  font-weight: 700;
  background: linear-gradient(135deg, #ff9f43 0%, #ff7a18 100%);
  border: none;
  color: #fff;
  box-shadow: 0 6px 16px rgba(255, 122, 24, 0.3);
  transition: all 0.3s;

  &:hover {
    transform: translateY(-2px);
    box-shadow: 0 8px 22px rgba(255, 122, 24, 0.4);
    background: linear-gradient(135deg, #ffa853 0%, #ff8328 100%);
  }
}

/* 右侧动态流 */
.feed-card {
  min-height: 540px;
}

.feed-body {
  padding: 22px;
  flex: 1;
  display: flex;
  flex-direction: column;
}

.empty-feed {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 40px 20px;
  color: #94a3b8;

  .empty-icon-circle {
    width: 72px;
    height: 72px;
    border-radius: 50%;
    background: #fff5eb;
    color: #ff9f43;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 32px;
    margin-bottom: 16px;
  }

  h4 {
    font-size: 17px;
    font-weight: 600;
    color: #475569;
    margin: 0 0 8px 0;
  }

  p {
    font-size: 13.5px;
    max-width: 380px;
    line-height: 1.6;
    margin: 0;
  }
}

.loading-feed {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60px 0;

  .spinner-ring {
    width: 48px;
    height: 48px;
    border: 4px solid #ffe8cc;
    border-top-color: #ff9f43;
    border-radius: 50%;
    animation: spin 1s linear infinite;
  }
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.timeline-box {
  display: flex;
  flex-direction: column;
  gap: 14px;
  max-height: 650px;
  overflow-y: auto;
  padding-right: 4px;
}

.feed-item-card {
  padding: 16px 18px;
  background: #fffaf5;
  border: 1px solid #ffe8cc;
  border-radius: 14px;
  transition: all 0.2s;

  &:hover {
    box-shadow: 0 6px 18px rgba(255, 159, 67, 0.08);
    transform: translateY(-2px);
  }
}

.feed-item-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;

  .type-and-time {
    display: flex;
    align-items: center;
    gap: 10px;

    .time-text {
      font-size: 12.5px;
      color: #94a3b8;
    }
  }

  .delivery-status {
    display: flex;
    align-items: center;
    gap: 12px;

    .read-badge {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      font-size: 12px;
      color: #10b981;
      background: #ecfdf5;
      padding: 2px 8px;
      border-radius: 10px;
      font-weight: 600;
    }
  }
}

.feed-title {
  margin: 0 0 8px 0;
  font-size: 15.5px;
  font-weight: 700;
  color: #1e293b;
}

.feed-content {
  margin: 0 0 12px 0;
  font-size: 14px;
  color: #475569;
  line-height: 1.6;
}

.feed-footer {
  border-top: 1px dashed #ffd8a8;
  padding-top: 8px;
  display: flex;
  justify-content: space-between;

  .target-info {
    font-size: 12px;
    color: #d35400;
    font-weight: 500;
  }
}
</style>
