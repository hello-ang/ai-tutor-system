<script setup lang="ts">
import { computed } from 'vue'
import type { Assignment, FileUploadResponse } from '@/types/api'
import type { StudentAssignment, QuizResult, QuizQuestion } from '@/composables/useStudentAssignments'
import FileUpload from '@/components/FileUpload.vue'
import MdRender from '@/components/MdRender.vue'
import { MagicStick, TrophyBase, EditPen, CircleCheck, Clock, Check } from '@element-plus/icons-vue'

const props = defineProps<{
  // 详情弹窗
  detailVisible: boolean
  detailData: Assignment | null
  // 批阅弹窗
  gradeVisible: boolean
  gradeData: Assignment | null
  hasTeacherGrade: boolean
  teacherFeedback: string
  // 提交及答题弹窗
  submitVisible: boolean
  selectedAssignment: StudentAssignment | null
  quizMode: boolean
  quizSubmitted: boolean
  quizResult: QuizResult | null
  submitting: boolean
  submitContent: string
  quizAnswers: Record<number, string | string[]>
  // 题目辅助映射
  questionTypeMap: Record<string, string>
}>()

const emit = defineEmits<{
  (e: 'update:detailVisible', val: boolean): void
  (e: 'update:gradeVisible', val: boolean): void
  (e: 'update:submitVisible', val: boolean): void
  (e: 'update:submitContent', val: string): void
  (e: 'file-uploaded', file: FileUploadResponse): void
  (e: 'file-removed', fileId: number): void
  (e: 'submit-text'): void
  (e: 'submit-quiz'): void
  (e: 'answer-change', idx: number, val: string | string[]): void
  (e: 'toggle-multi', idx: number, opt: string): void
}>()

// 本地可双向绑定的值与检查方法
const submitContentLocal = computed({
  get: () => props.submitContent,
  set: (val: string) => emit('update:submitContent', val)
})

function questionTypeTag(type?: string): 'primary' | 'success' | 'warning' | 'danger' | 'info' {
  if (!type) return 'info'
  const map: Record<string, 'primary' | 'success' | 'warning' | 'danger' | 'info'> = {
    single_choice: 'primary', multi_choice: 'success',
    fill_blank: 'warning', true_false: 'info', short_answer: 'danger',
  }
  return map[type] || 'info'
}

function optionLetter(opt: string): string {
  const match = opt.match(/^([A-Za-z])[.、.：:\s]/)
  return match && match[1] ? match[1].toUpperCase() : opt.charAt(0).toUpperCase()
}

function isOptionSelected(idx: number, opt: string): boolean {
  if (!props.quizAnswers) return false
  const ans = props.quizAnswers[idx]
  if (ans === undefined || ans === null) return false
  const letter = optionLetter(opt)
  if (Array.isArray(ans)) return ans.includes(letter)
  return String(ans).toUpperCase() === letter
}

function getAnswerString(idx: number): string {
  if (!props.quizAnswers) return ''
  const ans = props.quizAnswers[idx]
  if (ans === undefined || ans === null) return ''
  if (Array.isArray(ans)) return ans.join(',')
  return String(ans)
}
</script>

