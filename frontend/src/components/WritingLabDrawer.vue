<template>
  <component :is="embedded ? 'main' : ElDrawer" :model-value="embedded ? undefined : modelValue" title="写作实验室" size="min(1180px,96vw)" :append-to-body="embedded ? undefined : true" :class="['writing-workspace',{embedded}]" @update:model-value="emit('update:modelValue',$event)" @open="loadAll">
    <div class="writing-boundary"><b>写作研究边界</b><span>内容只取自你明确选择的库内文献或知识对象；Writing DNA 只约束写法，不复制原文观点，也不冒充原作者；去 AI 味只做可审阅的表达约束。</span></div>
    <div class="writing-toolbar"><span>新建、编辑和导出都在同一个作品库完成。</span><el-dropdown trigger="click" @command="selectWritingTool"><el-button plain size="small">写作工具 ▾</el-button><template #dropdown><el-dropdown-menu><el-dropdown-item command="dna">写作风格</el-dropdown-item><el-dropdown-item command="clean">去 AI 味</el-dropdown-item></el-dropdown-menu></template></el-dropdown></div>
    <el-tabs v-model="mode" class="writing-tabs">
      <el-tab-pane v-if="mode==='dna'" label="写作风格" name="dna">
        <div class="dna-layout">
          <aside class="dna-sidebar">
            <header><b>DNA 项目</b><el-button size="small" plain @click="creating=!creating">{{ creating?'收起':'新建' }}</el-button></header>
            <div v-if="creating" class="profile-form">
              <el-input v-model="profileForm.name" placeholder="项目名称，例如：我的评论写作" />
              <el-input v-model="profileForm.target_author" placeholder="作者或账号（可选）" />
              <el-select v-model="profileForm.book_ids" multiple collapse-tags filterable remote :remote-method="searchBooks" :loading="booksLoading" placeholder="搜索并选择至少20篇完整文章">
                <el-option v-for="book in bookOptions" :key="book.id" :label="book.title" :value="book.id" />
              </el-select>
              <span :class="['corpus-count',{ready:profileForm.book_ids.length>=20}]">{{ profileForm.book_ids.length }}/20 篇最低语料</span>
              <el-checkbox v-model="profileForm.rights_acknowledged">我确认有权处理所选文章</el-checkbox>
              <el-button type="primary" :disabled="!canDistill" :loading="submitting" @click="createProfile">开始蒸馏</el-button>
            </div>
            <button v-for="profile in profiles" :key="profile.id" :class="['profile-row',{active:selectedProfileId===profile.id}]" @click="openProfile(profile.id)">
              <span><b>{{ profile.name }}</b><small>{{ profile.corpus_count }}篇 · v{{ profile.current_version }}</small></span>
              <el-tag size="small" :type="statusType(profile.status)">{{ statusText(profile.status) }}</el-tag>
            </button>
            <StudyEmptyState v-if="!profiles.length&&!creating" compact title="尚无 Writing DNA" description="从至少20篇完整文章建立第一版。" />
          </aside>
          <main class="dna-main">
            <StudyEmptyState v-if="!profileDetail" title="选择或新建 DNA 项目" description="系统会分别保存语言、逻辑结构、文章结构、选题与认知、视觉和整合 DNA，并保留每次完善版本。" />
            <template v-else>
              <div class="profile-head"><div><span>Writing DNA · v{{ profileDetail.current_version }}</span><h3>{{ profileDetail.name }}</h3><p>{{ profileDetail.corpus_count }} 篇完整文章 · {{ profileDetail.target_author||'未指定作者' }}</p></div><div class="version-tools"><el-select v-if="profileDetail.revisions?.length" v-model="selectedRevisionId" size="small" aria-label="查看历史版本"><el-option v-for="revision in profileDetail.revisions" :key="revision.id" :label="`查看 v${revision.version}`" :value="revision.id" /></el-select><el-select v-if="profileDetail.revisions?.length>1" v-model="compareRevisionId" clearable size="small" placeholder="比较版本" aria-label="比较历史版本"><el-option v-for="revision in profileDetail.revisions.filter(item=>item.id!==selectedRevisionId)" :key="revision.id" :label="`比较 v${revision.version}`" :value="revision.id" /></el-select><el-tag :type="statusType(profileDetail.status)">{{ statusText(profileDetail.status) }}</el-tag><el-button text size="small" type="danger" :loading="submitting" @click="removeProfile">删除项目</el-button></div></div>
              <el-alert v-if="profileDetail.error_msg" type="error" :title="profileDetail.error_msg" show-icon />
              <el-alert v-if="profileDetail.missing_book_ids?.length" type="warning" :closable="false" show-icon :title="`语料中 ${profileDetail.missing_book_ids.length} 篇文章已从书库删除（见下方清单标记）；下次“生成下一版本”时会自动移除，若不足 20 篇请先补充语料。`" />
              <template v-if="activeRevision">
                <div class="quality-strip"><span><b>{{ activeRevision.quality?.article_count||profileDetail.corpus_count }}</b>文章</span><span><b>{{ activeRevision.quality?.structure_type_count||'—' }}</b>结构类型</span><span><b>{{ activeRevision.quality?.logic_pattern_count||'—' }}</b>逻辑模式</span><span><b>{{ activeRevision.quality?.cognitive_claim_count||'—' }}</b>认知命题</span><span><b>{{ activeRevision.quality?.visual_sample_count||0 }}</b>视觉样本</span></div>
                <div v-if="activeRevision.quality?.limitations?.length" class="quality-limit"><b>本版限制</b><span>{{ activeRevision.quality.limitations.join('；') }}</span></div>
                <section v-if="comparisonRevision" class="revision-compare"><header><b>v{{ activeRevision.version }} 与 v{{ comparisonRevision.version }}</b><el-button text size="small" @click="compareRevisionId=null">结束比较</el-button></header><div><span>语料 {{ activeRevision.quality?.article_count||0 }} / {{ comparisonRevision.quality?.article_count||0 }}</span><span>结构类型 {{ activeRevision.quality?.structure_type_count||'—' }} / {{ comparisonRevision.quality?.structure_type_count||'—' }}</span><span>认知命题 {{ activeRevision.quality?.cognitive_claim_count||'—' }} / {{ comparisonRevision.quality?.cognitive_claim_count||'—' }}</span></div><el-collapse><el-collapse-item title="并排核对整合 DNA" name="compare"><div class="compare-text"><article v-html="renderMarkdown(activeRevision.writing_dna)"/><article v-html="renderMarkdown(comparisonRevision.writing_dna)"/></div></el-collapse-item></el-collapse></section>
                <details class="corpus-audit"><summary>核对语料清单 · {{ profileDetail.corpus_manifest?.length||0 }} 篇</summary><div v-if="removeBookIds.length" class="corpus-pending">下一版将排除 {{ removeBookIds.length }} 篇；至少仍需保留 20 篇。</div><div class="corpus-rows"><div v-for="item in profileDetail.corpus_manifest" :key="item.book_id" :class="{removed:removeBookIds.includes(item.book_id)}"><span><b>{{ item.title }}</b><small>{{ item.file_type?.toUpperCase() }} · {{ item.chars?.toLocaleString() }} 字符</small></span><div><el-tag v-if="profileDetail.missing_book_ids?.includes(item.book_id)" size="small" type="danger" effect="plain">已删除</el-tag><el-tag v-if="item.image_count" size="small" effect="plain">图像 {{ item.image_count }}</el-tag><el-button text size="small" @click="toggleCorpusRemoval(item.book_id)">{{ removeBookIds.includes(item.book_id)?'恢复':'下一版排除' }}</el-button></div></div></div></details>
                <el-collapse accordion class="artifact-list">
                  <el-collapse-item title="Writing-DNA（整合）" name="all"><article v-html="renderMarkdown(activeRevision.writing_dna)" /></el-collapse-item>
                  <el-collapse-item title="语言 DNA" name="language"><article v-html="renderMarkdown(activeRevision.language_dna)" /></el-collapse-item>
                  <el-collapse-item title="文章结构模板" name="structure"><article v-html="renderMarkdown(activeRevision.structure_patterns)" /></el-collapse-item>
                  <el-collapse-item v-if="activeRevision.logic_dna" title="逻辑结构 DNA" name="logic"><article v-html="renderMarkdown(activeRevision.logic_dna)" /></el-collapse-item>
                  <el-collapse-item title="写作视角与认知框架" name="cognitive"><article v-html="renderMarkdown(activeRevision.cognitive_framework)" /></el-collapse-item>
                  <el-collapse-item title="视觉风格指南" name="visual"><article v-html="renderMarkdown(activeRevision.visual_style_guide)" /></el-collapse-item>
                </el-collapse>
              </template>
              <section class="refine-panel"><header><b>持续完善</b><small>补充、排除文章或写下修正意见，会生成新版本并保留旧版。</small></header><el-select v-model="refineBooks" multiple collapse-tags filterable remote :remote-method="searchBooks" :loading="booksLoading" placeholder="补充语料（可选）"><el-option v-for="book in bookOptions" :key="book.id" :label="book.title" :value="book.id" /></el-select><el-input v-model="refineFeedback" type="textarea" :rows="2" placeholder="例如：减少对早期文章的权重；视觉分析补充截图型证据。" /><el-button :disabled="!refineBooks.length&&!removeBookIds.length&&!refineFeedback.trim()" :loading="submitting" @click="refineProfile">生成下一版本</el-button></section>
            </template>
          </main>
        </div>
      </el-tab-pane>
      <el-tab-pane label="新建作品" name="generate">
        <div class="generate-layout">
          <section class="generate-config">
            <header><h3>基于所选材料写一篇新文章</h3></header>
            <p class="review-intro">跨文献比较、证据审查和研究综述统一在 <router-link to="/knowledge-hub?view=study">研读 · 研究报告</router-link> 中完成，再送到作品库编辑和导出。</p>
            <el-alert v-if="!readyProfiles.length" type="info" :closable="false" title="独立新作需要先建立写作风格。" description="在右上角「写作工具 → 写作风格」中选择至少 20 篇文章蒸馏；研究报告可直接从研读入口生成。" />
              <label class="review-field"><span>Writing DNA</span><el-select v-model="genProfileId" clearable placeholder="选择 Writing DNA" @change="loadGenProfile"><el-option v-for="profile in readyProfiles" :key="profile.id" :label="`${profile.name} · v${profile.current_version}`" :value="profile.id" /></el-select></label>
              <div class="review-field"><span>取材来源</span><WritingSourcePicker v-model="imitateSelection" style="max-height:none" /></div>
              <div class="review-fields three"><label class="review-field"><span>题目或议题</span><el-input v-model="imitateForm.topic" placeholder="新文章题目或议题" /></label><label class="review-field"><span>体裁</span><el-select v-model="imitateForm.genre"><el-option label="深度文章" value="深度文章"/><el-option label="评论" value="评论"/><el-option label="短评" value="短评"/><el-option label="综述" value="综述"/></el-select></label><label class="review-field"><span>目标字数</span><el-input-number v-model="imitateForm.length" :min="300" :max="12000" :step="100" controls-position="right" style="min-width:150px" /></label></div>
              <label class="review-field"><span>补充要求 <small>本次立场、素材边界与发布场景</small></span><el-input v-model="imitateForm.brief" type="textarea" :rows="2" placeholder="例如：站在政策执行者视角，只使用已选证据卡。" /></label>
              <el-button type="primary" size="large" :loading="generating" :disabled="!canImitate" @click="runImitation">生成独立新作</el-button>
            <p class="provider-note">所选材料才会进入提示词；写作风格只约束表达，不参与事实判断。</p>
          </section>
          <section class="generate-result">
            <StudyEmptyState v-if="!generatedOutput" title="等待生成结果" description="生成后会保存在作品库，可继续审阅、编辑或下载 Word。" />
            <template v-else>
              <header><div><span v-if="generatedOutput.kind==='literature_review'">证据锚点 {{ generatedOutput.audit?.citation_count||0 }} · 覆盖 {{ generatedOutput.audit?.cited_book_ids?.length||0 }}/{{ generatedOutput.audit?.book_ids?.length||0 }} 篇</span><span v-else>已生成作品</span><h3>{{ generatedOutput.title }}</h3></div><div><el-button plain @click="sendToTone(generatedOutput)">去 AI 味</el-button><el-button text @click="openInOutputs(generatedOutput.id)">打开作品</el-button><a :href="writingOutputDownloadUrl(generatedOutput.id)">下载 Word</a></div></header>
              <el-alert v-if="freshnessWarning" :type="freshnessType" :closable="false" :title="generatedOutput.source_freshness.message"/>
              <el-alert v-if="generatedOutput.kind==='literature_review' && generatedOutput.audit?.unreferenced_book_ids?.length" type="warning" :closable="false" :title="`有 ${generatedOutput.audit.unreferenced_book_ids.length} 篇已选文献未出现在正文锚点中，请人工核对。`" />
              <el-alert v-if="generatedOutput.kind==='literature_review' && generatedOutput.audit?.citation_warning" type="warning" :closable="false" :title="generatedOutput.audit.citation_warning" />
              <el-alert v-if="currentViolations" type="warning" :closable="false" :title="`AI 味硬性禁令检测：疑似违规 ${currentViolations.total} 处（${currentViolations.detail}）`" :description="currentViolations.samples" />
              <div class="review-audit"><span v-if="generatedOutput.kind==='literature_review'">限定：已选文献</span><span v-if="generatedOutput.kind==='literature_review'">{{ generatedOutput.audit?.discipline }} · {{ generatedOutput.audit?.review_type }}</span><span v-if="generatedOutput.audit?.dna_version">Writing DNA v{{ generatedOutput.audit.dna_version }}</span><span v-else>未使用 Writing DNA</span></div>
              <div v-if="imitateAudit" class="review-audit imitation-audit">
                <span>来源类型 {{ imitateAudit.types }}</span>
                <span>有效锚点 {{ imitateAudit.validAnchors }} · 引用 {{ imitateAudit.citations }}</span>
                <span v-if="imitateAudit.invalidAnchors" class="audit-warn">越界锚点 {{ imitateAudit.invalidAnchors }}</span>
                <span v-if="imitateAudit.unreferenced" class="audit-warn">未引用来源 {{ imitateAudit.unreferenced }}</span>
                <span v-if="imitateAudit.truncated" class="audit-warn">已截断来源 {{ imitateAudit.truncated }}</span>
                <span v-if="imitateAudit.retrievedAt">在线快照冻结于 {{ formatDate(imitateAudit.retrievedAt) }}</span>
              </div>
              <p class="output-note">正文已保存到「作品库」，在那里统一阅读、编辑和下载 Word。</p>
            </template>
          </section>
        </div>
      </el-tab-pane>
      <el-tab-pane v-if="mode==='clean'" label="去 AI 味" name="clean">
        <div class="clean-layout">
          <section class="clean-input">
            <header><b>白名单式最小改写</b><small>只处理13类可定位痕迹；结构、事实、数字、引语、链接和限定词保持不变。</small></header>
            <label class="review-field"><span>Writing DNA <small>可选：以语言、逻辑与整合层判断机械痕迹，不参与事实判断</small></span><el-select v-model="cleanProfileId" clearable placeholder="不选则按原体裁判断"><el-option v-for="profile in readyProfiles" :key="profile.id" :label="`${profile.name} · v${profile.current_version}`" :value="profile.id" /></el-select></label>
            <el-input v-model="cleanText" type="textarea" :rows="16" maxlength="120000" show-word-limit placeholder="粘贴需要处理的文本" />
            <div class="clean-actions"><el-button type="primary" :loading="cleaning" :disabled="!cleanText.trim()" @click="runTextClean">处理文本</el-button><el-upload :show-file-list="false" :auto-upload="false" accept=".docx" :on-change="runDocxClean"><el-button :loading="cleaning">导入 Word 并输出 Word</el-button></el-upload></div>
          </section>
          <section class="clean-output">
            <header><b>输出与审计</b><a v-if="currentOutput?.download_ready" :href="writingOutputDownloadUrl(currentOutput.id)">下载 Word</a></header>
            <StudyEmptyState v-if="!currentOutput||currentOutput.kind!=='ai_tone'" compact title="尚无处理结果" description="未命中白名单的文字会原样保留。" />
            <template v-else><div class="audit-strip"><span>候选 {{ outputChanges.length }} 处</span><span>已选择 {{ acceptedIndexes.length }} 处</span><span>拒绝 {{ currentOutput.audit?.rejected?.length||0 }} 处越界改写</span><span v-if="currentRemaining">残留违规 {{ currentRemaining.total }} 处</span></div><el-alert v-if="currentRemaining" type="warning" :closable="false" :title="`处理后仍残留 AI 味违规 ${currentRemaining.total} 处（${currentRemaining.detail}），多为需要整段改写或删减的问题，请人工处理。`" :description="currentRemaining.samples" /><div v-if="outputChanges.length" class="change-review"><header><b>逐条决定是否采用</b><el-checkbox :model-value="acceptedIndexes.length===outputChanges.length" @change="toggleAllChanges">全选</el-checkbox></header><label v-for="(change,index) in outputChanges" :key="`${change.id}-${index}`"><el-checkbox v-model="acceptedIndexes" :value="index"/><span><del>{{ change.old }}</del><ins>{{ change.new||'（删除）' }}</ins><small>规则 {{ change.rule_ids?.join('、') }}</small></span></label><el-button type="primary" plain :loading="reviewing" @click="applyReviewedChanges">按选择重新生成 Word</el-button></div><el-input v-model="currentOutput.output_text" type="textarea" :rows="12" readonly /></template>
          </section>
        </div>
      </el-tab-pane>
      <el-tab-pane label="作品库" name="outputs">
        <div class="output-layout">
          <aside class="output-history"><header><b>全部作品</b><div><el-select v-model="outputFilter" size="small" placeholder="全部类型" @change="loadOutputs(1)"><el-option label="全部类型" value=""/><el-option label="研究报告" value="study_report"/><el-option label="独立新作" value="imitation"/><el-option label="历史综述" value="literature_review"/><el-option label="去 AI 味" value="ai_tone"/></el-select><el-button text size="small" @click="loadOutputs()">刷新</el-button></div></header><p class="output-note">研究报告与独立新作统一在这里编辑、审阅、下载 Word；历史综述继续可读。</p><button v-for="item in outputs" :key="item.id" :class="{active:currentOutput?.id===item.id}" @click="openOutput(item.id)"><span><b>{{ item.title }}</b><small>{{ outputKindText(item.kind) }} · {{ item.output_length?.toLocaleString() }} 字</small></span><time>{{ formatDate(item.created_at) }}</time></button><StudyEmptyState v-if="!outputs.length" compact title="尚无作品" description="生成或处理稿件后会保存在这里。"/><el-pagination v-if="outputTotal>20" small layout="prev, pager, next" :total="outputTotal" :page-size="20" @current-change="loadOutputs"/></aside>
          <main class="output-detail"><StudyEmptyState v-if="!currentOutput" title="选择一条作品" description="正文按需加载，不在列表中返回完整内容。"/><template v-else><header><div><span>{{ outputKindText(currentOutput.kind) }}</span><h3>{{ currentOutput.title }}</h3></div><div><el-button v-if="currentOutput.kind!=='ai_tone'&&!editingOutput" plain @click="beginEditOutput">编辑</el-button><el-button v-if="currentOutput.kind!=='ai_tone'&&!editingOutput" plain @click="sendReviewToTone">去 AI 味审阅</el-button><el-button v-if="currentOutput.kind==='ai_tone'" plain @click="mode='clean'">逐条审阅</el-button><a v-if="currentOutput.download_ready" :href="writingOutputDownloadUrl(currentOutput.id)">下载 Word</a></div></header><el-alert v-if="freshnessWarning" :type="freshnessType" :closable="false" :title="currentOutput.source_freshness.message"/><div v-if="currentOutput.kind==='ai_tone'&&outputChanges.length" class="history-audit">{{ outputChanges.length }} 项候选修改 · 已采用 {{ currentOutput.audit?.accepted_indexes?.length ?? outputChanges.length }} 项 · 规则 {{ (currentOutput.audit?.rules||[]).join('、') }}</div><template v-if="editingOutput"><el-input v-model="draftTitle"/><el-input v-model="draftText" type="textarea" :rows="22" maxlength="200000" show-word-limit/><div class="edit-actions"><el-button @click="cancelEditOutput">取消</el-button><el-button type="primary" :loading="savingOutput" @click="saveOutput">保存并重新生成 Word</el-button></div></template><article v-else class="markdown-body" v-html="renderMarkdown(currentOutput.output_text)"/></template></main>
        </div>
      </el-tab-pane>
    </el-tabs>
  </component>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElDrawer, ElMessage, ElMessageBox } from 'element-plus'
