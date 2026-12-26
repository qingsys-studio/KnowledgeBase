---
name: kb-distill
description: >-
  把当前对话复盘写入外置记忆库，并调用 qingsys-kb 的 ingest_document 入库。
  在用户要求沉淀、复盘、写入知识库、提炼笔记或生成知识卡片时使用。
  用户说「更新进知识库」「存入知识库」「沉淀到知识库」「写入知识库」「提取本次工作进知识库」时同样启用。
  必须通过 qingsys-kb 的 ingest_document 入库。写入前先查 INDEX.md，同主题优先合并更新。
---

# 知识库复盘写入

使用项目 MCP `qingsys-kb`。笔记库是 `E:\02_Personal\02_Knowledge`。不要新建 `CATALOG.md`，不要创建下划线分区。

## 分区

只允许写入这三个日常分区之一：

- `01-confirmed`：已确认事实、踩坑结论、拍板决策、长期个人背景与体系档案
- `02-ideas`：灵感、产品或游戏设计草稿、待验证猜测
- `03-clips`：外部文章、调研资料、开源线索、客户需求或估算资料

硬约束：禁止向用户询问目标存放文件夹。必须根据内容自动推断上述三个分区中的一个，并直接调用 `ingest_document`。推断不唯一时自行选定最接近的分区，不要停下来确认。

`03-clips` 的 `state: settled` 只表示已归类留存，不代表个人定论。

## 轻量头

正文头部只保留：

```yaml
---
updated: YYYY-MM-DD
state: open | settled | parked | done
review: YYYY-MM-DD
---
```

- `02-ideas/` 默认 `state: open`
- 新建想法时，用户未提时间则 `review = 今天 + 14 天`
- 用户提到明确或相对时间，则换算为 `YYYY-MM-DD`
- 更新已有想法时：提了新时间就覆盖；未提且原日期未过期则保留；已过期则顺延为 `今天 + 14 天`
- 状态转为 `settled` / `parked` / `done` 时清空或忽略 `review`
- `01-confirmed/` 与 `03-clips/` 默认不挂 `review`，除非用户明确要求回看

不再要求五字段 YAML、字数上下限或分数门槛。

本地 `.docx`、`.xlsx`、`.pdf` 可把路径传给 `file_path`。

## 写入步骤

1. 先 `read_knowledge` 读取 `INDEX.md`，再按主题 `search_knowledge`。
2. 若已有同主题文件：
   - 定论：覆盖顶部结论，底部保留变更记录
   - 想法：按日期追加
   - 采集：另存或挂上来源
3. 没有同主题文件时，调用 `ingest_document`：
   - `category`：上面三个分区名之一
   - `raw_markdown`：完整 Markdown
   - `file_path`：用户给出的本地文件
4. 若返回 `MERGE_CANDIDATE`，读取 `duplicate_of` 后合并更新，不要另起重复稿。
5. 旧分区名会被拒绝。不要写入已撤销目录。

## 落盘反馈

写入后用 3 到 5 行回复：

- 写入或合并后的路径
- 关联或冲突的已有条目
- 盲点或风险
- 是否确认复查时间

同时顺扫 `INDEX.md`，最多带出 0 到 2 条到期或长期未动的 `open` 条目。

## 边界

- 只建议，不擅自覆盖定论、改状态或归档。
- AI 分析不混改用户原始记录。
- 不把 `03-clips` 写成定论。
