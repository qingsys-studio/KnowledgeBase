# USER_START_HERE

024-KnowledgeBase 是无头知识库服务。人类编辑在 Obsidian 中完成，本工程只提供 Python API、CLI 和 MCP。

架构、MCP 工具、轻量头、秘书技能和发布说明见根目录 [`TECHNICAL_MANUAL.md`](TECHNICAL_MANUAL.md)。日常入口也可先看 [`README.md`](README.md)。

## 两个仓库

| 角色 | 路径 | 内容 |
| --- | --- | --- |
| 代码仓 | `E:\01_Work\01_PersonalProjects\024-KnowledgeBase` | Python 服务、MCP、技能、发布脚本 |
| 数据仓 | `E:\02_Personal\02_Knowledge` | Obsidian 笔记、`INDEX.md` |

数据仓目录：

- `01-confirmed/`：已确认事实
- `02-ideas/`：未定案想法
- `03-clips/`：外部采集
- `00-clip-buffer/`：Web Clipper 临时落盘
- `99-archive/`：归档，默认不进日常检索

## 本机使用

1. 确认 MCP 服务名是 `qingsys-kb`，`KB_ROOT` 指向数据仓。
2. 查资料时先检索，再按路径读原文。
3. 写入知识库走 MCP 的 `prepare_distill` / `commit_distill`，不要直接改分区里的 `.md`。

开发地址是 `http://127.0.0.1:3860`。开发容器把数据仓只读挂到 `/knowledge`。
