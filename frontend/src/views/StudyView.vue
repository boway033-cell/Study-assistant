<template>
  <div class="report-workspace">
    <KnowledgeScopeSelector v-if="!embedded" />
    <div v-if="!knowledgeBookIds.length" class="scope-required">
      <b>先选择研究书目</b><span>未选择不会自动扩大到整个资料库。</span>
    </div>
    <div v-else class="workspace-grid">
      <aside class="source-pane panel">
        <header><b>研究材料</b><small>{{ knowledgeBookIds.length }} 本书 · {{ selectedChapterIds.length }} 章 · {{ selectedNoteIds.length }} 条笔记</small></header>
        <el-input v-model="sourceQuery" clearable placeholder="筛选章节或笔记" />
        <section>
          <h3>书目与章节</h3>
          <div v-for="book in materialBooks" :key="book.id" class="source-book">
            <b>《{{ book.title }}》</b>
            <el-checkbox-group v-model="selectedChapterIds">
              <el-checkbox v-for="chapter in filteredChapters(book.chapters)" :key="chapter.id" :value="chapter.id">{{ chapter.label }}</el-checkbox>
            </el-checkbox-group>
          </div>
        </section>
        <section>
          <h3>已有笔记</h3>
          <el-checkbox-group v-model="selectedNoteIds">
            <el-checkbox v-for="note in filteredNotes" :key="note.id" :value="note.id"><span>{{ note.title }}</span><small>《{{ note.book_title }}》</small></el-checkbox>
          </el-checkbox-group>
          <el-empty v-if="!filteredNotes.length" description="当前范围暂无知识笔记" :image-size="52" />
        </section>
      </aside>

      <main class="report-pane panel">
        <header>
          <div><b>研究报告工作区</b><small>在这里完成跨文献比较、叙事综述与证据审查；成稿后送入写作作品库继续编辑。</small></div>
          <div class="report-head-actions"><el-button v-if="content" @click="copyReport">复制 Markdown</el-button><el-button v-if="content" type="primary" plain @click="immersive=true">沉浸阅读</el-button></div>
        </header>
        <div class="research-brief">
          <div class="method-row">
            <label>研读方式
              <el-select v-model="researchMode">
                <el-option v-for="item in researchModes" :key="item.value" :label="item.label" :value="item.value" />
              </el-select>
            </label>
            <label>推演深度
              <el-radio-group v-model="reasoningDepth">
                <el-radio-button value="standard">快速</el-radio-button>
                <el-radio-button value="deep">深度</el-radio-button>
              </el-radio-group>
            </label>
          </div>
          <p class="method-hint">{{ activeMode.description }} <span v-if="reasoningDepth==='deep'">{{ selectedNoteIds.length && !selectedChapterIds.length ? '仅选笔记时使用所选笔记，不扩展到全文。' : '深度模式分批阅读所选书目或章节全文，再规划与综合；长书耗时和模型用量会随文本量增加。' }}</span><span v-else>快速模式使用所选章节或笔记；未点选具体材料时按问题检索书目片段。</span></p>
          <div class="method-row writing-options">
            <label>成文方式
              <el-select v-model="writingStyle"><el-option label="连贯分析文章" value="analytical_essay"/><el-option label="结构化研究报告" value="structured_report"/></el-select>
            </label>
            <label>推演自由度
              <el-select v-model="extensionLevel"><el-option label="探索性延伸（推荐）" value="exploratory"/><el-option label="紧贴直接证据" value="grounded"/></el-select>
            </label>
            <label>目标字数
              <el-input-number v-model="targetLength" :min="800" :max="12000" :step="500" controls-position="right" />
            </label>
            <label>Writing DNA（可选）
              <el-select v-model="dnaProfileId" clearable placeholder="不校准表达"><el-option v-for="profile in readyDnaProfiles" :key="profile.id" :label="`${profile.name} · v${profile.current_version}`" :value="profile.id" /></el-select>
            </label>
          </div>
          <label>研究问题
            <el-input v-model="focus" type="textarea" :rows="3" maxlength="500" placeholder="例如：不同文献如何解释基层协同治理，其证据边界有何差异？" />
          </label>
          <label>用户补充维度（可选）
            <el-input v-model="framework" type="textarea" :rows="2" maxlength="400" placeholder="留空时由 AI 根据材料自主选择；也可补充必须比较的概念、案例或方法" />
          </label>
          <p v-if="knowledgeBookIds.length" class="method-hint">本次已选 {{ knowledgeBookIds.length }} 本资料、{{ selectedChapterIds.length }} 章、{{ selectedNoteIds.length }} 条笔记；任务内容将发送至<router-link to="/settings">设置中的研究模型供应商</router-link>。{{ reasoningDepth === 'deep' && !(selectedNoteIds.length && !selectedChapterIds.length) ? '可能分批发送所选范围的全文。' : '发送所选材料或检索片段。' }}</p>
          <div class="plan-actions">
            <el-button v-if="reasoningDepth === 'deep'" :disabled="loading" @click="openPlanEditor">{{ confirmedPlan ? '编辑已确认计划' : '拟定研究计划' }}</el-button>
            <el-button type="primary" size="large" :disabled="loading" @click="generate">{{ loading ? '研读任务已在后台运行' : '生成研究报告' }}</el-button>
            <span v-if="confirmedPlan && reasoningDepth === 'deep'">计划已确认 · {{ confirmedPlan.report_outline.length }} 个小节</span>
          </div>
          <section v-if="loading" class="task-monitor" aria-live="polite">
            <header><div><b>研读进度</b><small>{{ activeTaskId }}</small></div><el-button link type="danger" @click="cancelActiveTask">停止任务</el-button></header>
            <el-progress :percentage="progress" :indeterminate="progress===0" :stroke-width="8" />
            <div class="task-stages">
              <span v-for="(item,index) in taskStages" :key="item.key" :class="{active:index===currentStageIndex,done:index<currentStageIndex}">{{ index < currentStageIndex ? '✓' : index + 1 }} {{ item.label }}</span>
            </div>
            <p>{{ stage }}</p><small>页面关闭或连接短暂中断不会丢失任务；返回本页会自动恢复进度与结果。</small>
          </section>
        </div>

        <section v-if="hasPlan" class="research-plan">
          <header><div><b>AI 研究路径</b><small>这是可审查的分析计划，不展示或保存模型隐性推理</small></div><el-tag size="small" effect="plain">{{ activePlan.material_type }}</el-tag></header>
          <p v-if="activePlan.central_question" class="plan-question"><b>中心问题</b> {{ activePlan.central_question }}</p>
          <div class="plan-columns">
            <div v-if="activePlan.subquestions?.length"><h3>子问题</h3><ol><li v-for="item in activePlan.subquestions" :key="item">{{ item }}</li></ol></div>
            <div v-if="activePlan.analysis_axes?.length"><h3>分析维度</h3><ul><li v-for="item in activePlan.analysis_axes" :key="item">{{ item }}</li></ul></div>
            <div v-if="activePlan.evidence_needs?.length">
              <h3>证据需求</h3>
              <ul v-if="!activePlan.evidence_need_checks?.length"><li v-for="item in activePlan.evidence_needs" :key="item">{{ item }}</li></ul>
              <ul v-else class="need-checks">
                <li v-for="item in activePlan.evidence_need_checks" :key="item.need">
                  <strong>{{ item.need }}</strong>
                  <small>{{ searchPurpose[item.purpose] }} {{ searchStatus[item.status] || '待核查' }}</small>
                  <small v-if="item.queries?.length">检索词　{{ item.queries.join(' / ') }}</small>
                  <div v-if="item.source_refs?.length" class="source-links">
                    <button v-for="ref in item.source_refs" :key="ref" type="button" @click="openSourceRef(ref)">{{ ref }} ↗</button>
                  </div>
                </li>
              </ul>
            </div>
          </div>
          <div v-if="activePlan.argument_sections?.length" class="writing-section-plan">
            <h3>论证编排</h3>
            <ol><li v-for="item in activePlan.argument_sections" :key="item.title"><b>{{ item.title }}</b> · {{ item.purpose }}<small v-if="item.transition">{{ item.transition }}</small></li></ol>
          </div>
          <div v-if="activePlan.writing_sections?.length" class="writing-section-plan">
            <h3>成文分工</h3>
            <ol><li v-for="(section, index) in activePlan.writing_sections" :key="index">第 {{ index + 1 }} 段：{{ section.focus.join('、') }}<span v-if="section.parts > 1">（主题内 {{ section.part }}/{{ section.parts }}）</span></li></ol>
          </div>
        </section>

        <section v-if="liveDraft && !activeReport" class="research-plan">
          <header><b>{{ loading ? '正在成文' : '已保留的未完成草稿' }}</b><el-button @click="copyDraft">复制草稿</el-button></header>
          <article class="markdown-body report-content" v-html="renderMarkdown(liveDraft)" />
        </section>
        <el-alert v-if="reportViolations" type="warning" :closable="false" class="report-violations" :title="`AI 味硬性禁令检测：疑似违规 ${reportViolations.total} 处（${reportViolations.detail}），提示词已禁止这些写法，此为机器检测结果，请人工复核。`" :description="reportViolations.samples" />
        <article v-if="content" ref="reportArticle" class="markdown-body report-content" v-html="renderMarkdown(content)" />
        <el-empty v-else description="选择材料并提出研究问题；不勾选章节时，AI 会在所选书目范围内检索证据。" />
        <footer v-if="content" class="output-actions">
          <el-button type="success" :loading="depositing" @click="depositReview">保存批判性审查到知识库</el-button>
          <el-button type="primary" :loading="promotingReport" @click="continueWriting">继续写作 / 导出 Word</el-button>
          <el-button type="primary" plain @click="sendToPptx">发送到 PPTX 工作台</el-button>
        </footer>
      </main>

      <aside class="audit-pane panel">
        <header><div><b>来源与主张审计</b><small>{{ activeReport?.claims?.length || 0 }} 条主张 · AI 初判需核对原文</small></div><div class="claim-review-actions"><el-button v-if="activeReport?.claims?.length&&!editingClaims" size="small" text @click="beginClaimReview">人工复核</el-button><template v-if="editingClaims"><el-button size="small" text @click="cancelClaimReview">取消</el-button><el-button size="small" type="primary" :loading="savingClaims" @click="saveClaimReview">保存</el-button></template></div></header>
        <section v-if="activeReport" class="audit-status">
          <el-button size="small" :loading="auditing" :disabled="loading || editingClaims" @click="rerunAudit">{{ auditing ? '正在核查原文' : '重新核查原文与论证' }}</el-button>
          <el-alert :type="auditState.status === 'complete' ? 'success' : 'warning'" :closable="false" :title="auditStatusTitle" :description="auditState.error || '引文匹配针对本次核查的材料快照；主张的支持程度仍需人工复核。'" />
          <small v-if="auditState.included_refs">本轮核查 {{ auditState.included_refs }} 段材料，覆盖正文 {{ auditState.included_cited_refs }} / {{ auditState.cited_refs }} 个来源锚点；最多检查 12 条关键主张。未覆盖部分仍需核查。</small>
        </section>
        <section v-if="auditState.logic_review" class="logic-review">
          <h3>论证检查</h3><p v-if="auditState.logic_review.central_claim">{{ auditState.logic_review.central_claim }}</p>
          <div v-for="item in logicReviewGroups" :key="item.key"><b>{{ item.label }}</b><ul><li v-for="text in item.items" :key="text">{{ text }}</li></ul></div>
          <details v-if="auditState.suggested_claims?.length">
            <summary>AI 核查建议（已保留人工复核结果）</summary>
            <div v-for="item in auditState.suggested_claims" :key="item.claim">
              <p>{{ statusLabel(item.status) }} · {{ item.claim }}<small>{{ item.reason }}</small></p>
              <ClaimScopeChecks :checks="item.scope_checks" @open-source="openSourceRef" />
            </div>
          </details>
        </section>
        <section class="source-summary"><h3>本次来源</h3><button v-for="book in scopedBooks" :key="book.id" @click="router.push(`/reader/${book.id}`)">《{{ book.title }}》 ↗</button></section>
        <section v-if="activeReport?.evidence_summary" class="evidence-summary"><h3>跨文献关系（台账标签计数）</h3><div><span>共识 <b>{{ relationCount('consensus') }}</b></span><span>互补 <b>{{ relationCount('complementary') }}</b></span><span>冲突 <b>{{ relationCount('conflict') }}</b></span><span>待定 <b>{{ relationCount('unresolved') }}</b></span></div></section>
        <section>
          <h3>逐条核对主张</h3>
          <article v-for="(claim,index) in displayedClaims" :key="index" class="claim-card" :class="{editing:editingClaims}">
            <div class="claim-meta"><span :class="claim.status">{{ statusLabel(claim.status) }}</span><span>{{ relationLabel(claim.synthesis_relation) }}</span><span>{{ qualityLabel(claim.evidence_quality) }}</span><small>{{ confidenceLabel(claim.confidence) }}</small><small>{{ activeReport?.selection?.claims_reviewed_at && !claim.human_review_required ? '人工已复核' : '待人工核对' }}</small></div>
            <template v-if="editingClaims"><el-input v-model="claim.claim" type="textarea" :rows="2" maxlength="1000" /><div class="claim-edit-grid"><el-select v-model="claim.status"><el-option label="支持" value="supported"/><el-option label="部分支持" value="partial"/><el-option label="待核验" value="needs_review"/><el-option label="不支持" value="unsupported"/></el-select><el-select v-model="claim.synthesis_relation"><el-option label="共识" value="consensus"/><el-option label="互补" value="complementary"/><el-option label="冲突" value="conflict"/><el-option label="单一来源" value="single_source"/><el-option label="待定" value="unresolved"/></el-select><el-select v-model="claim.evidence_quality"><el-option label="高质量" value="high"/><el-option label="中等质量" value="moderate"/><el-option label="低质量" value="low"/><el-option label="极低质量" value="very_low"/><el-option label="未评估" value="not_assessed"/></el-select></div><el-input v-model="claim.reason" type="textarea" :rows="2" placeholder="判断理由"/><el-input v-model="claim.counterpoint" type="textarea" :rows="2" placeholder="反例、限制或适用边界"/><el-checkbox v-model="claim.human_review_required">仍需进一步人工核验</el-checkbox></template><p v-else>{{ claim.claim }}</p>
            <div v-if="editingClaims" class="claim-revision-tools">
              <el-select v-if="auditSourceOptions.length" v-model="claim.source_refs" multiple collapse-tags filterable
                placeholder="选择对应原文" aria-label="替换主张来源">
                <el-option v-for="source in claimSourceOptions(claim)" :key="source.anchor" :value="source.anchor"
                  :label="source.title ? source.title + ' · ' + source.anchor : source.anchor">
                  <span :title="source.excerpt">{{ source.title }} · {{ source.anchor }}</span>
                </el-option>
              </el-select>
              <el-checkbox v-if="canReviseSentence(index, claim)" :model-value="revisionClaimIndex === index"
                @change="value => revisionClaimIndex = value ? index : null">同步替换正文原句</el-checkbox>
              <el-button v-if="canCheckClaim(claim)" link type="primary" :loading="checkingClaim === index"
                :disabled="checkingClaim !== null" @click="checkClaim(index, claim)">仅核查这条主张</el-button>
              <div v-if="localClaimAudit?.index === index" class="claim-check-result">
                <b>AI 建议 · {{ statusLabel(localClaimAudit.result.status) }}</b>
                <span>{{ localClaimAudit.result.reason }}</span>
                <small v-if="localClaimAudit.result.counterpoint">{{ localClaimAudit.result.counterpoint }}</small>
                <el-button link type="primary" @click="applyClaimCheck(claim)">采用核查建议</el-button>
              </div>
            </div>
            <div v-else-if="activeReport" class="claim-inline-actions">
              <el-button link type="primary" size="small" @click="locateClaim(claim)">定位正文</el-button>
              <el-button link size="small" @click="beginClaimReview">修订与补证</el-button>
            </div>
            <div class="source-links"><button v-for="ref in claim.source_refs || []" :key="ref" @click="openSourceRef(ref)">{{ ref }} ↗</button><small v-if="!(claim.source_refs || []).length">无有效来源锚点</small></div>
            <em>{{ claim.reason }}</em><em v-if="claim.counterpoint" class="counterpoint">限制：{{ claim.counterpoint }}</em>
            <blockquote v-for="(quote, quoteIndex) in claim.evidence_quotes || []" :key="quoteIndex" class="evidence-quote"><small>{{ quote.matched ? quote.source_kind === 'note' ? '已匹配用户笔记（非书籍原文）' : '已匹配原文' : '未匹配所给材料，待核对' }}</small>{{ quote.quote }}</blockquote>
            <ClaimScopeChecks :checks="claim.scope_checks" @open-source="openSourceRef" />
            <em v-if="claim.bias_flags?.length" class="counterpoint">偏倚风险：{{ claim.bias_flags.join('；') }}</em>
            <em v-if="claim.alternative_explanations?.length" class="counterpoint">竞争解释：{{ claim.alternative_explanations.join('；') }}</em>
          </article>
          <el-empty v-if="!(activeReport?.claims || []).length" description="生成后显示逐条主张与来源" :image-size="54" />
        </section>
        <section v-if="activeReport?.open_questions?.length" class="open-questions"><h3>待继续核查</h3><ul><li v-for="item in activeReport.open_questions" :key="item">{{ item }}</li></ul></section>
        <section v-if="activeReport?.hypotheses?.length" class="open-questions"><h3>候选假设（需人工检验）</h3><ul><li v-for="item in activeReport.hypotheses" :key="item.statement"><b>{{ item.statement }}</b><small v-if="item.falsifier">挑战条件：{{ item.falsifier }}</small></li></ul></section>
        <section class="history"><h3>历史报告</h3><button v-for="report in scopedReports" :key="report.id" :class="{active:activeReport?.id===report.id}" @click="openReport(report)">{{ report.created_at?.slice(0,16).replace('T',' ') }}<small>{{ report.focus || '未命名研究问题' }}</small></button></section>
      </aside>
    </div>
    <StudyPlanDialog v-model:open="planOpen" :plan="editablePlan" :busy="planning" :error="planError"
      @preview="draftWithAi" @confirm="confirmPlan" />
    <el-drawer v-model="immersive" :title="activeReport?.focus || '研究报告'" size="100%" destroy-on-close class="immersive-report-drawer">
      <div class="immersive-report">
        <main><div class="immersive-kicker">CRITICAL REVIEW · {{ activeReport?.research_mode || 'adaptive' }}</div><article class="markdown-body" v-html="renderMarkdown(content)" /></main>
        <aside><h2>证据审查</h2><div class="immersive-counts"><span>共识 <b>{{ relationCount('consensus') }}</b></span><span>互补 <b>{{ relationCount('complementary') }}</b></span><span>冲突 <b>{{ relationCount('conflict') }}</b></span><span>待定 <b>{{ relationCount('unresolved') }}</b></span></div><article v-for="(claim,index) in activeReport?.claims || []" :key="index"><b>{{ claim.claim }}</b><small>{{ relationLabel(claim.synthesis_relation) }} · {{ qualityLabel(claim.evidence_quality) }} · {{ statusLabel(claim.status) }}</small></article></aside>
      </div>
      <template #footer><div class="note-reader-actions"><el-button type="success" :loading="depositing" @click="depositReview">保存批判性审查到知识库</el-button><el-button @click="immersive=false">完成阅读</el-button></div></template>
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import ClaimScopeChecks from '../components/ClaimScopeChecks.vue'
import StudyPlanDialog from '../components/StudyPlanDialog.vue'
import KnowledgeScopeSelector from '../components/KnowledgeScopeSelector.vue'
import { knowledgeBooks, knowledgeBookIds, loadKnowledgeBooks } from '../stores/knowledgeScope'
import { cancelTask, getBook, subscribeTask, studyOverview, estimateStudyOverview, previewStudyPlan, studyReports, getStudyReport, estimateStudyReportAudit, auditStudyReport, listKnowledgeRecords, listWritingProfiles, depositStudyReport, updateStudyReportClaims, checkStudyClaim, promoteStudyReport } from '../api'
import { renderMarkdown } from '../utils/markdown'
import { notifyTaskSubmitted } from '../stores/taskCenter'

