<script setup lang="ts">
import { onMounted } from 'vue'
import { useHolographicProfile } from '@/composables/useHolographicProfile'
import MdRender from '@/components/MdRender.vue'
import { Search, User, Warning, Edit, Document, Trophy, Medal, Opportunity } from '@element-plus/icons-vue'

const {
  loading,
  searchQuery,
  filteredStudents,
  selectedStudent,
  profileLoading,
  studentContext,
  radarDimensions,
  streakDays,
  loadStudents,
  viewStudentProfile,
  textToList,
  masteryColor,
  masteryRate,
} = useHolographicProfile()

onMounted(async () => {
  await loadStudents()
})
</script>

<template>
  <div class="profile-bento-layout">
    <!-- 左侧：智能名册导览栏 (自适应便当网格项) -->
    <div class="roster-panel bento-card">
      <div class="roster-header">
        <div class="roster-title">
          <el-icon class="text-orange-500 text-lg"><User /></el-icon>
          <h3>学生智能名册</h3>
        </div>
        <el-tag type="warning" effect="dark" round size="small">{{ filteredStudents.length }} 名在读</el-tag>
      </div>

      <div class="search-bar-wrap">
        <el-input
          v-model="searchQuery"
          placeholder="快速查找姓名、学号或邮箱..."
          clearable
          :prefix-icon="Search"
          size="default"
        />
      </div>

      <div v-loading="loading" class="roster-list">
        <div v-if="!loading && filteredStudents.length === 0" class="p-8 text-center text-gray-400 text-sm">
          未检索到匹配的学生档案
        </div>

        <div
          v-for="s in filteredStudents"
          :key="s.id"
          class="student-item-card"
          :class="{ active: selectedStudent?.id === s.id }"
          @click="viewStudentProfile(s)"
        >
          <div class="student-left">
            <div class="avatar-ring">
              <el-avatar :size="38" class="custom-avatar">
                {{ (s.real_name || s.username || '?').charAt(0) }}
              </el-avatar>
            </div>
            <div class="student-basic">
              <span class="s-name">{{ s.real_name || s.username }}</span>
              <span class="s-uname">ID #{{ s.id }} · {{ s.username }}</span>
            </div>
          </div>

          <div class="student-right">
            <span class="status-badge" v-if="s.is_active !== false">✅ 正常</span>
            <span class="status-badge disabled" v-else>❌ 禁用</span>
          </div>
        </div>
      </div>
    </div>

    <!-- 右侧：全息 360° 画像展示与雷达矩阵 -->
    <div class="profile-main-panel bento-card">
      <!-- 默认导览界面 (当未选择任何具体学生时展示) -->
      <div v-if="!selectedStudent" class="welcome-guide-view">
        <div class="guide-hero">
          <div class="hero-icon-box">
            <el-icon><Opportunity /></el-icon>
          </div>
          <h3>全息多维学生智能画像中心</h3>
          <p>基于数字媒体学院（计算机学院）《全生命周期智能导学体系》，我们对每一位同学在人工智能与算法演练及综合实践中的多维表现进行全景数字孪生建模。</p>
        </div>

        <div class="guide-bento-grid">
          <div class="guide-feature-item">
            <el-icon class="f-icon text-orange-500"><Trophy /></el-icon>
            <h4>五维能力矩阵评估</h4>
            <p>综合衡量 Python 算法、机器学习与深度学习、PyTorch 张量计算与大模型表现，绘制全能坐标。</p>
          </div>

          <div class="guide-feature-item">
            <el-icon class="f-icon text-amber-500"><Warning /></el-icon>
            <h4>AI 薄弱点高精确诊</h4>
            <p>自动识别概念混淆区与逻辑漏洞，计算各知识点当前掌握率，推送定制化题库。</p>
          </div>

          <div class="guide-feature-item">
            <el-icon class="f-icon text-emerald-500"><Medal /></el-icon>
            <h4>学业轨迹与趋势跟踪</h4>
            <p>追踪学生历史作业提交质量与连续打卡学习动力，形成可视化的成长全记录。</p>
          </div>
        </div>

        <div class="guide-footer-hint">
          <span>👈 请从左侧名单点击任意一名同学，即刻生成并展示专属 360° 全息画像数据</span>
        </div>
      </div>

      <!-- 选定学生画像展示工作区 -->
      <div v-else v-loading="profileLoading" class="profile-active-view">
        <!-- 头部学生名片 -->
        <div class="student-profile-banner">
          <div class="banner-user">
            <el-avatar :size="58" class="banner-avatar">
              {{ (selectedStudent.real_name || selectedStudent.username || '?').charAt(0) }}
            </el-avatar>
            <div class="banner-info">
              <div class="name-row">
                <h3>{{ selectedStudent.real_name || selectedStudent.username }}</h3>
                <el-tag type="warning" effect="dark" round size="small">在读本研同学</el-tag>
                <el-tag type="success" effect="plain" round size="small" v-if="streakDays > 0">近期活跃 {{ streakDays }} 次 🔥</el-tag>
              </div>
              <p class="text-xs text-gray-500 mt-1">
                账号：{{ selectedStudent.username }} | 邮箱：{{ selectedStudent.email || '未绑定校园邮箱' }} | 档案状态：AI 实时监控同步中
              </p>
            </div>
          </div>
        </div>

        <!-- 中部核心：便当盒拆分：左五维能力条，右 AI 综合评语 -->
        <div class="profile-sub-bento">
          <div class="sub-card radar-panel">
            <div class="sub-card-header">
              <el-icon class="text-orange-500"><Trophy /></el-icon>
              <h4>学科五维能力掌握矩阵</h4>
            </div>
            <div class="dimensions-list">
              <div v-for="(dim, idx) in radarDimensions" :key="idx" class="dim-row">
                <div class="dim-top">
                  <span class="dim-name">{{ dim.subject }}</span>
                  <span class="dim-score">{{ dim.score }} <small>/ {{ dim.fullMark }}</small></span>
                </div>
                <div class="dim-progress-bg">
                  <div
                    class="dim-progress-bar"
                    :style="{ width: dim.score + '%', background: dim.score >= 80 ? 'linear-gradient(90deg, #ff9f43, #10b981)' : '#ff9f43' }"
                  ></div>
                </div>
              </div>
            </div>
          </div>

          <div class="sub-card context-panel flex-1">
            <el-tabs type="border-card" class="custom-profile-tabs">
              <!-- 基本学习画像 -->
              <el-tab-pane label="📋 AI 综合画像与综述">
                <div v-if="studentContext && studentContext.profile_summary" class="tab-content-pad animate-fade">
                  <MdRender :content="studentContext.profile_summary || ''" class="profile-md-view" />
                </div>
                <el-empty v-else description="AI 画像数据处理中或尚未生成足够多评测数据..." />
              </el-tab-pane>

              <!-- 薄弱知识点归因 -->
              <el-tab-pane label="⚠️ 薄弱易错点诊断排行榜">
                <div v-if="studentContext && textToList(studentContext.weak_points).length" class="weak-list animate-fade">
                  <div
                    v-for="(item, idx) in textToList(studentContext.weak_points)"
                    :key="idx"
                    class="weak-item-card"
                  >
                    <div class="weak-rank-box">
                      <el-tag :type="idx < 2 ? 'danger' : idx < 4 ? 'warning' : 'info'" effect="dark" round size="small">
                        No.{{ idx + 1 }}
                      </el-tag>
                    </div>
                    <div class="weak-text-body">
                      <span class="weak-title">{{ item }}</span>
                      <div class="mastery-track">
                        <div
                          class="mastery-fill"
                          :style="{ background: masteryColor(item), width: masteryRate(item) + '%' }"
                        ></div>
                      </div>
                    </div>
                  </div>
                </div>
                <el-empty v-else description="该同学知识点巩固优异，暂未检测到明显高频易错知识点" />
              </el-tab-pane>

              <!-- 作业提交流水档案 -->
              <el-tab-pane label="📝 历次作业评估流水">
                <div v-if="studentContext && textToList(studentContext.assignment_history).length" class="history-list animate-fade">
                  <div
                    v-for="(item, idx) in textToList(studentContext.assignment_history)"
                    :key="idx"
                    class="history-row-card"
                  >
                    <el-icon class="text-orange-500 mr-2"><Document /></el-icon>
                    <span>{{ item }}</span>
                  </div>
                </div>
                <el-empty v-else description="暂无作业提交追踪历史" />
              </el-tab-pane>
            </el-tabs>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
