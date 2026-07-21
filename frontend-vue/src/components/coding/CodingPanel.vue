<script setup lang="ts">
import type { PresetTemplate } from '@/composables/useCodingSandbox'
import { CaretRight, MagicStick, Collection, Refresh, VideoPlay, Cpu } from '@element-plus/icons-vue'

const props = defineProps<{
  language: string
  code: string
  output: string
  running: boolean
  reviewing: boolean
  executionStatus: 'idle' | 'running' | 'success' | 'error'
  executionTimeMs: number | null
  presetTemplates: PresetTemplate[]
}>()

const emit = defineEmits<{
  (e: 'update:code', val: string): void
  (e: 'change-language', lang: string): void
  (e: 'apply-preset', item: PresetTemplate): void
  (e: 'run-code'): void
  (e: 'review-code'): void
}>()
</script>

<template>
  <div class="coding-panel-bento">
    <!-- 顶部控制与预设案例速查栏 -->
    <div class="panel-header">
      <div class="header-left">
        <div class="lang-selector">
          <span class="label">运行语法底座：</span>
          <el-select
            :model-value="language"
            @update:model-value="(val: string) => emit('change-language', val)"
            size="default"
            style="width: 140px"
          >
            <el-option label="Python 3" value="python" />
            <el-option label="JavaScript" value="javascript" />
            <el-option label="C++ 17" value="cpp" />
            <el-option label="Java 11" value="java" />
            <el-option label="C (GCC)" value="c" />
          </el-select>
        </div>

        <div class="preset-selector">
          <el-dropdown trigger="click" @command="(item: PresetTemplate) => emit('apply-preset', item)">
            <button type="button" class="btn-preset-trigger">
              <el-icon><Collection /></el-icon>
              <span>经典实战算法案例库</span>
            </button>
            <template #dropdown>
              <el-dropdown-menu class="apricot-dropdown">
                <el-dropdown-item v-for="tpl in presetTemplates" :key="tpl.id" :command="tpl">
                  <div class="tpl-item">
                    <span class="tpl-title">{{ tpl.title }}</span>
                    <span class="tpl-tag">{{ tpl.difficulty }}</span>
                  </div>
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </div>

      <div class="header-right">
        <button
          type="button"
          class="btn-run primary-glow"
          :disabled="running"
          @click="emit('run-code')"
        >
          <el-icon class="icon" :class="{ 'is-spinning': running }"><VideoPlay /></el-icon>
          <span>{{ running ? '容器编译运行中...' : '编译运行并获取标准输出' }}</span>
        </button>

        <button
          type="button"
          class="btn-review secondary-apricot"
          :disabled="reviewing"
          @click="emit('review-code')"
        >
          <el-icon class="icon" :class="{ 'is-spinning': reviewing }"><MagicStick /></el-icon>
          <span>{{ reviewing ? '多维深度剖析中...' : 'AI 专家级 Code Review' }}</span>
        </button>
      </div>
    </div>

    <!-- 左右/上下分屏沙盒工作区 -->
    <div class="workspace-grid">
      <!-- 1. 左侧/上方：高阶单行/多行代码编辑区 -->
      <div class="editor-container">
        <div class="box-bar editor-bar">
          <div class="bar-left">
            <span class="mac-dot red"></span>
            <span class="mac-dot yellow"></span>
            <span class="mac-dot green"></span>
            <span class="bar-title">{{ language.toUpperCase() }} IDE 沙盒工作台</span>
          </div>
          <div class="bar-right">
            <span class="editor-hint">支持 Ctrl+V 粘贴经典算法解题代码或自定义创意实现</span>
          </div>
        </div>

        <div class="textarea-wrapper">
          <el-input
            :model-value="code"
            @update:model-value="(val: string) => emit('update:code', val)"
            type="textarea"
            :autosize="{ minRows: 18, maxRows: 26 }"
            placeholder="在极客编程空间中自由编写代码并进行多角度性能压测..."
            class="code-input-custom"
          />
        </div>
      </div>

      <!-- 2. 右侧/下方：云端容器终端输出显示屏 -->
      <div class="terminal-container">
        <div class="box-bar terminal-bar">
          <div class="bar-left">
            <el-icon class="term-icon"><Cpu /></el-icon>
            <span class="bar-title">Cloud Execution Terminal (虚拟容器终端 stdout)</span>
          </div>

          <div class="bar-right status-wrap">
            <span v-if="executionTimeMs != null" class="time-badge">
              耗时：{{ executionTimeMs }} ms
            </span>
            <span class="status-light" :class="'is-' + executionStatus">
              <span class="dot"></span>
              {{ executionStatus === 'idle' ? '待执行' : executionStatus === 'running' ? '编译运行中' : executionStatus === 'success' ? '运行完毕 (Success)' : '执行异常 (Error)' }}
            </span>
          </div>
        </div>

        <div class="terminal-output-panel">
          <pre v-if="output">{{ output }}</pre>
          <div v-else class="term-empty">
            <p>// 暂无运行日志输出</p>
            <p>// 请编写完上述代码后，点击右上角的“编译运行并获取标准输出”按钮启动云端实例测试...</p>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.coding-panel-bento {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 16px;
  background: var(--bg-surface-glass, rgba(255, 255, 255, 0.82));
  backdrop-filter: blur(20px);
  padding: 14px 20px;
  border-radius: var(--radius-lg, 20px);
  border: 1px solid var(--border-glass, rgba(255, 176, 58, 0.22));
  box-shadow: var(--shadow-bento);
}

