# Study Assistant 2.6.3 r6 下载、安装与更新

本文面向 Windows 10/11。学习助手提供本地 Web 版和 Windows 桌面安装版，两者都在本机保存和处理资料。

## Windows 桌面安装版

下载并运行 Windows x64 安装程序，在「选择安装位置」选择当前用户可写的文件夹，例如 `D:\Apps\StudyAssistant`，再从安装完成页打开「学习助手」。程序文件版本为 2.6.3.6。安装包内置 Python 与 OCR 模型，缺少 WebView2 时会联网补齐运行时。 [安装程序与 SHA-256 校验文件](https://github.com/boway033-cell/Study-assistant/releases/tag/v2.6.3-r6)

升级桌面版时，先退出桌面程序并备份实际资料目录，再运行安装包并选择原安装位置。重新打开后可在「学习助手 → 选择资料库」查看或恢复原有资料库关联。

r6 安装程序尚未签名，Windows 可能显示「未知发布者」。下载完成后可用 PowerShell 核对哈希值，并与 Release 附件中的 `.sha256` 文件比较。

```powershell
Get-FileHash .\study-assistant-v2.6.3-windows-x64-r6-setup.exe -Algorithm SHA256
```

- 想继续使用当前安装里的资料和模型配置，先更新该工作区并重启原后台，然后在桌面窗口选择「打开现有学习助手」，指定 `start.bat` 所在的目录。「连接现有 Web 版」也可接入已就绪的后台。桌面版会保存资料库关联，后台换端口时仍按资料库身份查找。旧版只记录了端口的用户需要确认一次原资料库。可从窗口菜单「学习助手 → 选择资料库」切换。
- 安装版会为当前 Windows 用户关联 `study-assistant://` 链接。书籍与页码链接会在当前桌面窗口打开。卸载桌面版时会恢复先前关联的网页版处理器。
- 新用户在首次启动页选择「开始使用」，创建独立桌面资料库。
- 迁移旧版时，先停止旧服务并运行 `scripts\maintenance\backup.bat`。随后在桌面版首次启动页选择「从备份导入」，打开生成的 ZIP。迁移会保留备份中的资料、数据库、索引和本机生成的 `.secret_key`。如果原先在 `.env` 中自行配置了密钥，请在桌面版设置里重新填写。
- 安装版的独立资料库默认位于 `%LOCALAPPDATA%\StudyAssistant\data`。默认目录不可写且尚无资料时，可以使用安装目录内的 `profile\data`。覆盖安装和卸载均保留资料目录。退出独立模式时会提示正在进行的任务可能中断，重新打开可在任务中心查看进展。
- 启动失败时，可在启动页选择「查看日志」。对应文件是 `%LOCALAPPDATA%\StudyAssistant\desktop.log`。

构建机需准备 Windows x64、Git、Node.js、64 位 Python 3.14 和 NSIS 3.11。从源码根目录运行 `pwsh -File desktop\build.ps1`，安装程序、免安装 ZIP 和对应的 SHA-256 文件生成在 `release-builds\`。构建时加 `-OfflineSetup` 可嵌入完整的 WebView2 安装组件。使用自行构建的免安装 ZIP 时，完整解压后打开 `StudyAssistant.exe`，由启动页确认实际资料位置。

## Microsoft Edge 浏览器端

运行环境为 Windows 10/11、Microsoft Edge 与 64 位 Python 3.12+。应用 ZIP 已包含前端构建产物。 [下载 Edge 浏览器端 ZIP](https://github.com/boway033-cell/Study-assistant/releases/download/v2.6.3-r6/study-assistant-v2.6.3-r6-edge.zip) · [下载校验文件](https://github.com/boway033-cell/Study-assistant/releases/download/v2.6.3-r6/study-assistant-v2.6.3-r6-edge.zip.sha256)

1. 完整解压到一个长期保留、路径较短的目录，例如 `D:\Apps\StudyAssistant-Edge`。
2. 首次双击 `install-edge.bat`。向导安装 Python 依赖，检查完成后在 Microsoft Edge 打开本机页面。
3. 日常双击 `start-edge.bat`。需要停止后台时运行 `stop.bat`。

Edge 端按 Web 版规则在本机保存资料。若希望 Windows 桌面窗口与 Edge 使用同一资料库，可在桌面启动页选择「打开现有学习助手」，然后指定解压得到的项目目录。

## 其他浏览器与源码

### A. 使用带前端的 Web 应用附件

1. 下载完整的 Web 应用，校验文件可在同一版本的 Release 页面获取。 [下载 r6 Web 应用 ZIP](https://github.com/boway033-cell/Study-assistant/releases/download/v2.6.3-r6/study-assistant-v2.6.3-r6.zip) · [查看 SHA-256 附件](https://github.com/boway033-cell/Study-assistant/releases/tag/v2.6.3-r6)
2. 完整解压到一个长期保留、路径较短的目录，例如 `D:\Apps\Study-assistant`。
3. 打开解压得到的项目目录，运行 `install.bat`。日常使用 `start.bat` 启动。

Web 应用 ZIP 已包含前端构建产物，运行时需要 64 位 Python 3.12+。使用 GitHub 自动生成的源码归档或 Git 克隆时，按下方源码方式构建前端。

### B. Git 克隆（开发者推荐）

```powershell
git clone https://github.com/boway033-cell/Study-assistant.git
cd Study-assistant
git checkout v2.6.3-r6
```

源码方式需要 Node.js 22+ 来构建前端。

## 首次安装

### 向导安装（推荐）

解压完整目录后双击项目根目录的 `install.bat`。向导会检查 64 位 Python 3.12+、建立 `.venv`、安装 Python 依赖；源码包缺少 `frontend/dist` 时会调用本机 Node.js 构建。每完成一步就记录到 `.setup-state.json`，安装中断后再次运行会从未完成步骤继续。安装结束会执行只读诊断并启动应用。

迁移旧版资料时，先停止旧版和新版服务，再在新版本目录运行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup-wizard.ps1 -OldDataDir "D:\旧版目录\backend\data"
```

迁移先复制到暂存目录并逐文件核对 SHA-256，再放入新版 `backend/data`；旧目录保留。新版数据目录已有资料时，向导会停止，避免覆盖。安装前后可双击 `diagnose.bat`，或在应用「设置 → 安装与数据诊断」点击「一键诊断」。诊断只读取环境和数据库，不修改资料。

无 API Key 也可以在「资料库」点击「试读演示资料」。应用会本地生成一份虚构 DOCX，完成导入、阅读、搜索、高亮和笔记流程；演示中的人物和数字不能当作真实研究证据。

下方保留手动安装步骤，适合需要自行控制依赖版本的用户。

### 1. 安装 Python

安装 64 位 Python 3.12 或更高版本，并勾选“Add Python to PATH”。确认：

```powershell
python --version
```

### 2. 创建隔离环境并安装依赖

在项目根目录执行：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

如果使用 Git 克隆或修改过前端，再执行：

```powershell
cd frontend
npm ci
npm run build
cd ..
```

### 3. 启动与停止

- 双击 `start.bat`：服务会在 `127.0.0.1:8000–8010` 中选择可用端口，健康检查通过后打开页面。
- 双击 `stop.bat`：只停止本项目确认拥有的本地进程。
- 关闭浏览器标签页不会自动停止后端；需要释放内存时请运行 `stop.bat`。

首次启动会创建 `backend/data/`。原始文献、数据库、索引、笔记和输出都在此目录中；如果通过环境变量 `DATA_DIR` 或仓库根 `.env` 指定了自定义数据目录，实际数据目录以该配置为准。

### 4. 可选：建立桌面入口

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\protocol\install.ps1
```

脚本会为当前 Windows 用户注册 `study-assistant://open`，并创建“打开学习助手”快捷方式。它不是开机自启；只有你打开入口时才启动服务。

## 配置 AI 模型

进入“设置 → 模型连接”：

1. 新建或编辑供应商连接，填写 API Key、Base URL 和模型名。
2. 运行连接检测。连接可用不代表所有任务都自动使用它。
3. 在任务路由中分别选择问答、研究、写作、PPTX 和通用生成的首选连接及回退顺序。
4. 视觉模型单独配置；未配置时只影响页面图像解读。

支持 DeepSeek、Kimi、智谱 GLM、通义、OpenAI、Anthropic、Gemini 与自定义接口。不同厂商的鉴权和请求格式由各适配器处理，不要求所有模型兼容 OpenAI。

API Key 只保存在本机并加密显示。调用云端模型时，所选范围的必要文本或图像会发送给对应供应商；完整边界见 [PRIVACY.md](../PRIVACY.md)。

研究报告提交前会展示选中材料字数、模型、预计调用次数、估算 Token 和费用，并要求确认本次 Token 上限。费用仅在「设置 → AI 费用估算」手动填写对应供应商的每百万 Token 费率后显示；未填写时明确显示未知。估算不等于供应商账单，模型内部推理、重试和回退可能增加实际用量。达到已确认的任务上限时生成会停止，已保存的草稿仍可在任务中心查看。

其他 AI 问答与后台生成任务使用「设置 → 所有 AI 任务的默认上限」，初始为每任务 200,000 估算 Token、50 次模型调用，可自行调整；研究报告使用提交前确认的单独上限。默认上限提供运行时保护，目前这些其他任务尚未逐一提供材料范围与费用的提交前预览。

## 更新到新版本

更新前必须先停止服务，再备份实际数据目录：

```powershell
.\stop.bat
.\scripts\maintenance\backup.bat
```

备份脚本遵循与应用相同的 `DATA_DIR` 解析规则：环境变量 `DATA_DIR` 优先，其次是仓库根 `.env` 中的 `DATA_DIR`，最后是默认的 `backend/data`；相对路径以仓库根为基准。执行前会打印“来源”（实际数据目录）和“目标”（备份 zip 绝对路径）。服务仍在运行、数据目录不存在、压缩或校验失败时，脚本以非零退出码结束，不会打印“成功”；成功后还会重新打开备份包，校验成员齐全并用 `PRAGMA integrity_check` 检查 `study.db`。

### Release 用户

1. 运行 `stop.bat`。
2. 下载并解压新版本到新目录。
3. 复制/解压旧数据到新目录的实际数据目录：默认把旧目录的 `backend/data/` 复制到新目录的 `backend/data/`；如果使用了自定义 `DATA_DIR`，复制该目录，并把同样的 `DATA_DIR` 配置带到新目录（环境变量或新目录的 `.env`）。也可以把上一步的备份包解压到新目录的数据目录。
4. 在新目录重新创建 `.venv` 并安装依赖。
5. 启动新版本；应用会自动执行幂等数据库迁移。
6. 确认文献、笔记和设置正常后，再决定是否删除旧目录。

不要覆盖唯一一份旧目录，也不要只复制 `study.db`；上传原文、写作输出和缓存索引也位于数据目录中。

### Git 用户

```powershell
.\stop.bat
.\scripts\maintenance\backup.bat
git pull --ff-only
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
cd frontend
npm ci
npm run build
cd ..
.\start.bat
```

如果本地修改与上游冲突，请先提交或另行备份，不要用 `git reset --hard` 覆盖自己的改动。

## 备份、迁移与卸载

- 推荐备份：先运行 `stop.bat`，再运行 `scripts\maintenance\backup.bat`。脚本按实际 `DATA_DIR` 备份，在仓库根生成 `backup-YYYYmmdd-HHMMSS.zip`；结束时校验压缩包可打开、必需成员齐全、`study.db` 的 `PRAGMA integrity_check` 为 `ok`。任一步失败都会以非零退出码结束且不打印“成功”；数据目录不存在时同样失败，不会静默创建目录。
- 备份包含 `study.db` 的一致性快照，以及原文、索引和输出等数据目录内容。快照包含 WAL 中已提交的内容，无需打包原始 `study.db-wal` 或 `study.db-shm`。备份排除 `.env`，但会保留数据目录中本机生成的 `.secret_key`，用于恢复数据库中加密的 API Key。请妥善保管备份包。若曾通过环境变量或 `.env` 设置 `SECRET_KEY`，迁移后需要安全地恢复同一值，或重新配置 API Key。
- 自定义数据目录：如果通过环境变量 `DATA_DIR` 或仓库根 `.env` 指定了数据目录，备份的就是该目录；迁移时复制该目录或把备份包解压到新位置，并在新环境配置相同的 `DATA_DIR`。也可用 `backup.bat --data-dir <目录>` 临时指定，`backup.bat --output <zip 路径>` 指定输出位置。
- 恢复：先停止服务，确认目标数据目录不存在或已另行备份，再把压缩包内容解压到该数据目录（保持包内相对结构），最后启动应用。
- 停服检查会探测环境变量或 `.env` 配置的 `PORT`、启动器记录的端口和默认端口。手动启动时若用 `--port` 覆盖了配置，备份时也可用 `backup.bat --port <端口>` 指定。必须在线备份时可用 `backup.bat --allow-online`。此时数据库仍使用 SQLite 一致性快照，附件可能在写入期间被复制。
- 自动化调用：`backup.bat --no-pause --quiet` 不等待按键并精简过程输出，退出码可直接用于脚本判断；手动双击时保留暂停以便查看结果。
- 手工备份：停止服务后复制整个实际数据目录。
- 迁移电脑：把项目目录或新的发布目录与备份的数据目录一起复制，在新电脑重建 `.venv`。
- 卸载：先备份，运行 `stop.bat`，再删除项目目录；如注册过协议入口，可运行 `scripts\protocol\uninstall.ps1`。

## 常见问题

### 双击后没有打开页面

查看：

- `backend/data/runtime/launcher.log`
- `server.err.log`

启动器最多等待 75 秒。首次建库或依赖缺失时，日志会给出具体原因。

### 页面显示连接被拒绝

固定的 `http://127.0.0.1:8000` 不是冷启动入口。先运行 `start.bat`，让启动器选择实际端口。

### OCR 很慢或长时间没有变化

在任务中心查看页级进度。OCR 可以取消，并会在无进展超过配置时间后失败退出；原文件不会因任务取消而删除。

### Office 文档或 PPTX 无法真实预览

- DOCX/PPTX 的高保真原版渲染依赖本机 Microsoft Office 或可用的兼容渲染环境。
- PPTX 生成不依赖本机 PowerPoint，但逐页真实视觉验收依赖 PowerPoint 自动化。
- 不可自动化时系统会保留文件并明确标记降级验收，需要用户在 PowerPoint 中打开核对。

### 如何确认安装正常

浏览器打开后进入：

1. “资料库”导入一份无敏感内容的测试 PDF。
2. 在任务中心确认解析完成。
3. 打开阅读器并测试目录跳转。
4. 进入“更多工具 → 知识库健康”确认审计能运行。
5. 如已配置模型，再分别检测连接和任务路由。

开发者可运行：

```powershell
.\.venv\Scripts\python.exe -m pytest -q
cd frontend
npm run test:unit
npm run build
```
