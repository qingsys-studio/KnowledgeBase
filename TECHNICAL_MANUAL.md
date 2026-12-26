# 024-KnowledgeBase 技术手册

版本 `0.1.0`。代码仓只提供无头索引、轻量校验、检索和 MCP。笔记正文在外部数据仓，不在本仓库。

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
| `linter` | 库内轻量头与相对链接检查；`ingest.py` 负责补齐 `updated/state`，并把相似稿返回为合并候选 |
| `search` | 进程内全文检索。跳过大于 10MB 的文件和二进制文件。默认排除 `99-archive` |
| `mcp` | stdio MCP。`server.py` 注册工具，`service.py` 执行入库和待办复查，`convert.py` 用 MarkItDown 抽取 Word、Excel、PDF |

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
| `01-confirmed` | 列入，日常优先 | `updated`、`state` | 已确认事实、踩坑结论、拍板决策、长期背景 |
| `02-ideas` | 列入 | `updated`、`state`，可选 `review` | 想法与待验证草稿，默认 `state: open` |
| `03-clips` | 列入 | `updated`、`state` | 外部采集。`state: settled` 只表示已归类留存 |
| 根目录 | 列入 | 不强制 | `README.md` 等说明文件 |
| `99-archive` | 列入但沉底 | 豁免 | 项目快照、旧文档、历史交接。默认不进日常检索 |

轻量头字段是 `updated`、`state`，以及可选的 `review`。日期必须是 `YYYY-MM-DD`。`state` 只能是 `open`、`settled`、`parked`、`done`。

入库只接受三个日常分区。写入后刷新 `INDEX.md`。与日常分区既有文档的汉字二元组 TF-IDF 余弦相似度达到 80% 时不新建，返回合并候选。`99-archive` 不参与日常合并扫描。

`GET /api/memory-context` 读取 `01-confirmed/` 下的 `local-infra-topology.md`、`port-registry.md`、`engineering-redlines.md`。

### 1.4 配置与技能的链接拓扑

实体文件在本仓库。`C:\Users\the_z\.cursor\skills` 是指向 `023-SkillBase` 生产槽位的父 Junction，本轮不改这个父联接，也不向 SkillBase 生产数据目录强塞文件。

| C 盘路径 | 类型 | 目标 |
| --- | --- | --- |
| `C:\Users\the_z\.cursor\mcp.json` | SymbolicLink | `024-KnowledgeBase\mcp.json` |

根目录 `mcp.json` 是本机全局配置，含绝对路径，已列入 `.gitignore`。仓库里另有项目级 `.cursor/mcp.json`，只登记 `qingsys-kb`。其余 Cursor 技能仍联接到 `023-SkillBase`，不属于本仓库。三份 `kb-*` 技能正文在本仓库 `skills/`。

## 第二章：MCP 服务与交互技能

服务名 `qingsys-kb`。实现使用官方 Python SDK `mcp 2.3.0` 的 `MCPServer`，传输为 stdio。入口：

```text
.venv\Scripts\python.exe -m kb.mcp.server
```

### 2.1 六个工具

`limit` 在检索工具里限制为 1 到 50。路径必须落在 `KB_ROOT` 内。工具名保持不变，便于旧挂载继续列出工具。

| 工具 | 参数 | 成功时的关键返回字段 |
| --- | --- | --- |
| `search_knowledge` | `query: str`，`limit: int = 20` | `query`、`count`、`scanned_files`、`hits[]`（`path`、`line`、`snippet`）、`next`。默认不返回 `99-archive` |
| `read_knowledge` | `path: str` | `ok`、`path`、`title`、`content`。全局索引用 `INDEX.md`。越界或不存在时 `ok: false` 与 `error` |
| `ingest_document` | `category: str`；`raw_markdown`、`source_path`、`file_path` 三选一，后两者可指向 `.md`、`.docx`、`.xlsx`、`.pdf` | `ACCEPTED`：`path`、`index_written`、`category`。`MERGE_CANDIDATE`：`duplicate_of`、`candidates`，`written: false`。旧分区名或解析失败：`status: ERROR` 与 `error` |
| `list_quarantine_queue` | 无 | `count`、`items[]`（`id`、`title`、`path`、`state`、`updated`、`review`、`summary`）。列出到期 review 与长期未动的 open 条目 |
| `resolve_quarantine_downgrade` | `queue_id: str` | 已停用。返回 `status: RETIRED` 与说明，不写盘 |
| `resolve_quarantine_revise` | `queue_id: str`，`revised_markdown: str` | 已停用。返回 `status: RETIRED` 与说明，不写盘 |

