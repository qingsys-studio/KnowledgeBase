# 024-KnowledgeBase 技术手册

版本 `0.1.0`。代码仓只提供无头索引、质检、检索和 MCP。笔记正文在外部数据仓，不在本仓库。

## 第一章：系统架构与目录组织

### 1.1 代码仓与数据仓

| 角色 | 路径 | 内容 |
| --- | --- | --- |
| 代码仓 DEV | `E:\01_Work\01_PersonalProjects\024-KnowledgeBase` | Python 服务、MCP、技能、发布脚本 |
| 数据仓 | `E:\02_Personal\02_Knowledge` | Obsidian 笔记、`INDEX.md` |
| Release | `E:\01_Work\03_Release\01_Personal\024-KnowledgeBase\vX.Y.Z` | 干净源码包 |
| PROD | `E:\01_Work\04_Prod\01_Personal\024-KnowledgeBase` | 生产运行目录，端口 `127.0.0.1:8093` |

服务通过环境变量 `KB_ROOT` 找到数据仓。代码仓里没有笔记分区。开发容器把数据仓只读挂到 `/knowledge`；本机 MCP 直接读写数据仓路径。

### 1.2 `src/kb/` 五个模块

| 模块 | 职责 |
| --- | --- |
| `api` | FastAPI。`GET /api/health`、`POST /api/index`、`GET /api/lint`、`GET /api/search`、`GET /api/notes/{note_path}`、`GET /api/memory-context`。开发态写开关关闭时，索引接口只返回文本 |
| `indexer` | 扫描分区并生成数据仓根目录的 `INDEX.md`。只有 `KB_ALLOW_INDEX_WRITE=1` 时落盘，且只能写根上的这一份 |
| `linter` | 库内 Frontmatter 与相对链接检查；`ingest.py` 负责入库两级质检 |
| `search` | 进程内全文检索。跳过大于 10MB 的文件和二进制文件 |
| `mcp` | stdio MCP。`server.py` 注册工具，`service.py` 执行入库和隔离队列，`convert.py` 用 MarkItDown 抽取 Word、Excel、PDF |

CLI 与 API 共用同一套模块：

```text
python -m kb.cli index
python -m kb.cli lint
python -m kb.cli search 关键词
```

### 1.3 数据仓流转

全局索引只有 `E:\02_Personal\02_Knowledge\INDEX.md`。不创建 `CATALOG.md`，不创建下划线分区名。

| 区域 | 索引 | Frontmatter | 流转 |
| --- | --- | --- | --- |
| `00-Inbox` | 列入 | 不强制 | 缓冲收件箱。降级卡片落到这里，并写入 `status: downgraded`。修改时间超过 14 天的文件进入 `_Archive`，`README.md` 不移动 |
| `00-Memory-Context` | 列入 | 五项必填 | 本机环境、端口、硬件参数、工程红线 |
| `01-Architecture-SOP` | 列入 | 五项必填 | 架构决定、操作规程、排障步骤 |
| `02-OpenSource-Radar` | 列入 | 五项必填 | 开源项目、上游工具、版本与许可证 |
| `03-Project-Archives` | 列入 | 五项必填 | 具体项目的背景、决策和交付记录 |
| `04-Career-Commercial` | 列入 | 五项必填 | 履历、获客、投标和商业机会 |
| `90-Legacy-Reading` | 列入 | 豁免 | 历史阅读材料，不作为入库目标 |
| `_templates` | 列入 | 豁免 | 笔记模板 |
| `_Quarantine` | 排除 | 豁免 | 质检未达标的待审稿，旁附同名 `.meta.json` |
| `_Archive` | 排除 | 豁免 | 收件箱超期冷备 |

五项字段是 `title`、`category`、`status`、`updated`、`tags`。`updated` 必须是 `YYYY-MM-DD`。`tags` 是非空字符串列表。

入库只接受五个业务分区。达标后写成该分区下的 `.md` 并刷新 `INDEX.md`。未达标写入 `_Quarantine/{队列ID}.md`。与已有业务分区文档的 TF-IDF 相似度达到 80% 时不新建，返回已有路径。

