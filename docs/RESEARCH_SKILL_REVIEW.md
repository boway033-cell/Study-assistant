# 科研 Skills 对照与研读接入

本轮审阅 50 份独立的 GitHub `SKILL.md`，以检索时默认分支的具体提交为版本快照。入选仓库的星标均超过 10,000。表中的三项评分依次是「与本项目的相关性、流程可操作性、证据与边界的明确性」，每项 0–2，入选总分至少 4。评分是本项目的适用性判断。GitHub 星标是仓库热度。

| 来源仓库 | 本轮读取时仓库星标 | 本轮选取 |
| --- | ---: | ---: |
| [K-Dense-AI/scientific-agent-skills](https://github.com/K-Dense-AI/scientific-agent-skills/tree/4c84072e38c381581b8217a314211d24cc20a4d3) | 59,073 | 34 |
| [obra/superpowers](https://github.com/obra/superpowers/tree/22f0b463e7a5e579904dd6211a520321035526f7) | 330,866 | 3 |
| [huggingface/skills](https://github.com/huggingface/skills/tree/aafb3adfb80951cc90836cc6fd17bb345aa49eef) | 11,437 | 3 |
| [anthropics/skills](https://github.com/anthropics/skills/tree/e4bb5d960d87126ff3b3a8af1a104b7db67560ba) | 202,835 | 2 |
| [everyinc/compound-engineering-plugin](https://github.com/everyinc/compound-engineering-plugin/tree/fee989473c030702c76a8e3e9df69f06cf49fb85) | 26,281 | 6 |
| [anthropics/financial-services](https://github.com/anthropics/financial-services/tree/18162e3e891fc005e5e44523e392e73a1a202da8) | 41,601 | 2 |

## 落地路径

- **资料搜集**。深度研读将证据需求绑定到支持、反证、方法、边界或背景。检索在用户选择的资料里执行，某本书初查未检出时可以换词。同一需求去重后先为每个问题争取第一条片段，再纳入额外片段。报告区分已纳入、未检出及检出但因材料预算未纳入。
- **分析深度**。分批记录和压缩保留能区分解释的观察、零结果、反例与对象、方法和时间边界。综合阶段先校准可比性，说明原文到判断的推断条件，并把缺少的证据列为待核查问题。
- **内容编排**。报告计划含中心问题、小节任务、证据需求和承接关系。长报告沿用逐段成文，每段接收与其小节对应的论证任务。生成的正文继续经已有的原文与论证核查。
- **接入范围**。改动复用现有模型规划调用、本地检索、报告 JSON 和工作区。检索策略和小节任务由深度研读生成，常规研读使用同一套综合提示。文档只提炼可复用方法，运行时使用项目内实现。

## 资料搜集与来源

检索先定义证据缺口和可查范围。定位到原文后记录使用的查询和实际纳入的片段；找不到时换用原文术语，并把仍未覆盖的部分留在报告中。

| Skill | 评分 | 可复用方法 |
| --- | :---: | --- |
| [research-lookup](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/research-lookup/SKILL.md) | 2 / 2 / 2 | 围绕支持、反证、负结果和局限分类寻找摘句，保留主张到来源的索引。 |
| [literature-review](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/literature-review/SKILL.md) | 2 / 2 / 2 | 在检索之前规定范围，记录检索词，筛去重复或不相干条目。 |
| [paper-lookup](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/paper-lookup/SKILL.md) | 2 / 2 / 2 | 按目标选择检索方式，标明全文、摘要或仅元数据及其覆盖限制。 |
| [citation-management](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/citation-management/SKILL.md) | 2 / 2 / 2 | 将来源身份与格式分开核验，核对引用和实际材料。 |
| [bgpt-paper-search](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/bgpt-paper-search/SKILL.md) | 2 / 2 / 2 | 按主张观察原文的样本、统计和局限，记录字段缺失。 |
| [exa-search](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/exa-search/SKILL.md) | 2 / 2 / 1 | 专题搜索优先找原始研究，先定位候选再提取内容。 |
| [parallel-web](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/parallel-web/SKILL.md) | 2 / 2 / 2 | 把发现、提取和证据核验分开，选择与任务规模相称的检索深度。 |
| [paperzilla](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/paperzilla/SKILL.md) | 1 / 2 / 1 | 区分推荐记录和原始论文身份，相关推荐先回到原论文。 |
| [database-lookup](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/database-lookup/SKILL.md) | 2 / 2 / 2 | 明确查询参数和过滤条件，查不到时换同义术语或标识。 |
| [open-notebook](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/open-notebook/SKILL.md) | 2 / 2 / 1 | 保持原始导入资料、后续分析、引用与笔记各自的来源身份。 |
| [pyzotero](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/pyzotero/SKILL.md) | 1 / 2 / 2 | 以文献条目为身份关联附件和笔记，避免把不同对象视作同一结果。 |
| [liteparse](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/liteparse/SKILL.md) | 1 / 2 / 2 | 保留页码与版面位置，区分抽取置信度和文本是否可靠。 |
| [huggingface-papers](https://github.com/huggingface/skills/blob/aafb3adfb80951cc90836cc6fd17bb345aa49eef/skills/huggingface-papers/SKILL.md) | 1 / 2 / 2 | 从稳定论文标识回查来源，摘要页与全文来源分开使用。 |
| [huggingface-datasets](https://github.com/huggingface/skills/blob/aafb3adfb80951cc90836cc6fd17bb345aa49eef/skills/huggingface-datasets/SKILL.md) | 1 / 2 / 2 | 记录已读配置和分区，区分筛选匹配与材料整体覆盖。 |

## 论证深度

分析从可区分的观察出发。读到反方向、零结果、不同适用条件或同一研究的重复表述时，在分批阅读和压缩中保留这些差异。

| Skill | 评分 | 可复用方法 |
| --- | :---: | --- |
| [scientific-critical-thinking](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/scientific-critical-thinking/SKILL.md) | 2 / 2 / 2 | 对齐分析对象、比较、结果与时点，检查设计能否承载推断。 |
| [peer-review](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/peer-review/SKILL.md) | 2 / 2 / 2 | 以主张为单位核对依据、替代解释、缺失材料和可执行修订。 |
| [hypothesis-generation](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/hypothesis-generation/SKILL.md) | 2 / 2 / 2 | 用不同解释的可区分预测组织问题，将待检验假设和现有结论分开。 |
| [scientific-brainstorming](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/scientific-brainstorming/SKILL.md) | 2 / 2 / 2 | 先区分假设、预测与已找到的证据，再用反向材料挑战常见解释。 |
| [experimental-design](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/experimental-design/SKILL.md) | 2 / 2 / 2 | 讨论比较时先说明独立分析单位和设计条件，避免把重复测量当独立证据。 |
| [exploratory-data-analysis](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/exploratory-data-analysis/SKILL.md) | 2 / 2 / 2 | 区分抽样覆盖、真实缺失和不能推断的结果，保留探索性判断边界。 |
| [statistical-analysis](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/statistical-analysis/SKILL.md) | 2 / 2 / 2 | 比较前核对分组、假设、效应量和不确定性，避免只挑显著结果。 |
| [statistical-power](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/statistical-power/SKILL.md) | 2 / 2 / 2 | 判断零结果时考虑精度、最小有意义效应和分析单位。 |
| [uncertainty-and-units](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/uncertainty-and-units/SKILL.md) | 1 / 2 / 2 | 数值比较保留单位、估计量和区间类型，避免跨口径合并。 |
| [analytical-method-validation](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/analytical-method-validation/SKILL.md) | 1 / 2 / 2 | 核对测量条件与适用范围，保留对结果造成影响的重复性限制。 |
| [scholar-evaluation](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/scholar-evaluation/SKILL.md) | 2 / 2 / 2 | 按具体判据给出有依据的判断，证据缺失独立记录。 |
| [folklore-variant-evidence](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/folklore-variant-evidence/SKILL.md) | 1 / 2 / 2 | 报告保存准确查询、版本、来源与可用性限制。 |
| [hypogenic](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/hypogenic/SKILL.md) | 1 / 2 / 2 | 将假设与预测效用分开，保留能挑战候选规律的例子。 |
| [ontology-term-resolution](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/ontology-term-resolution/SKILL.md) | 1 / 2 / 2 | 比对同名术语的上下文，检索词可使用经核对的别名。 |
| [brainstorming](https://github.com/obra/superpowers/blob/22f0b463e7a5e579904dd6211a520321035526f7/skills/brainstorming/SKILL.md) | 2 / 2 / 1 | 先整理已知条件和待决定的问题，再比较几条可行的解释路径。 |
| [systematic-debugging](https://github.com/obra/superpowers/blob/22f0b463e7a5e579904dd6211a520321035526f7/skills/systematic-debugging/SKILL.md) | 2 / 2 / 2 | 把异常现象与原因分开，用可以区分解释的观测逐步缩小范围。 |
| [verification-before-completion](https://github.com/obra/superpowers/blob/22f0b463e7a5e579904dd6211a520321035526f7/skills/verification-before-completion/SKILL.md) | 2 / 2 / 2 | 明确什么证据才能支持结论，核查结果保留实际状态。 |
| [huggingface-best](https://github.com/huggingface/skills/blob/aafb3adfb80951cc90836cc6fd17bb345aa49eef/skills/huggingface-best/SKILL.md) | 1 / 2 / 2 | 比较先对齐基准与约束，未测得的项目保留缺失状态。 |
| [discernment-nudge](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/discernment-nudge/SKILL.md) | 2 / 2 / 1 | 复核最影响结论的假设和数据解读，给出可以追查的问题。 |
| [ce-bakeoff](https://github.com/everyinc/compound-engineering-plugin/blob/fee989473c030702c76a8e3e9df69f06cf49fb85/skills/ce-bakeoff/SKILL.md) | 2 / 2 / 2 | 在共享约束下形成竞争解释，选用同一标准比较各自的证据。 |
| [thesis-tracker](https://github.com/anthropics/financial-services/blob/18162e3e891fc005e5e44523e392e73a1a202da8/plugins/vertical-plugins/equity-research/skills/thesis-tracker/SKILL.md) | 2 / 2 / 2 | 与支持材料同等追踪推翻判断的证据，并说明何时修订主张。 |

## 内容编排与写作

论证先回答中心问题，小节承担不同任务并按依赖推进。先建立理解后文所需的定义和依据，再解释分歧与局限。

| Skill | 评分 | 可复用方法 |
| --- | :---: | --- |
| [scientific-writing](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/scientific-writing/SKILL.md) | 2 / 2 / 2 | 讨论综合正反结果，以来源追溯和读者可理解性组织段落。 |
| [venue-templates](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/venue-templates/SKILL.md) | 1 / 2 / 1 | 按读者和写作目的选择支持结构，使用适合该材料的章节。 |
| [markdown-mermaid-writing](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/markdown-mermaid-writing/SKILL.md) | 2 / 2 / 1 | 让标题表达层次，比较内容用平行结构呈现，保留事实的来源。 |
| [scientific-slides](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/scientific-slides/SKILL.md) | 2 / 2 / 1 | 从问题和核心概念逐步推进到证据，每一部分围绕一个交流任务。 |
| [scientific-visualization](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/scientific-visualization/SKILL.md) | 1 / 2 / 2 | 结果叙述呈现基线、缺失值和不确定性，避免隐藏不利材料。 |
| [scientific-schematics](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/scientific-schematics/SKILL.md) | 1 / 2 / 1 | 区分流程结构与实证结果，图示草稿的可查性来自审阅路径。 |
| [market-research-reports](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/market-research-reports/SKILL.md) | 2 / 2 / 2 | 先定义研究边界及口径，再写可追溯的结论和敏感条件。 |
| [research-grants](https://github.com/K-Dense-AI/scientific-agent-skills/blob/4c84072e38c381581b8217a314211d24cc20a4d3/skills/research-grants/SKILL.md) | 2 / 2 / 1 | 按问题意义、研究目标、可行依据和可检验下一步串联材料。 |
| [doc-coauthoring](https://github.com/anthropics/skills/blob/e4bb5d960d87126ff3b3a8af1a104b7db67560ba/skills/doc-coauthoring/SKILL.md) | 2 / 2 / 2 | 把收集背景、梳理论证与读者理解检查分为不同任务。 |
| [ce-doc-review](https://github.com/everyinc/compound-engineering-plugin/blob/fee989473c030702c76a8e3e9df69f06cf49fb85/skills/ce-doc-review/SKILL.md) | 2 / 2 / 1 | 用互补的审查角度检查方案，合并重复发现并优先写影响最大的部分。 |
| [ce-explain](https://github.com/everyinc/compound-engineering-plugin/blob/fee989473c030702c76a8e3e9df69f06cf49fb85/skills/ce-explain/SKILL.md) | 2 / 2 / 2 | 围绕读者问的是什么、如何发生与为何成立来安排证据。 |
| [ce-noslop](https://github.com/everyinc/compound-engineering-plugin/blob/fee989473c030702c76a8e3e9df69f06cf49fb85/skills/ce-noslop/SKILL.md) | 2 / 2 / 1 | 在精简措辞时保留来源事实，段落须对读者的理解有实际帮助。 |
| [ce-strategy](https://github.com/everyinc/compound-engineering-plugin/blob/fee989473c030702c76a8e3e9df69f06cf49fb85/skills/ce-strategy/SKILL.md) | 2 / 2 / 1 | 用上游已确认的问题约束下游结构，保留影响结论的决策依据。 |
| [ce-plan](https://github.com/everyinc/compound-engineering-plugin/blob/fee989473c030702c76a8e3e9df69f06cf49fb85/skills/ce-plan/SKILL.md) | 2 / 2 / 2 | 把章节任务与前置条件、来源和验收关联起来，保持递进。 |
| [initiating-coverage](https://github.com/anthropics/financial-services/blob/18162e3e891fc005e5e44523e392e73a1a202da8/plugins/vertical-plugins/equity-research/skills/initiating-coverage/SKILL.md) | 2 / 2 / 1 | 先核对前置证据，再按分析依赖组装报告，保证结论可以回查。 |