defineProps({ embedded: { type: Boolean, default: false } })
const researchModes = [
  { value: 'adaptive', label: 'AI 自主研读（推荐）', description: '先判断材料与问题类型，再自主选择分析维度和报告结构，不套用固定期刊模板。' },
  { value: 'comparative', label: '观点与理论比较', description: '比较概念、机制、证据和适用边界，只保留对当前问题有效的维度。' },
  { value: 'critical', label: '证据与方法审查', description: '重点检查证据强度、替代解释、反例、方法限制与因果外推。' },
  { value: 'gap', label: '研究缺口探索', description: '梳理共识与分歧，找出材料尚未回答的问题和下一步研究方向。' },
]
const router = useRouter()
const route = useRoute()
const promotingReport = ref(false)
const continueWriting = async () => {
  if (!activeReport.value?.id) return ElMessage.warning('请先生成或打开报告')
  promotingReport.value = true
  try {
    const output = await promoteStudyReport(activeReport.value.id)
    router.push({ path: '/writing', query: { outputId: output.id } })
  } catch (error) { ElMessage.error(error.message) }
  finally { promotingReport.value = false }
}
const materialBooks = ref([]), notes = ref([]), selectedChapterIds = ref([]), selectedNoteIds = ref([])
const sourceQuery = ref(''), focus = ref(''), framework = ref(''), content = ref('')
const researchMode = ref('adaptive'), reasoningDepth = ref('deep')
const writingStyle = ref('analytical_essay'), extensionLevel = ref('exploratory'), targetLength = ref(3000), dnaProfileId = ref(null)
const readyDnaProfiles = ref([])
const reportViolations = computed(() => {
  const v = activeReport.value?.selection?.ai_tone_violations
  if (!v || typeof v !== 'object') return null
  const items = [['“不是……而是……”句式', v.not_but], ['翻案式铺垫', v.fan_an], ['定语后置嫌疑', v.postposed_attr], ['例证复用', Array.isArray(v.repeated_example_pairs) ? v.repeated_example_pairs.map(pair => `${pair[0]} ≈ ${pair[1]}`) : null]]
  const hits = items.filter(([, list]) => Array.isArray(list) && list.length)
  if (!hits.length) return null
  return { total: hits.reduce((sum, [, list]) => sum + list.length, 0), detail: hits.map(([label, list]) => `${label} ${list.length} 处`).join('、'), samples: hits.flatMap(([, list]) => list).slice(0, 4).join('；') }
})
const loading = ref(false), progress = ref(0), stage = ref(''), reports = ref([]), activeReport = ref(null)
const auditing = ref(false)
let auditAbortController = null
const AUDIT_TASK_KEY = 'sa-study-audit-task'
const auditState = computed(() => activeReport.value?.source_audit || {})
const auditStatusTitle = computed(() => ({ complete: '原文与论证自动核查已完成', running: '正在核查原文与论证', queued: '来源核查正在排队', failed: '正文已保留，来源核查未完成', not_checked: '该报告尚未进行原文核查' }[auditState.value.status] || '该报告尚未进行原文核查'))
const logicReviewGroups = computed(() => [
  { key: 'gaps', label: '推理跳步' }, { key: 'repetition', label: '重复论证' }, { key: 'unsupported_conclusions', label: '超出证据的结论' },
].map(item => ({ ...item, items: auditState.value.logic_review?.[item.key] || [] })).filter(item => item.items.length))
const activeTaskId = ref('')
const livePlan = ref({})
const liveDraft = ref('')
const copyDraft = async () => { await navigator.clipboard.writeText(liveDraft.value); ElMessage.success('已复制草稿') }
const taskStages = [
  { key: 'overview', label: '汇总材料' }, { key: 'evidence-reading', label: '分批研读' }, { key: 'research-plan', label: '规划问题' },
  { key: 'evidence', label: '检索证据' }, { key: 'synthesis', label: '综合写作' },
  { key: 'source-audit', label: '原文核查' }, { key: 'done', label: '保存报告' },
]
let taskAbortController = null
const ACTIVE_TASK_KEY = 'sa-study-active-task'
const depositing = ref(false)
const editingClaims=ref(false),savingClaims=ref(false),claimDraft=ref([])
const reportArticle = ref(null)
const revisionClaimIndex = ref(null)
const checkingClaim = ref(null)
const localClaimAudit = ref(null)
const auditSourceOptions = computed(() => activeReport.value?.selection?.audit_source_options || [])
const immersive = ref(false)
const activeMode = computed(() => researchModes.find(item => item.value === researchMode.value) || researchModes[0])
const activePlan = computed(() => activeReport.value?.research_plan || livePlan.value || {})
const currentStageIndex = computed(() => {
  if (progress.value >= 100) return taskStages.length - 1
  const index = taskStages.findIndex(item => item.key === stageKey.value)
  return index < 0 ? 0 : index
})
const stageKey = ref('overview')
const hasPlan = computed(() => ['central_question', 'subquestions', 'analysis_axes', 'evidence_needs', 'argument_sections', 'writing_sections'].some(key => activePlan.value[key]?.length))
const searchPurpose = { support: '支持证据', challenge: '反证', method: '方法核对', boundary: '适用边界', background: '背景' }
const searchStatus = { candidate_found: '已纳入候选片段', no_candidate: '未检出候选片段', not_in_context: '检出候选但未纳入材料包' }
const scopedBooks = computed(() => knowledgeBooks.value.filter(book => knowledgeBookIds.value.includes(book.id)))
const sameScope = (ids = []) => { const a = [...ids].sort((x,y) => x-y), b = [...knowledgeBookIds.value].sort((x,y) => x-y); return a.length === b.length && a.every((id,i) => id === b[i]) }
const scopedReports = computed(() => reports.value.filter(report => sameScope(report.book_ids)))
const filteredNotes = computed(() => notes.value.filter(note => !sourceQuery.value || `${note.title}${note.book_title}`.toLowerCase().includes(sourceQuery.value.toLowerCase())))
const filteredChapters = items => items.filter(item => !sourceQuery.value || item.label.toLowerCase().includes(sourceQuery.value.toLowerCase()))
const displayedClaims=computed(()=>editingClaims.value?claimDraft.value:(activeReport.value?.claims||[]))
const flatten = (nodes, depth = 0, out = []) => { for (const node of nodes) { out.push({ id: node.id, label: '　'.repeat(depth) + node.title }); flatten(node.children || [], depth + 1, out) } return out }
const loadMaterials = async () => { const books = []; for (const book of scopedBooks.value) { try { const detail = await getBook(book.id); books.push({ ...book, chapters: flatten(detail.chapters || []) }) } catch { books.push({ ...book, chapters: [] }) } } materialBooks.value = books; try { const result = await listKnowledgeRecords({ book_ids: knowledgeBookIds.value, record_types: ['note'] }); notes.value = result.items || [] } catch { notes.value = [] } }
const loadReports = async () => { try { const result=await studyReports(1,50); reports.value = result.items || [] } catch (error) { ElMessage.error(error.message) } }
const openReport = async report => { try { const full=report.content!==undefined?report:await getStudyReport(report.id); editingClaims.value=false;claimDraft.value=[]; activeReport.value = full; content.value = full.content; focus.value = full.focus || focus.value; framework.value = full.framework || framework.value; researchMode.value = full.research_mode || full.selection?.research_mode || 'adaptive'; reasoningDepth.value = full.reasoning_depth || full.selection?.reasoning_depth || 'standard'; writingStyle.value=full.writing_style||full.selection?.writing_style||'analytical_essay';extensionLevel.value=full.extension_level||full.selection?.extension_level||'exploratory';targetLength.value=Number(full.target_length||full.selection?.target_length)||3000;dnaProfileId.value=full.selection?.dna_profile_id??null; selectedChapterIds.value = full.selection?.chapter_ids || []; selectedNoteIds.value = full.selection?.note_ids || [] } catch(error){ ElMessage.error(`无法打开研究报告：${error.message}`) } }
const followStudyTask = async taskId => {
  taskAbortController?.abort()
  const controller = new AbortController()
  taskAbortController = controller
  activeTaskId.value = taskId
  localStorage.setItem(ACTIVE_TASK_KEY, taskId)
  loading.value = true
  try {
    const task = await subscribeTask(taskId, next => {
      progress.value = Math.round((next.progress || 0) * 100)
      stage.value = next.message || next.stage || '处理中'
      stageKey.value = next.stage || stageKey.value
      if (next.result?.research_plan) livePlan.value = next.result.research_plan
      if (next.result?.draft_markdown) liveDraft.value = next.result.draft_markdown
    }, { signal: controller.signal })
    if (task.result?.report_id && ['failed', 'cancelled'].includes(task.status) && !editingClaims.value) {
      await loadReports()
      await openReport({ id: task.result.report_id })
    }
    if (task.status === 'failed') throw new Error(task.error || task.message || '任务未完成')
    // 用户主动停止不是失败：草稿已由后端逐段写入任务结果，这里不做红色错误提示。
    if (task.status === 'cancelled') {
      ElMessage.info(task.result?.report_id ? '已停止任务，已保存正文可单独重跑核查' : liveDraft.value ? '已停止任务，已完成的草稿已保留' : '已停止任务')
      return
    }
    progress.value = 100
    stageKey.value = 'done'
    await loadReports()
    const latest = reports.value.find(report => report.id === task.result?.report_id) || scopedReports.value[0]
    if (latest && !editingClaims.value) await openReport(latest)
    if (activeReport.value?.source_audit?.status === 'complete') ElMessage.success('研究报告与原文核查已完成，主张仍需人工复核')
    else ElMessage.warning('报告正文已保留，原文核查未完成，可单独重跑核查')
  } catch (error) {
    if (error?.name === 'AbortError') return
    ElMessage.error(`生成失败：${error.message}`)
  } finally {
    if (taskAbortController === controller && !controller.signal.aborted) {
      localStorage.removeItem(ACTIVE_TASK_KEY)
      loading.value = false
      activeTaskId.value = ''
    }
  }
}
const studyRequest = computed(() => ({
  book_ids: [...knowledgeBookIds.value], chapter_ids: [...selectedChapterIds.value], note_ids: [...selectedNoteIds.value],
  focus: focus.value.trim(), framework: framework.value.trim(), research_mode: researchMode.value,
  reasoning_depth: reasoningDepth.value, writing_style: writingStyle.value, extension_level: extensionLevel.value,
  target_length: targetLength.value, profile_id: dnaProfileId.value,
}))
const planOpen = ref(false)
const planning = ref(false)
const planError = ref('')
const confirmedPlan = ref(null)
const editablePlan = ref(null)
watch(studyRequest, () => {
  confirmedPlan.value = null
  editablePlan.value = null
  planOpen.value = false
})

