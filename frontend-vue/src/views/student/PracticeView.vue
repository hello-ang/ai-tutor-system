<script setup lang="ts">
import { onMounted } from 'vue'
import { usePracticeData } from '@/composables/usePracticeData'
import MdRender from '@/components/MdRender.vue'
import {
  MagicStick, Collection, Warning, Reading, Check, ArrowRight,
  RefreshRight, DataAnalysis, Loading, Setting
} from '@element-plus/icons-vue'

const {
  phase,
  practiceMode,
  selectedSubject,
  difficulty,
  questionCount,
  analysis,
  analysisLoading,
  questions,
  currentIndex,
  answers,
  showResult,
  correctCount,
  subjects,
  classesLoading,
  currentQuestion,
  loadMyClasses,
  loadAnalysis,
  questionTypeMap,
  optionLetter,
  isOptionSelected,
  isCorrectOption,
  toggleMultiChoice,
  startPractice,
  submitAnswer,
  nextQuestion,
  restart,
  isAnswerCorrect
} = usePracticeData()

onMounted(() => {
  loadAnalysis()
  loadMyClasses()
})

function masteryColor(rate: number): string {
  if (rate >= 80) return '#00C49F'
  if (rate >= 50) return '#FF8A00'
  return '#FF5252'
}
</script>

