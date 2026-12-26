---
name: kb-distill
description: >-
  把当前对话复盘写入外置记忆库，并调用 qingsys-kb 的 prepare_distill / commit_distill 入库。
  在用户要求沉淀、复盘、写入知识库、提炼笔记或生成知识卡片时使用。
  用户说「更新进知识库」「存入知识库」「沉淀到知识库」「写入知识库」「提取本次工作进知识库」时同样启用。
  必须走 MCP，禁止直写磁盘 .md。写入前先查 INDEX.md，同主题优先合并更新。
---

# 知识库复盘写入

使用项目 MCP `qingsys-kb`。笔记库是 `E:\02_Personal\02_Knowledge`。

执行规则以仓库母本为准，不要在本技能里展开细则：

`E:\01_Work\01_PersonalProjects\024-KnowledgeBase\prompts\distill-rules.md`