.header-left, .header-right {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.lang-selector {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13.5px;
  font-weight: 700;
  color: var(--text-main, #2C241B);
}

.btn-preset-trigger {
  height: 36px;
  padding: 0 16px;
  border-radius: 12px;
  background: #F4EFEA;
  border: 1px solid rgba(255, 176, 58, 0.25);
  color: var(--text-regular, #594D41);
  font-size: 13px;
  font-weight: 600;
  display: flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  transition: all 0.2s ease;

  &:hover {
    background: var(--color-primary-tint, #FFF3E6);
    color: var(--color-primary-dark, #E66A00);
    border-color: var(--color-primary, #FF8A00);
  }
}

.tpl-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  width: 320px;

  .tpl-title {
    font-weight: 600;
    font-size: 13px;
    color: var(--text-main, #2C241B);
  }
  .tpl-tag {
    font-size: 11px;
    padding: 2px 8px;
    background: var(--color-primary-tint, #FFF3E6);
    color: var(--color-primary-dark, #E66A00);
    border-radius: 6px;
  }
}

.btn-run, .btn-review {
  height: 42px;
  padding: 0 20px;
  border-radius: 14px;
  font-size: 14px;
  font-weight: 700;
  display: flex;
  align-items: center;
  gap: 8px;
  border: none;
  cursor: pointer;
  transition: all 0.25s ease;

  &:disabled {
    opacity: 0.6;
    cursor: not-allowed;
  }
}

.primary-glow {
  background: var(--gradient-primary, linear-gradient(135deg, #FF8A00, #FFB03A));
  color: #ffffff;
  box-shadow: 0 4px 14px var(--color-primary-glow, rgba(255, 138, 0, 0.28));

  &:hover:not(:disabled) {
    transform: translateY(-2px);
    box-shadow: 0 6px 20px rgba(255, 138, 0, 0.45);
  }
}

.secondary-apricot {
  background: #ffffff;
  border: 1.5px solid var(--color-primary, #FF8A00);
  color: var(--color-primary-dark, #E66A00);

  &:hover:not(:disabled) {
    background: var(--color-primary-tint, #FFF3E6);
    transform: translateY(-2px);
  }
}

.workspace-grid {
  display: grid;
  grid-template-columns: 1.25fr 1fr;
  gap: 20px;

  @media (max-width: 1080px) {
    grid-template-columns: 1fr;
  }
}

.editor-container, .terminal-container {
  background: var(--bg-surface-glass, rgba(255, 255, 255, 0.85));
  backdrop-filter: blur(20px);
  border: 1px solid var(--border-glass, rgba(255, 176, 58, 0.25));
  border-radius: var(--radius-lg, 20px);
  overflow: hidden;
  display: flex;
  flex-direction: column;
  box-shadow: var(--shadow-bento);
}

.box-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 18px;
  border-bottom: 1px solid rgba(235, 225, 215, 0.8);

  .bar-left, .bar-right {
    display: flex;
    align-items: center;
    gap: 8px;
  }
}

.mac-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  &.red { background: #FF5F56; }
  &.yellow { background: #FFBD2E; }
  &.green { background: #27C93F; }
}

.bar-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-main, #2C241B);
  margin-left: 6px;
}

.editor-hint {
  font-size: 12px;
  color: var(--text-muted, #968A7C);
}

.textarea-wrapper {
  padding: 12px;
  flex: 1;
}

.code-input-custom :deep(textarea) {
  font-family: 'JetBrains Mono', 'Fira Code', 'Consolas', monospace;
  font-size: 14px;
  line-height: 1.65;
  background: #FAF6F0;
  border: 1px solid rgba(235, 225, 215, 0.9);
  border-radius: 12px;
  color: #2C241B;
  padding: 16px;
}

.terminal-container {
  background: #1E1A17;
  border-color: #38302A;

  .box-bar {
    background: #28231F;
    border-bottom: 1px solid #3A322C;

    .bar-title { color: #E8E0D5; }
    .term-icon { color: #FF8A00; }
  }
}

.status-wrap {
  .time-badge {
    font-size: 12px;
    padding: 3px 10px;
    background: rgba(255, 176, 58, 0.15);
    color: #FFB03A;
    border-radius: 6px;
    font-family: monospace;
  }
}

.status-light {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 600;
  padding: 4px 12px;
  border-radius: 99px;

  .dot { width: 8px; height: 8px; border-radius: 50%; }

  &.is-idle { color: #968A7C; .dot { background: #968A7C; } }
  &.is-running { color: #FFB03A; .dot { background: #FFB03A; animation: pulse 1s infinite; } }
  &.is-success { color: #00C49F; .dot { background: #00C49F; } }
  &.is-error { color: #FF5252; .dot { background: #FF5252; } }
}

.terminal-output-panel {
  padding: 18px;
  flex: 1;
  font-family: 'JetBrains Mono', 'Consolas', monospace;
  font-size: 13.5px;
  line-height: 1.7;
  color: #00E6A8;
  overflow-y: auto;
  min-height: 360px;
  max-height: 520px;

  pre {
    margin: 0;
    white-space: pre-wrap;
    word-break: break-all;
  }
}

.term-empty {
  color: #6C5F54;
  font-style: italic;
  p { margin: 6px 0; }
}

.is-spinning {
  animation: spin 1.4s linear infinite;
}

@keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
@keyframes pulse { 0% { opacity: 1; } 50% { opacity: 0.3; } 100% { opacity: 1; } }
</style>
