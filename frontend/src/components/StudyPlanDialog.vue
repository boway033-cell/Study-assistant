<template>
  <el-dialog :model-value="open" title="确认研究计划" width="min(850px, 94vw)" @update:model-value="emit('update:open', $event)">
    <div v-loading="busy" class="plan-editor">
      <el-alert v-if="error" :title="error" type="warning" :closable="false" />
      <label>中心问题<el-input v-model="draft.central_question" maxlength="180" show-word-limit /></label>
      <div class="plan-grid">
        <label>子问题（每行一条）<el-input v-model="questions" type="textarea" :rows="4" /></label>
        <label>分析维度（每行一条）<el-input v-model="axes" type="textarea" :rows="4" /></label>
      </div>
      <section>
        <header><b>证据需求</b><el-button text type="primary" :disabled="draft.evidence_needs.length >= 6"
          @click="draft.evidence_needs.push({ need: '', purpose: 'support', query: '', fallback_query: '' })">添加需求</el-button></header>
        <article v-for="(need, index) in draft.evidence_needs" :key="index">
          <div class="plan-item-head">
            <el-select v-model="need.purpose" aria-label="证据用途" style="width: 133px">
              <el-option v-for="purpose in purposes" :key="purpose.value" :value="purpose.value" :label="purpose.label" />
            </el-select>
            <el-button text type="danger" @click="draft.evidence_needs.splice(index, 1)">移除</el-button>
          </div>
          <el-input v-model="need.need" maxlength="160" placeholder="要核查的具体证据" aria-label="证据需求" />
          <div class="plan-grid">
            <el-input v-model="need.query" maxlength="120" placeholder="检索词" aria-label="检索词" />
            <el-input v-model="need.fallback_query" maxlength="120" placeholder="备用检索词" aria-label="备用检索词" />
          </div>
        </article>
      </section>
      <section>
        <header><b>报告小节与论证顺序</b><el-button text type="primary" :disabled="draft.report_outline.length >= 8"
          @click="draft.report_outline.push({ title: '', purpose: '', transition: '', evidence_needs: [] })">添加小节</el-button></header>
        <article v-for="(section, index) in draft.report_outline" :key="index">
          <div class="plan-item-head"><span>第 {{ index + 1 }} 节</span><div>
            <el-button text :disabled="index === 0" @click="moveSection(index, -1)">上移</el-button>
            <el-button text :disabled="index === draft.report_outline.length - 1" @click="moveSection(index, 1)">下移</el-button>
            <el-button text type="danger" @click="draft.report_outline.splice(index, 1)">移除</el-button>
          </div></div>
          <el-input v-model="section.title" maxlength="100" placeholder="小节标题" aria-label="小节标题" />
          <el-input v-model="section.purpose" maxlength="180" placeholder="本节回答什么问题" aria-label="小节任务" />
          <el-input v-model="section.transition" maxlength="140" placeholder="与前一节如何衔接" aria-label="与前一节如何衔接" />
          <el-select v-if="evidenceNames.length" v-model="section.evidence_needs" multiple collapse-tags
            placeholder="关联本节需要的证据" aria-label="关联证据需求">
            <el-option v-for="name in evidenceNames" :key="name" :value="name" />
          </el-select>
        </article>
      </section>
    </div>
    <template #footer>
      <el-button :disabled="busy" @click="emit('preview')">AI 拟定计划</el-button>
      <el-button type="primary" :disabled="busy || !draft.central_question.trim() || !draft.report_outline.some(item => item.title.trim())"
        @click="confirm">确认计划</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  open: Boolean,
  plan: { type: Object, default: null },
  busy: Boolean,
  error: { type: String, default: '' },
})
const emit = defineEmits(['update:open', 'preview', 'confirm'])
const purposes = [
  { value: 'support', label: '支持证据' }, { value: 'challenge', label: '反证' },
  { value: 'method', label: '方法核对' }, { value: 'boundary', label: '适用边界' },
  { value: 'background', label: '背景' },
]
const draft = ref({ central_question: '', material_type: '', subquestions: [], analysis_axes: [], evidence_needs: [], report_outline: [] })
const questions = ref('')
const axes = ref('')
const evidenceNames = computed(() => [...new Set(draft.value.evidence_needs.map(item => item.need.trim()).filter(Boolean))])
watch(() => props.plan, plan => {
  if (!plan) return
  draft.value = JSON.parse(JSON.stringify(plan))
  questions.value = draft.value.subquestions.join('\n')
  axes.value = draft.value.analysis_axes.join('\n')
}, { immediate: true })

function moveSection(index, delta) {
  const rows = draft.value.report_outline
  const target = index + delta
  if (target >= 0 && target < rows.length) [rows[index], rows[target]] = [rows[target], rows[index]]
}
function confirm() {
  const lines = (value, limit) => value.split('\n').map(line => line.trim()).filter(Boolean).slice(0, limit)
  emit('confirm', {
    ...draft.value,
    central_question: draft.value.central_question.trim(),
    subquestions: lines(questions.value, 6),
    analysis_axes: lines(axes.value, 5),
    evidence_needs: draft.value.evidence_needs.filter(item => item.need.trim()),
    report_outline: draft.value.report_outline.filter(item => item.title.trim()).map(item => ({
      ...item, evidence_needs: (item.evidence_needs || []).filter(name => evidenceNames.value.includes(name)),
    })),
  })
}
</script>

<style scoped>
.plan-editor{display:grid;gap:13px;max-height:62vh;overflow:auto;padding:1px 8px 8px 1px}
.plan-editor label,.plan-editor article{display:grid;gap:6px}
.plan-grid{display:grid;gap:8px;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr))}
.plan-editor header,.plan-item-head{display:flex;align-items:center;justify-content:space-between}
.plan-editor article{padding:9px;margin-bottom:6px;border:1px solid var(--el-border-color);border-radius:8px}
</style>