<template>
  <div class="assignment-drawers-container">
    <!-- 1. 作业要求详情弹窗 -->
    <el-dialog
      :model-value="detailVisible"
      @update:model-value="emit('update:detailVisible', $event)"
      title="✦ 作业要求与能力考核指标"
      width="640px"
      class="apricot-dialog"
    >
      <div v-if="detailData" class="dialog-content">
        <h3 class="detail-title">{{ detailData.title }}</h3>
        <p class="detail-desc">{{ detailData.description || '无补充详细文字说明，请按要求提交或在线完成答题。' }}</p>
        
        <div class="detail-grid">
          <div class="grid-item">
            <span class="grid-label">截止倒计时 / 日期</span>
            <span class="grid-val">{{ detailData.due_date ? new Date(detailData.due_date).toLocaleString('zh-CN') : '长期有效' }}</span>
          </div>
          <div class="grid-item">
            <span class="grid-label">考核总分</span>
            <span class="grid-val highlight-score">{{ detailData.total_score }} 分</span>
          </div>
          <div class="grid-item">
            <span class="grid-label">难度等阶</span>
            <span class="grid-val">{{ detailData.difficulty_level || '标准适应度' }}</span>
          </div>
          <div class="grid-item">
            <span class="grid-label">当前全班已交人数</span>
            <span class="grid-val">{{ detailData.submission_count || 0 }} 人</span>
          </div>
        </div>

        <!-- 如果已有预评 AI 反馈 -->
        <div v-if="detailData.ai_feedback" class="detail-ai-section">
          <div class="section-badge"><el-icon><MagicStick /></el-icon> AI 智导预估反馈</div>
          <div class="feedback-markdown">{{ detailData.ai_feedback }}</div>
        </div>
      </div>
      <template #footer>
        <el-button type="primary" @click="emit('update:detailVisible', false)">我知道了</el-button>
      </template>
    </el-dialog>

    <!-- 2. AI 维度评分与教师反馈弹窗 -->
    <el-dialog
      :model-value="gradeVisible"
      @update:model-value="emit('update:gradeVisible', $event)"
      title="🏆 AI 维度评分与作业反馈报告"
      width="640px"
      class="apricot-dialog"
    >
      <div v-if="gradeData" class="dialog-content">
        <!-- 顶部亮橘色雷达/得分徽章 -->
        <div class="grade-score-banner">
          <div class="banner-label">综评考评得分</div>
          <div class="banner-num">
            <span class="score-main">{{ gradeData.score ?? gradeData.ai_score ?? '-' }}</span>
            <span class="score-sub">/ {{ gradeData.total_score }}</span>
          </div>
          <el-progress
            :percentage="gradeData.score != null ? Math.round((gradeData.score / gradeData.total_score) * 100) : 0"
            :color="(gradeData.score ?? 0) >= gradeData.total_score * 0.6 ? '#00C49F' : '#FF5252'"
            :stroke-width="12"
            style="width: 80%; margin: 12px auto 0"
          />
          <div class="banner-tags">
            <span v-if="gradeData.ai_feedback" class="tag-ai">
              <el-icon><MagicStick /></el-icon> AI 苏格拉底诊断点评
            </span>
            <span v-if="hasTeacherGrade" class="tag-teacher">
              <el-icon><EditPen /></el-icon> 导师人工定阅
            </span>
          </div>
        </div>

        <!-- AI 批改细则 -->
        <div v-if="gradeData.ai_feedback" class="grade-feedback-section">
          <h4 class="section-title ai-title"><el-icon><MagicStick /></el-icon> AI 逐项维度审查点评</h4>
          <div class="feedback-box ai-box">
            {{ gradeData.ai_feedback }}
          </div>
          <div v-if="gradeData.ai_score != null" class="ai-suggest-score">
            AI 算法预评建议得分：<strong>{{ gradeData.ai_score }}</strong> 分
          </div>
        </div>

        <!-- 教师导师评语 -->
        <div v-if="hasTeacherGrade" class="grade-feedback-section">
          <h4 class="section-title teacher-title"><el-icon><EditPen /></el-icon> 导师精批反馈</h4>
          <div class="feedback-box teacher-box">
            {{ teacherFeedback }}
          </div>
        </div>

        <div v-if="!gradeData.ai_feedback && !hasTeacherGrade" class="empty-state">
          <p>作业还在深入评估中，稍后可再次进入查阅...</p>
        </div>

        <div class="submit-time">
          首次或最终提交时间：{{ gradeData.submitted_at ? new Date(gradeData.submitted_at).toLocaleString('zh-CN') : '-' }}
        </div>
      </div>
      <template #footer>
        <el-button type="primary" @click="emit('update:gradeVisible', false)">确认收悉</el-button>
      </template>
    </el-dialog>

    <!-- 3. 作业在线答题 / 附件文本提交弹窗 -->
    <el-dialog
      :model-value="submitVisible"
      @update:model-value="emit('update:submitVisible', $event)"
      :title="quizMode ? `✨ 在线演练答题：${selectedAssignment?.title}` : `📤 提交作业与多模态作品：${selectedAssignment?.title}`"
      :width="quizMode ? '820px' : '620px'"
      :close-on-click-modal="false"
      class="apricot-dialog"
    >
      <!-- 非题库：传统文本与文件上传 -->
      <div v-if="!quizMode" class="text-submit-area">
        <label class="area-label">作业正文文本 / Code 思考笔记</label>
        <el-input
          v-model="submitContentLocal"
          type="textarea"
          :rows="6"
          placeholder="在此直接填写作业答案、算法伪代码、多媒体创意描述等，AI 引擎将自动提取分析..."
        />
        <div class="file-upload-wrapper">
          <label class="area-label">上传多模态作业附件作品 (可选项，支持与文字一同提交)</label>
          <FileUpload
            :key="selectedAssignment?.id"
            file-type="submission"
            :related-id="selectedAssignment?.id"
            tip="支持 PDF、Word 文档、原画设定图片、代码压缩包，单文件上限 20MB"
            @uploaded="(f) => emit('file-uploaded', f)"
            @removed="(id: number) => emit('file-removed', id)"
          />
        </div>
      </div>

      <!-- 题库答题模式：结构化答题及答题结果对比 -->
      <div v-else class="quiz-submit-area">
        <!-- 如果已作答完成，显示得分卡片 -->
        <div v-if="quizSubmitted && quizResult" class="quiz-completed-card">
          <div class="result-banner">
            <el-icon :size="48" :color="quizResult.correct_count >= quizResult.total_questions * 0.6 ? '#00C49F' : '#FFB03A'">
              <CircleCheck />
            </el-icon>
            <h2>在线自适应测评已完成！</h2>
            <p>共 {{ quizResult.total_questions }} 道题 · 正确命中 {{ quizResult.correct_count }} 道</p>
            <div class="final-score-pill">
              得分：<span>{{ quizResult.score }}</span> / {{ quizResult.total_score }} 分
            </div>
          </div>

          <div class="result-details-list">
            <div v-for="(r, idx) in quizResult.details" :key="idx" class="detail-row" :class="r.is_correct ? 'is-pass' : 'is-error'">
              <span class="q-tag" :class="r.is_correct ? 'tag-pass' : 'tag-error'">
                第 {{ r.question_index + 1 }} 题 {{ r.is_correct ? '解答正确 ✓' : '解答偏差 ✕' }}
              </span>
              <span v-if="!r.is_correct" class="q-correct-ans">
                正确参考答案：<strong>{{ r.correct_answer }}</strong>
              </span>
            </div>
          </div>

          <div style="text-align: center; margin-top: 24px">
            <el-button type="primary" size="large" @click="emit('update:submitVisible', false)">完成测评并退出</el-button>
          </div>
        </div>

        <!-- 正常题目逐题作答界面 -->
        <div v-else class="quiz-questions-list">
          <div
            v-for="(q, idx) in (selectedAssignment?.questions || [])"
            :key="idx"
            class="quiz-q-card"
          >
            <div class="q-header">
              <span class="q-type-pill">{{ questionTypeMap[q.type || ''] || q.type }}</span>
              <span class="q-index">第 {{ idx + 1 }} 题</span>
              <span v-if="q.knowledge_point" class="q-kp">✦ {{ q.knowledge_point }}</span>
            </div>

            <div class="q-content"><MdRender :content="q.question || ''" /></div>

            <!-- 单选 -->
            <div v-if="q.type === 'single_choice'" class="q-options">
              <div
                v-for="opt in q.options" :key="opt"
                :class="['q-opt-item', { active: isOptionSelected(idx, opt) }]"
                @click="emit('answer-change', idx, optionLetter(opt))"
              >
                <span class="opt-badge">{{ optionLetter(opt) }}</span>
                <span>{{ opt.replace(/^[A-Za-z][.、.：:\s]\s*/, '') }}</span>
              </div>
            </div>

            <!-- 多选 -->
            <div v-else-if="q.type === 'multi_choice'" class="q-options">
              <div class="multi-tip">注：本题为多选考核，需全对才能得分</div>
              <div
                v-for="opt in q.options" :key="opt"
                :class="['q-opt-item', { active: isOptionSelected(idx, opt) }]"
                @click="emit('toggle-multi', idx, opt)"
              >
                <span class="opt-badge multi-badge">{{ optionLetter(opt) }}</span>
                <span>{{ opt }}</span>
              </div>
            </div>

            <!-- 判断 -->
            <div v-else-if="q.type === 'true_false'" class="q-options">
              <div
                v-for="opt in ['A. 正确 (True)', 'B. 错误 (False)']" :key="opt"
                :class="['q-opt-item', { active: isOptionSelected(idx, opt) }]"
                @click="emit('answer-change', idx, optionLetter(opt))"
              >
                <span class="opt-badge">{{ optionLetter(opt) }}</span>
                <span>{{ opt.replace(/^[A-Za-z][.、.：:\s]\s*/, '') }}</span>
              </div>
            </div>

            <!-- 填空或简答 -->
            <div v-else class="q-text-input">
              <el-input
                :model-value="getAnswerString(idx)"
                @update:model-value="(val: string) => emit('answer-change', idx, val)"
                :type="q.type === 'short_answer' ? 'textarea' : 'text'"
                :rows="3"
                placeholder="直接键入你的解题思路或最终答案数值..."
              />
            </div>
          </div>

          <div class="quiz-submit-bar">
            <el-button type="primary" size="large" :loading="submitting" @click="emit('submit-quiz')" class="btn-submit-all">
              <el-icon><Check /></el-icon> 确认全部解答 · 提交 AI 实时阅评
            </el-button>
          </div>
        </div>
      </div>

      <template #footer v-if="!quizMode && !quizSubmitted">
        <el-button @click="emit('update:submitVisible', false)">暂存取消</el-button>
        <el-button type="primary" :loading="submitting" @click="emit('submit-text')">确认并马上提交作业</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped lang="scss">