const openPlanEditor = () => {
  if (!focus.value.trim()) return ElMessage.warning('请先写明研究问题')
  planError.value = ''
  editablePlan.value = confirmedPlan.value || editablePlan.value || {
    central_question: focus.value.trim().slice(0, 180), material_type: '',
    subquestions: [], analysis_axes: [], evidence_needs: [],
    report_outline: [{ title: '', purpose: '', transition: '', evidence_needs: [] }],
  }
  planOpen.value = true
}
const draftWithAi = async () => {
  const snapshot = studyRequest.value
  planning.value = true
  planError.value = ''
  try {
    const plan = await previewStudyPlan(snapshot)
    if (snapshot === studyRequest.value) editablePlan.value = plan
  } catch (error) {
    if (snapshot === studyRequest.value) planError.value = error.message
  } finally {
    planning.value = false
  }
}
const confirmPlan = (plan) => {
  confirmedPlan.value = plan
  editablePlan.value = plan
  planOpen.value = false
}
const generate = async () => {
  if (!focus.value.trim()) return ElMessage.warning('请先写明研究问题')
  if (reasoningDepth.value === 'deep' && !confirmedPlan.value) return openPlanEditor()
  const request = { ...studyRequest.value }
  if (reasoningDepth.value === 'deep') request.research_plan = confirmedPlan.value
  let cap
  try {
    const estimate = await estimateStudyOverview(request)
    if (!estimate.configured) return ElMessage.warning('研究模型尚未配置，请先在设置中添加并检测模型')
    const suggested = Math.min(2_000_000, Math.ceil(estimate.estimated_tokens * 1.5))
    const callCap = Math.min(200, Math.max(estimate.estimated_calls, estimate.estimated_calls * 2))
    const cost = estimate.estimated_cost_cny == null ? '费率未设置，费用未知' : `约 ¥${estimate.estimated_cost_cny}`
    const { value } = await ElMessageBox.prompt(
      `材料约 ${estimate.material_chars.toLocaleString()} 字；${estimate.provider_name} / ${estimate.model}；预计 ${estimate.estimated_calls} 次调用、输入 ${estimate.estimated_input_tokens.toLocaleString()} + 输出 ${estimate.estimated_output_tokens.toLocaleString()} 估算 Token；${cost}。本任务调用上限 ${callCap} 次。${estimate.boundary}`,
      '确认本次 AI 用量上限',
      { confirmButtonText: '确认并开始', cancelButtonText: '返回调整材料', inputValue: String(suggested),
        inputPlaceholder: '输入本任务最大估算 Token',
        inputValidator: text => Number.isInteger(Number(text)) && Number(text) >= estimate.estimated_tokens && Number(text) <= 2_000_000 ? true : `请输入 ${estimate.estimated_tokens}–2,000,000 之间的整数` }
    )
    cap = { budget_max_tokens: Number(value), budget_max_calls: callCap,
      route_signature: estimate.route_signature }
  } catch (error) {
    if (error === 'cancel' || error === 'close') return
    return ElMessage.error(`无法预估任务用量：${error.message || error}`)
  }
  loading.value = true
  progress.value = 0
  stageKey.value = 'overview'
  stage.value = '正在提交到全局任务中心'
  livePlan.value = {}
  liveDraft.value = ''
  activeReport.value = null
  content.value = ''
  try {
    const response = await studyOverview({ ...request, ...cap })
    notifyTaskSubmitted()
    followStudyTask(response.task_id)
  } catch (error) {
    loading.value = false
    ElMessage.error(`无法提交研读任务：${error.message}`)
  }
}
const cancelActiveTask = async () => {
  if (!activeTaskId.value) return
  try {
    await cancelTask(activeTaskId.value)
    stage.value = '正在安全停止任务…'
  } catch (error) { ElMessage.error(`无法停止任务：${error.message}`) }
}
const followAuditTask = async taskId => {
  auditAbortController?.abort()
  const controller = new AbortController()
  auditAbortController = controller
  auditing.value = true
  localStorage.setItem(AUDIT_TASK_KEY, taskId)
  try {
    const task = await subscribeTask(taskId, () => {}, { signal: controller.signal })
    if (task.status === 'failed') throw new Error(task.error || '原文核查未完成')
    await loadReports()
    if (activeReport.value?.id === task.result?.report_id && !editingClaims.value) await openReport({ id: task.result.report_id })
    if (task.status === 'cancelled') return ElMessage.info('已停止原文核查，正文和人工复核结果已保留')
    ElMessage.success('原文与论证核查已完成，正文和人工复核结果已保留')
  } catch (error) {
    if (error?.name !== 'AbortError') {
      if (activeReport.value?.id && !editingClaims.value) await openReport({ id: activeReport.value.id })
      ElMessage.error(error.message || '核查失败，可稍后重试')
    }
  } finally {
    if (auditAbortController === controller && !controller.signal.aborted) {
      localStorage.removeItem(AUDIT_TASK_KEY)
      auditing.value = false
    }
  }
}
const rerunAudit = async () => {
  const reportId = activeReport.value?.id
  if (!reportId) return
  try {
    const estimate = await estimateStudyReportAudit(reportId)
    if (!estimate.configured) return ElMessage.warning('请先在设置中配置研究模型')
    const suggested = Math.min(2_000_000, Math.ceil(estimate.estimated_tokens * 1.5))
    const { value } = await ElMessageBox.prompt(
      `核查约 ${estimate.material_chars.toLocaleString()} 字原文；${estimate.provider_name} / ${estimate.model}；预计 1 次调用、${estimate.estimated_tokens.toLocaleString()} 估算 Token，最多允许 3 次调用。${estimate.boundary}`,
      '确认原文核查用量', { inputValue: String(suggested), confirmButtonText: '开始核查', cancelButtonText: '取消',
        inputValidator: text => Number.isInteger(Number(text)) && Number(text) >= estimate.estimated_tokens && Number(text) <= 2_000_000 ? true : `请输入 ${estimate.estimated_tokens}–2,000,000 之间的整数` },
    )
    const response = await auditStudyReport(reportId, { budget_max_tokens: Number(value), budget_max_calls: 3, route_signature: estimate.route_signature })
    notifyTaskSubmitted()
    followAuditTask(response.task_id)
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(error.message || '无法提交原文核查')
  }
}
const copyReport = async () => { try { await navigator.clipboard.writeText(content.value); ElMessage.success('Markdown 已复制') } catch { ElMessage.warning('请手动复制') } }
const depositReview = async () => { if(!activeReport.value?.id)return ElMessage.warning('请先生成或打开报告');depositing.value=true;try{const result=await depositStudyReport(activeReport.value.id,{include_report_note:true,include_claim_cards:true});await loadMaterials();ElMessage.success(`已沉淀审查笔记和 ${result.claim_count} 张证据卡；重复保存不会产生副本`)}catch(error){ElMessage.error(error.message)}finally{depositing.value=false} }
const beginClaimReview = () => {
  revisionClaimIndex.value = null
  localClaimAudit.value = null
  claimDraft.value = JSON.parse(JSON.stringify(activeReport.value?.claims || []))
  editingClaims.value = true
}
const cancelClaimReview = () => {
  claimDraft.value = []
  editingClaims.value = false
  revisionClaimIndex.value = null
  localClaimAudit.value = null
}
const claimSourceOptions = (claim) => [
  ...auditSourceOptions.value,
  ...(claim.source_refs || []).filter(ref => !auditSourceOptions.value.some(source => source.anchor === ref))
    .map(anchor => ({ anchor })),
]
const canCheckClaim = (claim) => claim.claim?.trim() && claim.source_refs?.length &&
  claim.source_refs.every(ref => auditSourceOptions.value.some(source => source.anchor === ref))
