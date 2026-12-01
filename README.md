<div align="center">

# Study Assistant · 学习助手

**把自己的资料，建成能追问、能核查、能产出的研究助手。**

本地优先的文献知识库与 AI 研读工作台。整理资料，从原页取证，再把判断写成报告、Word 文稿或 PPTX 汇报。

[![Desktop release](https://img.shields.io/badge/Windows-v2.6.3--r6-24695C)](https://github.com/boway033-cell/Study-assistant/releases/tag/v2.6.3-r6)
[![CI](https://github.com/boway033-cell/Study-assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/boway033-cell/Study-assistant/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-MIT-6153AD)](LICENSE)

**[下载 Windows x64 安装包](https://github.com/boway033-cell/Study-assistant/releases/download/v2.6.3-r6/study-assistant-v2.6.3-windows-x64-r6-setup.exe)** · [界面图册](docs/PRODUCT_TOUR.md) · [安装与迁移](docs/DOWNLOAD_AND_INSTALL.md) · [版本记录](CHANGELOG.md)

</div>

![学习助手产品总览。虚构示例书架、文献清单和导出资料包入口。](docs/assets/screenshots/product-overview.jpg)

## 这一版的变化

| 功能 | 可以怎样使用 |
| --- | --- |
| **按书架导出资料包** | 从资料库选中书架并导出 ZIP。解压后打开 **index.html** 浏览目录。包中还有 **manifest.json**、可用原文、笔记和引用，方便归档、交接和分发。 |
| **按证据需求搜集资料** | 深度研读先拆解支持、反证、方法、适用边界和背景等需求。在选定资料里检索，初查无结果时换用原文术语，并记录缺口和预算取舍。 |
| **把研究问题编排成报告** | 分析计划列出中心问题、小节任务、所需证据和段落衔接。综合时比较共识、分歧和竞争解释，把可以区分解释的观察与反例带到正文。 |
| **检查结论的适用范围** | 从主张打开引文，再核对研究对象、比较条件、时间和方法。若原文只能支持较窄的结论，保留范围提示及人工复核入口。 |
| **桌面启动与后台任务** | Windows 安装版可创建独立资料库，也可连接既有 Web 资料库。导入、研读和输出任务可按状态查看，并从任务详情返回对应工作区。 |

研究改进来自对 6 个开源仓库中 50 份科研 Skills 的对照。查阅[来源快照、评分方法和接入位置](docs/RESEARCH_SKILL_REVIEW.md)，或直接查看[研究报告的生成与核查方法](docs/RESEARCH_REPORT_METHOD.md)。

| **分析计划与检索记录** | **主张与适用范围检查** |
| --- | --- |
| ![报告计划、证据需求和逐小节的写作任务](docs/assets/screenshots/research-method.jpg) | ![拟核查的主张、原文引用和适用范围提示](docs/assets/screenshots/evidence-audit.jpg) |

## 从资料到成果

```mermaid
flowchart LR
    A[导入资料] --> B[书架或项目]
    B --> C[读原页与做笔记]
    B --> D[限定范围提问]
    C --> E[核对来源与证据]
    D --> E
    E --> F[形成研究报告]
    F --> G[Word 文稿]
    F --> H[PPTX 汇报]
    B --> I[书架 ZIP]
```

| 工作区 | 提供的能力 |
| --- | --- |
| **资料库** | 导入 PDF、DOCX、PPTX；书目、书架、批量操作、本地全文搜索、扫描页 OCR；按需检索 Crossref 并导入开放获取文献。 |
| **原文阅读** | 用目录、页码与阅读位置找回上下文。高亮、划线和批注可以留在原页。长文的自动目录也可手工校正。 |
| **研读与问答** | 按单本、书架或项目限定范围。使用连续追问、概念对齐和长文研读；回答的来源可以回到原文。 |
| **知识整理与研究** | 保存知识笔记、证据卡、个人记忆与项目档案，用知识树和图谱组织关系。报告支持跨文献比较、逐条主张审计与待核查问题。 |
| **写作与汇报** | 在作品库编辑稿件，按需使用 Writing DNA 和表达审阅，导出 Word。公文写作提供专门工作区。文献汇报可编辑逐页提纲、审计来源并输出可编辑 PPTX。 |
| **设置与维护** | 查看任务进度、知识库健康和阅读洞察。可为问答、研究、写作和 PPTX 指定模型，分别配置视觉模型、用量预算及回退顺序。 |

![限定书架范围的多轮问答，右侧展开引用原文](docs/assets/screenshots/assistant-chat.jpg)

用书架限定问答范围，点击回答中的来源即可进入核对。完整图册按「整理资料、阅读问答、科研分析、写作汇报、维护设置」展示操作。 [打开界面图册](docs/PRODUCT_TOUR.md)

## 不同领域的用法

| 场景 | 从什么资料开始 | 可以形成什么 |
| --- | --- | --- |
| 课程学习与备考 | 教材、课程讲义、题目解析 | 带页码的概念笔记、知识树、复习问题 |
| 人文与历史研究 | 不同版本的文本、专著、研究论文 | 术语沿革、观点对照、保留出处的论证提纲 |
| 社科与政策分析 | 政策文本、调查报告、公开研究 | 口径差异、证据等级与适用范围、专题报告 |
| 理工科与技术调研 | 方法论文、实验报告、标准与规范 | 方法和评价条件对照、结果差异、验证问题 |
| 教学与组会汇报 | 教案、论文、关键图表、证据卡 | 可审计的讲解提纲与可编辑 PPTX |
| 工作写作与资料交接 | 项目资料、参考稿件、规则文件 | Word 文稿、带目录和来源的书架资料包 |

## 快速开始

### Windows 桌面版

1. 下载并运行 Windows 10/11 x64 安装程序，选择当前用户可写的安装位置。安装包内置 Python 与 OCR 模型；缺少 WebView2 时，安装程序会联网获取运行时。
2. 新用户打开「学习助手」并选择「开始使用」。已有资料库可选择连接既有 Web 版，或从备份 ZIP 导入。
3. 在「资料库」打开「试读演示资料」，或导入自己的文件。导入、阅读、批注和本地搜索可直接使用。
4. 使用 AI 时，在「设置 → 模型连接」配置供应商连接、检测模型并设置任务路由。首次体验可以从单篇资料问一个具体问题，接着打开引用原页。

已有桌面安装可在退出程序后选择原安装目录更新。迁移资料时，按安装指南定位并备份实际资料目录。 [获取安装包与 SHA-256](https://github.com/boway033-cell/Study-assistant/releases/tag/v2.6.3-r6) · [安装、覆盖更新与迁移](docs/DOWNLOAD_AND_INSTALL.md)

### 源码与本地 Web 版

想直接使用本地 Web 版，可以下载已构建前端的应用 ZIP，完整解压后运行 **install.bat**。运行环境需要 64 位 Python 3.12+。 [下载 Web 应用 ZIP](https://github.com/boway033-cell/Study-assistant/releases/download/v2.6.3-r6/study-assistant-v2.6.3-r6.zip)

准备 64 位 Python 3.12+、Git 和 Node.js 22+，在 PowerShell 运行以下命令。向导建立虚拟环境、安装依赖并构建前端。

```powershell
git clone https://github.com/boway033-cell/Study-assistant.git
cd Study-assistant
git checkout v2.6.3-r6
.\install.bat
```

日常使用 **start.bat** 启动、**stop.bat** 停止，使用 **diagnose.bat** 检查环境。需要自定义依赖、路径或模型连接时，参阅[完整安装指南](docs/DOWNLOAD_AND_INSTALL.md)。

## 数据、来源与模型

- **本地处理。** 导入、解析、OCR、阅读、批注和全文搜索在本机运行。Web 版默认使用 **backend/data/**；桌面独立库以启动页显示的数据位置为准。
- **按需调用。** 主动运行 AI 任务时，任务所需的文本或所选页面图像会发送给配置的模型供应商。全文研读可能分批使用所选资料的全部已提取文字。Crossref 和开放获取导入会向对应服务发起外部请求。
- **回到原文。** 页码与引文提供核查入口，论证是否成立还要结合原文和适用条件判断。报告分析覆盖本次选定资料。做系统综述时，还需完整的检索、纳排和质量评价流程。

[隐私细则](PRIVACY.md) · [报告方法](docs/RESEARCH_REPORT_METHOD.md) · [问题反馈](https://github.com/boway033-cell/Study-assistant/issues)

## 开发与文档

| 层次 | 实现 |
| --- | --- |
| 界面与阅读 | Vue 3、Vite、Element Plus、PDF.js、ECharts |
| API 与任务 | Python、FastAPI、Uvicorn、本地任务队列 |
| 存储与检索 | SQLite、SQLAlchemy、FTS5、jieba；可选 ChromaDB 与 fastembed |
| 解析与交付 | PyMuPDF、RapidOCR、python-docx、python-pptx；Windows WebView2 与 NSIS |

[文档索引](docs/README.md) · [架构](docs/01-architecture.md) · [API](docs/03-api.md) · [开发交接](docs/PROJECT_HANDOVER.md) · [截图与维护脚本](scripts/README.md)

主项目采用 [MIT 许可证](LICENSE)。随附第三方材料保留各自许可，其中公文写作部分含 PolyForm Noncommercial 1.0.0 材料。 [第三方许可](THIRD_PARTY_NOTICES.md)
