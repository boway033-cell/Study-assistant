<template>
  <details v-if="checks?.length" class="scope-checks" :open="checks.some(item => item.verdict !== 'aligned')">
    <summary>适用范围核查（AI）</summary>
    <ul>
      <li v-for="(item, index) in checks" :key="index">
        <b>{{ dimensions[item.dimension] }} · {{ verdicts[item.verdict] }}</b>
        <p>{{ item.observation }}</p>
        <p v-if="item.revision">复核建议　{{ item.revision }}</p>
        <button type="button" @click="$emit('open-source', item.source_ref)">查看原文 ↗</button>
      </li>
    </ul>
  </details>
</template>

<script setup>
defineProps({ checks: Array })
defineEmits(['open-source'])

const dimensions = {
  population: '研究对象与场景', comparison: '比较条件', outcome: '结果指标',
  time: '时间范围', causal_design: '因果识别设计', uncertainty: '不确定性',
}
const verdicts = { aligned: '范围相符', mismatch: '范围不符', insufficient: '片段不足' }
</script>

<style scoped>
.scope-checks { margin-top: 8px; font-size: 12px; }
summary { cursor: pointer; color: var(--study-ink-soft); font-weight: 600; }
ul { margin: 6px 0 0; padding: 0; list-style: none; }
li { padding: 7px 0 7px 9px; border-left: 2px solid var(--study-card-border); overflow-wrap: anywhere; }
li + li { margin-top: 4px; }
p { margin: 3px 0; }
button { border: 0; padding: 0; color: var(--el-color-primary); background: none; cursor: pointer; }
</style>