const canReviseSentence = (index, claim) => {
  const original = activeReport.value?.claims?.[index]?.claim
  return original && claim.claim.trim() && claim.claim.trim() !== original &&
    (content.value.split(original).length === 2)
}
const locateClaim = (claim) => {
  const target = [...(reportArticle.value?.querySelectorAll('p, li, blockquote') || [])]
    .find(node => node.textContent.includes(claim.claim))
  if (!target) return ElMessage.info('未找到逐字对应的正文，可从下方引文核对原文')
  target.scrollIntoView({ block: 'center', behavior: 'smooth' })
  target.classList.add('located-claim')
  setTimeout(() => target.classList.remove('located-claim'), 2400)
}
async function checkClaim(index, claim) {
  const reportId = activeReport.value.id
  const statement = claim.claim.trim()
  const refs = [...claim.source_refs]
  checkingClaim.value = index
  localClaimAudit.value = null
  try {
    const result = await checkStudyClaim(reportId, { claim: statement, source_refs: refs })
    if (editingClaims.value && claimDraft.value[index] === claim && activeReport.value?.id === reportId) {
      localClaimAudit.value = { index, statement, refs, result }
    }
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    checkingClaim.value = null
  }
}
function applyClaimCheck(claim) {
  const audit = localClaimAudit.value
  if (claim.claim.trim() !== audit.statement || JSON.stringify(claim.source_refs) !== JSON.stringify(audit.refs)) {
    localClaimAudit.value = null
    return ElMessage.warning('主张或引用已改变，请重新核查')
  }
  const { status, reason, counterpoint, confidence } = audit.result
  Object.assign(claim, { status, reason, counterpoint, confidence, human_review_required: true })
  localClaimAudit.value = null
}
async function saveClaimReview() {
  if (claimDraft.value.some(claim => !claim.claim?.trim())) return ElMessage.warning('主张文本不能为空')
  savingClaims.value = true
  try {
    const index = revisionClaimIndex.value
    const revised = claimDraft.value[index]
    const paragraphRevision = revised && canReviseSentence(index, revised)
      ? { previous: activeReport.value.claims[index].claim, revised: revised.claim.trim() }
      : undefined
    activeReport.value = await updateStudyReportClaims(activeReport.value.id, claimDraft.value, paragraphRevision)
    content.value = activeReport.value.content
    cancelClaimReview()
    await loadReports()
    ElMessage.success('复核结果已保存')
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    savingClaims.value = false
  }
}
const sendToPptx = () => {
  const report = activeReport.value
  const books = report?.book_ids?.length ? report.book_ids : knowledgeBookIds.value
  sessionStorage.setItem('deckSelectedText', report?.id ? '' : content.value.slice(0, 20000))
  sessionStorage.setItem('deckSourceBookIds', JSON.stringify(books))
  sessionStorage.setItem('deckSourceReportId', String(report?.id || ''))
  sessionStorage.setItem('deckSourceChapterIds', JSON.stringify(report?.selection?.chapter_ids || selectedChapterIds.value))
  router.push({ path: '/literature-workbench', query: { from: 'research-report', bookId: books[0] } })
}
const openSourceRef = refText => { const match = String(refText).match(/^B(\d+)(?::CH\d+)?(?::P(\d+)(?:-\d+)?)?/); if (!match) return ElMessage.warning('来源锚点无法定位'); router.push({ path: `/reader/${match[1]}`, query: match[2] ? { page: match[2] } : {} }) }
const statusLabel = status => ({ supported: '支持', partial: '部分支持', needs_review: '待核验', unsupported: '不支持' }[status] || '待核验')
const confidenceLabel = confidence => ({ high: '高置信', medium: '中置信', low: '低置信' }[confidence] || '低置信')
const relationLabel = relation => ({ consensus:'共识', complementary:'互补', conflict:'冲突', single_source:'单一来源', unresolved:'待定' }[relation] || '待定')
const qualityLabel = quality => ({ high:'高质量', moderate:'中等质量', low:'低质量', very_low:'极低质量', not_assessed:'未评估' }[quality] || '未评估')
const relationCount = relation => activeReport.value?.evidence_summary?.relations?.[relation] || 0
const resetScope = async () => { activeReport.value = null; content.value = ''; selectedChapterIds.value = []; selectedNoteIds.value = []; await loadMaterials() }
// 挂载阶段 loadKnowledgeBooks() 填充书目也会触发这个 watcher，而紧接着
// onMounted 自己会加载一次材料；不加这个开关，每本书的详情会请求两遍。
let initialised = false
// knowledgeBookIds 每次由 setKnowledgeScope 整体替换，引用比较即可感知变化。
watch(knowledgeBookIds, () => { if (initialised) resetScope() })
onMounted(async () => {
  await loadKnowledgeBooks()
  await Promise.all([loadMaterials(), loadReports(), listWritingProfiles().then(r => { readyDnaProfiles.value = (r.items || []).filter(item => item.status === 'ready') }).catch(() => {})])
  const reportId = Number(route.query.reportId)
  if (!reportId && typeof route.query.focus === 'string') {
    focus.value = route.query.focus.slice(0, 500)
    researchMode.value = 'gap'
  }
  if (Number.isInteger(reportId) && reportId > 0) {
    const report = reports.value.find(item => item.id === reportId) || { id: reportId }
    await openReport(report)
  }
  const taskId = String(route.query.taskId || localStorage.getItem(ACTIVE_TASK_KEY) || '')
  if (taskId) followStudyTask(taskId)
  const auditTaskId = String(route.query.auditTaskId || localStorage.getItem(AUDIT_TASK_KEY) || '')
  if (auditTaskId) followAuditTask(auditTaskId)
  initialised = true
})
onBeforeUnmount(() => { taskAbortController?.abort(); auditAbortController?.abort() })
</script>

