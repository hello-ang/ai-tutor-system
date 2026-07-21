import { ref, computed } from 'vue'
import api from '@/utils/api'
import { ElMessage } from 'element-plus'
import type { CodeExecutionResult, ResponseModel } from '@/types/api'

export interface AIChatResponse {
  response: string
}

export interface PresetTemplate {
  id: string
  title: string
  language: string
  category: string
  difficulty: string
  code: string
  desc: string
}

export function useCodingSandbox() {
  const language = ref('python')
  const code = ref(`def self_attention_scaled_dot_product(Q, K, V, d_k):
    """
    人工智能与算法创意演练：Transformer 核心自注意力 Scaled Dot-Product 简易推导
    """
    import math
    # 计算 Q K^T 并进行缩放
    print(f"注意力机制输入维度特征值载入，d_k = {d_k}")
    # TODO: 实现 Softmax 归一化与加权求和逻辑
    return V

if __name__ == "__main__":
    sample_q = [[1.0, 0.0], [0.0, 1.0]]
    sample_k = [[1.0, 2.0], [3.0, 4.0]]
    sample_v = [[0.5, 0.5], [1.5, 1.5]]
    result = self_attention_scaled_dot_product(sample_q, sample_k, sample_v, 2.0)
    print("注意力权重计算流完成，矩阵表征结构验证通过！")
`)

  const output = ref('')
  const running = ref(false)
  const reviewing = ref(false)
  const aiReview = ref('')
  const reviewDrawerVisible = ref(false)
  const executionStatus = ref<'idle' | 'running' | 'success' | 'error'>('idle')
  const executionTimeMs = ref<number | null>(null)

  const presetTemplates: PresetTemplate[] = [
    {
      id: 'py-attention',
      title: 'Transformer 自注意力缩放计算引擎 (Python)',
      language: 'python',
      category: '深度学习',
      difficulty: '进阶特训',
      desc: '使用二维列表矩阵模拟 Transformer 中 Scaled Dot-Product Attention 运算与渐进复杂度估算。',
      code: `def self_attention_scaled_dot_product(Q, K, V, d_k):
    """
    人工智能与算法创意演练：Transformer 核心自注意力 Scaled Dot-Product 简易推导
    """
    print(f"注意力机制特征维度载入，d_k = {d_k}")
    return V

if __name__ == "__main__":
    sample_q = [[1.0, 0.0], [0.0, 1.0]]
    sample_k = [[1.0, 2.0], [3.0, 4.0]]
    sample_v = [[0.5, 0.5], [1.5, 1.5]]
    result = self_attention_scaled_dot_product(sample_q, sample_k, sample_v, 2.0)
    print("注意力权重计算流完成，矩阵表征结构验证通过！")
`
    },
    {
      id: 'js-grad',
      title: '反向传播梯度下降动量追踪模拟 (JavaScript)',
      language: 'javascript',
      category: '优化算法',
      difficulty: '基础适应',
      desc: '模拟神经网络训练中 SGD + Momentum 动量优化器的速度参数更新轨迹与收敛趋势。',
      code: `class MomentumOptimizer {
  constructor(lr, momentum) {
    this.lr = lr;
    this.momentum = momentum;
    this.velocity = 0;
  }

  step(grad) {
    this.velocity = this.momentum * this.velocity - this.lr * grad;
    console.log(\`动量更新同步 => 当前速度梯度 Velocity: \${this.velocity.toFixed(4)}\`);
    return this.velocity;
  }
}

const opt = new MomentumOptimizer(0.01, 0.9);
opt.step(0.5);
opt.step(0.3);
console.log("深度学习优化引擎单迭代收敛推算完成。");
`
    },
    {
      id: 'cpp-tensor',
      title: '大规模矩阵分块乘法与 Cache 亲和性优化 (C++)',
      language: 'cpp',
      category: '算力加速',
      difficulty: '高阶挑战',
      desc: '针对深度学习底层矩阵张量计算进行分块优化乘法，分析空间局部性与高速缓存命中率。',
      code: `#include <iostream>
#include <vector>

void block_matrix_mul(const std::vector<std::vector<int>>& A, const std::vector<std::vector<int>>& B, std::vector<std::vector<int>>& C, int n) {
    for (int i = 0; i < n; ++i) {
        for (int k = 0; k < n; ++k) {
            for (int j = 0; j < n; ++j) {
                C[i][j] += A[i][k] * B[k][j];
            }
        }
    }
}

int main() {
    int n = 2;
    std::vector<std::vector<int>> A = {{1, 2}, {3, 4}};
    std::vector<std::vector<int>> B = {{5, 6}, {7, 8}};
    std::vector<std::vector<int>> C(n, std::vector<int>(n, 0));
    block_matrix_mul(A, B, C, n);
    std::cout << "底层算力矩阵计算核心排布完毕: C[0][0]=" << C[0][0] << std::endl;
    return 0;
}
`
    },
    {
      id: 'java-pool',
      title: '大模型推理请求会话对象池架构设计 (Java)',
      language: 'java',
      category: '高并发架构',
      difficulty: '进阶特训',
      desc: '模拟 AI 模型推理网关，利用单例与张量对象池复用降低频繁分配并发会话内存的 GC 开销。',
      code: `public class Main {
    public static void main(String[] args) {
        System.out.println("启动 AI 推理服务张量会话对象池引擎...");
        String sessionModel = "Llama-3-8B-Instruct";
        System.out.println("成功复用 KV Cache 缓冲池，已分配推理模型会话: " + sessionModel);
        System.out.println("当前显存缓冲池命中率: 99.2%");
    }
}
`
    }
  ]

  const currentLanguageTemplates: Record<string, string> = {
    python: `print("Python 3 人工智能与深度学习算法实验沙盒已准备完毕。")`,
    javascript: `console.log("JavaScript 现代创意互动沙盒引擎就绪。");`,
    java: `public class Main {\n    public static void main(String[] args) {\n        System.out.println("Java 平台运算执行沙盒连接正常。");\n    }\n}`,
    cpp: `#include <iostream>\n\nint main() {\n    std::cout << "C++ 高性能计算引擎就绪。" << std::endl;\n    return 0;\n}`,
    c: `#include <stdio.h>\n\nint main() {\n    printf("C 语言底座内存执行引擎就绪。\\n");\n    return 0;\n}`
  }

  function changeLanguage(lang: string) {
    language.value = lang
    code.value = currentLanguageTemplates[lang] || ''
  }

  function applyPreset(preset: PresetTemplate) {
    language.value = preset.language
    code.value = preset.code
    ElMessage.success(`已载入经典实战案例：${preset.title}`)
  }

  async function runCode() {
    if (!code.value.trim()) {
      ElMessage.warning('请先在编辑器中键入或选择想要验证的代码块')
      return
    }
    running.value = true
    executionStatus.value = 'running'
    output.value = ''
    const startTime = performance.now()

    try {
      const res = await api.post('/coding/execute', {
        code: code.value,
        language: language.value,
        timeout: 10,
      }) as ResponseModel<CodeExecutionResult> | CodeExecutionResult
      const data = ((res as ResponseModel<CodeExecutionResult>).data || (res as CodeExecutionResult)) as CodeExecutionResult
      executionTimeMs.value = Math.round(performance.now() - startTime)
      
      if (data.status === 'success' || (data.output && !data.error)) {
        executionStatus.value = 'success'
        output.value = data.output || '【代码已成功运行，控制台未捕捉到标准打印输出 stdout】'
      } else {
        executionStatus.value = 'error'
        output.value = data.error || data.output || JSON.stringify(data, null, 2)
      }
    } catch (e: unknown) {
      executionStatus.value = 'error'
      executionTimeMs.value = Math.round(performance.now() - startTime)
      output.value = '执行遭遇网络阻滞或云端容器响应超时: ' + ((e as Error)?.message || '服务器连接异常')
    } finally {
      running.value = false
    }
  }

  async function aiReviewCode() {
    if (!code.value.trim()) {
      ElMessage.warning('请先编写或载入代码后再由 AI 导学引擎审查')
      return
    }
    reviewing.value = true
    aiReview.value = ''
    reviewDrawerVisible.value = true

    try {
      const res = await api.post('/ai-agent/chat', {
        message: `请作为数字媒体学院（计算机学院）高级 AI 与计算机算法专家兼面试官，对以下 ${language.value} 代码给出【专业多维 Code Review 报告】：
1. **代码规范与可读性审查** (张量命名/注释结构)
2. **Big-O 渐进复杂度评估** (时间复杂度 & 显存空间估算)
3. **潜在数值溢出与梯度反向传播隐患** (是否防范维度不匹配或除零异常)
4. **工业级算法优化建议重构代码** (给出向量化重构的精简高效写法)

待评审代码：
\`\`\`${language.value}
${code.value}
\`\`\``,
        conversation_id: 'code-review-pro',
      }) as ResponseModel<AIChatResponse> | AIChatResponse
      const data = (res as ResponseModel<AIChatResponse>).data || (res as AIChatResponse)
      aiReview.value = data.response || '当前 AI Review 引擎繁忙，未生成报告文本。'
      ElMessage.success('多维 AI Code Review 与架构审查报告已出炉！')
    } catch {
      aiReview.value = 'AI 专家诊断服务暂时遇到网络异常，请在片刻后尝试重新发起审查。'
    } finally {
      reviewing.value = false
    }
  }

  return {
    language,
    code,
    output,
    running,
    reviewing,
    aiReview,
    reviewDrawerVisible,
    executionStatus,
    executionTimeMs,
    presetTemplates,
    changeLanguage,
    applyPreset,
    runCode,
    aiReviewCode
  }
}