import { listBooks, listWritingProfiles, getWritingProfile, createWritingProfile, refineWritingProfile, deleteWritingProfile, imitateWriting, cleanAiToneText, cleanAiToneDocx, listWritingOutputs, getWritingOutput, updateWritingOutput, reviewWritingOutput, writingOutputDownloadUrl, subscribeTask } from '../api'
import { notifyTaskSubmitted } from '../stores/taskCenter'
import { createSequencer } from '../utils/requestSequencer'
import { renderMarkdown } from '../utils/markdown'
import { buildImitatePayload, canGenerateImitate, emptySelection, SOURCE_LABELS } from '../utils/writingSourceModel'
import StudyEmptyState from './StudyEmptyState.vue'
import WritingSourcePicker from './WritingSourcePicker.vue'

const props=defineProps({ modelValue:Boolean, embedded:{type:Boolean,default:false} })
const emit=defineEmits(['update:modelValue'])
const route=useRoute()
const mode=ref('generate'),profiles=ref([]),profileDetail=ref(null),selectedProfileId=ref(null),selectedRevisionId=ref(null),compareRevisionId=ref(null),creating=ref(false),submitting=ref(false),generating=ref(false),cleaning=ref(false)
const selectWritingTool=value=>{mode.value=value}
const bookOptions=ref([]),booksLoading=ref(false),refineBooks=ref([]),removeBookIds=ref([]),refineFeedback=ref(''),cleanProfileId=ref(null),cleanText=ref(''),currentOutput=ref(null)
const imitateSelection=ref(emptySelection())
const outputs=ref([]),outputTotal=ref(0),acceptedIndexes=ref([]),reviewing=ref(false),editingOutput=ref(false),savingOutput=ref(false),draftTitle=ref(''),draftText=ref('')
const genProfileId=ref(null),outputFilter=ref('')
const profileForm=ref({name:'',target_author:'',book_ids:[],rights_acknowledged:false})
const imitateForm=ref({topic:'',genre:'深度文章',length:1800,brief:''})
const readyProfiles=computed(()=>profiles.value.filter(p=>p.status==='ready'))
const generatedOutput=computed(()=>['imitation','literature_review'].includes(currentOutput.value?.kind)?currentOutput.value:null)
const activeRevision=computed(()=>profileDetail.value?.revisions?.find(item=>item.id===selectedRevisionId.value)||profileDetail.value?.revisions?.[0]||null)
const comparisonRevision=computed(()=>profileDetail.value?.revisions?.find(item=>item.id===compareRevisionId.value)||null)
const outputChanges=computed(()=>Array.isArray(currentOutput.value?.audit?.changes)?currentOutput.value.audit.changes:[])
const violationInfo=v=>{if(!v||typeof v!=='object')return null;const items=[['“不是……而是……”句式',v.not_but],['翻案式铺垫',v.fan_an],['定语后置嫌疑',v.postposed_attr],['例证复用',Array.isArray(v.repeated_example_pairs)?v.repeated_example_pairs.map(pair=>`${pair[0]} ≈ ${pair[1]}`):null]];const hits=items.filter(([,list])=>Array.isArray(list)&&list.length);if(!hits.length)return null;return{total:hits.reduce((sum,[,list])=>sum+list.length,0),detail:hits.map(([label,list])=>`${label} ${list.length} 处`).join('、'),samples:hits.flatMap(([,list])=>list).slice(0,4).join('；')}}
const currentViolations=computed(()=>violationInfo(currentOutput.value?.audit?.ai_tone_violations))
const currentRemaining=computed(()=>violationInfo(currentOutput.value?.audit?.remaining_violations))
const freshnessWarning=computed(()=>['stale','missing','unknown'].includes(currentOutput.value?.source_freshness?.status))
const freshnessType=computed(()=>currentOutput.value?.source_freshness?.status==='unknown'?'info':'warning')
const canDistill=computed(()=>profileForm.value.name.trim()&&profileForm.value.book_ids.length>=20&&profileForm.value.rights_acknowledged)
const canImitate=computed(()=>Boolean(genProfileId.value)&&canGenerateImitate(imitateSelection.value,imitateForm.value.topic))
// 独立新作的审计摘要：来源类型计数、有效/越界锚点、未引用与截断、在线快照时间。
const imitateAudit=computed(()=>{
  const audit=generatedOutput.value?.audit||{}
  if(generatedOutput.value?.kind!=='imitation')return null
  const counts=audit.content_source_counts||{}
  return{
    types:['note','evidence','report','local_literature','web'].map(type=>`${SOURCE_LABELS[type]} ${counts[type]||0}`).join(' · '),
    validAnchors:audit.valid_anchor_count||0,
    citations:audit.citation_count||0,
    invalidAnchors:audit.invalid_anchors?.length||0,
    unreferenced:audit.unreferenced_sources?.length||0,
    truncated:audit.truncated_sources?.length||0,
    retrievedAt:audit.external_retrieved_at||'',
  }
})
const statusText=s=>({pending:'排队中',running:'蒸馏中',ready:'可使用',failed:'需重试'}[s]||s)
const statusType=s=>({ready:'success',failed:'danger',running:'warning',pending:'info'}[s]||'info')
const outputKindText=kind=>({imitation:'独立新作',literature_review:'多文献综述',study_report:'研究报告',ai_tone:'白名单去 AI 味'}[kind]||kind)
const searchBooks=async(q='')=>{booksLoading.value=true;try{const r=await listBooks({status:'ready',q:q.trim()||undefined,page_size:40});const selected=bookOptions.value.filter(b=>profileForm.value.book_ids.includes(b.id)||refineBooks.value.includes(b.id));bookOptions.value=[...new Map([...selected,...r.items].map(b=>[b.id,b])).values()]}finally{booksLoading.value=false}}
const loadProfiles=async()=>{profiles.value=(await listWritingProfiles()).items||[];if(!readyProfiles.value.some(item=>item.id===genProfileId.value))genProfileId.value=readyProfiles.value[0]?.id||null}
const loadGenProfile=async id=>{genProfileId.value=id||null}
const profileRequests = createSequencer()
const outputRequests = createSequencer()
const openProfile = async id => {
  const token = profileRequests.next()
  if (selectedProfileId.value !== id) profileDetail.value = null
  selectedProfileId.value = id
  try {
    const profile = await getWritingProfile(id)
    if (!profileRequests.isCurrent(token)) return
    profileDetail.value = profile
    selectedRevisionId.value = profile.revisions?.[0]?.id || null
    compareRevisionId.value = null
    removeBookIds.value = []
  } catch (error) {
    if (profileRequests.isCurrent(token)) ElMessage.error(error.message)
  }
}
const loadOutputs=async(page=1)=>{const result=await listWritingOutputs({page,page_size:20,exclude_official:true,kind:outputFilter.value||undefined});outputs.value=result.items||[];outputTotal.value=result.total||0}
const loadAll = async () => {
  try { await Promise.all([loadProfiles(), searchBooks(''), loadOutputs()]) }
  catch (error) { ElMessage.error(error.message) }
}
const followTask = async (taskId, profileId) => {
  notifyTaskSubmitted()
  try { await subscribeTask(taskId, undefined, { signal: taskAbort.signal }) }
  catch (error) {
    if (error.name === 'AbortError') return
    ElMessage.error(error.message)
  }
  try {
    await loadProfiles()
    if (!taskAbort.signal.aborted && selectedProfileId.value === profileId) await openProfile(profileId)
  } catch (error) { ElMessage.error(error.message) }
}
const createProfile=async()=>{submitting.value=true;try{const r=await createWritingProfile(profileForm.value);creating.value=false;await loadProfiles();await openProfile(r.profile_id);followTask(r.task_id,r.profile_id);ElMessage.success('蒸馏已进入全局任务中心')}catch(e){ElMessage.error(e.message)}finally{submitting.value=false}}
const toggleCorpusRemoval=id=>{removeBookIds.value=removeBookIds.value.includes(id)?removeBookIds.value.filter(value=>value!==id):[...removeBookIds.value,id]}
const removeProfile=async()=>{const p=profileDetail.value;if(!p)return;try{await ElMessageBox.confirm(`确定删除「${p.name}」？全部蒸馏版本（v1–v${p.current_version}）与语料清单会一并删除，且无法恢复；已生成的写作输出会保留，仅解除与该项目的关联。`,'删除 Writing DNA 项目',{type:'warning',confirmButtonText:'删除',cancelButtonText:'取消'})}catch(e){return}
submitting.value=true;try{await deleteWritingProfile(p.id);if(selectedProfileId.value===p.id){selectedProfileId.value=null;profileDetail.value=null}await loadProfiles();ElMessage.success('项目已删除，写作输出仍保留')}catch(e){ElMessage.error(e.message)}finally{submitting.value=false}}
const refineProfile=async()=>{submitting.value=true;try{const r=await refineWritingProfile(selectedProfileId.value,{book_ids:refineBooks.value,remove_book_ids:removeBookIds.value,feedback:refineFeedback.value});refineBooks.value=[];removeBookIds.value=[];refineFeedback.value='';followTask(r.task_id,r.profile_id);if(r.pruned_book_ids?.length)ElMessage.info(`已自动移除 ${r.pruned_book_ids.length} 篇已删除的书目`);ElMessage.success('新版本已提交，旧版本会保留')}catch(e){ElMessage.error(e.message)}finally{submitting.value=false}}
const prepareOutput=row=>{currentOutput.value=row;editingOutput.value=false;draftTitle.value=row?.title||'';draftText.value=row?.output_text||'';const saved=row?.audit?.accepted_indexes;acceptedIndexes.value=Array.isArray(saved)?[...saved]:outputChanges.value.map((_,index)=>index)}
const runViaTask = async (submitted, { success, failure } = {}) => {
  const token = outputRequests.next()
  notifyTaskSubmitted()
  const task = await subscribeTask(submitted.task_id, undefined, { signal: taskAbort.signal })
  if (task.status !== 'done' || !task.result?.output_id) {
    throw new Error(task.error || task.message || failure || '任务未完成')
  }
  const row = await getWritingOutput(task.result.output_id)
  if (outputRequests.isCurrent(token)) prepareOutput(row)
  await loadOutputs()
  ElMessage.success(success || '任务已完成')
  return row
}
const runImitation=async()=>{const payload={...buildImitatePayload(imitateForm.value,imitateSelection.value)};generating.value=true;try{await runViaTask(await imitateWriting(genProfileId.value,payload),{success:'已从选定来源生成独立新作与 Word',failure:'仿写任务未完成'})}catch(e){ElMessage.error(e.message)}finally{generating.value=false}}
const sendToTone=output=>{if(!output?.output_text)return;cleanText.value=output.output_text;cleanProfileId.value=output.profile_id||genProfileId.value||null;mode.value='clean';ElMessage.info('已送入去 AI 味；处理后逐条决定是否采用')}
const sendReviewToTone=()=>sendToTone(currentOutput.value)
const openInOutputs=async id=>{await openOutput(id);mode.value='outputs'}
const runTextClean=async()=>{cleaning.value=true;try{await runViaTask(await cleanAiToneText({text:cleanText.value,title:'去 AI 味稿件',profile_id:cleanProfileId.value||null}),{success:'候选改写已生成，请逐条审阅',failure:'去 AI 味任务未完成'})}catch(e){ElMessage.error(e.message)}finally{cleaning.value=false}}
const runDocxClean=async file=>{cleaning.value=true;try{await runViaTask(await cleanAiToneDocx(file.raw,cleanProfileId.value),{success:'Word 候选改写已生成，请逐条审阅',failure:'Word 去 AI 味任务未完成'})}catch(e){ElMessage.error(e.message)}finally{cleaning.value=false}}
const toggleAllChanges=value=>{acceptedIndexes.value=value?outputChanges.value.map((_,index)=>index):[]}
const applyReviewedChanges=async()=>{reviewing.value=true;try{prepareOutput(await reviewWritingOutput(currentOutput.value.id,acceptedIndexes.value));await loadOutputs();ElMessage.success('已按人工选择重新生成 Word')}catch(e){ElMessage.error(e.message)}finally{reviewing.value=false}}
const beginEditOutput=()=>{draftTitle.value=currentOutput.value?.title||'';draftText.value=currentOutput.value?.output_text||'';editingOutput.value=true}
const cancelEditOutput=()=>{editingOutput.value=false}
const saveOutput=async()=>{if(!draftTitle.value.trim()||!draftText.value.trim())return ElMessage.warning('标题和正文不能为空');savingOutput.value=true;try{prepareOutput(await updateWritingOutput(currentOutput.value.id,{title:draftTitle.value,output_text:draftText.value}));await loadOutputs();ElMessage.success('稿件和 Word 已更新')}catch(e){ElMessage.error(e.message)}finally{savingOutput.value=false}}
const openOutput = async id => {
  const token = outputRequests.next()
  try {
    const row = await getWritingOutput(id)
    if (outputRequests.isCurrent(token)) prepareOutput(row)
  } catch (error) {
    if (outputRequests.isCurrent(token)) ElMessage.error(error.message)
  }
}
const followWritingRoute = () => {
  if (!props.embedded || route.name !== 'writing') return
  const { tab, outputId, profileId } = route.query
  if (outputId) {
    mode.value = 'outputs'
    if (outputFilter.value) {
      outputFilter.value = ''
      loadOutputs().catch(error => ElMessage.error(error.message))
    }
    if (Number(outputId) !== currentOutput.value?.id) prepareOutput(null)
    openOutput(Number(outputId))
  } else if (['dna', 'clean', 'generate', 'outputs'].includes(tab)) {
    mode.value = tab
    if (tab === 'dna' && profileId) openProfile(Number(profileId))
  }
}
const formatDate=value=>value?new Date(value).toLocaleDateString('zh-CN'):'—'
// 离开页面后必须停止任务跟踪，否则 SSE + 1.8s 轮询会一直占用连接。
const taskAbort = new AbortController()
onMounted(() => {
  if (!props.embedded) return
  loadAll()
  followWritingRoute()
})
watch(() => [route.query.tab, route.query.outputId, route.query.profileId], followWritingRoute)
onUnmounted(() => {
  profileRequests.invalidate()
  outputRequests.invalidate()
  taskAbort.abort()
})
</script>