### 1.4 配置与技能的链接拓扑

实体文件在本仓库，C 盘只保留重解析点：

| C 盘路径 | 类型 | 目标 |
| --- | --- | --- |
| `C:\Users\the_z\.cursor\mcp.json` | SymbolicLink | `024-KnowledgeBase\mcp.json` |
| `C:\Users\the_z\.cursor\skills\kb-recall` | Junction | `024-KnowledgeBase\skills\kb-recall` |
| `C:\Users\the_z\.cursor\skills\kb-distill` | Junction | `024-KnowledgeBase\skills\kb-distill` |
| `C:\Users\the_z\.cursor\skills\kb-review-queue` | Junction | `024-KnowledgeBase\skills\kb-review-queue` |

根目录 `mcp.json` 是本机全局配置，含绝对路径，已列入 `.gitignore`。仓库里另有项目级 `.cursor/mcp.json`，只登记 `qingsys-kb`。其余 Cursor 技能仍联接到 `023-SkillBase`，不属于本仓库。

## 第二章：MCP 服务与交互技能

服务名 `qingsys-kb`。实现使用官方 Python SDK `mcp 2.3.0` 的 `MCPServer`，传输为 stdio。入口：

```text
.venv\Scripts\python.exe -m kb.mcp.server
```

### 2.1 六个工具

`limit` 在检索工具里限制为 1 到 50。路径必须落在 `KB_ROOT` 内。

| 工具 | 参数 | 成功时的关键返回字段 |
| --- | --- | --- |
| `search_knowledge` | `query: str`，`limit: int = 20` | `query`、`count`、`scanned_files`、`hits[]`（`path`、`line`、`snippet`）、`next`。不返回 `_Quarantine` 与 `_Archive` |
| `read_knowledge` | `path: str` | `ok`、`path`、`title`、`content`。全局索引用 `INDEX.md`。越界或不存在时 `ok: false` 与 `error` |
| `ingest_document` | `category: str`；`raw_markdown`、`source_path`、`file_path` 三选一，后两者可指向 `.md`、`.docx`、`.xlsx`、`.pdf` | `ACCEPTED`：`score`、`path`、`index_written`、`category`。`PENDING_REVIEW`：`queue_id`、`path`、`meta_path`、`score`、`defects`，诊断文件含 `source_path`。`DUPLICATE`：`duplicate_of`，`written: false`。解析失败：`status: ERROR` 与 `error` |
| `list_quarantine_queue` | 无 | `count`、`items[]`（`id`、`title`、`score`、`summary`、`category`、`status`） |
| `resolve_quarantine_downgrade` | `queue_id: str`，形如 `Qyyyymmdd-HHMMSS-` 加 6 位十六进制 | `status: downgraded`、`path`（`00-Inbox/` 下）、`meta_removed: true` |
| `resolve_quarantine_revise` | `queue_id: str`，`revised_markdown: str` | 再次走全套质检。达标则 `ACCEPTED` 且 `quarantine_cleared: true`，并刷新 `INDEX.md`。仍不达标则保留原队列 ID |

非 Markdown 会先经 MarkItDown 转成文本，并补齐缺失的五项 Frontmatter。手写 Markdown 只补缺失的 `category`、`status`、`updated`；`title` 和 `tags` 必须自带。

### 2.2 脱敏配置模板

不要把含本机绝对路径的根目录 `mcp.json` 打进发布包。模板只保留键和占位符：

```json
{
  "mcpServers": {
    "qingsys-kb": {
      "command": "<仓库>\\.venv\\Scripts\\python.exe",
      "args": ["-m", "kb.mcp.server"],
      "env": {
        "KB_ROOT": "<数据仓绝对路径>",
        "KB_ALLOW_INDEX_WRITE": "1",
        "PYTHONPATH": "<仓库>\\src"
      }
    }
  }
}
```

