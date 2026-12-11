---
name: kb-distill
description: >-
  把当前对话复盘提炼成一张知识卡片，并调用 qingsys-kb 的 ingest_document 入库。
  在用户要求沉淀、复盘、写入知识库、提炼笔记或生成知识卡片时使用。
  用户说「更新进知识库」「存入知识库」「沉淀到知识库」「写入知识库」「提取本次工作进知识库」时同样启用。
  必须通过 qingsys-kb 的 ingest_document 入库，严禁直接写文件绕过质检。
---

# 知识库复盘提炼

使用项目 MCP `qingsys-kb`。笔记库是 `E:\02_Personal\02_Knowledge`。不要新建 `CATALOG.md`，不要创建下划线分区。

## 分区

只允许把卡片送进这五个业务分区之一：

- `00-Memory-Context`：本机环境、端口、硬件参数、工程红线
- `01-Architecture-SOP`：架构决定、操作规程、排障步骤
- `02-OpenSource-Radar`：开源项目、上游工具、版本与许可证
- `03-Project-Archives`：具体项目的背景、决策和交付记录
- `04-Career-Commercial`：履历、获客、投标和商业机会

硬约束：禁止向用户询问目标存放文件夹。必须根据内容自动推断上述五个分区中的一个，并直接调用 `ingest_document`。推断不唯一时自行选定最接近的分区，不要停下来确认。

## 卡片要求

正文使用这五项 Frontmatter：`title`、`category`、`status`、`updated`、`tags`。`updated` 写成 `YYYY-MM-DD`。`tags` 是字符串列表，至少 2 个。

正文至少包含：

- 一个二级标题 `##`
- 一句加粗的核心结论
- 版本号、报错名或根因、路径或命令
- 适用条件或验证方式
- 净汉字 80 到 4000，去掉代码块和 URL 之后计算

不要写套话，例如「在当今快速发展的时代」「综上所述」「赋能」「抓手」「闭环」。

手写 Markdown 会补全缺失的 `category`、`status`、`updated`。`title` 和 `tags` 仍要由卡片自己带上。

本地 `.docx`、`.xlsx`、`.pdf` 会先转成 Markdown，再自动补齐缺失的 `title`、`category`、`status`、`updated`、`tags`，然后走同一套质检。

## 调用

调用 `ingest_document`：

- `category`：上面五个分区名之一
- `raw_markdown`：对话里已经写好的完整 Markdown
- `file_path`：用户给出的本地文件。接受 `.md`、`.docx`、`.xlsx`、`.pdf`

用户直接丢来文件路径时，只传 `file_path`，不要把二进制内容贴进 `raw_markdown`。

按返回状态回复：

- `ACCEPTED`：说明分数、写入路径，并说明 `INDEX.md` 已刷新。
- `PENDING_REVIEW`：说明队列 ID、分数和缺陷摘要。明确告诉用户卡片在 `_Quarantine`，还没有进入业务分区。
- `DUPLICATE`：给出 `duplicate_of` 路径，停止新建。
- `ERROR`：转述 `error`，不要改写隔离区或业务分区。

入库后如需引用原文，用 `read_knowledge`。查找已有笔记时先 `search_knowledge`，再按路径读取。全局索引的路径是 `INDEX.md`。
