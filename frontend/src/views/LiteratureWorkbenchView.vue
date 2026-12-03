<template>
  <div class="workbench study-page">
    <StudyCommandBar compact class="workbench-commandbar" title="文献汇报" description="限定证据范围，人工审阅提纲，完成来源审计后再生成可编辑文件。">
      <div class="workbench-summary" aria-label="汇报任务概况"><span><b>{{ decks.length }}</b>全部任务</span><span><b>{{ outlineReadyCount }}</b>待审提纲</span><span><b>{{ finishedDeckCount }}</b>可下载</span></div>
      <template #actions><el-button plain @click="router.push('/writing')">写作工作台</el-button><el-button plain @click="recordsDrawer=true">输出记录</el-button></template>
    </StudyCommandBar>

    <section class="primary-workflow">
        <div class="deck-flowbar">
          <el-steps :active="workflowStep" finish-status="success" simple>
            <el-step title="选择范围" /><el-step title="编辑提纲" /><el-step title="来源审计" /><el-step title="生成与验收" />
          </el-steps>
          <div class="scope-summary"><b>当前范围</b><span>{{ scopeSummary }}</span></div>
        </div>
        <div class="deck-workspace">
          <el-card shadow="never" class="scope-panel">
            <template #header><div class="panel-heading"><div><b>资料与证据范围</b><small>所有输出都受这里的选择约束</small></div></div></template>
            <el-select v-model="form.book_id" filterable remote :remote-method="searchBookOptions" :loading="booksLoading" placeholder="搜索已解析文献" style="width:100%" @change="changePrimaryBook">
              <el-option v-for="b in readyBooks" :key="b.id" :label="b.title" :value="b.id" />
            </el-select>
            <div class="scope-secondary-actions">
              <el-button plain @click="sourceSearchVisible = true">AI 搜索文献</el-button>
              <el-button plain @click="accessDrawer=true">获取或导入全文</el-button>
              <el-button plain :disabled="!form.book_id" @click="rightsDrawer=true">来源与权利</el-button>
            </div>
            <template v-if="form.book_id">
              <div class="section-label">对照原文</div>
              <el-select v-model="form.source_book_ids" multiple :multiple-limit="49" filterable remote collapse-tags
                :remote-method="searchBookOptions" :loading="booksLoading" placeholder="可加入其他文献进行比较"
                style="width:100%" @change="loadKnowledgeOptions">
                <el-option v-for="b in readyBooks" :key="b.id" :label="b.title" :value="b.id" :disabled="b.id===form.book_id" />
              </el-select>
            </template>
            <div class="section-label">研究报告、笔记与证据卡（可选）</div>
            <el-select v-model="knowledgeKeys" multiple filterable collapse-tags :loading="knowledgeLoading" placeholder="选择笔记、证据卡或批判性审查报告" aria-label="选择报告与证据" style="width:100%"><el-option v-for="item in knowledgeOptions" :key="item.value" :label="item.label" :value="item.value" /></el-select>
            <div class="section-label">章节范围</div>
            <el-tree ref="chapterTree" :data="chapters" node-key="id" show-checkbox @check="onChapterCheck"
              :props="{ label: 'title', children: 'children' }" class="chapter-tree" empty-text="选择文献后显示章节" />
            <template v-if="linkedResources.length">
              <div class="section-label">补充材料与其他资源</div>
              <el-checkbox-group v-model="form.resource_ids" class="resource-checks"><el-checkbox v-for="resource in linkedResources" :key="resource.id" :value="resource.id">{{ resource.role === 'supplementary' ? 'SI' : resource.role }} · {{ resource.title }}</el-checkbox></el-checkbox-group>
            </template>
            <div class="section-label">补充选段</div>
            <el-input v-model="form.selected_text" type="textarea" :rows="5" maxlength="20000" show-word-limit placeholder="从阅读器带入选段，或在此粘贴需要重点汇报的原文。" />
          </el-card>

          <el-card shadow="never" class="brief-panel">
            <template #header><div class="panel-heading"><div><b>汇报目标与输出约束</b><small>先定义听众应该理解什么，再生成提纲</small></div></div></template>
            <div class="communication-job"><span>汇报目标</span><p>{{ communicationJob }}</p></div>
            <el-form label-position="top">
              <div class="two-col"><el-form-item label="目标受众"><el-input v-model="form.audience" placeholder="例如：公共管理课程同学" /></el-form-item><el-form-item label="汇报用途"><el-input v-model="form.purpose" placeholder="例如：解释核心发现并讨论局限" /></el-form-item></div>
              <div class="two-col"><el-form-item label="汇报时长"><el-input-number v-model="form.duration_minutes" :min="5" :max="90" /><span class="field-unit">分钟</span></el-form-item><el-form-item label="目标页数"><el-input-number v-model="form.slide_count" :min="6" :max="18" /><span class="field-unit">页</span></el-form-item></div>
              <el-form-item label="幻灯片主题">
                <div class="deck-themes">
                  <button v-for="theme in themeOptions" :key="theme.value" type="button"
                    :class="{ active: form.theme === theme.value }" :aria-pressed="form.theme === theme.value"
                    @click="form.theme = theme.value">
                    <span class="theme-sample" :style="{ '--sample-cover': theme.cover, '--sample-accent': theme.accent, '--sample-paper': theme.paper }"><i></i><i></i></span>
                    <span>{{ theme.label }}</span>
                  </button>
                </div>
              </el-form-item>
              <el-form-item label="使用场景"><el-segmented v-model="form.use_scope" :options="useScopeOptions" /></el-form-item>
              <el-collapse class="advanced-settings"><el-collapse-item title="高级证据与图像设置" name="advanced"><el-form-item label="证据取样预算"><el-slider v-model="form.max_source_chars" :min="16000" :max="100000" :step="4000" show-input /></el-form-item><el-checkbox v-model="form.include_figures">优先选择支持核心主张的来源图像</el-checkbox><el-checkbox v-if="form.include_figures" v-model="form.rights_acknowledged">我已核对所选资源的使用范围；未知权利内容仍可能被排除</el-checkbox></el-collapse-item></el-collapse>
            </el-form>
            <section class="delivery-inline">
              <header><b>生成条件</b><small>来源、权利与输出规则集中确认</small></header>
            <div class="gate-list">
              <div :class="{ready:form.book_id}"><i>{{ form.book_id ? '✓' : '1' }}</i><span><b>来源已限定</b><small>{{ form.book_id ? scopeSummary : '请选择主文献' }}</small></span></div>
              <div :class="{ready:form.book_id}"><i>{{ form.book_id ? '✓' : '2' }}</i><span><b>原文与研究材料</b><small>{{ knowledgeKeys.length ? '综合原文与 ' + knowledgeKeys.length + ' 项研究材料' : '直接从所选原文提炼汇报内容' }}</small></span></div>
              <div class="ready"><i>✓</i><span><b>证据叙事</b><small>一页一个主张，按论文类型组织论证</small></span></div>
              <div class="ready"><i>✓</i><span><b>来源可回溯</b><small>事实页写入 chunk、章节或页码来源</small></span></div>
              <div :class="{ready:!form.include_figures || form.rights_acknowledged}"><i>{{ !form.include_figures || form.rights_acknowledged ? '✓' : '!' }}</i><span><b>图像权利</b><small>{{ !form.include_figures ? '本次不复用来源图像' : form.rights_acknowledged ? '已确认，仍会执行资源门禁' : '请在高级设置中确认使用范围' }}</small></span></div>
            </div>
            <div class="output-spec"><b>默认输出</b><span>中文可编辑 PPTX</span><span>术语保持一致</span><span>逐页演讲者备注</span><span>真实渲染与溢出检查</span></div>
            <el-button class="generate" type="primary" size="large" :loading="generating" :disabled="!form.book_id || deckTask.active || knowledgeLoading" @click="generate">分析材料并生成 PPT 提纲</el-button>
            <p class="generate-tip">提纲生成会将所选资料片段发给设置中的汇报模型。生成后可编辑每页论点、版式和讲稿。</p>
            <section v-if="deckTask.active" class="deck-task-monitor" aria-live="polite">
              <header><b>{{ deckTask.kind === 'render' ? 'PPTX 生成进度' : '提纲生成进度' }}</b></header>
              <el-progress :percentage="deckTask.progress" :indeterminate="deckTask.progress === 0" :stroke-width="8" />
              <p>{{ deckTask.stage }}</p>
            </section>
            </section>
          </el-card>
        </div>
    </section>

    <el-dialog v-model="sourceSearchVisible" title="AI 搜索文献" width="min(780px, 94vw)">
      <form class="source-search-form" @submit.prevent="runSourceSearch">
        <el-input v-model="sourceSearchQuery" maxlength="300" placeholder="输入研究主题、问题或关键词" aria-label="文献搜索主题" />
        <el-button native-type="submit" type="primary" :loading="sourceSearching">搜索</el-button>
      </form>
      <el-checkbox v-model="searchOnline">同时搜索 Crossref 学术书目</el-checkbox>
      <p class="source-search-hint">汇报模型会改写检索主题。开启在线搜索时，搜索词也会发给 Crossref。</p>
      <div v-if="sourceSearchResult" class="source-search-results">
        <p class="source-search-hint">{{ sourceSearchResult.ai_expanded ? 'AI 检索词' : '检索词' }}　{{ sourceSearchResult.queries.local }}<template v-if="searchedOnline"> ／ {{ sourceSearchResult.queries.online }}</template></p>
        <h3>本机资料</h3>
        <p v-if="!sourceSearchResult.local.length" class="source-search-hint">没有匹配的本机正文。</p>
        <article v-for="hit in sourceSearchResult.local" :key="hit.book_id">
          <div><b>{{ hit.title }}</b><p>{{ hit.page_start ? '第 ' + hit.page_start + ' 页 · ' : '' }}{{ hit.excerpt }}</p></div>
          <el-button link type="primary" :disabled="selectedBookIds.includes(hit.book_id)" @click="addSearchSource(hit)">{{ selectedBookIds.includes(hit.book_id) ? '已选' : '加入取材' }}</el-button>
        </article>
        <template v-if="searchedOnline">
          <h3>在线文献</h3>
          <el-alert v-if="sourceSearchResult.online_error" :title="sourceSearchResult.online_error" type="warning" :closable="false" />
          <p v-else-if="!sourceSearchResult.online.length" class="source-search-hint">没有匹配的在线文献。</p>
          <article v-for="hit in sourceSearchResult.online" :key="hit.doi">
            <div><b>{{ hit.title }}</b><p>{{ hit.year || '' }} {{ hit.container_title }} · {{ hit.doi }}</p><p v-if="hit.abstract">{{ hit.abstract.slice(0, 220) }}</p></div>
            <el-button link type="primary" @click="openOnlineHit(hit)">获取全文</el-button>
          </article>
        </template>
      </div>
    </el-dialog>

    <el-drawer v-model="accessDrawer" title="获取或导入全文" size="min(1080px,96vw)" append-to-body>
        <div class="access-route" aria-label="全文获取流程">
          <div><i>1</i><span><b>识别文献</b><small>DOI、arXiv 或详情页</small></span></div>
          <div><i>2</i><span><b>选择合法路径</b><small>开放全文优先，馆藏登录接续</small></span></div>
          <div><i>3</i><span><b>校验后导入</b><small>拒绝登录页、HTML 与伪 PDF</small></span></div>
        </div>
        <div class="access-grid">
          <el-card shadow="never" class="access-main">
            <template #header><div class="card-head"><div><b>查找可用全文</b><small>系统只解析公开链接；需要登录时交给浏览器完成</small></div><el-tag type="success" effect="plain">开放获取优先</el-tag></div></template>
            <el-form label-position="top">
              <el-form-item label="DOI、arXiv ID、论文页面或 PDF 地址"><el-input v-model="access.query" placeholder="10.xxxx/... / 2401.01234 / https://论文详情页或PDF" /></el-form-item>
              <el-form-item label="是否需要补充材料（必须明确选择）"><el-radio-group v-model="access.include_si"><el-radio :value="false">不需要</el-radio><el-radio :value="true">需要</el-radio></el-radio-group></el-form-item>
              <div class="access-actions"><el-button type="primary" :loading="resolving" @click="resolveAccess">查找开放全文</el-button><el-button @click="handoff">通过图书馆 / CARSI</el-button></div>
            </el-form>
            <div v-if="candidates.length" class="candidate-list">
              <div class="result-heading"><b>发现 {{ candidates.length }} 条获取路径</b><span>直接下载仍会先验证文件类型</span></div>
              <div v-for="c in candidates" :key="c.url" class="candidate"><div><b>{{ c.label }}</b><small>{{ c.url }}</small><small v-if="c.message" class="candidate-note">{{ c.message }}</small></div><el-button v-if="c.direct_download" type="success" plain :loading="importingUrl===c.url" @click="importCandidate(c)">校验并导入</el-button><el-button v-else type="primary" plain @click="browserCandidate(c)">在 Chrome 打开</el-button></div>
            </div>
            <div v-else-if="accessSearched" class="access-empty"><b>没有发现可直接导入的开放 PDF</b><span>可继续使用学校馆藏入口，或在 Chrome 登录后打开原始详情页并手动下载。</span><el-button plain @click="handoff">转到图书馆 / CARSI</el-button></div>
            <el-alert class="boundary" type="warning" :closable="false" title="不会绕过付费墙、DRM、验证码或双因素认证；若拿到登录页而非 PDF，校验会拒绝导入。" />
          </el-card>
          <el-card shadow="never" class="access-config">
            <template #header><div class="card-head"><div><b>馆藏与开放服务</b><small>设置一次，之后作为失败后的接续路径</small></div></div></template>
            <el-form label-position="top"><el-form-item label="学校图书馆 / CARSI 检索入口（HTTPS）"><el-input v-model="config.library_resource_url" /></el-form-item>
              <el-form-item label="Unpaywall 联系邮箱"><el-input v-model="config.unpaywall_email" /></el-form-item>
              <el-button type="primary" plain :loading="savingConfig" @click="saveConfig">保存入口</el-button></el-form>
            <div class="provider-list"><div v-for="p in config.providers || []" :key="p.id"><span>{{ p.label }}</span><el-tag size="small" :type="p.implemented?'success':'info'">{{ p.implemented ? '可用' : '扩展点' }}</el-tag></div></div>
          </el-card>
        </div>
    </el-drawer>

    <el-drawer v-model="rightsDrawer" title="来源与权利" size="min(980px,96vw)" append-to-body>
        <el-card shadow="never">
          <template #header><div class="card-head"><div><b>正文、SI 与来源权利</b><small>权利状态按资源记录，不自动推断法律许可</small></div><el-button type="primary" :disabled="!form.book_id" @click="newResource">添加资源</el-button></div></template>
          <el-select v-model="form.book_id" filterable remote :remote-method="searchBookOptions" :loading="booksLoading" placeholder="选择主文献" style="width:min(520px,100%)" @change="loadBook"><el-option v-for="b in readyBooks" :key="b.id" :label="b.title" :value="b.id" /></el-select>
          <div v-if="form.book_id" class="rights-summary"><span><b>{{ resources.length }}</b>登记资源</span><span><b>{{ reusableResourceCount }}</b>确认可复用</span><span><b>{{ unresolvedResourceCount }}</b>待核对权利</span></div>
          <el-table :data="resources" style="margin-top:14px" empty-text="尚未登记来源资源">
            <el-table-column prop="title" label="资源" min-width="240" /><el-table-column prop="role" label="类型" width="120" />
            <el-table-column prop="license_expression" label="许可证" width="150" /><el-table-column prop="rights_status" label="权利状态" width="150" />
            <el-table-column label="可复用" width="90"><template #default="{row}">{{ row.allow_reuse ? '是' : '否' }}</template></el-table-column>
            <el-table-column label="操作" width="100"><template #default="{row}"><el-button link @click="editResource(row)">编辑</el-button></template></el-table-column>
          </el-table>
          <el-alert class="boundary" type="warning" :closable="false" title="许可证说明授权条件；Rights Statement 描述版权状态。系统不会把“开放获取”自动等同于“允许复制图表”。" />
        </el-card>
    </el-drawer>

    <el-drawer v-model="recordsDrawer" title="输出记录" size="min(1080px,96vw)" append-to-body>
        <el-card shadow="never" class="history records-card">
          <template #header><div class="card-head"><div><b>汇报任务与输出</b><small>提纲、审计、预览和下载集中管理</small></div><el-button plain size="small" @click="loadRecords">刷新状态</el-button></div></template>
          <el-table v-loading="recordsLoading" :data="taskRecords ?? decks" empty-text="当前范围没有汇报记录">
            <el-table-column prop="title" label="文献汇报" min-width="280" />
            <el-table-column label="叙事类型" width="130"><template #default="{row}">{{ typeLabel(row.paper_type) }}</template></el-table-column>
            <el-table-column label="当前阶段" width="110"><template #default="{row}"><el-tag :type="row.status==='done'?'success':row.status==='failed'?'danger':'warning'">{{ statusLabel(row.status) }}</el-tag></template></el-table-column>
            <el-table-column label="证据覆盖" width="130"><template #default="{row}">{{ percent(row.qa?.coverage?.content_coverage) }} / {{ percent(row.qa?.coverage?.structure_coverage) }}</template></el-table-column>
            <el-table-column label="来源审计" width="120"><template #default="{row}">{{ row.qa?.claim_source?.ok ? '已通过' : row.qa?.claim_source?.blocking_slides?.length ? `${row.qa.claim_source.blocking_slides.length} 页待处理` : '待执行' }}</template></el-table-column>
            <el-table-column label="操作" width="250"><template #default="{row}"><el-button v-if="row.outline_editable" link type="primary" @click="openOutline(row)">{{ row.download_ready ? '编辑与美化' : '审阅提纲' }}</el-button><el-button v-if="row.preview_count" link @click="openPreview(row)">视觉预览</el-button><small v-else-if="row.download_ready && row.preview_status" class="preview-status">{{ row.preview_status === 'unavailable' ? '本机无法预览' : '预览未完成' }}</small><el-link v-if="row.download_ready" type="success" :href="presentationDownloadUrl(row.id)">下载 PPTX</el-link></template></el-table-column>
          </el-table>
        </el-card>
    </el-drawer>

    <el-dialog v-model="outlineVisible" title="文献汇报提纲审阅" width="min(1320px,96vw)" destroy-on-close>
      <el-alert v-if="editingDeck?.source_freshness && editingDeck.source_freshness.status!=='fresh'" :type="editingDeck.source_freshness.status==='unknown'?'info':'warning'" :closable="false" :title="editingDeck.source_freshness.message" class="freshness-alert" />
      <div v-if="editingDeck" class="outline-toolbar">
        <div><b>内容覆盖 {{ percent(editingDeck.qa?.coverage?.content_coverage) }}</b><small>结构覆盖 {{ percent(editingDeck.qa?.coverage?.structure_coverage) }} · {{ editingDeck.qa?.coverage?.covered_groups || 0 }}/{{ editingDeck.qa?.coverage?.total_groups || 0 }} 个来源组</small></div>
        <el-tag :type="editingDeck.qa?.claim_source?.ok ? 'success' : 'warning'">{{ editingDeck.qa?.claim_source?.ok ? '来源审计通过' : `${editingDeck.qa?.claim_source?.blocking_slides?.length || 0} 页需处理` }}</el-tag>
      </div>
      <div v-if="activeSlide" class="outline-workspace">
        <aside class="outline-nav"><div class="outline-nav-title"><b>页面顺序</b><span>{{ outlineDraft.length }} 页</span></div><button v-for="(slide,index) in outlineDraft" :key="index" :class="{active:activeSlideIndex===index,warning:auditForSlide(index+1)?.issues?.length}" @click="activeSlideIndex=index"><i>{{ String(index+1).padStart(2,'0') }}</i><span><b>{{ slide.title || '未命名页面' }}</b><small>{{ index===0 ? '封面' : slide.claim || '尚未填写主张' }}</small></span></button><el-button plain class="outline-add" @click="addSlide">＋ 添加一页</el-button></aside>
        <main class="outline-editor"><div class="outline-editor-head"><div><span>第 {{ activeSlideIndex+1 }} 页</span><b>{{ activeSlideIndex===0 ? '封面信息' : '页面内容与叙事职责' }}</b></div><div><el-button text :disabled="activeSlideIndex<=1" @click="moveSlide(activeSlideIndex,-1)">上移</el-button><el-button text :disabled="activeSlideIndex===0 || activeSlideIndex===outlineDraft.length-1" @click="moveSlide(activeSlideIndex,1)">下移</el-button><el-button text type="danger" :disabled="activeSlideIndex===0 || outlineDraft.length<=2" @click="removeActiveSlide">删除</el-button></div></div><label>页面标题<el-input v-model="activeSlide.title" maxlength="70" show-word-limit placeholder="用一句可直接讲出的结论作为标题" /></label><label v-if="activeSlideIndex>0">本页核心主张<el-input v-model="activeSlide.claim" type="textarea" :rows="3" maxlength="220" show-word-limit placeholder="这一页希望听众理解、相信或讨论什么？" /></label><label v-if="activeSlideIndex>0">支撑要点<el-input v-model="activeSlide.bulletsText" type="textarea" :rows="6" placeholder="每行一个要点，最多四条；细节放入演讲者备注。" /></label><label v-if="activeSlideIndex>0">页面版式<el-select v-model="activeSlide.layout"><el-option v-for="layout in layoutOptions" :key="layout.value" :label="layout.label" :value="layout.value" /></el-select></label><label>演讲者备注<el-input v-model="activeSlide.speaker_notes" type="textarea" :rows="3" maxlength="1000" /></label></main>
        <aside class="outline-source"><div class="outline-source-title"><b>来源与审计</b><span>{{ activeSlideIndex===0 ? '封面无需来源' : `${activeSlide.source_ids?.length || 0} 个来源` }}</span></div><template v-if="activeSlideIndex>0"><el-select v-model="activeSlide.source_ids" multiple filterable collapse-tags placeholder="至少选择一个来源" style="width:100%"><el-option v-for="source in sourceOptions" :key="source.value" :label="source.label" :value="source.value" /></el-select><div v-if="activeSlideAudit?.issues?.length" class="audit-issues"><b>需要处理</b><span v-for="issue in activeSlideAudit.issues" :key="issue">{{ issue }}</span></div><div v-else class="audit-pass"><b>当前页没有阻断问题</b><span>保存后仍会重新检查数字、关键词和来源定位。</span></div></template><div class="source-note"><b>演讲者备注</b><span>最终文件会为外部主张与素材写入来源块；内部规划说明不会出现在观众可见页面。</span></div></aside>
      </div>
      <template #footer><div class="outline-footer"><el-select v-model="renderTheme" aria-label="生成主题" style="width: 140px"><el-option v-for="theme in themeOptions" :key="theme.value" :label="theme.label" :value="theme.value" /></el-select><div><el-button @click="outlineVisible=false">稍后继续</el-button><el-button :loading="savingOutline" @click="saveOutline">保存并重新审计</el-button><el-button type="primary" :loading="rendering" :disabled="deckTask.active" @click="submitRender">{{ editingDeck?.manifest?.editable ? '应用主题并重新生成' : '确认提纲并生成 PPTX' }}</el-button></div></div></template>
    </el-dialog>
    <el-dialog v-model="previewVisible" title="PowerPoint 视觉验收" width="min(1200px,96vw)">
      <div v-if="previewDeck" class="preview-toolbar"><div><b>{{ previewDeck.preview_count }} 页已渲染</b><span>逐页检查标题换行、内容溢出、图像裁切与视觉一致性</span></div><el-tag :type="previewDeck.qa?.visual?.ok ? 'success' : 'warning'">{{ previewDeck.qa?.visual?.ok ? '视觉检查通过' : '存在待复核项' }}</el-tag></div>
      <div class="preview-grid"><figure v-for="i in previewDeck?.preview_count || 0" :key="i"><img :src="presentationPreviewUrl(previewDeck.id,i)" :alt="`第 ${i} 页渲染预览`" loading="lazy" /><figcaption>第 {{ i }} 页</figcaption></figure></div>
    </el-dialog>

    <el-dialog v-model="resourceVisible" title="来源与权利信息" width="min(620px,94vw)">
      <el-form label-position="top"><div class="two-col"><el-form-item label="资源类型"><el-select v-model="resourceForm.role"><el-option label="正文" value="main" /><el-option label="补充材料 SI" value="supplementary" /><el-option label="图" value="figure" /><el-option label="表" value="table" /><el-option label="数据集" value="dataset" /><el-option label="其他" value="other" /></el-select></el-form-item><el-form-item label="关联已导入资料"><el-select v-model="resourceForm.resource_book_id" clearable filterable><el-option v-for="b in readyBooks" :key="b.id" :label="b.title" :value="b.id" /></el-select></el-form-item></div>
        <el-form-item label="资源标题"><el-input v-model="resourceForm.title" /></el-form-item><el-form-item label="来源 HTTPS 地址"><el-input v-model="resourceForm.source_url" /></el-form-item>
        <div class="two-col"><el-form-item label="许可证表达式"><el-input v-model="resourceForm.license_expression" placeholder="例如 CC-BY-4.0" /></el-form-item><el-form-item label="权利状态"><el-select v-model="resourceForm.rights_status"><el-option label="未评估" value="not_evaluated" /><el-option label="状态不确定" value="undetermined" /><el-option label="受版权保护" value="in_copyright" /><el-option label="开放许可" value="open_license" /><el-option label="已获授权" value="permission_granted" /><el-option label="公有领域" value="public_domain" /><el-option label="限制使用" value="restricted" /></el-select></el-form-item></div>
        <el-form-item label="RightsStatements URI"><el-input v-model="resourceForm.rights_statement_uri" /></el-form-item><el-form-item label="署名文本"><el-input v-model="resourceForm.attribution" type="textarea" :rows="2" /></el-form-item><el-checkbox v-model="resourceForm.allow_reuse">已确认允许在汇报中复用</el-checkbox>
      </el-form>
      <template #footer><el-button @click="resourceVisible=false">取消</el-button><el-button type="primary" :loading="savingResource" @click="saveResource">保存</el-button></template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import StudyCommandBar from '../components/StudyCommandBar.vue'
