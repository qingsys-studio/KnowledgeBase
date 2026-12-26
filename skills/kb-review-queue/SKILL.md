---
name: kb-review-queue
description: >-
  汇总外置记忆库的待收尾事项、到期想法和前后冲突。
  用户说「秘书汇报」「过一遍记忆库」「待办复查」「到期想法」「知识库待收尾」时启用。
  用户提到待审、隔离区、质检队列时，也改走本技能的复查汇报，不再做隔离降级。
---

# 秘书汇报与待办复查

使用项目 MCP `qingsys-kb`。调用 `secretary_scan`。没有明确指令时只汇报，不改文件。

执行规则以仓库母本为准：

`E:\01_Work\01_PersonalProjects\024-KnowledgeBase\prompts\secretary-rules.md`
