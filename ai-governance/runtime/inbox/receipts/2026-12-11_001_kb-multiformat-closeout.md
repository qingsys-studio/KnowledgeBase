---
created_at: 2026-12-11T08:45:00+08:00
slug: kb-multiformat-closeout
gate_id: null
validation_status: PARTIALLY_VERIFIED
---

# 知识库 MCP 与多格式入库收工

## 本次目标

完成阶段 1 收尾和阶段 2 多格式入库：收件箱归档跳过 `README.md`，把 `qingsys-kb` 注册到用户级 MCP，新增 `kb-recall`，并用 MarkItDown 把 `.docx`、`.xlsx`、`.pdf` 转成 Markdown 后送入现有质检。

## 修改文件列表

- `scripts/dev/archive-inbox.ps1`
- `scripts/dev/pre-commit.sh`
- `.cursor/mcp.json`
- `pyproject.toml`
- `requirements.txt`
- `src/kb/config.py`
- `src/kb/indexer/build.py`
- `src/kb/linter/__init__.py`
- `src/kb/linter/ingest.py`
- `src/kb/mcp/`
- `tests/test_archive_inbox.py`
- `tests/test_convert.py`
- `tests/test_indexer.py`
- `tests/test_ingest.py`
- `tests/test_linter.py`
- `tests/test_mcp_service.py`
- `ai-governance/runtime/project-state.yaml`
- `ai-governance/runtime/TASK_CURRENT.md`

仓库外写入：`C:\Users\the_z\.cursor\mcp.json`，以及 `C:\Users\the_z\.cursor\skills\` 下的 `kb-recall`、`kb-distill`。

## 关键 diff 摘要

- `00-Inbox` 进入索引；`_Quarantine` 与 `_Archive` 豁免 Frontmatter 且不进 `INDEX.md`。
- `ingest_document` 增加 `file_path`。非 Markdown 先抽取正文并补齐五项 Frontmatter，再走原有两级质检。未达标草稿的 `.meta.json` 记录 `source_path`。
- 归档脚本遇到 `README.md` 直接跳过。
- 全量 pytest：24 passed，退出码 0。技术验证字段仍是 `NOT_RUN`，因为该字段只允许 evidence-backed patch，本回执不把它改成 VERIFIED。

## 本轮已读治理文档（路径）

- `AGENTS.md`
- `ai-governance/runtime/project-state.yaml`
- 外核 `E:\01_Work\01_PersonalProjects\000-AIWorkTemplate\delivery-dev-release\delivery-dev-v2.6.2\template\.cursor\skills\project-state-service\SKILL.md`
- 外核 `...\template\.cursor\rules\receipt-default.mdc`
- 外核 `...\template\.cursor\skills\receipt-minimum\SKILL.md`（读到固定四段、验证记录区、模型记录区）
- 外核 `...\template\ai-governance\control-plane\state\state-service-contract.md`
- 外核 `...\template\ai-governance\control-plane\state\state-field-ownership.yaml`
- 外核 `...\template\ai-governance\control-plane\state\projection-generator-contract.md`
- 外核 `...\template\ai-governance\control-plane\state\task-current-projection-map.yaml`
- 外核 `...\template\ai-governance\control-plane\schemas\state-patch-request.schema.json`
- 外核 `...\scripts\verify-init-artifacts.py`（只读 content_hash 算法）

本轮开始时仓库没有 `ai-governance/runtime/TASK_CURRENT.md`。未读 `AI_START_HERE.md` 与 `EXECUTION_GUARDRAILS.md`。

## 验证记录

- 验证状态：PARTIALLY_VERIFIED
- 项目验证模式：FORMAL
- 模式来源：缺失·待确认安全缺省为 FORMAL
- 实际执行的最低验证门槛：本轮用户要求的全量 pytest；未对照 milestone-minimum 全文
- 工作目录：`E:\01_Work\01_PersonalProjects\024-KnowledgeBase`
- 实际命令：`.venv\Scripts\python.exe -m pytest -q --tb=line`
- 退出码：0
- 通过数量：24
- 失败数量：0
- 核心结果摘要：24 passed
- 未执行项及原因：没有用真实加密 PDF 样本做解析；加密分支由异常文本和「解析结果仍以 %PDF 开头」守卫覆盖
- 人工验收结果：未验收
- 日志路径：无
- 剩余风险：Office 转换依赖 markitdown 0.1.10；损坏的 docx 依赖 zip 头判断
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
- 剩余复核风险：没有第二人复核 diff
- 是否完成独立复核：否
- 是否需要真人复核：否
- 真人复核状态：不适用
- 模型风险：含金量评分是规则打分，不是模型阅卷
- 剩余风险：见验证记录

## 人工验收提醒

当前没有功能点锚点。请在 Cursor 重新加载 MCP 后确认全局工具 `qingsys-kb` 可见，并用一份本地 `.docx` 或 `.pdf` 试一次 `ingest_document`。