<template>
  <div class="practice-view-container">
    <!-- ===== 选择配置阶段 (select) ===== -->
    <template v-if="phase === 'select'">
      <div class="page-banner">
        <div class="banner-info">
          <div class="tag-pill"><el-icon><MagicStick /></el-icon> AI 智导测评练习引擎</div>
          <h1 class="page-title">自适应训练与 <span class="accent-orange">专项提升</span></h1>
          <p class="page-subtitle">根据你的课堂学情与近期错题分布，自适应抽取演练习题并实时进行推导点拨。</p>
        </div>
      </div>

      <!-- 薄弱知识点透视分析 -->
      <div v-if="analysis" v-loading="analysisLoading" class="analysis-bento-card">
        <div class="analysis-header">
          <el-icon class="icon"><DataAnalysis /></el-icon>
          <h3>学情雷达与薄弱领域扫视</h3>
        </div>

        <div class="stat-boxes">
          <div class="stat-item is-danger">
            <span class="num">{{ analysis.weak_points?.filter(w => w.status === '薄弱').length || 0 }}</span>
            <span class="lbl">极待攻克 (薄弱)</span>
          </div>
          <div class="stat-item is-warning">
            <span class="num">{{ analysis.weak_points?.filter(w => w.status === '需巩固').length || 0 }}</span>
            <span class="lbl">建议复盘 (需巩固)</span>
          </div>
          <div class="stat-item is-muted">
            <span class="num">{{ analysis.recent_wrong?.length || 0 }}</span>
            <span class="lbl">未掌握错题总数</span>
          </div>
        </div>

        <div v-if="analysis.weak_points?.length" class="weak-list-box">
          <h4 class="list-title">急需巩固知识点 Top 5</h4>
          <div v-for="(wp, idx) in analysis.weak_points.slice(0, 5)" :key="idx" class="weak-row">
            <span class="rank-badge" :class="'top-' + idx">{{ idx + 1 }}</span>
            <span class="wp-name">{{ wp.knowledge_point }}</span>
            <span class="wp-status" :class="wp.status === '薄弱' ? 'status-red' : 'status-orange'">{{ wp.status }}</span>
            <div class="progress-bar">
              <div class="bar-fill" :style="{ width: wp.mastery_rate + '%', backgroundColor: masteryColor(wp.mastery_rate) }"></div>
            </div>
            <span class="rate-text">{{ wp.mastery_rate }}%</span>
          </div>
        </div>
      </div>

      <!-- 练习配置控制面板 -->
      <div class="config-bento-card">
        <div class="card-header">
          <el-icon class="icon"><Setting /></el-icon>
          <h3>定制练习维度与抽查参数</h3>
        </div>

        <div class="config-form">
          <div class="form-row">
            <label class="row-label">训练模式选择</label>
            <div class="mode-pills">
              <button
                type="button"
                :class="['mode-pill', { active: practiceMode === 'smart' }]"
                @click="practiceMode = 'smart'"
              >
                <el-icon><MagicStick /></el-icon>
                <span>智能推导匹配</span>
              </button>
              <button
                type="button"
                :class="['mode-pill', { active: practiceMode === 'subject' }]"
                @click="practiceMode = 'subject'"
              >
                <el-icon><Collection /></el-icon>
                <span>学科专项突围</span>
              </button>
              <button
                type="button"
                :class="['mode-pill', { active: practiceMode === 'wrong' }]"
                @click="practiceMode = 'wrong'"
              >
                <el-icon><Warning /></el-icon>
                <span>近期错题重演</span>
              </button>
            </div>
          </div>

          <div v-if="practiceMode === 'subject'" class="form-row">
            <label class="row-label">选定具体课程与学科</label>
            <el-select
              v-model="selectedSubject"
              placeholder="选择指定班级课程学科"
              style="width: 280px"
              :loading="classesLoading"
            >
              <el-option v-for="s in subjects" :key="s" :label="s" :value="s" />
            </el-select>
          </div>

          <div v-if="practiceMode !== 'wrong'" class="form-row">
            <label class="row-label">题库难度进阶</label>
            <div class="diff-pills">
              <button
                v-for="d in ['easy', 'medium', 'hard']"
                :key="d"
                type="button"
                :class="['diff-pill', { active: difficulty === d }]"
                @click="difficulty = d"
              >
                {{ d === 'easy' ? '基础适应' : d === 'medium' ? '中阶训练' : '高阶挑战' }}
              </button>
            </div>
          </div>

          <div class="form-row">
            <label class="row-label">单轮抽查题数</label>
            <el-input-number v-model="questionCount" :min="3" :max="15" size="large" />
          </div>

          <div class="form-actions">
            <button type="button" class="btn-start-practice" @click="startPractice">
              <el-icon><Reading /></el-icon>
              <span>立即开启专属自适应特训</span>
            </button>
          </div>
        </div>
      </div>
    </template>

    <!-- ===== 加载生成阶段 (loading) ===== -->
    <div v-else-if="phase === 'loading'" class="loading-panel">
      <el-icon class="is-loading loading-icon"><Loading /></el-icon>
      <h2>AI 正在为你的近期学情推算最优习题图谱...</h2>
      <p>自动匹配你最需要的考点组合与易错变式</p>
    </div>

    <!-- ===== 作答阶段 (practicing) ===== -->
    <template v-else-if="phase === 'practicing' && currentQuestion">
      <div class="practicing-header-bar">
        <div class="header-left">
          <span class="type-badge">{{ questionTypeMap(currentQuestion.type) }}</span>
          <span class="q-progress">第 {{ currentIndex + 1 }} / {{ questions.length }} 题</span>
          <span v-if="currentQuestion.knowledge_point" class="kp-badge">✦ {{ currentQuestion.knowledge_point }}</span>
        </div>

        <div class="header-right">
          <span class="correct-pill">当前正确 {{ correctCount }}</span>
          <el-progress
            :percentage="Math.round(((currentIndex + 1) / questions.length) * 100)"
            :stroke-width="10"
            color="#FF8A00"
            style="width: 140px"
          />
        </div>
      </div>

      <div class="practice-q-card">
        <div class="q-content"><MdRender :content="currentQuestion.question" /></div>

        <!-- 单选 -->
        <div v-if="currentQuestion.type === 'single_choice' || currentQuestion.type === 'true_false'" class="q-options">
          <div
            v-for="opt in (currentQuestion.options || (currentQuestion.type === 'true_false' ? ['A. 正确', 'B. 错误'] : []))"
            :key="opt"
            :class="['opt-item', {
              selected: isOptionSelected(currentIndex, opt),
              isRight: showResult[currentIndex] && isCorrectOption(currentQuestion, opt),
              isWrong: showResult[currentIndex] && isOptionSelected(currentIndex, opt) && !isCorrectOption(currentQuestion, opt)
            }]"
            @click="!showResult[currentIndex] && (answers[currentIndex] = optionLetter(opt))"
          >
            <span class="opt-letter">{{ optionLetter(opt) }}</span>
            <span class="opt-text">{{ opt.replace(/^[A-Za-z][.、.：:\s]\s*/, '') }}</span>
          </div>
        </div>

        <!-- 多选 -->
        <div v-else-if="currentQuestion.type === 'multi_choice'" class="q-options">
          <div
            v-for="opt in (currentQuestion.options || [])"
            :key="opt"
            :class="['opt-item', {
              selected: isOptionSelected(currentIndex, opt),
              isRight: showResult[currentIndex] && isCorrectOption(currentQuestion, opt),
              isWrong: showResult[currentIndex] && isOptionSelected(currentIndex, opt) && !isCorrectOption(currentQuestion, opt)
            }]"
            @click="!showResult[currentIndex] && toggleMultiChoice(currentIndex, opt)"
          >
            <span class="opt-letter multi">{{ optionLetter(opt) }}</span>
            <span class="opt-text">{{ opt }}</span>
          </div>
        </div>

        <!-- 填空或简答 -->
        <div v-else class="text-input-row">
          <el-input
            :model-value="(answers[currentIndex] as string) || ''"
            @update:model-value="(val: string) => (answers[currentIndex] = val)"
            :type="currentQuestion.type === 'short_answer' ? 'textarea' : 'text'"
            :rows="3"
            placeholder="填写作答内容..."
            :disabled="!!showResult[currentIndex]"
          />
          <div v-if="showResult[currentIndex]" class="ref-box">
            <span>参考标准答案：<strong>{{ currentQuestion.answer }}</strong></span>
          </div>
        </div>

        <!-- 详细解析 -->
        <div v-if="showResult[currentIndex] && currentQuestion.explanation" class="explanation-box">
          <h4 class="exp-title"><el-icon><MagicStick /></el-icon> AI 考点提示与解析</h4>
          <div class="exp-content"><MdRender :content="currentQuestion.explanation" /></div>
        </div>

        <!-- 操作条 -->
        <div class="q-action-bar">
          <button
            v-if="!showResult[currentIndex]"
            type="button"
            class="btn-submit-ans"
            @click="submitAnswer"
          >
            <el-icon><Check /></el-icon> 提交这道题，核对答案
          </button>
          <button
            v-else
            type="button"
            class="btn-next-ans"
            @click="nextQuestion"
          >
            <span>{{ currentIndex < questions.length - 1 ? '继续挑战下一题' : '完成测评 · 查看结果分析' }}</span>
            <el-icon><ArrowRight /></el-icon>
          </button>
        </div>
      </div>
    </template>

    <!-- ===== 结果总结报告阶段 (result) ===== -->
    <template v-else-if="phase === 'result'">
      <div class="result-summary-card">
        <div class="banner-badge">
          <el-icon :size="56" :color="correctCount >= questions.length * 0.6 ? '#00C49F' : '#FF8A00'"><Check /></el-icon>
          <h2>自适应特训本轮达成！</h2>
          <p>共解答 {{ questions.length }} 题 · 正确攻破 <strong>{{ correctCount }}</strong> 题</p>
          <div class="rate-pill">命中准确率：<span>{{ Math.round((correctCount / questions.length) * 100) }}%</span></div>
        </div>

        <div class="result-items-list">
          <div v-for="(q, idx) in questions" :key="idx" class="result-row" :class="isAnswerCorrect(idx) ? 'is-pass' : 'is-error'">
            <span class="row-idx">第 {{ idx + 1 }} 题</span>
            <span class="row-kp">{{ q.knowledge_point || '基础适应题' }}</span>
            <span class="row-status">{{ isAnswerCorrect(idx) ? '解答正确 ✓' : '需要复盘 ✕' }}</span>
          </div>
        </div>

        <div class="result-action-btns">
          <button type="button" class="btn-retry" @click="restart">
            <el-icon><RefreshRight /></el-icon> 再来新的一轮抽检
          </button>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped lang="scss">
