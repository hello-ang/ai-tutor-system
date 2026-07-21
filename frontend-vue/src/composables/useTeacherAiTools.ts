import { ref, reactive } from 'vue'
import api from '@/utils/api'
import { ElMessage } from 'element-plus'
import type { ClassInfo, Course, LessonPlan } from '@/types/api'

export interface ReportHistoryItem {
  id: number
  created_at: string
  title?: string
  report_content?: string
  report_type?: string
}

export interface InspirationTag {
  label: string
  topic: string
  objectives: string
}

export function useTeacherAiTools() {
  const classes = ref<ClassInfo[]>([])
  const courses = ref<Course[]>([])
  const loadingClasses = ref(false)

  // ==================== AI 教案生成部分 ====================
  const lessonLoading = ref(false)
  const generatedLesson = ref('')
  const lessonHistory = ref<LessonPlan[]>([])
  const lessonHistoryLoading = ref(false)

  const lessonForm = reactive({
    classId: null as number | null,
    courseId: null as number | null,
    topic: '',
    objectives: '',
  })

  const inspirationTags: InspirationTag[] = [
    {
      label: '✨ Transformer 自注意力架构与原理',
      topic: '大语言模型的核心：Transformer 编码器与自注意力计算机制导论',
      objectives: '1. 掌握 Scaled Dot-Product Attention 数学公式与计算流\n2. 理解 Multi-Head Attention 多头机制的并列表征能力\n3. 能够独立完成简易 Self-Attention 矩阵张量推导'
    },
    {
      label: '🎨 计算机视觉与 CNN 特征提取',
      topic: '深度卷积神经网络在图像分类与目标检测中的核心原理及实践',
      objectives: '1. 掌握二维卷积核、池化层与感受野计算推导\n2. 理解 ResNet 残差连接解决深层梯度消失问题的机制\n3. 完成基于 PyTorch 的基础图像分类模型训练搭建'
    },
    {
      label: '🛠️ 强化学习 Q-Learning 核心机制',
      topic: '强化学习马尔可夫决策过程 (MDP) 与 Q-Learning 价值迭代算法基础',
      objectives: '1. 掌握贝尔曼最优方程与状态-动作价值函数定义\n2. 理解 Epsilon-Greedy 探索与利用权衡策略\n3. 能够使用 Python/Gym 编写简易强化学习智能体'
    },
    {
      label: '🚀 大模型微调与 RAG 落地应用',
      topic: '预训练大语言模型 LoRA 高效微调与检索增强生成 (RAG) 工业流程导论',
      objectives: '1. 掌握 LoRA 低秩适应微调原理与显存优化技巧\n2. 建立向量数据库 Embedding 检索与 prompt 组装工程规范\n3. 能够阐述大模型领域专精能力调优的工程实战流程'
    }
  ]

  // ==================== AI 学情图谱部分 ====================
  const analyzing = ref(false)
  const selectedAnalysisClassId = ref<number | null>(null)
  const analysisResult = ref('')
  const reportHistory = ref<ReportHistoryItem[]>([])
  const reportHistoryLoading = ref(false)

  const analysisDimensions = reactive({
    knowledge: true,
    errorBreakdown: true,
    teachingStrategy: true,
    studentWarning: true
  })

  // 1. 加载基础数据（班级列表）
  async function loadInitialData() {
    loadingClasses.value = true
    try {
      const res = await api.get<ClassInfo[]>('/classes/')
      classes.value = res || []
    } catch {
      ElMessage.error('获取班级列表失败')
    } finally {
      loadingClasses.value = false
    }
  }

  // 根据班级加载相关课程
  async function loadCoursesByClass(classId: number | null) {
    lessonForm.classId = classId
    lessonForm.courseId = null
    courses.value = []
    if (classId) {
      try {
        const res = await api.get<Course[]>('/courses/')
        const allCourses = res || []
        courses.value = allCourses.filter((c: Course) => c.class_id === classId)
      } catch {
        courses.value = []
      }
    }
  }

  // 选择预设胶囊
  function applyInspiration(tag: InspirationTag) {
    lessonForm.topic = tag.topic
    lessonForm.objectives = tag.objectives
    ElMessage.success(`已应用预设：${tag.label}`)
  }

  // 2. 生成 AI 教案
  async function generateLesson() {
    if (!lessonForm.topic.trim()) {
      ElMessage.warning('请先填写教案主题')
      return
    }
    lessonLoading.value = true
    try {
      const selectedClass = classes.value.find((c: ClassInfo) => c.id === lessonForm.classId)
      const selectedCourse = courses.value.find((c: Course) => c.id === lessonForm.courseId)

      const res = await api.post<{ success: boolean; message: string; data: { lesson: string } }>('/teacher-tools/generate-lesson', {
        topic: lessonForm.topic,
        objectives: lessonForm.objectives,
        class_id: lessonForm.classId,
        class_name: selectedClass?.class_name || '',
        course_name: selectedCourse?.course_name || '',
        subject: selectedClass?.subject || '人工智能与深度学习工程',
        grade_level: selectedClass?.grade_level || '大学本科',
      })
      const data = res.data
      generatedLesson.value = data.lesson || '暂无生成内容'
      ElMessage.success('🎉 AI 教案生成成功并已自动入库！')
    } catch {
      ElMessage.error('教案生成失败，请稍后重试')
    } finally {
      lessonLoading.value = false
    }
  }

  // 加载教案历史
  async function loadLessonHistory() {
    lessonHistoryLoading.value = true
    try {
      const res = await api.get<{ success: boolean; data: LessonPlan[] }>('/teacher-tools/history/lessons', {
        params: { class_id: lessonForm.classId },
      })
      lessonHistory.value = res.data || []
    } catch {
      lessonHistory.value = []
    } finally {
      lessonHistoryLoading.value = false
    }
  }

  // 3. 生成 AI 学情诊断
  async function generateClassAnalysis() {
    analyzing.value = true
    analysisResult.value = ''
    try {
      const res = await api.post<{ success: boolean; message: string; data: { analysis: string } }>('/teacher-tools/analyze-class', {
        class_id: selectedAnalysisClassId.value,
        dimensions: {
          knowledge: analysisDimensions.knowledge,
          error_breakdown: analysisDimensions.errorBreakdown,
          teaching_strategy: analysisDimensions.teachingStrategy,
          student_warning: analysisDimensions.studentWarning
        }
      })
      const data = res.data
      analysisResult.value = data.analysis || '暂无分析内容'
      ElMessage.success('🌟 学情全息图谱诊断完成并保存！')
    } catch {
      ElMessage.error('学情诊断失败，请稍后重试')
    } finally {
      analyzing.value = false
    }
  }

  // 加载诊断历史
  async function loadReportHistory() {
    reportHistoryLoading.value = true
    try {
      const res = await api.get<{ success: boolean; data: ReportHistoryItem[] }>('/teacher-tools/history/reports', {
        params: { class_id: selectedAnalysisClassId.value, report_type: 'class_analysis' },
      })
      reportHistory.value = res.data || []
    } catch {
      reportHistory.value = []
    } finally {
      reportHistoryLoading.value = false
    }
  }

  return {
    classes,
    courses,
    loadingClasses,
    lessonLoading,
    generatedLesson,
    lessonHistory,
    lessonHistoryLoading,
    lessonForm,
    inspirationTags,
    analyzing,
    selectedAnalysisClassId,
    analysisResult,
    reportHistory,
    reportHistoryLoading,
    analysisDimensions,
    loadInitialData,
    loadCoursesByClass,
    applyInspiration,
    generateLesson,
    loadLessonHistory,
    generateClassAnalysis,
    loadReportHistory,
  }
}
