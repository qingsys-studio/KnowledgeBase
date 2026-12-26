---
name: kb-recall
description: >-
  当用户询问历史项目架构、私有业务规范、硬件性能参数或过往疑难排障经验时自动激活。
  用户说「查知识库」「从知识库查询」「检索知识库」「知识库里有没有」时同样启用。
  先用 qingsys-kb 的 recall 检索，再用 read_knowledge 读取匹配全文。
  回答按 01-confirmed、02-ideas、03-clips 的权威顺序组织。
---

# 知识库自动检索

使用全局 MCP `qingsys-kb`。笔记库是 `E:\02_Personal\02_Knowledge`。

执行规则以仓库母本为准：

`E:\01_Work\01_PersonalProjects\024-KnowledgeBase\prompts\recall-rules.md`
