<script setup lang="ts">
import { computed } from 'vue'
import { marked } from 'marked'
import DOMPurify from 'dompurify'

const props = defineProps<{
  content: string
}>()

const html = computed(() => {
  if (!props.content) return ''
  return DOMPurify.sanitize(marked(props.content) as string)
})
</script>

<template>
  <div class="md-body" v-html="html" />
</template>

<style>
.md-body {
  font-size: 14px;
  line-height: 1.8;
  color: var(--text-main, #2C241B);
  word-break: break-word;
}
.md-body h1 { font-size: 20px; font-weight: 700; margin: 18px 0 10px; padding-bottom: 8px; border-bottom: 1px solid rgba(255, 176, 58, 0.25); color: var(--text-main); }
.md-body h2 { font-size: 17px; font-weight: 600; margin: 16px 0 8px; padding-bottom: 6px; border-bottom: 1px solid rgba(255, 176, 58, 0.2); color: var(--text-main); }
.md-body h3 { font-size: 15px; font-weight: 600; margin: 14px 0 6px; color: var(--text-main); }
.md-body h4 { font-size: 14px; font-weight: 600; margin: 12px 0 4px; color: var(--text-main); }
.md-body p { margin: 8px 0; }
.md-body ul, .md-body ol { padding-left: 22px; margin: 8px 0; }
.md-body li { margin: 4px 0; }
.md-body blockquote {
  margin: 12px 0;
  padding: 10px 16px;
  border-left: 4px solid var(--color-primary, #FF8A00);
  background: var(--color-primary-tint, #FFF3E6);
  color: var(--text-regular, #594D41);
  border-radius: 0 8px 8px 0;
}
.md-body code {
  background: rgba(255, 176, 58, 0.15);
  padding: 2px 6px;
  border-radius: 4px;
  font-size: 13px;
  font-family: 'Courier New', monospace;
  color: var(--color-primary-dark, #E66A00);
}
.md-body pre {
  background: #1C1917;
  color: #F8FAFC;
  padding: 16px;
  border-radius: 12px;
  overflow-x: auto;
  margin: 12px 0;
  border: 1px solid rgba(255, 176, 58, 0.2);
}
.md-body pre code {
  background: none;
  color: inherit;
  padding: 0;
  font-size: 13px;
}
.md-body table {
  border-collapse: collapse;
  width: 100%;
  margin: 12px 0;
  border-radius: 8px;
  overflow: hidden;
}
.md-body th, .md-body td {
  border: 1px solid rgba(255, 176, 58, 0.2);
  padding: 8px 12px;
  text-align: left;
}
.md-body th {
  background: var(--color-primary-tint, #FFF3E6);
  font-weight: 600;
  color: var(--color-primary-dark, #E66A00);
}
.md-body tr:hover td {
  background: rgba(255, 176, 58, 0.06);
}
.md-body hr {
  border: none;
  border-top: 1px dashed rgba(255, 176, 58, 0.3);
  margin: 16px 0;
}
.md-body img {
  max-width: 100%;
  border-radius: 8px;
}
.md-body a {
  color: var(--color-primary, #FF8A00);
  text-decoration: none;
  font-weight: 600;
}
.md-body a:hover {
  text-decoration: underline;
}
.md-body strong {
  font-weight: 700;
  color: var(--text-main, #2C241B);
}
</style>