.practice-view-container {
  display: flex;
  flex-direction: column;
  gap: clamp(20px, 3.2vh, 28px);
  padding: clamp(16px, 3vw, 36px);
  max-width: 1320px;
  margin: 0 auto;
  width: 100%;
}

.page-banner {
  .tag-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 5px 14px;
    background: var(--color-primary-tint, #FFF3E6);
    color: var(--color-primary-dark, #E66A00);
    border: 1px solid rgba(255, 138, 0, 0.28);
    border-radius: 99px;
    font-size: 12px;
    font-weight: 700;
    margin-bottom: 12px;
  }
  .page-title {
    font-size: clamp(24px, 2.6vw, 34px);
    font-weight: 800;
    color: var(--text-main, #2C241B);
    margin: 0 0 8px;
    .accent-orange { color: var(--color-primary, #FF8A00); }
  }
  .page-subtitle {
    font-size: 14px;
    color: var(--text-regular, #594D41);
    margin: 0;
  }
}

.analysis-bento-card, .config-bento-card, .practice-q-card, .result-summary-card {
  background: var(--bg-surface-glass, rgba(255, 255, 255, 0.85));
  backdrop-filter: blur(20px);
  border: 1px solid var(--border-glass, rgba(255, 176, 58, 0.22));
  border-radius: var(--radius-lg, 20px);
  padding: clamp(18px, 2.4vw, 28px);
  box-shadow: var(--shadow-bento);
}

.analysis-header, .card-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 18px;
  .icon { font-size: 20px; color: var(--color-primary, #FF8A00); }
  h3 { font-size: 18px; font-weight: 700; margin: 0; color: var(--text-main, #2C241B); }
}

.stat-boxes {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
  margin-bottom: 20px;

  .stat-item {
    background: var(--bg-canvas, #FFFBF7);
    padding: 16px;
    border-radius: 14px;
    text-align: center;
    border: 1px solid rgba(255, 176, 58, 0.15);

    .num { font-size: 28px; font-weight: 800; display: block; }
    .lbl { font-size: 13px; color: var(--text-muted, #968A7C); }

    &.is-danger .num { color: #FF5252; }
    &.is-warning .num { color: #FF8A00; }
    &.is-muted .num { color: #968A7C; }
  }
}

.weak-list-box {
  .list-title { font-size: 14px; font-weight: 700; margin: 0 0 12px; }
  .weak-row {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 10px 0;
    border-bottom: 1px dashed rgba(235, 225, 215, 0.8);
    font-size: 14px;

    .rank-badge {
      width: 24px;
      height: 24px;
      border-radius: 6px;
      background: #F4EFEA;
      display: flex;
      align-items: center;
      justify-content: center;
      font-weight: 700;
      font-size: 12px;
      &.top-0 { background: #FF5252; color: #fff; }
      &.top-1 { background: #FF8A00; color: #fff; }
    }
    .wp-name { flex: 1; font-weight: 600; }
    .progress-bar { width: 120px; height: 6px; background: #EAE3DA; border-radius: 99px; overflow: hidden; }
    .bar-fill { height: 100%; border-radius: 99px; }
  }
}

.config-form {
  display: flex;
  flex-direction: column;
  gap: 20px;

  .form-row {
    display: flex;
    flex-direction: column;
    gap: 8px;
    .row-label { font-size: 14px; font-weight: 700; color: var(--text-main, #2C241B); }
  }
}

.mode-pills, .diff-pills {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;

  button {
    height: 44px;
    padding: 0 20px;
    border-radius: 14px;
    border: 1.5px solid var(--border-glass, rgba(255, 176, 58, 0.28));
    background: #ffffff;
    font-size: 14px;
    font-weight: 600;
    display: flex;
    align-items: center;
    gap: 8px;
    cursor: pointer;
    transition: all 0.2s ease;

    &:hover, &.active {
      background: var(--color-primary-tint, #FFF3E6);
      border-color: var(--color-primary, #FF8A00);
      color: var(--color-primary-dark, #E66A00);
    }
    &.active { font-weight: 700; }
  }
}

.btn-start-practice {
  width: 100%;
  max-width: 320px;
  height: 50px;
  border-radius: 16px;
  background: var(--gradient-primary, linear-gradient(135deg, #FF8A00, #FFB03A));
  border: none;
  color: #ffffff;
  font-size: 16px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  cursor: pointer;
  box-shadow: 0 6px 20px var(--color-primary-glow, rgba(255, 138, 0, 0.35));
  margin-top: 10px;

  &:hover { transform: translateY(-2px); box-shadow: 0 8px 24px rgba(255, 138, 0, 0.5); }
}

.loading-panel {
  text-align: center;
  padding: 80px 20px;
  .loading-icon { font-size: 56px; color: var(--color-primary, #FF8A00); margin-bottom: 16px; animation: spin 1.2s linear infinite; }
  h2 { font-size: 22px; color: var(--text-main, #2C241B); margin: 0 0 8px; }
  p { color: var(--text-muted, #968A7C); font-size: 14px; }
}

.practicing-header-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  background: var(--bg-surface-glass, rgba(255, 255, 255, 0.8));
  padding: 12px 20px;
  border-radius: 16px;
  border: 1px solid var(--border-glass, rgba(255, 176, 58, 0.22));

  .header-left, .header-right { display: flex; align-items: center; gap: 10px; }
  .type-badge { background: var(--color-primary-tint, #FFF3E6); color: var(--color-primary-dark, #E66A00); padding: 3px 12px; border-radius: 8px; font-weight: 700; font-size: 13px; }
  .q-progress { font-weight: 700; font-size: 15px; }
}

.opt-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 18px;
  border: 1.5px solid var(--border-subtle, rgba(235, 225, 215, 0.8));
  border-radius: 14px;
  margin-bottom: 10px;
  cursor: pointer;
  transition: all 0.2s ease;

  &:hover, &.selected { border-color: var(--color-primary, #FF8A00); background: var(--color-primary-tint, #FFF3E6); }
  &.isRight { border-color: #00C49F; background: #E6F8F3; }
  &.isWrong { border-color: #FF5252; background: #FFEBEE; }

  .opt-letter { width: 28px; height: 28px; border-radius: 50%; background: #F4EFEA; display: flex; align-items: center; justify-content: center; font-weight: 700; }
}

.q-action-bar {
  text-align: center;
  margin-top: 24px;
  button {
    height: 48px;
    padding: 0 32px;
    border-radius: 14px;
    background: var(--gradient-primary, linear-gradient(135deg, #FF8A00, #FFB03A));
    border: none;
    color: #ffffff;
    font-size: 15px;
    font-weight: 700;
    display: inline-flex;
    align-items: center;
    gap: 8px;
    cursor: pointer;
  }
}

@keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
</style>
