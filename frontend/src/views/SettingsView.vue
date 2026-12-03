<template>
  <div class="settings-page study-page" @pointermove="moveDots">
    <div class="settings-dot-grid" aria-hidden="true"><div class="settings-dot-grid__wave"/><div class="settings-dot-grid__cursor"/></div>
    <header class="page-heading">
      <div><h1>设置</h1></div>
      <el-button v-if="settingsSection==='models'" :loading="probingAll" @click="probeDefault">检测默认模型</el-button>
    </header>
    <nav class="settings-sections" aria-label="设置分类">
      <button v-for="section in settingsSections" :key="section.id" type="button" :class="{active:settingsSection===section.id}" @click="settingsSection=section.id"><b>{{ section.label }}</b><small>{{ section.description }}</small></button>
    </nav>

    <GlowBorderCard v-show="settingsSection==='local'" class="appearance-panel" aria-label="界面设置">
      <template #header><div class="appearance-heading"><h2>界面</h2><el-button text @click="resetUiPreferences">恢复默认</el-button></div></template>
      <div class="appearance-grid">
        <div class="appearance-controls">
          <div class="appearance-control"><span>卡片光效</span><el-switch v-model="uiPreferences.glowBorders" aria-label="卡片光效" /></div>
          <div class="appearance-control"><span>机械按键</span><el-switch v-model="uiPreferences.keycapButtons" aria-label="机械按键" /></div>
          <div class="appearance-control"><span>列表密度</span><el-radio-group v-model="uiPreferences.libraryDensity" size="small" aria-label="列表密度"><el-radio-button value="comfortable">舒适</el-radio-button><el-radio-button value="compact">紧凑</el-radio-button></el-radio-group></div>
        </div>
      </div>
    </GlowBorderCard>

    <el-card v-show="settingsSection==='models'" shadow="never" class="model-panel">
      <div class="section-heading"><div><h2>模型供应商</h2><p>密钥只加密保存在本机。</p></div></div>

      <div class="provider-list">
        <div v-for="provider in textProviders" :key="provider.id" class="provider-item">
          <span :class="['status-dot', providerState(provider)]" />
          <div class="provider-main">
            <div class="provider-name">
              {{ provider.name }}
              <span v-if="provider.id === routing.default_provider_id" class="default-badge">默认</span>
            </div>
            <div class="provider-meta">{{ provider.model }}<span>·</span>{{ providerStatusText(provider) }}</div>
            <div v-if="probeMessages[provider.id]" class="probe-message">{{ probeMessages[provider.id] }}</div>
          </div>
          <div class="provider-actions">
            <el-button text :loading="probingId === provider.id" @click="probeProvider(provider)">检测</el-button>
            <el-button @click="editProvider(provider)">编辑</el-button>
            <el-button v-if="!provider.builtin" text type="danger" @click="removeProvider(provider)">删除</el-button>
          </div>
        </div>
      </div>

      <div class="default-row">
        <div><b>默认模型</b><small>未单独指定的 AI 功能都使用此模型</small></div>
        <el-select v-model="routing.default_provider_id" style="width: min(320px, 100%)" @change="saveRouting">
          <el-option v-for="provider in textProviders" :key="provider.id" :label="providerLabel(provider)" :value="provider.id" />
        </el-select>
      </div>

      <div class="add-actions">
        <el-button class="add-button" @click="openProvider('kimi')">＋ 添加模型连接</el-button>
      </div>
    </el-card>

    <el-card v-show="settingsSection==='local'" shadow="never" class="advanced-panel">
      <div class="section-heading"><div><h2>安装与数据诊断</h2><p>检查运行环境、前端、数据目录与数据库；不修改资料。</p></div><el-button :loading="diagnosticsLoading" @click="runDiagnostics">一键诊断</el-button></div>
      <div v-if="diagnostics.checks.length" class="diagnostic-list">
        <div v-for="item in diagnostics.checks" :key="item.key"><el-tag :type="item.ok ? 'success' : 'danger'" size="small" effect="plain">{{ item.ok ? '正常' : '需处理' }}</el-tag><span>{{ item.detail }}</span><small v-if="item.action">{{ item.action }}</small></div>
      </div>
      <p class="usage-boundary">首次安装或迁移旧资料可运行项目目录的 install.bat；失败后再次运行会继续。安装前也可双击 diagnose.bat。</p>
    </el-card>

    <el-card v-show="settingsSection==='cost'" shadow="never" class="advanced-panel">
      <div class="section-heading"><div><h2>AI 费用估算</h2><p>按供应商填写每百万 Token 的输入和输出单价（人民币）。研究任务确认前会显示估算费用。</p></div></div>
      <div class="price-grid">
        <label>供应商<el-select v-model="priceForm.provider_id" placeholder="选择供应商"><el-option v-for="provider in textProviders" :key="provider.id" :label="providerLabel(provider)" :value="provider.id" /></el-select></label>
        <label>输入单价<el-input-number v-model="priceForm.input" :min="0" :max="100000" :precision="4" controls-position="right" aria-label="输入价格" /></label>
        <label>输出单价<el-input-number v-model="priceForm.output" :min="0" :max="100000" :precision="4" controls-position="right" aria-label="输出价格" /></label>
        <el-button :disabled="!priceForm.provider_id" @click="savePriceRate">保存费率</el-button>
      </div>
      <p class="usage-boundary">顺序为供应商、输入单价、输出单价。费用依据你填写的费率和本地估算 Token 计算；请以供应商账单为准。</p>
      <div class="section-heading budget-heading"><div><h2>所有 AI 任务的默认上限</h2><p>问答及未单独确认预算的生成任务达到上限后会停止。0 表示不限制。</p></div></div>
      <div class="price-grid budget-grid">
        <label>估算 Token 上限<el-input-number v-model="defaultBudget.max_tokens" :min="0" :max="2000000" :step="10000" controls-position="right" /></label>
        <label>调用次数上限<el-input-number v-model="defaultBudget.max_calls" :min="0" :max="200" :step="5" controls-position="right" /></label>
        <el-button @click="saveDefaultBudget">保存默认上限</el-button>
      </div>
    </el-card>

    <el-card shadow="never" class="advanced-panel">
      <el-collapse v-model="openSections">
        <el-collapse-item v-if="settingsSection==='models'" name="routes">
          <template #title><div class="collapse-title"><b>按功能选择模型</b><span>可选</span><small>研究、写作和 PPT 可以使用不同模型</small></div></template>
          <div class="route-grid">
            <label v-for="(label, key) in taskLabels" :key="key">
              <span>{{ label }}</span>
              <el-select v-model="routing.task_routes[key]" @change="saveRouting">
                <el-option label="跟随默认模型" value="" />
                <el-option v-for="provider in textProviders" :key="provider.id" :label="providerLabel(provider)" :value="provider.id" />
              </el-select>
            </label>
          </div>
          <div class="fallback-row"><div><b>失败降级顺序</b><small>仅在主模型尚未输出任何文字时依次尝试，防止不同模型内容被拼接。</small></div><el-select v-model="routing.fallback_provider_ids" multiple collapse-tags placeholder="不自动降级" @change="saveRouting"><el-option v-for="provider in textProviders" :key="provider.id" :disabled="provider.id===routing.default_provider_id" :label="providerLabel(provider)" :value="provider.id" /></el-select></div>
        </el-collapse-item>

        <el-collapse-item v-if="settingsSection==='cost'" name="usage">
          <template #title><div class="collapse-title"><b>模型使用与故障</b><span>本机统计</span><small>调用、失败、降级与估算 token</small></div></template>
          <div class="usage-summary"><span>调用 <b>{{ usage.totals.calls || 0 }}</b></span><span>失败 <b>{{ usage.totals.failures || 0 }}</b></span><span>降级 <b>{{ usage.totals.fallback_activations || 0 }}</b></span><span>估算 Token <b>{{ formatNumber(usage.totals.estimated_tokens) }}</b></span></div>
          <p class="usage-boundary">{{ usage.boundary }}</p>
        </el-collapse-item>

        <el-collapse-item v-if="settingsSection==='local'" name="backup">
          <template #title><div class="collapse-title"><b>资料库备份</b><small>备份文献、笔记、输出与模型配置</small></div></template>
          <p class="usage-boundary">备份时会校验 ZIP 和数据库。请等导入、写作和汇报任务结束后生成，附件会按复制时的内容保存。备份可能含本机模型密钥，请妥善保管。</p>
          <div class="backup-actions">
            <el-button type="primary" :loading="backingUp" @click="startBackup">备份当前资料库</el-button>
            <el-button v-if="backup.available" tag="a" :href="libraryBackupDownloadUrl" download>下载最近备份</el-button>
            <small v-if="backup.available">上次备份 {{ new Date(backup.created_at).toLocaleString() }} · {{ formatBytes(backup.bytes) }}</small>
          </div>
          <p class="usage-boundary">换机时，在桌面版启动页选择「从备份导入」。</p>
        </el-collapse-item>

        <el-collapse-item v-if="settingsSection==='local'" name="local">
          <template #title><div class="collapse-title"><b>本地检索与存储</b><span>高级</span><small>一般无需调整</small></div></template>
          <el-form label-position="top" class="compact-form">
            <div class="two-columns">
              <el-form-item label="检索片段数"><el-input-number v-model="form.rag_top_k" :min="1" :max="20" /></el-form-item>
              <el-form-item label="向量检索"><el-switch v-model="form.vector_search" /><span class="field-hint">开启后加载本地嵌入模型</span></el-form-item>
            </div>
            <div class="form-actions"><el-button type="primary" @click="saveAdvanced">保存检索设置</el-button></div>
          </el-form>
          <el-divider />
          <div :class="['capacity-card', capacity.tier || 'normal']">
            <div><span>知识库容量</span><b>{{ formatNumber(capacity.books) }} 本 · {{ formatNumber(capacity.chunks) }} 个片段 · {{ formatBytes(capacity.database_bytes) }}</b><small>{{ capacity.recommendation }}</small></div>
            <el-tag :type="capacity.tier==='migration_review'?'danger':capacity.tier==='attention'?'warning':'success'" effect="plain">{{ capacityTierText }}</el-tag>
          </div>
          <p class="usage-boundary">{{ capacity.boundary }}</p>
          <el-divider />
          <div class="storage-head"><div>受管数据约 <b>{{ formatBytes(storage.total_bytes) }}</b><small>原始文献、数据库、备份和 PPTX 成品不会清理。</small></div><el-button text :loading="storageLoading" @click="loadStorage">重新统计</el-button></div>
          <div class="storage-list">
            <label v-for="item in storage.items || []" :key="item.key" class="storage-row">
              <el-checkbox v-if="item.clearable" v-model="cleanupSelection" :value="item.key" />
              <span v-else class="protected-label">保护</span>
              <b>{{ item.label }}</b><span>{{ formatBytes(item.bytes) }}</span><small>{{ item.recoverability }}</small>
            </label>
          </div>
          <el-button :disabled="!cleanupSelection.length" :loading="storageLoading" @click="clearSelectedCaches">清理所选缓存</el-button>
        </el-collapse-item>
      </el-collapse>
    </el-card>

    <el-dialog v-model="providerDialog" :title="providerForm.id ? `编辑 ${providerForm.name}` : '添加模型供应商'" width="min(560px, 94vw)" append-to-body>
      <el-form label-position="top">
        <el-form-item v-if="!providerForm.id" label="供应商">
          <el-select v-model="providerForm.vendor" style="width: 100%" @change="applyPreset"><el-option v-for="(preset, key) in providerPresets" :key="key" :value="key" :label="preset.label" /></el-select>
        </el-form-item>
        <el-form-item label="显示名称"><el-input v-model="providerForm.name" :disabled="providerForm.id==='deepseek'" /></el-form-item>
        <el-form-item label="API Key"><el-input v-model="providerForm.api_key" type="password" show-password :placeholder="providerForm.id ? '留空保持原 Key' : '输入 API Key；本机无鉴权服务可留空'" @blur="autoSyncModels" /></el-form-item>
        <el-form-item label="模型">
          <div class="model-input"><el-select v-model="providerForm.model" filterable allow-create default-first-option><el-option v-for="model in discoveredModels" :key="model" :label="model" :value="model" /></el-select><el-button :disabled="!providerForm.base_url" :loading="modelsLoading" @click="syncModels">识别模型</el-button></div>
          <div v-if="discoveredModels.length" class="model-discovery-hint">已识别 {{ discoveredModels.length }} 个模型，可在上方直接切换。</div>
          <div v-if="providerForm.id==='deepseek'" class="model-discovery-hint">DeepSeek V4.1 Flash 使用模型 ID：deepseek-flash。</div>
        </el-form-item>
        <el-form-item v-if="providerForm.id==='deepseek'" label="Base URL"><el-input v-model="providerForm.base_url" @blur="autoSyncModels" /></el-form-item>
        <el-collapse class="dialog-advanced">
          <el-collapse-item name="connection" title="自定义连接设置">
            <el-form-item v-if="providerForm.id!=='deepseek'" label="协议"><el-select v-model="providerForm.protocol" style="width:100%"><el-option v-for="(label, key) in protocolNames" :key="key" :label="label" :value="key" /></el-select></el-form-item>
            <el-form-item v-if="providerForm.id!=='deepseek'" label="Base URL"><el-input v-model="providerForm.base_url" @blur="autoSyncModels" /></el-form-item>
          </el-collapse-item>
        </el-collapse>
      </el-form>
      <template #footer><el-button @click="providerDialog=false">取消</el-button><el-button type="primary" @click="submitProvider">保存</el-button></template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import GlowBorderCard from '../components/GlowBorderCard.vue'
