<template>
  <el-button plain size="small" @click="open">继续工作</el-button>
  <el-dialog v-model="visible" append-to-body title="继续工作" width="min(650px, 94vw)">
    <div v-loading="loading" class="continue-body">
      <el-alert v-if="error" :title="error" type="warning" :closable="false" />
      <template v-else-if="result">
        <h3>{{ result.name }}</h3>
        <el-empty v-if="!result.items.length" description="这个范围还没有阅读记录或研究成果" :image-size="55" />
        <button v-for="item in result.items" :key="item.path" type="button" class="continue-row" @click="follow(item)">
          <span>{{ item.kind }}</span><b>{{ item.title }}</b><small>{{ item.detail }}　›</small>
        </button>
      </template>
    </div>
  </el-dialog>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { getContinueWork } from '../api'
import { searchKnowledgeBooks, setKnowledgeScope } from '../stores/knowledgeScope'

const props = defineProps({
  scopeType: { type: String, required: true },
  scopeId: { type: Number, required: true },
})
const router = useRouter()
const visible = ref(false)
const loading = ref(false)
const error = ref('')
const result = ref(null)
let requestId = 0

async function open() {
  const id = ++requestId
  visible.value = true
  loading.value = true
  error.value = ''
  result.value = null
  try {
    const response = await getContinueWork(props.scopeType, props.scopeId)
    if (id === requestId) result.value = response
  } catch (failure) {
    if (id === requestId) error.value = failure.message
  } finally {
    if (id === requestId) loading.value = false
  }
}

async function follow(item) {
  if (item.book_ids?.length) {
    setKnowledgeScope(item.book_ids)
    await searchKnowledgeBooks().catch(() => {})
  }
  visible.value = false
  router.push(item.path)
}
</script>

<style scoped>
.continue-body{min-height:80px}.continue-body h3{margin:0 0 8px;font-size:16px}
.continue-row{display:grid;grid-template-columns:36px minmax(0,1fr) minmax(90px,auto);gap:9px;width:100%;padding:10px 5px;border:0;border-bottom:1px solid var(--el-border-color-lighter);background:transparent;color:var(--el-text-color-primary);text-align:left;cursor:pointer}
.continue-row:hover,.continue-row:focus-visible{background:var(--study-surface-muted)}
.continue-row span,.continue-row small{font-size:12px;color:var(--el-text-color-secondary)}.continue-row b{overflow-wrap:anywhere}
</style>