| 变量 | 作用 |
| --- | --- |
| `KB_ROOT` | 数据仓根目录。容器内固定为 `/knowledge` |
| `KB_ALLOW_INDEX_WRITE` | `1` 时允许把索引写入数据仓根目录的 `INDEX.md`。开发容器为 `0` |
| `PYTHONPATH` | 指向 `src`，使 `python -m kb.mcp.server` 能导入 `kb` |

### 2.3 客户端接入

Cursor 读用户级 `C:\Users\the_z\.cursor\mcp.json`（符号链接到本仓库根目录 `mcp.json`）和项目级 `.cursor/mcp.json`。改完配置后在 MCP 面板刷新服务器，或重载窗口。

Codex CLI 使用本机 `config.toml` 的 `mcp_servers` 表，字段与上面的命令、参数、环境变量相同：

```toml
[mcp_servers.qingsys-kb]
command = "<仓库>\\.venv\\Scripts\\python.exe"
args = ["-m", "kb.mcp.server"]

[mcp_servers.qingsys-kb.env]
KB_ROOT = "<数据仓绝对路径>"
KB_ALLOW_INDEX_WRITE = "1"
PYTHONPATH = "<仓库>\\src"
```

### 2.4 三套技能

| 技能 | 触发 | 边界 |
| --- | --- | --- |
| `kb-recall` | 历史项目架构、私有业务规范、硬件性能参数、过往疑难排障 | 先 `search_knowledge`，再按路径 `read_knowledge`。未命中不得编造。隔离稿和归档不是已确认规范 |
| `kb-distill` | 沉淀、复盘、写入知识库、提炼笔记；也可直接给 `.md`、`.docx`、`.xlsx`、`.pdf` 路径 | 禁止询问存放文件夹。按内容推断五个业务分区之一并直接 `ingest_document`。不新建 `CATALOG.md` 或下划线分区 |
| `kb-review-queue` | 待审、隔离区、质检队列、降级、重审 | 先 `list_quarantine_queue`。没有明确降级或改写指令时只展示队列。降级只进 `00-Inbox` |

## 第三章：日常使用

### 3.1 隐式检索

提问属于 `kb-recall` 的四类范围时，代理应检索而不是凭记忆回答。示例意图：「3860 和 8093 分别是什么端口」。期望动作是 `search_knowledge`，必要时再 `read_knowledge` 读取 `INDEX.md` 和命中的笔记，回答里写明相对路径。

### 3.2 对话或代码沉淀

对代理说「把这次只读挂载的结论沉淀进知识库」，或调用 `/kb-distill`。代理自行选定分区并调用 `ingest_document`。返回 `ACCEPTED` 时告知分数、路径，以及 `INDEX.md` 已刷新。返回 `PENDING_REVIEW` 时告知队列 ID 和缺陷，并说明稿件在 `_Quarantine`，尚未进入业务分区。

### 3.3 多格式导入

把本地路径交给 `ingest_document` 的 `file_path`。接受 `.md`、`.docx`、`.xlsx`、`.pdf`。Office 和 PDF 先转成 Markdown 再质检。空文件、损坏的 Office 压缩包、加密 PDF，或解析结果仍以 `%PDF` 开头时，返回 `校验失败`，不写分区。

### 3.4 人工审批

`/kb-review-queue` 先列出待审表。操作员明确说「降级」并给出队列 ID 后，调用 `resolve_quarantine_downgrade`：文件移入 `00-Inbox`，`status` 改为 `downgraded`，`.meta.json` 删除。操作员给出改写全文后，调用 `resolve_quarantine_revise`。达标则转正并刷新索引；不达标则留在原队列 ID。

### 3.5 两级质检

第一级不调用模型：

- 五项 Frontmatter 完整；`updated` 为 `YYYY-MM-DD`；`tags` 为非空字符串列表
- 正文至少有一个二级标题 `##`
- 至少一句加粗结论，其中不少于 8 个汉字，或去掉空白后不少于 12 个字符
- 去掉围栏代码、行内代码和 URL 后，净汉字在 80 到 4,000 之间
- 与五个业务分区既有文档的汉字二元组 TF-IDF 余弦相似度达到 0.80 时拒绝新建，并返回已有路径

