---
name: kb-recall
description: >-
  当用户询问历史项目架构、私有业务规范、硬件性能参数或过往疑难排障经验时自动激活。
  先用 qingsys-kb 的 search_knowledge 检索 INDEX.md 所覆盖的笔记，再用 read_knowledge 读取匹配全文。
---

# 知识库自动检索

使用全局 MCP `qingsys-kb`。笔记库是 `E:\02_Personal\02_Knowledge`。先检索，再读全文，不要凭记忆回答库内事实。

## 何时使用

用户在问下面任何一类问题时启用本技能：

- 历史项目架构
- 私有业务规范
- 硬件性能参数
- 过往疑难排障经验

## 步骤

1. 从问题里抽出检索词，调用 `search_knowledge`。
2. 若结果指向全局索引，或需要先看目录，调用 `read_knowledge`，`path` 传 `INDEX.md`。
3. 对最相关的 1 到 3 条命中，再调用 `read_knowledge` 读取完整笔记。
4. 回答时标明笔记相对路径。库里没有对应笔记时直接说明未命中，不要编造架构、参数或排障结论。

隔离区 `_Quarantine` 和归档区 `_Archive` 不在检索结果里。未达标草稿不能当作已确认规范。