.dialog-content {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.detail-title {
  font-size: 18px;
  font-weight: 700;
  color: var(--text-main, #2C241B);
  margin: 0;
}

.detail-desc {
  font-size: 14px;
  color: var(--text-regular, #594D41);
  line-height: 1.6;
  margin: 0;
}

.detail-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12px;
  background: var(--bg-canvas, #FFFBF7);
  padding: 16px;
  border-radius: 14px;
  border: 1px solid var(--border-glass, rgba(255, 176, 58, 0.22));

  .grid-item {
    display: flex;
    flex-direction: column;
    gap: 4px;

    .grid-label {
      font-size: 12px;
      color: var(--text-muted, #968A7C);
    }
    .grid-val {
      font-size: 15px;
      font-weight: 600;
      color: var(--text-main, #2C241B);
    }
    .highlight-score {
      color: var(--color-primary, #FF8A00);
      font-weight: 800;
    }
  }
}

.detail-ai-section {
  background: linear-gradient(135deg, #FFF3E6, #FFE6CC);
  padding: 14px 16px;
  border-radius: 14px;
  border: 1px solid rgba(255, 138, 0, 0.3);

  .section-badge {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 13px;
    font-weight: 700;
    color: var(--color-primary-dark, #E66A00);
    margin-bottom: 8px;
  }
  .feedback-markdown {
    font-size: 13px;
    line-height: 1.6;
    color: var(--text-main, #2C241B);
  }
}

/* 批阅结果横幅 */
.grade-score-banner {
  background: radial-gradient(circle at top right, rgba(255, 176, 58, 0.15) 0%, rgba(255, 255, 255, 0.9) 70%);
  border: 1px solid var(--border-glass, rgba(255, 176, 58, 0.25));
  border-radius: 20px;
  padding: 24px;
  text-align: center;

  .banner-label {
    font-size: 13px;
    color: var(--text-muted, #968A7C);
    margin-bottom: 8px;
  }
  .banner-num {
    .score-main {
      font-size: 46px;
      font-weight: 800;
      color: var(--color-primary, #FF8A00);
    }
    .score-sub {
      font-size: 18px;
      color: var(--text-muted, #968A7C);
    }
  }
  .banner-tags {
    margin-top: 14px;
    display: flex;
    justify-content: center;
    gap: 8px;

    span {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      padding: 4px 12px;
      border-radius: 99px;
      font-size: 12px;
      font-weight: 600;
    }
    .tag-ai {
      background: var(--color-primary-tint, #FFF3E6);
      color: var(--color-primary-dark, #E66A00);
    }
    .tag-teacher {
      background: #E6F8F3;
      color: #008B70;
    }
  }
}

.grade-feedback-section {
  .section-title {
    font-size: 15px;
    font-weight: 700;
    display: flex;
    align-items: center;
    gap: 6px;
    margin: 0 0 8px;
  }
  .ai-title { color: var(--color-primary, #FF8A00); }
  .teacher-title { color: #5B8FF9; }

  .feedback-box {
    padding: 16px;
    border-radius: 14px;
    font-size: 14px;
    line-height: 1.65;
  }
  .ai-box {
    background: #FFFBF7;
    border: 1px solid rgba(255, 176, 58, 0.25);
    color: var(--text-main, #2C241B);
  }
  .teacher-box {
    background: #F0F6FF;
    border: 1px solid rgba(91, 143, 249, 0.3);
    color: #1A3C7A;
  }
}

.submit-time {
  text-align: right;
  font-size: 12px;
  color: var(--text-muted, #968A7C);
}

/* 在线测评界面 */
.quiz-questions-list {
  max-height: 62vh;
  overflow-y: auto;
  padding-right: 8px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.quiz-q-card {
  background: #ffffff;
  border: 1px solid var(--border-glass, rgba(255, 176, 58, 0.22));
  border-radius: 16px;
  padding: 18px;

  .q-header {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 12px;

    .q-type-pill {
      background: var(--color-primary-tint, #FFF3E6);
      color: var(--color-primary-dark, #E66A00);
      padding: 2px 10px;
      border-radius: 6px;
      font-size: 12px;
      font-weight: 700;
    }
    .q-index {
      font-size: 14px;
      font-weight: 700;
      color: var(--text-main, #2C241B);
    }
    .q-kp {
      font-size: 12px;
      color: var(--text-muted, #968A7C);
      margin-left: auto;
    }
  }

  .q-content {
    font-size: 15px;
    line-height: 1.6;
    color: var(--text-main, #2C241B);
    margin-bottom: 14px;
  }
}

.q-options {
  display: flex;
  flex-direction: column;
  gap: 8px;

  .multi-tip {
    font-size: 12px;
    color: var(--color-warning, #FFB03A);
    margin-bottom: 4px;
  }
  .q-opt-item {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 12px 16px;
    border: 1.5px solid var(--border-subtle, rgba(235, 225, 215, 0.8));
    border-radius: 12px;
    cursor: pointer;
    transition: all 0.2s ease;

    &:hover {
      border-color: var(--color-primary, #FF8A00);
      background: var(--color-primary-tint, #FFF3E6);
    }

    &.active {
      border-color: var(--color-primary, #FF8A00);
      background: var(--color-primary-tint, #FFF3E6);
      box-shadow: 0 0 8px var(--color-primary-glow, rgba(255, 138, 0, 0.2));

      .opt-badge {
        background: var(--color-primary, #FF8A00) !important;
        color: #ffffff !important;
      }
    }

    .opt-badge {
      width: 26px;
      height: 26px;
      border-radius: 50%;
      background: #F4EFEA;
      color: var(--text-regular, #594D41);
      font-size: 13px;
      font-weight: 700;
      display: flex;
      align-items: center;
      justify-content: center;
    }
  }
}

.quiz-submit-bar {
  text-align: center;
  padding: 16px 0;

  .btn-submit-all {
    width: 100%;
    max-width: 360px;
    height: 46px;
    border-radius: 14px;
    font-size: 15px;
    font-weight: 700;
  }
}

.area-label {
  display: block;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-main, #2C241B);
  margin-bottom: 8px;
}

.file-upload-wrapper {
  margin-top: 18px;
}
</style>