/* 全局布局自适应：大屏左右分栏，中小窗口自动折叠单栏显示 */
.profile-bento-layout {
  display: grid;
  grid-template-columns: 340px 1fr;
  gap: 20px;
  align-items: flex-start;

  @media (max-width: 1080px) {
    grid-template-columns: 1fr;
  }
}

.bento-card {
  background: #ffffff;
  border-radius: 18px;
  border: 1px solid #ffeedb;
  box-shadow: 0 6px 24px rgba(255, 159, 67, 0.06);
  overflow: hidden;
}

/* 左侧名册面板 */
.roster-panel {
  display: flex;
  flex-direction: column;
  max-height: 800px;
}

.roster-header {
  padding: 16px 20px;
  background: linear-gradient(135deg, #fffaf5 0%, #fff4e6 100%);
  border-bottom: 1px solid #ffe8cc;
  display: flex;
  justify-content: space-between;
  align-items: center;

  .roster-title {
    display: flex;
    align-items: center;
    gap: 8px;

    h3 {
      margin: 0;
      font-size: 16px;
      font-weight: 700;
      color: #1e293b;
    }
  }
}

.search-bar-wrap {
  padding: 12px 16px;
  border-bottom: 1px dashed #ffe8cc;
  background: #fffcf8;
}

.roster-list {
  flex: 1;
  overflow-y: auto;
  padding: 10px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.student-item-card {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 14px;
  border-radius: 12px;
  border: 1px solid transparent;
  background: #ffffff;
  cursor: pointer;
  transition: all 0.2s ease;

  &:hover {
    background: #fffaf5;
    border-color: #ffd8a8;
    transform: translateX(3px);
  }

  &.active {
    background: #fff5eb;
    border-color: #ff9f43;
    box-shadow: 0 4px 12px rgba(255, 159, 67, 0.15);

    .s-name {
      color: #d35400;
      font-weight: 800;
    }
  }

  .student-left {
    display: flex;
    align-items: center;
    gap: 12px;
  }

  .custom-avatar {
    background: linear-gradient(135deg, #ff9f43 0%, #ff7a18 100%);
    color: #fff;
    font-weight: 700;
    font-size: 16px;
  }

  .student-basic {
    display: flex;
    flex-direction: column;

    .s-name {
      font-size: 14.5px;
      font-weight: 600;
      color: #334155;
    }

    .s-uname {
      font-size: 12px;
      color: #94a3b8;
    }
  }

  .status-badge {
    font-size: 12px;
    font-weight: 700;
    color: #10b981;
    background: #d1fae5;
    padding: 3px 8px;
    border-radius: 12px;
    
    &.disabled {
      color: #ef4444;
      background: #fee2e2;
    }
  }
}

/* 右侧核心画像展示 */
.profile-main-panel {
  min-height: 720px;
  display: flex;
  flex-direction: column;
}

.welcome-guide-view {
  flex: 1;
  padding: 46px 40px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  text-align: center;
}

.guide-hero {
  max-width: 580px;

  .hero-icon-box {
    width: 80px;
    height: 80px;
    border-radius: 50%;
    background: #fff5eb;
    color: #ff9f43;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 40px;
    margin: 0 auto 20px auto;
    box-shadow: 0 8px 24px rgba(255, 159, 67, 0.18);
  }

  h3 {
    font-size: 22px;
    font-weight: 800;
    color: #1e293b;
    margin: 0 0 12px 0;
  }

  p {
    font-size: 14.5px;
    color: #64748b;
    line-height: 1.7;
    margin: 0;
  }
}

.guide-bento-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 18px;
  width: 100%;
  margin: 36px 0;
}

.guide-feature-item {
  background: #fffaf5;
  border: 1px solid #ffe8cc;
  padding: 20px 18px;
  border-radius: 16px;
  text-align: left;
  transition: all 0.2s;

  &:hover {
    transform: translateY(-3px);
    box-shadow: 0 8px 20px rgba(255, 159, 67, 0.08);
  }

  .f-icon {
    font-size: 28px;
    margin-bottom: 12px;
  }

  h4 {
    margin: 0 0 6px 0;
    font-size: 15px;
    font-weight: 700;
    color: #334155;
  }

  p {
    margin: 0;
    font-size: 13px;
    color: #64748b;
    line-height: 1.5;
  }
}

.guide-footer-hint {
  padding: 10px 20px;
  background: #f8fafc;
  border: 1px dashed #cbd5e1;
  border-radius: 20px;
  color: #475569;
  font-size: 13.5px;
  font-weight: 500;
}

/* 激活后的具体学生数据视图 */
.profile-active-view {
  display: flex;
  flex-direction: column;
}

.student-profile-banner {
  padding: 22px 28px;
  background: linear-gradient(135deg, #fffaf5 0%, #fff0dc 100%);
  border-bottom: 1px solid #ffe8cc;
}

.banner-user {
  display: flex;
  align-items: center;
  gap: 18px;

  .banner-avatar {
    background: linear-gradient(135deg, #ff9f43 0%, #ff6b00 100%);
    color: #fff;
    font-size: 24px;
    font-weight: 800;
    box-shadow: 0 6px 16px rgba(255, 159, 67, 0.3);
  }

  .banner-info {
    .name-row {
      display: flex;
      align-items: center;
      gap: 12px;

      h3 {
        margin: 0;
        font-size: 20px;
        font-weight: 800;
        color: #1e293b;
      }
    }
  }
}

.profile-sub-bento {
  display: flex;
  flex-wrap: wrap;
  gap: 20px;
  padding: 22px;
}

.sub-card {
  background: #ffffff;
  border-radius: 14px;
  border: 1px solid #ffeedb;
  overflow: hidden;
}

.radar-panel {
  width: 320px;
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 16px;

  @media (max-width: 1400px) {
    width: 100%;
  }

  .sub-card-header {
    display: flex;
    align-items: center;
    gap: 8px;
    border-bottom: 1px dashed #ffe8cc;
    padding-bottom: 12px;

    h4 {
      margin: 0;
      font-size: 15px;
      font-weight: 700;
      color: #334155;
    }
  }
}

.dimensions-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.dim-row {
  display: flex;
  flex-direction: column;
  gap: 6px;

  .dim-top {
    display: flex;
    justify-content: space-between;
    font-size: 13.5px;

    .dim-name {
      font-weight: 600;
      color: #475569;
    }

    .dim-score {
      font-weight: 700;
      color: #e65100;

      small {
        font-weight: 400;
        color: #94a3b8;
      }
    }
  }

  .dim-progress-bg {
    height: 8px;
    background: #f1f5f9;
    border-radius: 4px;
    overflow: hidden;
  }

  .dim-progress-bar {
    height: 100%;
    border-radius: 4px;
    transition: width 0.6s cubic-bezier(0.4, 0, 0.2, 1);
  }
}

.context-panel {
  min-width: 380px;
}

.custom-profile-tabs {
  border: none !important;
  box-shadow: none !important;
}

.tab-content-pad {
  padding: 12px 6px;
}

.profile-md-view {
  background: #fffcf8;
  padding: 18px;
  border-radius: 12px;
  border: 1px solid #ffeedb;
  font-size: 14px;
  line-height: 1.8;
}

/* 薄弱知识点样式 */
.weak-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 10px 4px;
}

.weak-item-card {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 14px 16px;
  background: #fffaf5;
  border: 1px solid #ffe8cc;
  border-radius: 12px;

  .weak-text-body {
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 8px;

    .weak-title {
      font-size: 14px;
      font-weight: 600;
      color: #334155;
    }

    .mastery-track {
      height: 6px;
      background: #e2e8f0;
      border-radius: 3px;
      overflow: hidden;

      .mastery-fill {
        height: 100%;
        border-radius: 3px;
        transition: width 0.4s ease;
      }
    }
  }
}

/* 历史列表 */
.history-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 10px 4px;
}

.history-row-card {
  display: flex;
  align-items: center;
  padding: 12px 16px;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  font-size: 14px;
  color: #475569;

  &:hover {
    border-color: #ff9f43;
    background: #fffaf5;
  }
}
</style>