第二级：

- 空洞套话段落占比超过 20% 则不合格。套话包括「在当今快速发展的时代」「综上所述」「赋能」「抓手」「闭环」等。段落里若仍有版本号、报错、路径或数字，不把该段算作空洞
- 含金量满分 10，低于 7.0 则拦截。事实与版本或数据锚点 4.0 分，结论明确与可操作性 3.5 分，跨任务复用价值 2.5 分。返回具体缺陷，而不只给一个总分

两项都通过才写入业务分区。任一项失败进入 `_Quarantine`。

## 第四章：运维、测试与排障

### 4.1 收件箱归档

在代码仓执行。默认数据仓是 `KB_ROOT`，否则是 `E:\02_Personal\02_Knowledge`。只移动 `00-Inbox` 中最后修改时间早于 14 天的文件，目标为 `_Archive`。文件名 `README.md` 永远不移动。

```text
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\dev\archive-inbox.ps1 -Days 14
```

脚本不会在发布或提交时自动运行。要对真实收件箱执行前，先看它打印的 `archived` 列表。

### 4.2 提交前测试

`.git/hooks/pre-commit` 调用 `scripts/dev/pre-commit.sh`。钩子使用仓库 `.venv\Scripts\python.exe -m pytest -q --tb=line`。当前套件为 24 项。任一失败则提交中止。钩子在 `.git/hooks/`，不随源码包分发；可重复安装的脚本在 `scripts/dev/pre-commit.sh`。

单独复跑：

```text
.venv\Scripts\python.exe -m pytest -q --tb=line
```

### 4.3 发布包里的手册

`02_制作Release.bat` 调用 `scripts/dev/make-release.ps1`，再调用 `scripts/release/package-release.ps1`。打包要求工作区干净。源码包必须带上 `TECHNICAL_MANUAL.md`、`README.md`、`USER_START_HERE.md` 和 `skills/` 下三份 `SKILL.md`。根目录 `mcp.json` 在复制后删除，不进入 Release，也不进入随后的 Prod 同步。`docker-compose.yml` 仍是 DEV 专用，不进 Release。

生产镜像由 Release 内的 `Dockerfile` 构建。镜像工作目录 `/app` 包含 `TECHNICAL_MANUAL.md`、`README.md`、`USER_START_HERE.md` 和 `skills/`。`.dockerignore` 排除 `mcp.json`，避免本机配置进入构建上下文。

### 4.4 常见故障

开发容器与本机 MCP 的写权限不同。`docker-compose.yml` 把数据仓挂成 `/knowledge:ro`，并且 `KB_ALLOW_INDEX_WRITE=0`，所以容器里的索引接口不改 `INDEX.md`。本机 MCP 把 `KB_ROOT` 指到 `E:\02_Personal\02_Knowledge`，`KB_ALLOW_INDEX_WRITE=1`，只用 `.venv` 的解释器，可以刷新索引。生产编排挂载没有 `:ro`，写开关为 `1`，端口是 `127.0.0.1:8093`。

文件符号链接需要 `SeCreateSymbolicLinkPrivilege`。普通权限下 `mklink` 会报权限不足；目录联接 `mklink /J` 不需要提权。检查重解析点：

```text
cmd /c "dir /AL C:\Users\the_z\.cursor\mcp.json"
cmd /c "dir /AL C:\Users\the_z\.cursor\skills"
```

`mcp.json` 应显示 `<SYMLINK>`，三个 `kb-*` 目录应显示 `<JUNCTION>`，目标都在本仓库。

改过 MCP 配置或技能后，在 Cursor 的 MCP 面板刷新 `qingsys-kb`，或重载窗口。Codex CLI 需要重启会话后才会重读 `config.toml`。进程仍报找不到 `kb` 时，确认命令是仓库 `.venv\Scripts\python.exe`，且 `PYTHONPATH` 指向 `src`。