<style scoped>.writing-toolbar{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 8px;color:var(--study-text-secondary);font-size:var(--study-font-size-xs)}</style>

<style scoped>.writing-boundary{display:flex;gap:12px;margin-bottom:10px;padding:10px 12px;border-left:3px solid var(--el-color-primary);background:var(--study-surface-muted);font-size:var(--study-font-size-xs)}.writing-boundary span{color:var(--study-text-secondary)}.dna-layout{display:grid;grid-template-columns:280px minmax(0,1fr);min-height:640px;border:1px solid var(--study-card-border);border-radius:12px;overflow:hidden}.dna-sidebar{padding:12px;border-right:1px solid var(--study-card-border);background:#f5efe5}.dna-sidebar>header,.profile-head,.refine-panel header,.clean-input header,.clean-output header{display:flex;align-items:center;justify-content:space-between;gap:10px}.version-tools{display:flex;align-items:center;gap:8px}.version-tools .el-select{width:112px}.profile-form{display:grid;gap:8px;margin:10px 0;padding:10px;border:1px solid var(--study-card-border);border-radius:8px;background:#fffaf2}.corpus-count{color:var(--study-accent);font-size:var(--study-font-size-xs)}.corpus-count.ready{color:#47715c}.profile-row{display:flex;width:100%;align-items:center;justify-content:space-between;gap:8px;margin-top:5px;padding:9px;border:1px solid transparent;border-radius:8px;background:transparent;text-align:left;cursor:pointer}.profile-row:hover,.profile-row.active{border-color:#dcc9b1;background:#fffaf2}.profile-row span{display:flex;min-width:0;flex-direction:column}.profile-row b,.profile-row small{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.profile-row small{margin-top:3px;color:var(--study-text-secondary);font-size:var(--study-font-size-micro)}.dna-main{padding:16px;overflow:auto}.profile-head span,.profile-head p,.refine-panel small,.clean-input small{color:var(--study-text-secondary);font-size:var(--study-font-size-xs)}.profile-head h3{margin:3px 0;font-family:var(--study-font-reading);font-size:var(--study-font-size-xl)}.quality-strip{display:grid;grid-template-columns:repeat(5,1fr);gap:1px;margin:14px 0;background:var(--study-card-border);border:1px solid var(--study-card-border);border-radius:8px;overflow:hidden}.quality-strip span{display:flex;flex-direction:column;padding:9px;background:#f8f3ea;color:var(--study-text-secondary);font-size:var(--study-font-size-micro)}.quality-strip b{color:var(--study-ink-strong);font-size:var(--study-font-size-lg)}.artifact-list article{font-family:var(--study-font-reading);font-size:var(--study-font-size-md);line-height:1.85}.refine-panel{display:grid;gap:9px;margin-top:14px;padding-top:14px;border-top:1px solid var(--study-card-border)}.clean-output a{color:var(--el-color-primary)}.clean-layout{display:grid;grid-template-columns:1fr 1fr;gap:12px}.clean-input,.clean-output{display:grid;align-content:start;gap:10px;padding:14px;border:1px solid var(--study-card-border);border-radius:10px;background:#f8f4ec}.clean-input header{align-items:flex-start;flex-direction:column}.clean-actions{display:flex;gap:8px}.audit-strip{display:flex;flex-wrap:wrap;gap:6px}.audit-strip span{padding:4px 7px;border-radius:6px;background:#ece4d7;color:#6e6254;font-size:var(--study-font-size-xs)}@media(max-width:800px){.dna-layout,.clean-layout{grid-template-columns:1fr}.dna-sidebar{border-right:0;border-bottom:1px solid var(--study-card-border)}}.profile-head h3{font-family:var(--study-font-display);font-weight:600}.quality-strip b{font-family:var(--study-font-latin)}.artifact-list article{font-size:var(--study-font-size-lg)}.quality-limit{display:flex;gap:8px;margin:-4px 0 12px;padding:8px 10px;border-left:2px solid var(--el-color-warning);background:#fbf5e9;color:var(--study-text-secondary);font-size:var(--study-font-size-xs)}.quality-limit b{flex:none;color:#795a36}.revision-compare{margin-bottom:12px;padding:10px;border:1px solid var(--study-card-border);border-radius:8px;background:#faf6ee}.revision-compare>header,.revision-compare>div{display:flex;align-items:center;justify-content:space-between;gap:8px}.revision-compare>div{justify-content:flex-start;margin:7px 0;color:var(--study-text-secondary);font-size:var(--study-font-size-xs)}.compare-text{display:grid!important;grid-template-columns:1fr 1fr!important;align-items:start!important}.compare-text article{max-height:360px;overflow:auto;padding:10px;font-family:var(--study-font-reading);font-size:var(--study-font-size-md);line-height:1.75}.compare-text article+article{border-left:1px solid var(--study-card-border)}.corpus-audit{margin:10px 0;border-bottom:1px solid var(--study-card-border)}.corpus-audit summary{padding:9px 2px;color:#725538;cursor:pointer;font-size:var(--study-font-size-sm)}.corpus-pending{padding:7px 9px;background:#fbefe2;color:#93582b;font-size:var(--study-font-size-xs)}.corpus-rows{max-height:260px;overflow:auto}.corpus-rows>div{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:8px 3px;border-top:1px solid #eee6da}.corpus-rows>div.removed{opacity:.55}.corpus-rows>div>div{display:flex;align-items:center;gap:5px}.corpus-rows span{display:flex;min-width:0;flex-direction:column}.corpus-rows b,.corpus-rows small{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.corpus-rows b{font-family:var(--study-font-reading);font-size:var(--study-font-size-sm)}.corpus-rows small{color:var(--study-text-secondary);font-size:var(--study-font-size-micro)}.output-detail>header>div:last-child{display:flex;align-items:center;gap:8px}.change-review{display:grid;gap:6px;max-height:340px;overflow:auto;padding:9px;border:1px solid var(--study-card-border);border-radius:8px;background:#fffdf8}.change-review>header{display:flex;align-items:center;justify-content:space-between}.change-review>label{display:grid;grid-template-columns:24px 1fr;gap:4px;padding:8px;border-top:1px solid #eee7dc}.change-review>label>span{display:grid;gap:3px;min-width:0}.change-review del{color:#9a5147;text-decoration-color:#c98c84}.change-review ins{color:#35694f;text-decoration:none}.change-review small{color:var(--study-text-muted)}.output-layout{display:grid;grid-template-columns:300px minmax(0,1fr);min-height:650px;border:1px solid var(--study-card-border);border-radius:10px;overflow:hidden}.output-history{padding:12px;border-right:1px solid var(--study-card-border);background:#f5efe5}.output-history>header{display:flex;align-items:center;justify-content:space-between}.output-history>button{display:flex;width:100%;align-items:center;justify-content:space-between;gap:8px;padding:10px 8px;border:0;border-bottom:1px solid #e8dfd2;border-radius:0;background:transparent;text-align:left}.output-history>button.active,.output-history>button:hover{background:#fffaf2}.output-history>button span{display:flex;min-width:0;flex-direction:column}.output-history>button b,.output-history>button small{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.output-history>button small,.output-history time{color:var(--study-text-secondary);font-size:var(--study-font-size-micro)}.output-detail{min-width:0;padding:18px;overflow:auto}.output-detail>header{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:12px}.output-detail>header span{color:var(--el-color-primary);font-size:var(--study-font-size-micro)}.output-detail h3{margin:3px 0;font-family:var(--study-font-display);font-size:var(--study-font-size-xl)}.output-detail article{font-family:var(--study-font-reading);font-size:var(--study-font-size-lg);line-height:1.85}.history-audit{margin-bottom:10px;padding:7px 9px;background:#f3ebde;color:var(--study-text-secondary);font-size:var(--study-font-size-xs)}.edit-actions{display:flex;justify-content:flex-end;gap:8px;margin-top:9px}.output-detail>.el-input+.el-input{margin-top:8px}@media(max-width:800px){.output-layout,.compare-text{grid-template-columns:1fr!important}.output-history{border-right:0;border-bottom:1px solid var(--study-card-border)}.compare-text article+article{border-left:0;border-top:1px solid var(--study-card-border)}}.writing-workspace.embedded{box-sizing:border-box;display:block;width:100%;max-width:1500px;margin:0 auto;padding:16px;border:1px solid var(--study-card-border);border-radius:12px;background:#fbf8f1;box-shadow:var(--study-shadow-sm)}.writing-workspace.embedded .writing-boundary{margin-top:2px}.writing-workspace.embedded .dna-layout{min-height:calc(100dvh - 244px)}.review-intro,.provider-note{margin:0;color:var(--study-text-secondary);font-size:var(--study-font-size-sm);line-height:1.7}.provider-note{font-size:var(--study-font-size-micro)}.review-field{display:grid;gap:6px;min-width:0}.review-field>span{display:flex;align-items:center;justify-content:space-between;color:#564a3e;font-size:var(--study-font-size-xs);font-weight:600}.review-field small{color:var(--study-text-muted);font-weight:400}.review-fields{display:grid;gap:10px}.review-fields.two{grid-template-columns:1fr 1fr}.review-fields.three{grid-template-columns:1fr 1.15fr 1fr}.review-fields :deep(.el-input-number){width:100%}.review-audit{display:flex;flex-wrap:wrap;gap:6px;margin-top:12px}.review-audit span{padding:4px 8px;border:1px solid #ded3c4;border-radius:999px;color:#6c5c49;font-size:var(--study-font-size-micro)}@media(max-width:800px){.writing-workspace.embedded{padding:10px}.writing-boundary{align-items:flex-start;flex-direction:column}.writing-boundary span{min-width:0;overflow-wrap:anywhere}.writing-workspace.embedded .dna-layout,.writing-workspace.embedded .dna-main{box-sizing:border-box;width:100%;min-width:0}.writing-workspace.embedded .dna-main{overflow:hidden}}@media(max-width:980px){.review-fields.two,.review-fields.three{grid-template-columns:1fr}}.generate-layout{display:grid;grid-template-columns:minmax(400px,.85fr) minmax(0,1.15fr);min-height:680px;border:1px solid var(--study-card-border);border-radius:12px;overflow:hidden;background:#fffdf8}.generate-config{display:grid;align-content:start;gap:14px;padding:24px;border-right:1px solid var(--study-card-border);background:linear-gradient(155deg,#f6efe4 0%,#fbf8f1 58%,#f2eadf 100%)}.generate-config>header,.generate-result>header{display:flex;align-items:flex-start;justify-content:space-between;gap:14px}.generate-config header span,.generate-result header span{color:#8b6742;font:600 10px/1.2 var(--study-font-latin);letter-spacing:.12em}.generate-config h3,.generate-result h3{margin:4px 0 0;font-family:var(--study-font-display);font-size:var(--study-font-size-xl);font-weight:600}.generate-result{min-width:0;max-height:720px;overflow:auto;padding:26px}.generate-result>header>div:last-child{display:flex;align-items:center;gap:8px}.generate-result a{color:var(--el-color-primary)}.generate-result article{margin-top:16px;font-family:var(--study-font-reading);font-size:var(--study-font-size-md);line-height:1.9}.generate-result .review-audit{display:flex;flex-wrap:wrap;gap:10px;margin-top:12px;color:var(--study-text-secondary);font-size:var(--study-font-size-xs)}.gen-mode{display:flex;width:100%}.gen-mode .el-radio-button{flex:1}.gen-mode .el-radio-button__inner{width:100%}.output-note{margin:8px 0 0;color:var(--study-text-secondary);font-size:var(--study-font-size-xs);line-height:1.6}.output-history>header>div{display:flex;align-items:center;gap:6px}.output-history .el-select{width:118px}@media(max-width:980px){.generate-layout{grid-template-columns:1fr}.generate-config{border-right:0;border-bottom:1px solid var(--study-card-border)}.generate-result{max-height:none}}.generate-result .markdown-body,.output-detail .markdown-body{width:min(100%,76ch);margin:0 auto}.generate-result :deep(table),.output-detail :deep(table){display:block;overflow-x:auto}.imitate-summary{display:flex;flex-wrap:wrap;gap:6px}.imitate-summary span{padding:3px 7px;border-radius:999px;background:#f1e8db;color:#6c5c49;font-size:var(--study-font-size-micro)}.generate-config>.review-field>.source-picker{max-height:420px}.imitation-audit{margin-top:8px}.imitation-audit .audit-warn{border-color:#e2b98a;color:#8a5a20;background:#fdf4e6}</style>
