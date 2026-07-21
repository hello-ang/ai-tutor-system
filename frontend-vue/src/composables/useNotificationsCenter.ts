import { ref, reactive } from 'vue'
import api from '@/utils/api'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { ClassInfo, Notification, ResponseModel } from '@/types/api'

export interface NoticeTemplate {
  label: string
  title: string
  content: string
  type: string
}

export function useNotificationsCenter() {
  const classes = ref<ClassInfo[]>([])
  const loadingClasses = ref(false)

  const sendForm = reactive({
    title: '',
    content: '',
    notification_type: 'system',
    target: 'class' as 'class' | 'role',
    class_id: null as number | null,
  })

  const sentList = ref<Notification[]>([])
  const sentLoading = ref(false)
  const sending = ref(false)

  const quickTemplates: NoticeTemplate[] = [
    {
      label: '📢 紧急作业提交截止提醒',
      title: '关于【深度学习与自然语言处理】期中大作业最后截止时间的提醒',
      content: '各位同学好，本周日晚 23:59 为期中大作业的最后提交窗口。请大家及时核查模型架构代码与权重评估报告并打包上传至系统。逾期系统自动关闭通道，请抓紧最后时间！',
      type: 'assignment'
    },
    {
      label: '🗓️ 算力机房调课与排期变动',
      title: '【调课通知】人工智能算力集群与深度学习训练中心使用变动说明',
      content: '接学院通知，原定于周四下午在 302 AI 算力机房的实训课程，因 A100/H800 集群驱动维护升级，调至周五上午 10:00 在 405 智能算法实训室进行，请务必准时出席。',
      type: 'system'
    },
    {
      label: '🎉 综合实战测评成绩发布',
      title: '期中大模型微调与多模态实训评测成绩已全面上线',
      content: '各位同学，期中实训评估与代码 AI Review 综合评分已经完成发布！请登录个人学习平台查看专属多维能力雷达与导师评语。有异议请在3个工作日内反馈给助教。',
      type: 'grade'
    },
    {
      label: '⚠️ 重点错题复习指引',
      title: '近期随堂小测高频易错知识点攻克建议',
      content: '根据 AI 学情系统分析，部分同学在「Transformer 自注意力缩放公式」与「反向传播梯度流计算」题型上错误率偏高。建议在“错题攻克”模块进行变式题针对训练。',
      type: 'reminder'
    }
  ]

  async function loadClasses() {
    loadingClasses.value = true
    try {
      const res = await api.get<ClassInfo[]>('/classes/')
      classes.value = res || []
      if (classes.value.length > 0 && !sendForm.class_id) {
        const first = classes.value[0]
        if (first && first.id) sendForm.class_id = first.id
      }
    } catch {
      ElMessage.error('获取班级列表失败')
    } finally {
      loadingClasses.value = false
    }
  }

  function applyTemplate(tpl: NoticeTemplate) {
    sendForm.title = tpl.title
    sendForm.content = tpl.content
    sendForm.notification_type = tpl.type
    ElMessage.success(`已载入预设模板：${tpl.label}`)
  }

  async function loadSentList() {
    sentLoading.value = true
    try {
      const res = await api.get<ResponseModel<{ notifications: Notification[]; total: number }>>('/notifications/', { params: { limit: 50, as_sender: true } })
      sentList.value = res.data?.notifications || []
    } catch {
      sentList.value = []
    } finally {
      sentLoading.value = false
    }
  }

  async function submitNotification() {
    if (!sendForm.title.trim()) {
      ElMessage.warning('请输入通知标题')
      return
    }
    if (!sendForm.content.trim()) {
      ElMessage.warning('请输入通知内容')
      return
    }
    if (sendForm.target === 'class' && !sendForm.class_id) {
      ElMessage.warning('请选择要发送的具体班级')
      return
    }

    sending.value = true
    try {
      const formData = new FormData()
      formData.append('title', sendForm.title)
      formData.append('content', sendForm.content)
      formData.append('notification_type', sendForm.notification_type)

      if (sendForm.target === 'class' && sendForm.class_id) {
        formData.append('class_id', String(sendForm.class_id))
      } else if (sendForm.target === 'role') {
        formData.append('target_role', 'student')
      }

      await api.post('/notifications/', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      ElMessage.success('🎉 广播通知发送成功！全站已同步推送')
      sendForm.title = ''
      sendForm.content = ''
      await loadSentList()
    } catch {
      ElMessage.error('通知发送失败，请核对网络状态')
    } finally {
      sending.value = false
    }
  }

  async function deleteSentNotification(id: number) {
    try {
      await ElMessageBox.confirm('确认撤回/删除这条已发送的系统广播通知吗？删除后同学端将不再展示。', '敏感操作确认', {
        type: 'warning',
        confirmButtonText: '立即撤回',
        cancelButtonText: '取消',
      })
      await api.delete(`/notifications/${id}`).catch(() => {})
      ElMessage.success('已撤回该通知')
      sentList.value = sentList.value.filter(item => item.id !== id)
    } catch {
      // 已取消
    }
  }

  function typeLabel(type: string) {
    const map: Record<string, string> = {
      system: '系统通知',
      assignment: '作业通知',
      grade: '成绩评估',
      reminder: '学情提醒'
    }
    return map[type] || type
  }

  function typeTagColor(type: string): 'info' | 'success' | 'warning' | 'danger' {
    const map: Record<string, 'info' | 'success' | 'warning' | 'danger'> = {
      system: 'info',
      assignment: 'warning',
      grade: 'success',
      reminder: 'danger'
    }
    return map[type] || 'info'
  }

  return {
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
  }
}