import { uiPreferences, resetUiPreferences } from '../stores/uiPreferences'
import { cleanupStorage, deleteCompatibleProvider, discoverProviderModels, getCapacityStatus, getProviderUsage, getSettings, getStorageUsage, listCompatibleProviders, probeCompatibleProvider, saveCompatibleProvider, updateProviderRouting, updateSettings, getDiagnostics, getAiPriceRates, updateAiPriceRate, getAiDefaultBudget, updateAiDefaultBudget, createLibraryBackup, getLibraryBackup, libraryBackupDownloadUrl } from '../api'
import { useRoute } from 'vue-router'

const taskLabels = { chat: 'AI 问答', research: '研究与跨文献分析', writing: '写作台', presentation: 'PPT 生成', utility: '通用生成与页面解读' }
const settingsSections = [{id:'models',label:'模型连接',description:'供应商 · 功能分配'},{id:'cost',label:'用量与预算',description:'费率 · 调用统计 · 默认上限'},{id:'local',label:'本机与界面',description:'诊断 · 存储 · 外观'}]
const route = useRoute()
const settingsSection = ref(route.query.section === 'local' ? 'local' : 'models')
watch(() => route.query.section, section => { if (section === 'local') settingsSection.value = 'local' })
const backup = ref({ available: false })
const backingUp = ref(false)
const startBackup = async () => {
  backingUp.value = true
  try {
    backup.value = await createLibraryBackup()
    ElMessage.success('备份已校验，可以下载')
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    backingUp.value = false
  }
}
const protocolNames = { openai_chat: 'Chat Completions', anthropic_messages: 'Anthropic Messages', google_generate: 'Google GenerateContent' }
const providerPresets = {
  deepseek: { label: 'DeepSeek', name: 'DeepSeek', protocol: 'openai_chat', base_url: 'https://api.deepseek.com', model: 'deepseek-flash' },
  kimi: { label: 'Kimi / Moonshot', name: 'Kimi', protocol: 'openai_chat', base_url: 'https://api.moonshot.cn/v1', model: 'kimi-k2.6' },
  zhipu: { label: '智谱 GLM', name: '智谱 GLM', protocol: 'openai_chat', base_url: 'https://open.bigmodel.cn/api/paas/v4', model: 'glm-5.2' },
  qwen: { label: '通义千问 / 阿里百炼', name: '通义千问', protocol: 'openai_chat', base_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1', model: 'qwen3-max' },
  openai: { label: 'OpenAI', name: 'OpenAI', protocol: 'openai_chat', base_url: 'https://api.openai.com/v1', model: 'gpt-5.4' },
  anthropic: { label: 'Anthropic Claude', name: 'Anthropic Claude', protocol: 'anthropic_messages', base_url: 'https://api.anthropic.com/v1', model: 'claude-sonnet-4-6' },
  gemini: { label: 'Google Gemini', name: 'Google Gemini', protocol: 'google_generate', base_url: 'https://generativelanguage.googleapis.com/v1beta', model: 'gemini-3.7-flash' },
  custom: { label: '自定义 / 本机服务', name: '自定义模型', protocol: 'openai_chat', base_url: '', model: '' },
}

const providers = ref([])
const routing = ref({ default_provider_id: 'deepseek', task_routes: {}, fallback_provider_ids: [] })
const usage = ref({items:[],totals:{},boundary:''})
const capacity = ref({tier:'normal',books:0,chunks:0,database_bytes:0,recommendation:'',boundary:''})
const form = ref({ rag_top_k: 5, vector_search: false })
const providerDialog = ref(false)
const providerForm = ref({ id: null, vendor: 'kimi', capability: 'text', ...providerPresets.kimi, api_key: '' })
const discoveredModels = ref([])
const modelsLoading = ref(false)
const openSections = ref([])
const probeStates = ref({})
const probeMessages = ref({})
const probingId = ref('')
const probingAll = ref(false)
const storage = ref({ total_bytes: 0, items: [] })
const storageLoading = ref(false)
const diagnostics = ref({ checks: [] })
const diagnosticsLoading = ref(false)
const priceRates = ref({})
const priceForm = ref({ provider_id: '', input: 0, output: 0 })
const defaultBudget = ref({ max_tokens: 200000, max_calls: 50 })
const cleanupSelection = ref([])
const textProviders = computed(() => providers.value.filter(provider => provider.capability === 'text'))
const selectedPriceProvider = computed(() => textProviders.value.find(provider => provider.id === priceForm.value.provider_id))
const capacityTierText = computed(() => ({normal:'常规区间',attention:'需要关注',migration_review:'迁移评审'}[capacity.value.tier] || '待评估'))

const providerLabel = provider => `${provider.name} · ${provider.model}`
const providerState = provider => probeStates.value[provider.id] || (provider.configured ? 'configured' : 'missing')
const providerStatusText = provider => ({ ok: '连接正常', error: '连接失败', configured: '已保存，尚未检测', missing: '缺少 API Key' })[providerState(provider)]
const moveDots = event => { const rect = event.currentTarget.getBoundingClientRect(); event.currentTarget.style.setProperty('--x', `${event.clientX - rect.left}px`); event.currentTarget.style.setProperty('--y', `${event.clientY - rect.top}px`) }

const load = async () => {
  const settings = await getSettings()
  form.value = { rag_top_k: Number.parseInt(settings.rag_top_k, 10) || 5, vector_search: Boolean(settings.vector_search) }
}

const loadProviders = async () => {
  const data = await listCompatibleProviders()
  providers.value = data.items || []
  routing.value = { default_provider_id: data.default_text_provider || 'deepseek', task_routes: { ...(data.task_routes || {}) }, fallback_provider_ids: data.fallback_provider_ids || [] }
  if (!priceForm.value.provider_id) priceForm.value.provider_id = routing.value.task_routes.research || routing.value.default_provider_id
  syncPriceForm()
}
const runDiagnostics = async () => { diagnosticsLoading.value = true; try { diagnostics.value = await getDiagnostics() } catch (error) { ElMessage.error(error.message) } finally { diagnosticsLoading.value = false } }
const loadPriceRates = async () => { priceRates.value = (await getAiPriceRates()).rates || {}; syncPriceForm() }
const syncPriceForm = () => { const key = `${priceForm.value.provider_id}:${selectedPriceProvider.value?.model || ''}`; const rate = priceRates.value[key] || {}; priceForm.value.input = Number(rate.input ?? 0); priceForm.value.output = Number(rate.output ?? 0) }
const savePriceRate = async () => { try { const result = await updateAiPriceRate({ ...priceForm.value, model: selectedPriceProvider.value?.model || '' }); priceRates.value = result.rates || {}; ElMessage.success('该模型的估算费率已保存') } catch (error) { ElMessage.error(error.message) } }
const loadDefaultBudget = async () => { const value = await getAiDefaultBudget(); defaultBudget.value = { max_tokens: value.max_tokens, max_calls: value.max_calls } }
const saveDefaultBudget = async () => { try { await updateAiDefaultBudget(defaultBudget.value); ElMessage.success('默认任务上限已保存') } catch (error) { ElMessage.error(error.message) } }
watch(() => priceForm.value.provider_id, syncPriceForm)
const loadUsage=async()=>{usage.value=await getProviderUsage()}
const loadCapacity=async()=>{capacity.value=await getCapacityStatus()}
const formatNumber=value=>Number(value||0).toLocaleString('zh-CN')

const applyPreset = vendor => Object.assign(providerForm.value, providerPresets[vendor] || providerPresets.custom, { vendor })
const openProvider = vendor => { providerForm.value = { id: null, vendor, capability: 'text', ...(providerPresets[vendor] || providerPresets.custom), api_key: '' }; discoveredModels.value = []; providerDialog.value = true }
const editProvider = provider => {
  providerForm.value = { ...provider, api_key: '' }; discoveredModels.value = []; providerDialog.value = true
  void syncModels(false)
}

const submitProvider = async () => {
  if (!providerForm.value.name.trim() || !providerForm.value.base_url.trim() || !providerForm.value.model.trim()) return ElMessage.warning('请填写名称、模型和 Base URL')
  try {
    if (providerForm.value.id === 'deepseek') {
      await updateSettings({ deepseek_api_key: providerForm.value.api_key || undefined, deepseek_base_url: providerForm.value.base_url, deepseek_model: providerForm.value.model })
    } else {
      await saveCompatibleProvider({ ...providerForm.value, api_key: providerForm.value.api_key || undefined })
    }
    providerDialog.value = false; await loadProviders(); ElMessage.success('模型连接已保存')
  } catch (error) { ElMessage.error(error.message) }
}

const saveRouting = async () => {
  try { await updateProviderRouting(routing.value); await loadProviders(); ElMessage.success('默认模型已更新') }
  catch (error) { ElMessage.error(error.message) }
}

const probeProvider = async provider => {
  probingId.value = provider.id
  try { const result = await probeCompatibleProvider(provider.id); probeStates.value[provider.id] = result.ok ? 'ok' : 'error'; probeMessages.value[provider.id] = result.reason || (result.ok ? '连接正常' : '连接失败') }
  catch (error) { probeStates.value[provider.id] = 'error'; probeMessages.value[provider.id] = error.message }
  finally { probingId.value = '' }
}

const probeDefault = async () => {
  probingAll.value = true
  try {
    const id = routing.value.default_provider_id || 'deepseek'
    const result = await probeCompatibleProvider(id)
    probeStates.value[id] = result.ok ? 'ok' : 'error'
    probeMessages.value[id] = result.reason || (result.ok ? '连接正常' : '未返回检测结果')
  } catch (error) { ElMessage.error(error.message) }
  finally { probingAll.value = false }
}

const syncModels = async (announce = true) => {
  if (!providerForm.value.base_url?.trim()) return
  modelsLoading.value = true
  try {
    const result = await discoverProviderModels({
      provider_id: providerForm.value.id || undefined,
      protocol: providerForm.value.protocol,
      base_url: providerForm.value.base_url,
      api_key: providerForm.value.api_key || undefined,
    })
    discoveredModels.value = result.items || []
    if (!providerForm.value.model && discoveredModels.value.length) providerForm.value.model = discoveredModels.value[0]
    if (announce) ElMessage.success(`识别到 ${discoveredModels.value.length} 个模型，可直接选择切换`)
  }
  catch (error) { if (announce) ElMessage.error(error.message) }
  finally { modelsLoading.value = false }
}
const autoSyncModels = () => {
  const hasCredential = providerForm.value.id || providerForm.value.api_key || /^http:\/\/(localhost|127\.0\.0\.1)(:|\/|$)/i.test(providerForm.value.base_url || '')
  if (providerForm.value.base_url?.trim() && hasCredential && !modelsLoading.value) void syncModels(false)
}

const removeProvider = async provider => {
  try { await ElMessageBox.confirm(`删除“${provider.name}”？`, '删除供应商'); await deleteCompatibleProvider(provider.id); await loadProviders() }
  catch (error) { if (error !== 'cancel' && error !== 'close') ElMessage.error(error.message) }
}

const saveAdvanced = async () => {
  try { await updateSettings({ rag_top_k: form.value.rag_top_k, vector_search: form.value.vector_search }); await load(); ElMessage.success('设置已保存') }
  catch (error) { ElMessage.error(error.message) }
}

const formatBytes = (bytes = 0) => bytes < 1024 * 1024 ? `${(bytes / 1024).toFixed(1)} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`
const loadStorage = async () => { storageLoading.value = true; try { storage.value = await getStorageUsage() } catch (error) { ElMessage.error(error.message) } finally { storageLoading.value = false } }
const clearSelectedCaches = async () => {
  try { await ElMessageBox.confirm('只清理可重建缓存，原始文献和知识库不会删除。', '清理缓存', { type: 'warning' }); storageLoading.value = true; const result = await cleanupStorage(cleanupSelection.value); storage.value = result.storage; cleanupSelection.value = []; ElMessage.success(`已释放 ${formatBytes(result.released_bytes)}`) }
  catch (error) { if (error !== 'cancel' && error !== 'close') ElMessage.error(error.message) }
  finally { storageLoading.value = false }
}

onMounted(async () => {
  try { await Promise.all([load(), loadProviders(), loadStorage(), loadUsage(), loadCapacity(), loadPriceRates(), loadDefaultBudget(), getLibraryBackup().then(result => { backup.value = result })]) }
  catch (error) { ElMessage.error(error.message) }
})
</script>

<style scoped>
.backup-actions{display:flex;align-items:center;flex-wrap:wrap;gap:8px}.backup-actions small{color:var(--el-text-color-secondary)}
.settings-page{--x:50%;--y:0px;position:relative;isolation:isolate;max-width:1040px;min-height:calc(100dvh - 92px);padding:28px 32px 48px;border:1px solid #e4e4e7;border-radius:20px;background:#fafafa;overflow:hidden;font-family:var(--study-font-ui)}
.settings-page>:not(.settings-dot-grid){position:relative;z-index:1}
.settings-page .page-heading h1{color:#18181b;text-shadow:none;font-family:var(--study-font-ui);font-size:28px;letter-spacing:-.02em}
.settings-dot-grid,.settings-dot-grid__wave,.settings-dot-grid__cursor{position:absolute;inset:0;pointer-events:none}
.settings-dot-grid{z-index:0;background-image:radial-gradient(circle,#d4d4d8 1px,transparent 1.2px);background-size:24px 24px;opacity:.45}
.settings-dot-grid__wave{background-image:radial-gradient(circle,#a1a1aa 1px,transparent 1.2px);background-size:24px 24px;mask-image:radial-gradient(circle at 50% 50%,transparent calc(var(--wave-radius) - 130px),#000 var(--wave-radius),transparent calc(var(--wave-radius) + 155px));animation:dot-breathe 6s ease-in-out infinite}
.settings-dot-grid__cursor{background-image:radial-gradient(circle,#18181b 1px,transparent 1.2px);background-size:24px 24px;mask-image:radial-gradient(120px circle at var(--x) var(--y),#000,transparent 100%)}
@property --wave-radius{syntax:'<length>';inherits:false;initial-value:0px}
@keyframes dot-breathe{0%{--wave-radius:0px;opacity:.2}50%{--wave-radius:460px;opacity:.8}100%{--wave-radius:900px;opacity:.2}}
.settings-page :deep(.el-card){background:#fff}
.settings-sections button{min-height:76px;background:rgba(255,255,255,.94)}
.settings-sections button.active{border-color:#a1a1aa;background:#f4f4f5;box-shadow:0 0 0 2px rgba(161,161,170,.1)}
.provider-item{background:#fff}
@media(prefers-reduced-motion:reduce){.settings-dot-grid__wave{animation:none;--wave-radius:280px}}
.settings-sections{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:0 0 18px}.settings-sections button{display:grid;gap:4px;padding:14px 16px;border:1px solid var(--study-card-border);border-radius:12px;background:var(--study-surface-muted);color:var(--study-text-strong);text-align:left;cursor:pointer}.settings-sections button.active{border-color:var(--el-color-primary);background:var(--el-color-primary-light-9)}.settings-sections small{color:var(--study-text-secondary);font-size:11px}.add-actions{grid-template-columns:1fr}.appearance-grid{grid-template-columns:1fr}@media(max-width:720px){.settings-sections{grid-template-columns:1fr}.settings-sections button{padding:10px 12px}}
.settings-page{max-width:920px;margin:0 auto;padding-bottom:32px}.page-heading{display:flex;align-items:flex-start;justify-content:space-between;margin-bottom:18px}.page-heading h1{font-size:24px;line-height:1.3;color:#f7f2e9;font-weight:650;text-shadow:0 1px 8px rgba(0,0,0,.22)}.page-heading>div>p{margin-top:5px;color:rgba(247,242,233,.72);font-size:14px}.section-heading p{margin-top:5px;color:var(--el-text-color-secondary);font-size:14px}.model-panel,.advanced-panel{border:1px solid var(--study-card-border);border-radius:14px}.advanced-panel{margin-top:14px}.section-heading{display:flex;justify-content:space-between;align-items:center;margin-bottom:12px}.section-heading h2{font-size:17px}.provider-list{display:grid;gap:10px}.provider-item{display:grid;grid-template-columns:10px minmax(0,1fr) auto;align-items:center;gap:12px;min-height:68px;padding:11px 14px;border:1px solid var(--study-card-border);border-radius:12px;background:var(--el-bg-color)}.status-dot{width:9px;height:9px;border-radius:50%;background:#c8cdd4}.status-dot.ok{background:#2fbf71;box-shadow:0 0 0 3px rgba(47,191,113,.12)}.status-dot.error,.status-dot.missing{background:#e46b5d}.status-dot.configured{background:#d5a83e}.provider-main{min-width:0}.provider-name{display:flex;align-items:center;gap:8px;font-size:15px;font-weight:650}.default-badge{padding:2px 7px;border-radius:999px;background:#eef4f1;color:#396c5c;font-size:11px;font-weight:500}.provider-meta,.probe-message{margin-top:4px;color:var(--el-text-color-secondary);font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.provider-meta span{margin:0 6px}.probe-message{color:var(--study-text-strong)}.provider-actions{display:flex;align-items:center}.default-row{display:flex;justify-content:space-between;align-items:center;gap:18px;margin-top:14px;padding:14px;border-radius:12px;background:var(--el-fill-color-lighter)}.default-row>div{display:flex;flex-direction:column;gap:3px}.default-row small{color:var(--el-text-color-secondary)}.add-actions{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:14px}.add-button{height:44px;border-style:dashed}.advanced-panel :deep(.el-card__body){padding:0 18px}.advanced-panel :deep(.el-collapse){border:0}.collapse-title{display:flex;align-items:center;min-width:0;gap:9px}.collapse-title span{padding:1px 6px;border-radius:5px;background:var(--el-fill-color-light);color:var(--el-text-color-secondary);font-size:11px}.collapse-title small{color:var(--el-text-color-secondary);font-weight:400}.route-grid{display:grid;grid-template-columns:1fr 1fr;gap:14px;padding:4px 0 16px}.route-grid label{display:flex;flex-direction:column;gap:6px;color:var(--el-text-color-secondary);font-size:12px}.fallback-row{display:grid;grid-template-columns:minmax(240px,1fr) minmax(260px,1fr);align-items:center;gap:18px;padding:12px 0 16px;border-top:1px solid var(--study-card-border)}.fallback-row>div{display:flex;flex-direction:column;gap:4px}.fallback-row small,.usage-boundary{color:var(--study-text-secondary);font-size:11px}.usage-summary{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;padding:4px 0 10px}.usage-summary span{display:flex;flex-direction:column;padding:10px;border-radius:8px;background:var(--study-surface-muted);font-size:11px}.usage-summary b{margin-top:4px;font:600 18px var(--study-font-latin)}.compact-form{padding:4px 0 16px}.two-columns{display:grid;grid-template-columns:1fr 1fr;gap:14px}.field-hint{margin-left:10px;color:var(--el-text-color-secondary);font-size:12px}.form-actions{display:flex;gap:8px}.inline-message{margin-top:8px;color:var(--el-text-color-secondary);font-size:12px}.storage-head{display:flex;justify-content:space-between;align-items:center}.storage-head>div{display:flex;flex-direction:column;gap:3px}.storage-head small{color:var(--el-text-color-secondary)}.storage-list{margin:12px 0}.storage-row{display:grid;grid-template-columns:56px minmax(120px,1fr) 90px minmax(160px,1.4fr);align-items:center;gap:8px;min-height:40px;border-top:1px solid var(--study-card-border);font-size:12px}.storage-row span,.storage-row small{color:var(--study-text-secondary)}.protected-label{font-size:11px}.model-input{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:8px;width:100%}.dialog-advanced{margin-top:6px;border-top:1px solid var(--study-card-border)}
.capacity-card{display:flex;align-items:flex-start;justify-content:space-between;gap:14px;padding:13px;border:1px solid var(--study-card-border);border-radius:10px;background:var(--study-surface-muted)}.capacity-card>div{display:flex;flex-direction:column;gap:4px}.capacity-card span,.capacity-card small{color:var(--study-text-secondary);font-size:12px}.capacity-card b{font-size:14px}.capacity-card.attention{border-color:#d8b46b}.capacity-card.migration_review{border-color:#d98474}
.diagnostic-list{display:grid;gap:8px;margin:12px 0}.diagnostic-list>div{display:flex;align-items:center;flex-wrap:wrap;gap:8px}.diagnostic-list small{color:var(--study-text-secondary)}.price-grid{display:grid;grid-template-columns:minmax(180px,2fr) repeat(2,minmax(130px,1fr)) auto;gap:10px;align-items:end}.price-grid label{display:grid;gap:5px;color:var(--study-text-secondary);font-size:12px}.price-grid :deep(.el-input-number){width:100%}
.budget-heading{margin-top:22px;padding-top:16px;border-top:1px solid var(--study-card-border)}.budget-grid{grid-template-columns:repeat(2,minmax(170px,1fr)) auto}.budget-grid label{display:grid;gap:5px;color:var(--study-text-secondary);font-size:12px}
.model-discovery-hint{width:100%;margin-top:6px;color:var(--el-color-success);font-size:12px}
.appearance-panel { margin-bottom: 16px; }
.settings-page .add-actions{grid-template-columns:1fr}
.settings-page .appearance-grid{grid-template-columns:1fr}
.appearance-heading { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.appearance-heading h2 { font-size: 17px; }
.appearance-grid { display: grid; grid-template-columns: minmax(0, 1fr) 200px; align-items: center; gap: 24px; }
.appearance-controls { display: grid; gap: 8px; }
.appearance-control { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 40px; }
.appearance-control > span { flex: none; font-size: 13px; }
.appearance-preview { display: flex; align-items: center; justify-content: center; min-height: 184px; }
@media(max-width:720px) { .appearance-grid { grid-template-columns: minmax(0, 1fr); gap: 14px; } }
@media(max-width:720px){.settings-page{padding:0 2px 24px}.page-heading{align-items:center}.route-grid,.two-columns,.add-actions,.fallback-row,.usage-summary,.price-grid{grid-template-columns:1fr}.provider-item{grid-template-columns:10px minmax(0,1fr)}.provider-actions{grid-column:2;justify-content:flex-start}.default-row{align-items:stretch;flex-direction:column}.collapse-title small{display:none}.storage-row{grid-template-columns:48px 1fr 80px}.storage-row small{display:none}}
@media(max-width:720px){.settings-page{min-height:calc(100dvh - 68px);padding:20px 14px 32px;border-radius:14px}.settings-sections{gap:8px}.settings-sections button{min-height:0}.settings-page .page-heading h1{font-size:24px}.model-panel :deep(.el-card__body){padding:16px}.provider-actions{flex-wrap:wrap;gap:4px}.provider-actions .el-button{margin-left:0}}
.settings-page{width:100%;min-width:0}.settings-page .provider-item{background:#fff}.settings-page .page-heading{flex-wrap:wrap;gap:12px}.settings-page .page-heading>.el-button{max-width:100%}
</style>
