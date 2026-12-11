---
created_at: 2026-12-11T10:00:00+08:00
slug: kb-skill-cn-trigger
gate_id: null
validation_status: PARTIALLY_VERIFIED
---

# 知识库技能中文触发词

## 本次目标

登记功能点 `FP-KB-SKILL-CN-TRIGGER`，只更新三份 `skills/*/SKILL.md` 的 YAML `description`，补上中文口语触发词。`kb-distill` 必须通过 `qingsys-kb` 的 `ingest_document` 入库。然后跑全量 pytest，并把回执与治理状态提交到当前 `main`。

## 修改文件列表

- `skills/kb-recall/SKILL.md`
- `skills/kb-distill/SKILL.md`
- `skills/kb-review-queue/SKILL.md`
- `ai-governance/runtime/project-state.yaml`
- `ai-governance/runtime/TASK_CURRENT.md`
- `ai-governance/runtime/inbox/receipts/2026-12-11_003_kb-skill-cn-trigger.md`

## 关键 diff 摘要

- `kb-recall` 增加「查知识库」「从知识库查询」「检索知识库」「知识库里有没有」，并保留先 `search_knowledge`、再 `read_knowledge` 的执行流。
- `kb-distill` 增加「更新进知识库」「存入知识库」「沉淀到知识库」「写入知识库」「提取本次工作进知识库」，并写明必须调用 `ingest_document`，严禁直接写文件绕过质检。
- `kb-review-queue` 增加「知识库待审队列」「查看隔离区」「未达标文档处理」。
- 三份 Markdown 正文与 `HEAD` 逐字相同。全文仍远低于 500 行。
- `project-state.yaml` 的 `state_revision` 改为 4，`last_writer.module_id` 为 `dev-task-current`。`current_anchor.fp` 登记为 `FP-KB-SKILL-CN-TRIGGER` / `v1`。`authorization.status` 为 `CONSUMED`。`workflow_phase` 仍是 `PLANNING`。`quality.technical_verification` 仍是 `NOT_RUN`。`completion` 与 `legal_actions` 未手改。
- 仓库里没有可执行的 state service。本次按字段所有权把功能点锚点、授权状态和回执列表写入状态文件，写入者记为 `dev-task-current`，并重算顶层 `content_hash`。
- `fp.content_hash` 不是某份技能文件的哈希。它是下面三行 UTF-8 文本的 SHA-256：`FP-KB-SKILL-CN-TRIGGER`、`v1`、`知识库三套全局技能中文口语触发词与防绕过约束增强`。授权范围没有单独的功能点工件文件。
- `recent_refs.receipts` 仍是路径字符串。Schema 要求对象，但 `main` 上已有记录用的就是路径字符串，这次没有改形，也没有给旧回执编造工件哈希。
- 上一版顶层 `content_hash` 与「去掉顶层 `content_hash` 行再做 SHA-256」不一致。这次写成 UTF-8、无 BOM，并按该算法重算。

## 本轮已读治理文档（路径）

- `.delivery-dev/project-binding.yaml`
- `ai-governance/runtime/project-state.yaml`
- `ai-governance/runtime/TASK_CURRENT.md`
- `ai-governance/runtime/inbox/receipts/2026-12-11_001_kb-multiformat-closeout.md`
- `ai-governance/runtime/inbox/receipts/2026-12-11_002_technical-manual-release.md`
- 外核 `E:\01_Work\01_PersonalProjects\000-AIWorkTemplate\delivery-dev-release\delivery-dev-v2.6.2\template\AGENTS.md`（读到写盘门禁与收工义务）
- 外核 `...\template\.cursor\skills\project-state-service\SKILL.md`
- 外核 `...\template\.cursor\skills\receipt-minimum\SKILL.md`（读到固定四段、验证记录区和模型记录区）
- 外核 `...\template\ai-governance\control-plane\state\state-service-contract.md`
- 外核 `...\template\ai-governance\control-plane\state\state-field-ownership.yaml`
- 外核 `...\template\ai-governance\control-plane\state\projection-generator-contract.md`
- 外核 `...\template\ai-governance\control-plane\state\task-current-projection-map.yaml`
- 外核 `...\template\ai-governance\control-plane\schemas\state-patch-request.schema.json`
- 外核 `...\template\ai-governance\control-plane\schemas\project-state.schema.json`（读到锚点、授权、质量与 `legal_actions`）
- 外核 `...\template\ai-governance\control-plane\schemas\hash-policy.yaml`
- 外核 `...\scripts\verify-init-artifacts.py`（读到 `canonical_sha256`）
- 外核 `...\scripts\init-project.ps1`（读到 `Get-CanonicContentHash` 注释）

未读 `AI_START_HERE.md`、`EXECUTION_GUARDRAILS.md` 全文与 `TECH_BASELINE.md`。

## 验证记录

- 验证状态：PARTIALLY_VERIFIED
- 项目验证模式：FORMAL
- 模式来源：缺失·待确认安全缺省为 FORMAL。本轮未打开项目验证模式文件
- 实际执行的最低验证门槛：用户指定的全量 pytest
- 工作目录：`E:\01_Work\01_PersonalProjects\024-KnowledgeBase`
- 实际命令：`.venv\Scripts\python.exe -m pytest -q --tb=line`
- 退出码：0
- 通过数量：24
- 失败数量：0
- 核心结果摘要：24 passed in 4.34s
- 未执行项及原因：没有把 `technical_verification` 写成 VERIFIED。该字段只允许 evidence-backed patch，仓库里没有对应可执行模块
- 人工验收结果：未验收
- 日志路径：无
- 剩余风险：口语触发词写在 `description` 里，是否被宿主选中要靠新对话试。`project-state.yaml` 的回执列表仍不是 Schema 要求的对象
- 是否接受验证缺口：否
- 验证缺口内容：无
- 受影响范围：无
- 后续补验证动作：无

## 模型记录

- 设计模型及等级：—
- 执行模型及等级：Grok 4.7；未映射到仓库内 MC 等级
- 复核模型及等级：—
- 当前模型角色：执行
- 是否发生模型降级：否
- 降级原因：无
- 独立复核级别：未执行
- 命中触发条件：未对照 T1–T8
- 复核对象：无
- 复核时点：不适用
- 独立复核者及能力等级：无
- 独立性依据：无
- 复核结果：未执行
- 复核证据位置：无
- SHOULD 未执行原因：本轮没有独立复核者
- 剩余复核风险：没有第二人复核三份 `description` 的措辞
- 是否完成独立复核：否
- 是否需要真人复核：否
- 真人复核状态：不适用
- 模型风险：触发词是否生效取决于宿主怎么读 `description`，不是 pytest 能证明的
- 剩余风险：见验证记录

## 人工验收提醒

当前功能点是 `FP-KB-SKILL-CN-TRIGGER`，授权状态是 `CONSUMED`。请在新对话里分别用「查知识库」「更新进知识库」「知识库待审队列」试一次，确认三套技能会被选中，并且入库走 `ingest_document`。
