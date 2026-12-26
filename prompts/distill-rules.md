# 提炼入库

先 `get_schema`，再读 `INDEX.md`。同主题优先合并，不要另起重复稿。用 `prepare_distill` 预检，确认后再 `commit_distill`。禁止直写磁盘 `.md`。

## 两阶段判断

1. 性质：定论 → `01-confirmed`；未定案 → `02-ideas`；外部原件 → `03-clips`。
2. 分类：按 `categories.yaml` 的 includes/excludes 与 tie_breaker。不确定的偶发杂项进 `general/`。不擅自建新类；要升类先提案，用户确认后才 `register_category`。

## 合并

查到旧档：定论覆盖顶部结论、底部留变更；想法按日期追加；采集另存或挂来源。`commit_distill` 的 `target_path` 指向旧文件。返回 `MERGE_CANDIDATE` 时先读 `duplicate_of`。

## 三类采集评审槽

- 技术文章：来源 / 核心做法 / 前提与局限
- 开源 Demo：仓库 / 协议 / 技术栈 / 维护状态日期 / 借鉴点 / 局限；缺失标「未核实」
- 运营视频：拆「可复用具体动作」与「单方说法/存疑前提」。想试则另拆 `02-ideas/` 3 行实验卡（假设、步骤、回看日）

`03-clips` 的 `state: settled` 只表示已归类留存，不是个人定论。

## 反馈（3–5 行）

路径；关联或冲突；盲点；复查时间；**1 行归类理由**（性质 × 分类）。