import { listBooks, getBook, listPresentations, presentationDownloadUrl,
  createPresentationOutline, updatePresentationOutline, renderPresentation, getPresentation, presentationPreviewUrl,
  getLiteratureConfig, updateLiteratureConfig, resolveLiterature, importOpenAccess, openLibraryHandoff, openBrowserHandoff,
  listLiteratureResources, createLiteratureResource, updateLiteratureResource, listKnowledgeRecords, studyReports, getStudyReport,
  searchPresentationSources, subscribeTask } from '../api'
import { notifyTaskSubmitted } from '../stores/taskCenter'
import { createSequencer } from '../utils/requestSequencer'

const route = useRoute()
const router = useRouter()
const accessDrawer = ref(route.query.tab === 'access')
const rightsDrawer = ref(route.query.tab === 'rights')
const recordsDrawer = ref(route.query.tab === 'records')
const taskRecords = ref(null)
const recordsLoading = ref(false)
const recordsRequests = createSequencer()
const knowledgeRequests = createSequencer()
const books = ref([]); const chapters = ref([]); const chapterTree = ref(); const decks = ref([]); const checkedChapterCount = ref(0)
const booksLoading = ref(false)
const generating = ref(false); const resolving = ref(false); const candidates = ref([]); const accessSearched = ref(false); const importingUrl = ref(''); const savingConfig = ref(false)
const deckTask = ref({ active: false, kind: '', taskId: '', progress: 0, stage: '', status: '' })
const deckAbort = new AbortController()
const parseStoredList = (key) => { try { const value=JSON.parse(sessionStorage.getItem(key)||'[]'); return Array.isArray(value)?value.map(Number).filter(Number.isInteger):[] } catch { return [] } }
const transferredBookIds = parseStoredList('deckSourceBookIds')
const transferredChapterIds = ref(parseStoredList('deckSourceChapterIds'))
const transferredReportId = Number(sessionStorage.getItem('deckSourceReportId')) || null
const primaryBookId = Number(route.query.bookId) || transferredBookIds[0] || null
const form = ref({ book_id: primaryBookId, source_book_ids: transferredBookIds.filter(id => id !== primaryBookId), source_report_id: transferredReportId, selected_text: sessionStorage.getItem('deckSelectedText') || '', resource_ids: [], audience: '课题组', purpose: '文献精读汇报', duration_minutes: 15, slide_count: 12, max_source_chars: 52000, use_scope: 'personal', include_figures: true, rights_acknowledged: false, theme: 'editorial' })
const themeOptions = [
  { value: 'editorial', label: '书刊暖绿', cover: '#18322f', accent: '#9c4c31', paper: '#f7f4eb' },
  { value: 'conference', label: '学术深蓝', cover: '#102039', accent: '#166095', paper: '#f2f7fa' },
  { value: 'minimal', label: '简约浅紫', cover: '#f3f1fa', accent: '#50488a', paper: '#fff' },
]
const layoutOptions = [
  { value: 'auto', label: '自动匹配内容' }, { value: 'statement', label: '突出核心判断' },
  { value: 'evidence', label: '原文证据与图像' }, { value: 'comparison', label: '双栏对照' },
  { value: 'cards', label: '并列要点' },
]
const renderTheme = ref('editorial')
const sourceSearchVisible = ref(false)
const sourceSearchQuery = ref('')
const searchOnline = ref(false)
const searchedOnline = ref(false)
const sourceSearching = ref(false)
const sourceSearchResult = ref(null)
const selectedBookIds = computed(() => [...new Set([form.value.book_id, ...form.value.source_book_ids].filter(Boolean))])
const knowledgeKeys = ref(transferredReportId ? [`report:${transferredReportId}`] : [])
const knowledgeOptions = ref([]), knowledgeLoading = ref(false)
for (const key of ['deckSelectedText','deckSourceBookIds','deckSourceReportId','deckSourceChapterIds']) sessionStorage.removeItem(key)
const access = ref({ query: '', include_si: null }); const config = ref({ library_resource_url: '', unpaywall_email: '', providers: [] })
const resources = ref([]); const outlineVisible = ref(false); const previewVisible = ref(false); const resourceVisible = ref(false)
const editingDeck = ref(null); const previewDeck = ref(null); const outlineDraft = ref([])
const activeSlideIndex = ref(0)
const savingOutline = ref(false); const rendering = ref(false); const savingResource = ref(false)
const resourceForm = ref({ id: null, role: 'supplementary', resource_book_id: null, title: '', source_url: '', license_expression: '', rights_statement_uri: '', rights_status: 'not_evaluated', attribution: '', allow_reuse: false })
const readyBooks = computed(() => books.value.filter(x => x.status === 'ready'))
const searchBookOptions = async (query='') => { booksLoading.value=true; try{const r=await listBooks({status:'ready',q:query.trim()||undefined,page_size:30}); const keep=books.value.filter(b=>b.id===form.value.book_id||form.value.source_book_ids.includes(b.id)); books.value=[...new Map([...keep,...r.items].map(b=>[b.id,b])).values()]}finally{booksLoading.value=false} }
const outlineReadyCount = computed(() => decks.value.filter(x => x.status === 'outline_ready').length)
const finishedDeckCount = computed(() => decks.value.filter(x => x.download_ready).length)
const reusableResourceCount = computed(() => resources.value.filter(x => x.allow_reuse || ['open_license','permission_granted','public_domain'].includes(x.rights_status)).length)
const unresolvedResourceCount = computed(() => resources.value.filter(x => ['not_evaluated','undetermined','in_copyright','restricted'].includes(x.rights_status)).length)
const useScopeOptions = [{label:'个人学习',value:'personal'},{label:'内部组会',value:'internal'},{label:'公开发布',value:'public'},{label:'商业用途',value:'commercial'}]
const linkedResources = computed(() => resources.value.filter(x => x.resource_book_id && x.resource_book_id !== form.value.book_id))
const sourceOptions = computed(() => (editingDeck.value?.selection?.sources || []).map(source => ({ value: source.source_id, label: `${source.source_id}${source.chapter_title ? ` · ${source.chapter_title}` : ''}${source.page_start ? ` · p.${source.page_start}` : ' · 无页码'}` })))
const scopeSummary = computed(() => {
  if (!form.value.book_id) return '尚未选择文献'
  const segments = []
  if (selectedBookIds.value.length > 1) segments.push(selectedBookIds.value.length + ' 本来源')
  if (checkedChapterCount.value) segments.push(`${checkedChapterCount.value} 个章节`)
  if (form.value.selected_text.trim()) segments.push(`${form.value.selected_text.trim().length} 字选段`)
  return segments.length ? segments.join(' + ') : '整篇文献（按章节取样）'
})
const communicationJob = computed(() => `汇报结束时，${form.value.audience || '听众'}应能够${form.value.purpose || '理解论文的核心问题、证据与边界'}。`)
const activeSlide = computed(() => outlineDraft.value[activeSlideIndex.value] || null)
const activeSlideAudit = computed(() => auditForSlide(activeSlideIndex.value + 1))
const workflowStep = computed(() => {
  const latest = decks.value[0]
  if (!form.value.book_id || !latest) return 0
  if (['rendering', 'running', 'done'].includes(latest.status)) return 3
  if (latest.qa?.claim_source) return 2
  if (latest.outline_editable || latest.status === 'outline_ready') return 1
  return 0
})
const typeLabel = (x) => ({discovery:'发现 / 机制',methods:'方法 / 算法',resource:'资源 / 数据集',clinical:'临床 / 人群',materials:'材料 / 工程',review:'综述 / 观点'}[x] || '待识别')
const onChapterCheck = (_node, state) => { checkedChapterCount.value = state.checkedKeys?.length || 0 }
const statusLabel = (x) => ({pending:'排队中',outlining:'生成提纲',outline_ready:'待确认',rendering:'真实渲染',running:'生成中',done:'已完成',failed:'失败'}[x] || x)
const percent = (value) => value == null ? '—' : `${Math.round(value * 100)}%`
const loadResources = async () => { resources.value = form.value.book_id ? await listLiteratureResources(form.value.book_id) : [] }
const loadKnowledgeOptions = async () => {
  const token = knowledgeRequests.next()
  const ids = selectedBookIds.value
  knowledgeLoading.value = true
  try {
    const [records, response] = await Promise.all([
      listKnowledgeRecords({ book_ids: ids, record_types: ['note', 'evidence'], page_size: 100 }),
      studyReports(1, 50),
    ])
    const reports = response.items || []
    const handoff = form.value.source_report_id
    if (handoff && !reports.some(report => report.id === handoff)) {
      const report = await getStudyReport(handoff).catch(() => null)
      if (report) reports.unshift(report)
    }
    if (!knowledgeRequests.isCurrent(token)) return
    const reportOptions = reports.filter(report => report.book_ids?.length && report.book_ids.every(id => ids.includes(id)))
      .map(report => ({ value: 'report:' + report.id, label: '批判性审查｜' + (report.focus || '综合研读') }))
    const recordOptions = (records.items || []).map(item => ({
      value: item.record_type + ':' + item.id,
      label: (item.record_type === 'note' ? '笔记' : '证据卡') + '｜' + item.title,
    }))
    knowledgeOptions.value = [...reportOptions, ...recordOptions]
    knowledgeKeys.value = knowledgeKeys.value.filter(key => knowledgeOptions.value.some(item => item.value === key))
  } catch (error) {
    if (knowledgeRequests.isCurrent(token)) ElMessage.error('无法加载报告和证据：' + error.message)
  } finally {
    if (knowledgeRequests.isCurrent(token)) knowledgeLoading.value = false
  }
}
const loadBook = async () => {
  const bookId = form.value.book_id
  if (!bookId) return
  try {
    const [book, availableResources] = await Promise.all([
      getBook(bookId), listLiteratureResources(bookId), loadKnowledgeOptions(),
    ])
    if (form.value.book_id !== bookId) return
    if (!books.value.some(item => item.id === bookId)) books.value.push(book)
    chapters.value = book.chapters || []
    checkedChapterCount.value = 0
    resources.value = availableResources
    form.value.resource_ids = form.value.resource_ids.filter(id => availableResources.some(item => item.id === id))
    await loadDecks()
  } catch (error) {
    if (form.value.book_id === bookId) ElMessage.error('无法加载文献范围：' + error.message)
  }
}
const changePrimaryBook = () => {
  transferredChapterIds.value = []
  form.value.resource_ids = []
  form.value.source_book_ids = form.value.source_book_ids.filter(id => id !== form.value.book_id)
  loadBook()
}
const runSourceSearch = async () => {
  if (sourceSearchQuery.value.trim().length < 2) return ElMessage.warning('请输入至少两个字的检索主题')
  sourceSearching.value = true
  try {
    const online = searchOnline.value
    sourceSearchResult.value = await searchPresentationSources({ query: sourceSearchQuery.value.trim(), search_online: online })
    searchedOnline.value = online
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    sourceSearching.value = false
  }
}
const addSearchSource = async (hit) => {
  try {
    const book = await getBook(hit.book_id)
    if (book.status !== 'ready') return ElMessage.warning('请等待文献完成解析后再加入')
    if (!books.value.some(item => item.id === book.id)) books.value.push(book)
    if (!form.value.book_id) {
      form.value.book_id = book.id
      await loadBook()
    } else if (!selectedBookIds.value.includes(book.id)) {
      if (form.value.source_book_ids.length >= 49) return ElMessage.warning('最多可加入 49 本对照文献')
      form.value.source_book_ids.push(book.id)
      await loadKnowledgeOptions()
    }
  } catch (error) {
    ElMessage.error(error.message)
  }
}
const openOnlineHit = (hit) => {
  sourceSearchVisible.value = false
  access.value = { query: hit.doi, include_si: null }
  candidates.value = []
  accessSearched.value = false
  accessDrawer.value = true
}
const loadDecks = async () => { const response = await listPresentations(form.value.book_id); decks.value = response.items || [] }
const loadRecords = async () => {
  const token = recordsRequests.next()
  const inTaskScope = route.query.tab === 'records'
  taskRecords.value = inTaskScope ? [] : null
  recordsLoading.value = true
  try {
    if (!inTaskScope) {
      await loadDecks()
      return
    }
    const deckId = Number(route.query.deckId)
    const rows = deckId ? [await getPresentation(deckId)] : (await listPresentations(Number(route.query.bookId))).items
    if (recordsRequests.isCurrent(token)) taskRecords.value = rows || []
  } catch (error) {
    if (recordsRequests.isCurrent(token)) ElMessage.error(`无法加载汇报记录：${error.message}`)
  } finally {
    if (recordsRequests.isCurrent(token)) recordsLoading.value = false
  }
}
// 消费 submittedTaskId：订阅进度，成功后刷新产出列表，失败给出错误；离开页面时 abort。
const followDeckTask = async (taskId, kind) => {
  deckTask.value = { active: true, kind, taskId, progress: 0, stage: '提交中…', status: '' }
  try {
    const task = await subscribeTask(taskId, next => {
      deckTask.value.progress = Math.round((next.progress || 0) * 100)
      deckTask.value.stage = next.message || next.stage || '处理中'
    }, { signal: deckAbort.signal })
    if (task.status === 'cancelled') { ElMessage.info('已停止任务'); return }
    if (task.status === 'failed') throw new Error(task.error || task.message || '任务未完成')
    await loadDecks()
    if (kind === 'outline' && task.result?.deck_id) {
      const detail = await getPresentation(task.result.deck_id)
      if (detail.qa?.outline_origin === 'local') ElMessage.info('已生成本地提纲草案，可逐页编辑。')
      await openOutline(detail)
    } else if (task.result?.qa?.visual?.ok) {
      ElMessage.success('PPTX 已生成，可在「输出记录」预览与下载')
    } else {
      ElMessage.info('PPTX 已生成。可以下载并在 PowerPoint 中查看。')
    }
  } catch (error) {
    if (error?.name === 'AbortError') return
    ElMessage.error(`生成失败：${error.message}`)
  } finally {
    deckTask.value.active = false
  }
}
const generate = async () => {
  if (!form.value.book_id) return ElMessage.warning('请先选择主文献，再限定章节或选段')
  generating.value = true
  try { const noteIds=[],evidenceIds=[],reportIds=[];for(const key of knowledgeKeys.value){const [type,id]=key.split(':');if(type==='note')noteIds.push(Number(id));else if(type==='evidence')evidenceIds.push(Number(id));else if(type==='report')reportIds.push(Number(id))}form.value.source_report_id=reportIds[0]||null;const chapterIds=[...new Set([...(chapterTree.value?.getCheckedKeys() || []),...transferredChapterIds.value])]; const r = await createPresentationOutline({...form.value, analyze_originals:true, knowledge_note_ids:noteIds, evidence_card_ids:evidenceIds, report_ids:reportIds, source_book_ids:[...new Set([form.value.book_id,...form.value.source_book_ids])], chapter_ids:chapterIds, chunk_ids: []}); notifyTaskSubmitted(); followDeckTask(r.task_id,'outline'); ElMessage.success(`提纲已进入任务中心；当前内容覆盖约 ${percent(r.coverage?.content_coverage)}`)
    await loadDecks()
  } catch(e){ElMessage.error(`提纲没有生成：${e.message}。当前选择会保留，可调整范围或模型设置后重试。`)} finally { generating.value=false }
}
const normalizeOutline = (outline) => outline.map(slide => ({...slide, source_ids: [...(slide.source_ids || [])], layout: slide.layout || 'auto', speaker_notes: slide.speaker_notes || '', bulletsText: (slide.bullets || []).join('\n')}))
const openOutline = async (row) => { try { editingDeck.value = row.outline ? row : await getPresentation(row.id); renderTheme.value = editingDeck.value.options?.theme || form.value.theme; outlineDraft.value = normalizeOutline(editingDeck.value.outline || []); activeSlideIndex.value = 0; outlineVisible.value = true } catch(e){ ElMessage.error(`无法打开提纲：${e.message}。请刷新输出记录后重试。`) } }
const moveSlide = (index, delta) => { const target=index+delta; if(target<0 || target>=outlineDraft.value.length) return; const [item]=outlineDraft.value.splice(index,1); outlineDraft.value.splice(target,0,item); activeSlideIndex.value=target }
const addSlide = () => { const source = sourceOptions.value[0]?.value; outlineDraft.value.push({title:'新增页面',kind:'content',layout:'auto',speaker_notes:'',claim:'',bulletsText:'',source_ids:source?[source]:[]}); activeSlideIndex.value=outlineDraft.value.length-1 }
const removeActiveSlide = () => { if(activeSlideIndex.value===0 || outlineDraft.value.length<=2) return; outlineDraft.value.splice(activeSlideIndex.value,1); activeSlideIndex.value=Math.min(activeSlideIndex.value,outlineDraft.value.length-1) }
const serializeOutline = () => outlineDraft.value.map((slide,index) => ({ title:slide.title, kind:index===0?'cover':slide.kind || 'content', layout:slide.layout || 'auto', speaker_notes:slide.speaker_notes || '', claim:slide.claim || '', bullets:(slide.bulletsText || '').split('\n').map(x=>x.trim()).filter(Boolean).slice(0,4), source_ids:index===0?[]:slide.source_ids || [] }))
const saveOutline = async () => { savingOutline.value=true; try { editingDeck.value=await updatePresentationOutline(editingDeck.value.id,serializeOutline()); outlineDraft.value=normalizeOutline(editingDeck.value.outline); ElMessage.success('提纲与来源审计已更新') } catch(e){ElMessage.error(e.message); throw e} finally{savingOutline.value=false} }
const submitRender = async () => { try { await saveOutline(); let confirmUnsupported=false; const blocked=editingDeck.value?.qa?.claim_source?.blocking_slides || []; if(blocked.length){ await ElMessageBox.confirm(`第 ${blocked.join('、')} 页存在无效来源或数字不一致。确认保留并继续渲染吗？`,'主张—来源审计',{type:'warning',confirmButtonText:'确认并继续'}); confirmUnsupported=true } rendering.value=true; const r=await renderPresentation(editingDeck.value.id,{use_scope:editingDeck.value.options?.use_scope || form.value.use_scope,include_figures:editingDeck.value.options?.include_figures ?? form.value.include_figures,rights_acknowledged:editingDeck.value.options?.rights_acknowledged ?? form.value.rights_acknowledged,confirm_unsupported_claims:confirmUnsupported,theme:renderTheme.value}); notifyTaskSubmitted(); followDeckTask(r.task_id,'render'); outlineVisible.value=false; ElMessage.success('已提交 PPTX 生成；若 PowerPoint 不可自动化，将降级为结构验收'); await loadDecks() } catch(e){ if(e!=='cancel') ElMessage.error(e.message || '已取消') } finally{rendering.value=false} }
const auditForSlide = (slideNo) => editingDeck.value?.qa?.claim_source?.items?.find(x => x.slide === slideNo)
const openPreview = (row) => { previewDeck.value=row; previewVisible.value=true }
const newResource = () => { resourceForm.value={id:null,role:'supplementary',resource_book_id:null,title:'',source_url:'',license_expression:'',rights_statement_uri:'',rights_status:'not_evaluated',attribution:'',allow_reuse:false}; resourceVisible.value=true }
const editResource = (row) => { resourceForm.value={...row}; resourceVisible.value=true }
const saveResource = async () => { if(!resourceForm.value.title.trim()) return ElMessage.warning('请填写资源标题'); savingResource.value=true; try{const payload={...resourceForm.value}; delete payload.id; delete payload.book_id; delete payload.created_at; delete payload.updated_at; if(!payload.source_url) payload.source_url=null; if(!payload.license_expression) payload.license_expression=null; if(!payload.rights_statement_uri) payload.rights_statement_uri=null; if(resourceForm.value.id) await updateLiteratureResource(resourceForm.value.id,payload); else await createLiteratureResource(form.value.book_id,payload); resourceVisible.value=false; await loadResources(); ElMessage.success('来源与权利信息已保存')}catch(e){ElMessage.error(e.message)}finally{savingResource.value=false} }
const resolveAccess = async () => { if(!access.value.query.trim()) return ElMessage.warning('请先输入 DOI、arXiv ID 或文献页面地址'); if(access.value.include_si===null) return ElMessage.warning('请选择是否同时查找补充材料，系统不会替你推断'); resolving.value=true; accessSearched.value=false; candidates.value=[]; try{const r=await resolveLiterature(access.value); candidates.value=r.candidates || []; accessSearched.value=true; ElMessage[candidates.value.length?'success':'info'](candidates.value.length?`已找到 ${candidates.value.length} 条合法获取路径`:'未发现开放 PDF，可继续通过馆藏入口获取')}catch(e){ElMessage.error(`全文检索失败：${e.message}。输入内容已保留，可检查标识符或改走馆藏入口。`)}finally{resolving.value=false} }
const importCandidate = async (c) => { importingUrl.value=c.url; try{const r=await importOpenAccess({...access.value,url:c.url,provider:c.provider,title:''}); if(r.task_id) notifyTaskSubmitted(); ElMessage.success(r.duplicate?'该文献已在资料库，可直接前往阅读':'文件通过 PDF 校验，已进入全局任务中心解析')}catch(e){ElMessage.error(`无法导入：${e.message}。该地址可能返回登录页或 HTML，请改用浏览器下载后从资料库导入。`)}finally{importingUrl.value=''} }
const browserCandidate = async (c) => { try{const r=await openBrowserHandoff({...access.value,url:c.url}); window.open(r.url,'_blank','noopener'); ElMessage.info(`${r.instruction}；若没有新页面，请允许浏览器弹窗后重试。`)}catch(e){ElMessage.error(`无法打开浏览器接续路径：${e.message}`)} }
const handoff = async () => { if(access.value.include_si===null) return ElMessage.warning('请选择是否需要补充材料'); try{const r=await openLibraryHandoff(access.value); window.open(r.url,'_blank','noopener'); ElMessage.info(`${r.instruction}；若没有新页面，请允许浏览器弹窗后重试。`)}catch(e){ElMessage.error(`馆藏入口不可用：${e.message}。请在右侧检查 HTTPS 入口设置。`)} }
const saveConfig = async () => { savingConfig.value=true; try{await updateLiteratureConfig(config.value); ElMessage.success('馆藏入口与开放服务设置已保存')}catch(e){ElMessage.error(`入口没有保存：${e.message}`)}finally{savingConfig.value=false} }
onMounted(async()=>{ try{const [,c]=await Promise.all([searchBookOptions(''),getLiteratureConfig()]); config.value=c; if(form.value.book_id) await loadBook(); else await loadDecks()}catch(e){ElMessage.error(e.message)} })
watch(() => [route.query.tab, route.query.bookId, route.query.deckId], () => {
  if (route.name !== 'literature-workbench') return
  if (route.query.tab === 'records') {
    recordsDrawer.value = true
    loadRecords()
  } else {
    recordsRequests.invalidate()
    recordsLoading.value = false
    taskRecords.value = null
  }
}, { immediate: true })
onUnmounted(() => {
  recordsRequests.invalidate()
  knowledgeRequests.invalidate()
  deckAbort.abort()
})
</script>