<style scoped>
.plan-question { margin: 0 14px 8px; font-size: 13px; overflow-wrap: anywhere; }
.need-checks { display: grid; gap: 8px; }
.need-checks small, .writing-section-plan small { display: block; color: var(--study-text-secondary); overflow-wrap: anywhere; }
.claim-revision-tools,.claim-check-result{display:grid;gap:5px;justify-items:start;margin:7px 0}.claim-check-result{padding:8px;background:var(--study-surface-muted);border-radius:5px;font-size:12px}.report-content :deep(.located-claim){background:#f4e4bc;outline:3px solid #f4e4bc}
.plan-actions{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.plan-actions span{font-size:12px;color:var(--el-color-success)}
.report-workspace{max-width:1560px}.scope-required{display:flex;flex-direction:column;gap:6px;padding:40px;border:1px dashed #d8c7b0;border-radius:12px;background:#f7f2e9;text-align:center}.workspace-grid{display:grid;grid-template-columns:280px minmax(520px,1fr) 320px;gap:10px;align-items:start}.panel{overflow:hidden;border:1px solid #e5e7eb;border-radius:11px;background:#fffdf9;box-shadow:0 1px 2px rgba(15,23,42,.06)}.panel>header{display:flex;align-items:center;justify-content:space-between;padding:13px 14px;border-bottom:1px solid #ece4d8}.panel>header>div,.source-pane header,.audit-pane header{display:flex;flex-direction:column}.panel header small{color:var(--el-text-color-secondary);font-size:11px}.source-pane>.el-input{margin:10px;width:calc(100% - 20px)}.source-pane section,.audit-pane>section{padding:0 12px 12px;border-top:1px solid #eee7dc}.panel h3{margin:12px 0 8px;color:#786b5b;font-size:12px}.source-book>b{display:block;margin:9px 0 4px;font-size:13px}.source-pane :deep(.el-checkbox-group){display:grid;gap:2px}.source-pane :deep(.el-checkbox){height:auto;margin:0;padding:4px 0;white-space:normal}.source-pane :deep(.el-checkbox__label){display:flex;min-width:0;flex-direction:column;font-size:12px}.source-pane :deep(.el-checkbox__label small){color:#988b7b}.report-pane{min-height:700px}.research-brief{display:grid;gap:10px;padding:14px;background:#f8f3ea}.method-row{display:grid;grid-template-columns:minmax(220px,1fr) auto;gap:12px}.research-brief label{display:grid;gap:5px;color:#675d50;font-size:12px;font-weight:700}.method-hint{margin:0;padding:8px 10px;border-left:2px solid var(--study-ink-soft);background:rgba(255,255,255,.55);color:#75695c;font-size:11px;line-height:1.6}.progress span{font-size:11px;color:#7b7165}.research-plan{margin:14px;border:1px solid #e7ddcf;border-radius:9px;background:#fffcf7}.research-plan>header{display:flex;align-items:center;justify-content:space-between;padding:11px 12px;border-bottom:1px solid #eee5d9}.research-plan>header div{display:flex;flex-direction:column}.research-plan>header small{color:#8b7f71;font-size:10px}.plan-columns{display:grid;grid-template-columns:1.25fr 1fr 1fr;gap:10px;padding:0 12px 10px}.plan-columns ol,.plan-columns ul,.open-questions ul{margin:0;padding-left:18px;color:#5e554b;font-size:11px;line-height:1.65}.report-content{max-height:calc(100vh - 430px);min-height:300px;overflow-y:auto;padding:18px 24px;line-height:1.9}.report-violations{margin:14px 14px 0}.output-actions{display:flex;justify-content:flex-end;gap:7px;padding:12px;border-top:1px solid #ece4d8}.source-summary{display:grid;gap:5px}.source-summary button,.history button{padding:7px;border:0;border-radius:7px;background:#f7f1e7;color:#82582e;cursor:pointer;text-align:left;transition:transform .15s ease,background-color .15s ease}.source-summary button:hover,.history button:hover,.source-links button:hover{transform:translateY(-1px);background:#f0e5d5}.claim-card{margin-bottom:8px;padding:9px;border:1px solid #ece3d7;border-radius:8px;box-shadow:0 1px 2px rgba(15,23,42,.04)}.claim-meta{display:flex;align-items:center;gap:7px}.claim-meta span,.claim-meta small{font-size:10px}.claim-meta span:first-child{font-weight:700}.claim-meta span.supported{color:#327052}.claim-meta span.partial{color:#8b6a20}.claim-meta span.needs_review{color:#b5661f}.claim-meta span.unsupported{color:#ad4242}.claim-meta small{margin-left:auto;color:#948779}.claim-card p{margin:7px 0;font-size:12px;line-height:1.55}.claim-card em{display:block;color:#817569;font-size:11px;font-style:normal;line-height:1.5}.claim-card .counterpoint{margin-top:4px;color:#8b5f46}.source-links{display:flex;flex-wrap:wrap;gap:4px;margin-bottom:6px}.source-links button{padding:2px 5px;border:0;border-radius:4px;background:#f5eee3;color:#8a5d31;cursor:pointer;font-size:9px;transition:transform .15s ease,background-color .15s ease}.source-links small{color:#a39688;font-size:10px}.history{display:grid;gap:5px}.history button{display:flex;flex-direction:column}.history button.active{outline:1px solid var(--study-ink-soft)}.history small{overflow:hidden;color:#82776a;text-overflow:ellipsis;white-space:nowrap}.open-questions li+li{margin-top:4px}@media(max-width:1240px){.workspace-grid{grid-template-columns:250px minmax(480px,1fr)}.audit-pane{grid-column:1/-1}}@media(max-width:780px){.workspace-grid{grid-template-columns:1fr}.audit-pane{grid-column:auto}.method-row,.plan-columns{grid-template-columns:1fr}.output-actions{flex-wrap:wrap;justify-content:flex-start}}
.evidence-summary>div{display:grid;grid-template-columns:1fr 1fr;gap:5px}.evidence-summary span{display:flex;justify-content:space-between;padding:6px 7px;border-radius:6px;background:#f7f1e7;color:#786b5b;font-size:11px}.claim-review-actions{display:flex!important;align-items:center;flex-direction:row!important}.claim-card.editing{display:grid;gap:7px}.claim-edit-grid{display:grid;grid-template-columns:1fr 1fr 1fr;gap:5px}.open-questions li{display:flex;flex-direction:column}.open-questions li small{margin-top:3px;color:#8b7460}
.report-head-actions{display:flex;gap:7px}.immersive-report{display:grid;grid-template-columns:minmax(0,1fr) 320px;gap:48px;width:min(100%,1280px);margin:0 auto;padding:10px 8px 72px}.immersive-report>main{min-width:0}.immersive-kicker{margin-bottom:20px;color:var(--study-ink-soft);font-size:10px;letter-spacing:1.5px}.immersive-report>main>.markdown-body{width:min(100%,76ch);font-family:var(--study-font-reading);font-size:17px;line-height:1.95}.immersive-report>aside{position:sticky;top:0;align-self:start;padding-left:22px;border-left:1px solid var(--study-card-border)}.immersive-report>aside h2{margin-bottom:12px;font-size:16px}.immersive-counts{display:grid;grid-template-columns:1fr 1fr;gap:5px;margin-bottom:14px}.immersive-counts span{display:flex;justify-content:space-between;padding:7px;background:var(--study-surface-muted);font-size:11px}.immersive-report>aside article{display:flex;flex-direction:column;padding:10px 0;border-top:1px solid var(--study-card-border)}.immersive-report>aside article b{font-family:var(--study-font-reading);font-size:12px;line-height:1.55}.immersive-report>aside article small{margin-top:5px;color:var(--study-text-secondary)}.note-reader-actions{display:flex;justify-content:flex-end;gap:8px}@media(max-width:840px){.immersive-report{grid-template-columns:1fr}.immersive-report>aside{position:static;padding-left:0;border-top:1px solid var(--study-card-border);border-left:0}.immersive-report>main>.markdown-body{font-size:16px}}
.task-monitor{display:grid;gap:9px;padding:12px;border:1px solid #dfcfb9;border-radius:9px;background:#fffaf1}.task-monitor header{display:flex;align-items:center;justify-content:space-between}.task-monitor header div{display:flex;min-width:0;flex-direction:column}.task-monitor header small{overflow:hidden;max-width:240px;color:#8c7e6d;font-size:10px;text-overflow:ellipsis;white-space:nowrap}.task-monitor p,.task-monitor>small{margin:0;color:#75695c;font-size:11px}.task-stages{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:4px}.task-stages span{padding:5px 3px;border-radius:5px;background:#eee7dc;color:#9a8f81;font-size:9px;text-align:center}.task-stages span.active{background:#ead8bd;color:#815627;font-weight:700}.task-stages span.done{background:#e5efe7;color:#39704e}@media(max-width:680px){.task-stages{grid-template-columns:1fr 1fr}.task-stages span:last-child{grid-column:1/-1}}
.report-content{max-width:min(100%,76ch);margin:0 auto}.report-content :deep(table){display:block;overflow-x:auto}
.writing-section-plan{padding:0 12px 12px;border-top:1px solid #eee5d9}.writing-section-plan h3{margin:12px 0 6px;font-size:12px;color:#786b5b}.writing-section-plan ol{margin:0;padding-left:20px;color:#5e554b;font-size:11px;line-height:1.65}
.audit-status{display:grid;gap:10px;padding-top:12px!important}.audit-status>.el-button{justify-self:start}.logic-review p,.logic-review li{font-size:12px;line-height:1.65;color:var(--study-text-secondary)}.logic-review ul{padding-left:18px}.logic-review details{font-size:12px;line-height:1.65}.logic-review details small{display:block;color:var(--study-text-muted)}.evidence-quote{margin:8px 0;padding:8px 10px;border-left:2px solid var(--study-ink-soft);background:var(--study-surface-muted);font-size:12px;line-height:1.65;white-space:pre-wrap;overflow-wrap:anywhere}.evidence-quote small{display:block;margin-bottom:4px;color:var(--study-text-secondary)}.task-stages{grid-template-columns:repeat(7,minmax(0,1fr))}@media(max-width:680px){.task-stages{grid-template-columns:1fr 1fr}}
</style>
