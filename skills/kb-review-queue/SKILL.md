---
name: kb-review-queue
description: >-
  查看 qingsys-kb 隔离队列，并按人工指令降级到 00-Inbox 或提交改写稿重审。
  在用户提到待审、隔离区、质检队列、降级或重审时使用。
  用户说「知识库待审队列」「查看隔离区」「未达标文档处理」时同样启用。
---

# 知识库隔离队列

使用项目 MCP `qingsys-kb`。先查队列，再按用户原话行动。没有明确的降级或改写指令时，只展示队列，不移动文件。

## 展示

调用 `list_quarantine_queue`。用表格列出 `id`、`title`、`score`、`summary`。队列为空时直接说明没有待审卡片。

用户点名某一条时，用 `read_knowledge` 读取 `_Quarantine/{id}.md`，只摘出标题、分数和缺陷，不把整篇长文重贴一遍，除非用户要求看原文。

## 降级

只有用户明确说「降级」并给出队列 ID 时，才调用 `resolve_quarantine_downgrade`。

成功后说明：

- 新路径在 `00-Inbox/`
- Frontmatter 已写入 `status: downgraded`
- 同名 `.meta.json` 已删除

不要把降级后的卡片写进五个业务分区，也不要刷新成正式索引条目。

## 重审

用户给出改写后的完整 Markdown，并点明队列 ID 时，调用 `resolve_quarantine_revise`：

- `queue_id`：队列 ID
- `revised_markdown`：用户定调后的全文

按返回状态回复：

- `ACCEPTED`：给出业务分区路径，说明隔离稿和诊断文件已清除，`INDEX.md` 已刷新。
- `PENDING_REVIEW`：说明仍留在原队列 ID，并列出新的缺陷。
- `DUPLICATE`：给出已有文档路径，说明改写稿留在隔离区，没有新建业务分区副本。

队列 ID 必须是工具返回的 `Q` 开头编号。不要自行编造 ID，不要手改 `E:\02_Personal\02_Knowledge` 里的文件。