<style scoped>
.deck-themes{display:flex;flex-wrap:wrap;gap:9px}.deck-themes button{width:96px;padding:6px;border:1px solid var(--el-border-color);border-radius:8px;background:var(--el-bg-color);color:var(--el-text-color-primary);cursor:pointer}.deck-themes button.active{border-color:var(--el-color-primary);box-shadow:0 0 0 1px var(--el-color-primary)}.theme-sample{display:grid;grid-template-columns:1.2fr 1fr;gap:3px;width:100%;height:30px;margin-bottom:2px}.theme-sample i{position:relative;border-radius:3px;background:var(--sample-cover)}.theme-sample i+ i{background:var(--sample-paper)}.theme-sample i::after{position:absolute;inset:9px 7px auto;height:3px;background:var(--sample-accent);content:''}.source-search-form{display:flex;gap:8px}.source-search-hint{font-size:12px;color:var(--el-text-color-secondary);line-height:1.55}.source-search-results{max-height:55vh;overflow:auto}.source-search-results article{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;padding:9px 0;border-top:1px solid var(--el-border-color-lighter)}.source-search-results article p{margin:4px 0;color:var(--el-text-color-secondary);font-size:12px}.preview-status{margin:0 8px;color:var(--el-text-color-secondary)}.outline-footer{display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px}
.transferred-scope{display:flex;flex-direction:column;gap:3px;margin-top:8px;padding:8px 10px;border-left:2px solid var(--el-color-primary);background:var(--study-surface-muted);font-size:12px}.transferred-scope span{color:var(--study-text-secondary)}
.workbench{max-width:1500px}.workspace-tabs{margin-top:4px}.workspace-tabs :deep(.el-tabs__header){margin-bottom:8px}.workspace-tabs :deep(.el-tabs__item){height:40px;color:var(--study-text-secondary);font-weight:650}.workspace-tabs :deep(.el-tabs__item:hover),.workspace-tabs :deep(.el-tabs__item.is-active){color:var(--el-color-primary)}.workspace-tabs :deep(.el-tabs__nav-wrap::after){height:1px;background:var(--el-border-color)}.deck-grid,.access-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(360px,.72fr);gap:14px}.section-label{margin:18px 0 8px;font-size:var(--study-font-size-xs);font-weight:700;color:#756958;letter-spacing:.5px}.chapter-tree{max-height:280px;overflow:auto;padding:8px;border-radius:8px;background:var(--el-fill-color-extra-light)}.two-col{display:grid;grid-template-columns:1fr 1fr;gap:12px}.generate{width:100%;margin-top:24px}.history{margin-top:14px}.card-head,.candidate,.provider-list div{display:flex;align-items:center;justify-content:space-between;gap:12px}.candidate-list{margin-top:16px}.candidate{padding:12px 0;border-bottom:1px solid var(--el-border-color-lighter)}.candidate div{min-width:0}.candidate small{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--el-text-color-secondary);max-width:680px}.candidate .candidate-note{margin-top:4px;color:#8b5a2b;white-space:normal}.boundary{margin-top:18px}.provider-list{margin-top:22px;padding-top:14px;border-top:1px solid var(--el-border-color-lighter)}.provider-list div{padding:7px 0;color:var(--el-text-color-regular)}@media(max-width:900px){.deck-grid,.access-grid{grid-template-columns:1fr}.two-col{grid-template-columns:1fr}}
.deck-steps{display:grid;grid-template-columns:minmax(0,1fr) 250px;align-items:center;gap:20px;margin-bottom:14px;padding:16px 18px;border:1px solid rgba(139,90,43,.15);border-radius:14px;background:#f7f2e9}.scope-summary{display:flex;flex-direction:column;padding-left:18px;border-left:1px solid #ded3c3}.scope-summary b{font-size:11px;color:#8b5a2b}.scope-summary span{margin-top:5px;font-size:12px;color:#6d6559}@media(max-width:760px){.deck-steps{grid-template-columns:1fr}.scope-summary{padding:10px 0 0;border-left:0;border-top:1px solid #ded3c3}}
.resource-checks{display:flex;flex-direction:column;gap:5px}.card-head small{display:block;margin-top:4px;color:var(--el-text-color-secondary);font-weight:400}.outline-toolbar{display:flex;align-items:center;justify-content:space-between;padding:12px 14px;margin-bottom:12px;border:1px solid #e5e7eb;border-radius:10px;background:#f7f2e9;box-shadow:0 1px 2px rgba(15,23,42,.06)}.outline-toolbar div{display:flex;flex-direction:column}.outline-toolbar small{margin-top:4px;color:#7b7165}.outline-list{display:grid;gap:10px;max-height:62vh;overflow:auto;padding:2px 4px 10px}.outline-slide{border:1px solid #e5e7eb;box-shadow:0 1px 2px rgba(15,23,42,.06)}.outline-slide :deep(.el-card__body){display:grid;gap:9px}.audit-issues{padding:8px 10px;border-radius:7px;color:#9a5d28;background:#fff5e7;font-size:12px}.preview-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.preview-grid img{width:100%;border:1px solid #e5e7eb;border-radius:8px;box-shadow:0 1px 2px rgba(15,23,42,.06)}@media(max-width:760px){.preview-grid{grid-template-columns:1fr}.outline-toolbar{align-items:flex-start;gap:8px;flex-direction:column}}
.freshness-alert{margin-bottom:10px}

/* 文献工作台迁移：任务流 + 证据范围 + 输出门禁 */
.workbench-commandbar{margin-bottom:0}.workbench-summary{display:flex;gap:18px}.workbench-summary span{display:flex;flex-direction:column;color:var(--study-text-secondary);font-size:var(--study-font-size-xs);text-align:center}.workbench-summary b{margin-bottom:1px;color:var(--el-color-primary);font:700 18px Georgia,serif}.workbench-boundary{display:flex;flex-direction:column;font-size:var(--study-font-size-xs);text-align:right}.workbench-boundary span{margin-top:2px;color:var(--study-text-secondary)}
.primary-workflow{min-width:0}.deck-flowbar{display:grid;grid-template-columns:minmax(0,1fr) 270px;align-items:center;gap:18px;margin-bottom:8px;padding:9px 12px;border:1px solid var(--study-card-border);border-radius:var(--study-radius-md);background:var(--study-surface-paper)}.deck-flowbar :deep(.el-steps--simple){padding:6px 4px;background:transparent}.deck-flowbar :deep(.el-step__title){font-size:var(--study-font-size-sm)}.deck-flowbar .scope-summary{padding-left:16px}
.deck-workspace{display:grid;grid-template-columns:minmax(300px,.78fr) minmax(520px,1.42fr);align-items:start;gap:12px}.scope-panel,.brief-panel{min-width:0}.scope-panel{position:sticky;top:60px}.scope-secondary-actions{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:10px}.scope-secondary-actions .el-button{margin:0}.panel-heading{display:flex;align-items:center;gap:10px}.panel-heading>div{display:flex;flex-direction:column}.panel-heading small{margin-top:3px;color:var(--el-text-color-secondary);font-size:var(--study-font-size-xs);font-weight:400}.chapter-tree{max-height:360px}.communication-job{margin-bottom:16px;padding:12px 14px;border-left:3px solid var(--el-color-primary);border-radius:0 8px 8px 0;background:#f7f0e5}.communication-job span{color:#8b5a2b;font-size:var(--study-font-size-xs);font-weight:700}.communication-job p{margin-top:5px;color:#49463f;line-height:1.65}.field-unit{margin-left:6px;color:var(--el-text-color-secondary);font-size:var(--study-font-size-xs)}.advanced-settings{margin-top:4px;border-top:1px solid var(--el-border-color-lighter);border-bottom:0}.advanced-settings :deep(.el-collapse-item__header){background:transparent;color:#716352}.advanced-settings :deep(.el-collapse-item__wrap){background:transparent}.advanced-settings :deep(.el-checkbox){height:auto;margin:5px 0;white-space:normal}.delivery-inline{margin-top:18px;padding-top:16px;border-top:1px solid var(--el-border-color-lighter)}.delivery-inline>header{display:flex;align-items:baseline;justify-content:space-between;gap:12px;margin-bottom:10px}.delivery-inline>header small{color:var(--study-text-secondary);font-size:var(--study-font-size-xs)}
.gate-list{display:grid;gap:6px}.gate-list>div{display:flex;align-items:flex-start;gap:9px;padding:9px;border:1px solid #e7ddd0;border-radius:8px;background:#fbf7f0}.gate-list i{display:grid;width:22px;height:22px;flex:none;place-items:center;border-radius:50%;background:#ead9c5;color:#8b5a2b;font-style:normal;font-size:12px;font-weight:700}.gate-list .ready i{background:#dce9df;color:#47715c}.gate-list span{display:flex;min-width:0;flex-direction:column}.gate-list small{margin-top:2px;color:var(--el-text-color-secondary);font-size:var(--study-font-size-xs);line-height:1.45}.output-spec{display:flex;flex-wrap:wrap;gap:6px;margin-top:14px;padding-top:13px;border-top:1px solid var(--el-border-color-lighter)}.output-spec b{width:100%;font-size:var(--study-font-size-sm)}.output-spec span{padding:3px 7px;border-radius:6px;background:#f0e8dc;color:#6d6254;font-size:var(--study-font-size-xs)}.generate{margin-top:16px}.generate-tip{margin-top:8px;color:var(--el-text-color-secondary);font-size:var(--study-font-size-xs);line-height:1.6;text-align:center}.records-card{margin-top:0}.records-card :deep(.el-table__row){transition:background .16s ease}.records-card :deep(.el-table__row:hover){background:#fbf6ed}
.candidate{border-radius:8px;transition:background .16s ease,padding .16s ease}.candidate:hover{padding-inline:10px;background:#f7f0e5}.access-actions{display:flex;gap:8px;flex-wrap:wrap}
.access-route{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1px;margin-bottom:12px;overflow:hidden;border:1px solid var(--study-card-border);border-radius:var(--study-radius-md);background:var(--study-card-border);box-shadow:var(--study-shadow-sm)}.access-route>div{display:flex;align-items:center;gap:10px;padding:12px 16px;background:#f7f2e9}.access-route i{display:grid;width:26px;height:26px;flex:none;place-items:center;border-radius:50%;background:#e5d4bd;color:#7c532f;font:700 12px Georgia,serif}.access-route span{display:flex;min-width:0;flex-direction:column}.access-route small{margin-top:2px;color:var(--el-text-color-secondary);font-size:var(--study-font-size-xs)}.result-heading{display:flex;justify-content:space-between;gap:12px;padding:12px 0 6px;border-bottom:1px solid var(--el-border-color-lighter)}.result-heading span{color:var(--el-text-color-secondary);font-size:var(--study-font-size-xs)}.access-empty{display:flex;align-items:flex-start;flex-direction:column;gap:7px;margin-top:16px;padding:16px;border:1px dashed #d8c7b0;border-radius:10px;background:#fbf7ef}.access-empty span{color:var(--el-text-color-secondary);font-size:var(--study-font-size-sm);line-height:1.6}.access-empty .el-button{margin-top:3px}.rights-summary{display:flex;gap:1px;width:min(520px,100%);margin-top:12px;overflow:hidden;border:1px solid var(--study-card-border);border-radius:9px;background:var(--study-card-border)}.rights-summary span{display:flex;flex:1;flex-direction:column;padding:9px 12px;background:#f8f3ea;color:var(--el-text-color-secondary);font-size:var(--study-font-size-xs)}.rights-summary b{margin-bottom:2px;color:#514a40;font:700 17px Georgia,serif}

/* 提纲审阅：页导航、当前页编辑、来源审计 */
.outline-workspace{display:grid;grid-template-columns:230px minmax(380px,1fr) 300px;height:min(64vh,680px);overflow:hidden;border:1px solid var(--study-card-border);border-radius:10px;background:#fbf8f1}.outline-nav,.outline-source{min-width:0;overflow-y:auto;background:#f3ecdf}.outline-nav{padding:10px;border-right:1px solid var(--el-border-color-lighter)}.outline-nav-title,.outline-source-title{display:flex;align-items:center;justify-content:space-between;padding:4px 5px 10px}.outline-nav-title span,.outline-source-title span{color:var(--el-text-color-secondary);font-size:var(--study-font-size-xs)}.outline-nav>button{display:flex;width:100%;align-items:flex-start;gap:9px;margin-bottom:5px;padding:9px;border:1px solid transparent;border-radius:8px;background:transparent;color:#514c43;text-align:left;cursor:pointer;transition:background .16s ease,border-color .16s ease,transform .16s ease}.outline-nav>button:hover{background:#fbf7ef;transform:translateX(2px)}.outline-nav>button.active{border-color:#d9c4a8;background:#fffaf2}.outline-nav>button.warning{box-shadow:inset 3px 0 0 #c78a3d}.outline-nav>button i{color:#9a7958;font:12px Georgia,serif}.outline-nav>button span{display:flex;min-width:0;flex-direction:column}.outline-nav>button b,.outline-nav>button small{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.outline-nav>button small{margin-top:3px;color:var(--el-text-color-secondary);font-size:11px}.outline-nav .outline-add{width:100%;margin-top:8px}
.outline-editor{overflow-y:auto;padding:18px 20px;background:#fffdf8}.outline-editor-head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:18px}.outline-editor-head>div:first-child{display:flex;flex-direction:column}.outline-editor-head span{color:#9a7958;font-size:var(--study-font-size-xs)}.outline-editor-head b{margin-top:3px;font-size:16px}.outline-editor label{display:grid;gap:6px;margin-bottom:15px;color:#665d50;font-size:var(--study-font-size-sm);font-weight:700}.slide-writing-rule{display:flex;flex-direction:column;margin-top:18px;padding:11px 12px;border-radius:8px;background:#f2ece1}.slide-writing-rule span{margin-top:4px;color:var(--el-text-color-secondary);font-size:var(--study-font-size-xs);line-height:1.55}
.outline-source{padding:12px;border-left:1px solid var(--el-border-color-lighter)}.audit-issues{display:flex;flex-direction:column;gap:5px;margin-top:12px}.audit-issues b{color:#8d5f28}.audit-issues span:before{content:'·';margin-right:6px}.audit-pass{display:flex;flex-direction:column;margin-top:12px;padding:10px;border-radius:8px;background:#edf4ed;color:#47715c}.audit-pass span{margin-top:4px;color:#61766a;font-size:var(--study-font-size-xs);line-height:1.5}.source-note{display:flex;flex-direction:column;margin-top:14px;padding-top:13px;border-top:1px solid var(--el-border-color-lighter)}.source-note span{margin-top:5px;color:var(--el-text-color-secondary);font-size:var(--study-font-size-xs);line-height:1.6}
.preview-toolbar{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:12px;padding:10px 12px;border:1px solid var(--study-card-border);border-radius:8px;background:#f7f2e9}.preview-toolbar>div{display:flex;flex-direction:column}.preview-toolbar span{margin-top:3px;color:var(--el-text-color-secondary);font-size:var(--study-font-size-xs)}.preview-grid figure{margin:0}.preview-grid figcaption{padding:5px;color:var(--el-text-color-secondary);font-size:var(--study-font-size-xs);text-align:center}

@media(max-width:1120px){.deck-workspace{grid-template-columns:minmax(280px,.72fr) minmax(440px,1.28fr)}.scope-panel{position:static}.outline-workspace{grid-template-columns:210px minmax(360px,1fr) 270px}}
@media(max-width:900px){.deck-flowbar,.deck-workspace{grid-template-columns:1fr}.workbench-summary{justify-content:flex-start}.workbench-summary span{text-align:left}.deck-flowbar .scope-summary{padding:10px 0 0;border-left:0;border-top:1px solid #ded3c3}.outline-workspace{grid-template-columns:190px minmax(360px,1fr)}.outline-source{grid-column:1/-1;max-height:230px;border-top:1px solid var(--el-border-color-lighter);border-left:0}.access-grid{grid-template-columns:1fr}}
@media(max-width:680px){.workbench-summary{width:100%;justify-content:space-between}.two-col{grid-template-columns:1fr}.access-route{grid-template-columns:1fr}.rights-summary{flex-direction:column}.outline-workspace{display:flex;height:68vh;flex-direction:column;overflow:auto}.outline-nav{max-height:180px;border-right:0;border-bottom:1px solid var(--el-border-color-lighter)}.outline-editor{overflow:visible}.outline-source{overflow:visible;max-height:none}.preview-grid{grid-template-columns:1fr}.preview-toolbar{align-items:flex-start;flex-direction:column}}
</style>