非 Markdown 会先经 MarkItDown 转成文本，并补齐缺失的 `updated`、`state`。想法区新建且未给 `review` 时，引擎会补 `今天 + 14 天`。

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
| `kb-recall` | 历史项目架构、私有业务规范、硬件性能参数、过往疑难排障；也可说「查知识库」 | 先定论，再想法，最后采集。未命中不得编造。提醒最多 2 条 |
| `kb-distill` | 沉淀、复盘、写入知识库、提炼笔记；也可直接给 `.md`、`.docx`、`.xlsx`、`.pdf` 路径 | 禁止询问存放文件夹。先查 INDEX 合并同主题，再写入三个日常分区之一 |
| `kb-review-queue` | 「秘书汇报」「过一遍记忆库」「待办复查」「到期想法」「知识库待收尾」 | 只汇报到期与长期未动的 open 条目。不擅自改状态或归档 |

## 第三章：日常使用

### 3.1 隐式检索

提问属于 `kb-recall` 的四类范围时，代理应检索而不是凭记忆回答。示例意图：「3860 和 8093 分别是什么端口」。期望动作是 `search_knowledge`，必要时再 `read_knowledge` 读取 `INDEX.md` 和命中的笔记，回答里写明相对路径。

### 3.2 对话或代码沉淀

对代理说「把这次只读挂载的结论沉淀进知识库」，或调用 `/kb-distill`。代理自行选定分区并调用 `ingest_document`。返回 `ACCEPTED` 时告知路径，以及 `INDEX.md` 已刷新。返回 `MERGE_CANDIDATE` 时先读已有文件再合并。

### 3.3 多格式导入

把本地路径交给 `ingest_document` 的 `file_path`。接受 `.md`、`.docx`、`.xlsx`、`.pdf`。Office 和 PDF 先转成 Markdown 再补轻量头。空文件、损坏的 Office 压缩包、加密 PDF，或解析结果仍以 `%PDF` 开头时，返回 `校验失败`，不写分区。

### 3.4 秘书汇报

`/kb-review-queue` 或口语「秘书汇报」先列出待收尾表。没有明确写入指令时只建议，不改状态、不归档。

### 3.5 轻量写入

- 不再检查五字段、80 到 4000 字、7.0 分或套话占比
- 不再把未达标稿送进 `_Quarantine`
- 相似稿返回合并候选，由技能合并更新

## 第四章：运维、测试与排障

### 4.1 收件箱归档

`scripts\dev\archive-inbox.ps1` 已退役。运行后只提示「已退役，不再按 14 天自动搬家」，并输出 `moved 0`。归档须人工确认后手工移动到 `99-archive/`。

### 4.2 提交前测试

`.git/hooks/pre-commit` 调用 `scripts/dev/pre-commit.sh`。钩子使用仓库 `.venv\Scripts\python.exe -m pytest -q --tb=line`。任一失败则提交中止。钩子在 `.git/hooks/`，不随源码包分发；可重复安装的脚本在 `scripts/dev/pre-commit.sh`。

单独复跑：

```text
.venv\Scripts\python.exe -m pytest -q --tb=line
```

### 4.3 发布包里的手册

`02_制作Release.bat` 调用 `scripts/dev/make-release.ps1`，再调用 `scripts/release/package-release.ps1`。打包要求工作区干净。源码包必须带上 `TECHNICAL_MANUAL.md`、`README.md`、`USER_START_HERE.md` 和 `skills/` 下三份 `SKILL.md`。根目录 `mcp.json` 在复制后删除，不进入 Release，也不进入随后的 Prod 同步。`docker-compose.yml` 仍是 DEV 专用，不进 Release。

生产镜像由 Release 内的 `Dockerfile` 构建。镜像工作目录 `/app` 包含 `TECHNICAL_MANUAL.md`、`README.md`、`USER_START_HERE.md` 和 `skills/`。`.dockerignore` 排除 `mcp.json`，避免本机配置进入构建上下文。

### 4.4 常见故障

开发容器与本机 MCP 的写权限不同。`docker-compose.yml` 把数据仓挂成 `/knowledge:ro`，并且 `KB_ALLOW_INDEX_WRITE=0`，所以容器里的索引接口不改 `INDEX.md`。本机 MCP 把 `KB_ROOT` 指到 `E:\02_Personal\02_Knowledge`，`KB_ALLOW_INDEX_WRITE=1`，只用 `.venv` 的解释器，可以刷新索引。生产编排挂载没有 `:ro`，写开关为 `1`，端口是 `127.0.0.1:8093`。本轮不改生产容器。

文件符号链接需要 `SeCreateSymbolicLinkPrivilege`。普通权限下 `mklink` 会报权限不足；目录联接 `mklink /J` 不需要提权。检查重解析点：

```text
cmd /c "dir /AL C:\Users\the_z\.cursor\mcp.json"
cmd /c "dir /AL C:\Users\the_z\.cursor\skills"
```

`mcp.json` 应显示 `<SYMLINK>`。`C:\Users\the_z\.cursor\skills` 应仍指向 `023-SkillBase` 生产槽位。

改过 MCP 配置或技能后，在 Cursor 的 MCP 面板刷新 `qingsys-kb`，或重载窗口。Codex CLI 需要重启会话后才会重读 `config.toml`。进程仍报找不到 `kb` 时，确认命令是仓库 `.venv\Scripts\python.exe`，且 `PYTHONPATH` 指向 `src`。
