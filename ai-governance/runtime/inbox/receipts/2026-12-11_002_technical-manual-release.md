---
created_at: 2026-12-11T09:25:00+08:00
slug: technical-manual-release
gate_id: null
validation_status: PARTIALLY_VERIFIED
---

# 技术手册与发布随包交付

## 本次目标

新建根目录 `TECHNICAL_MANUAL.md`，在 `README.md` 与 `USER_START_HERE.md` 加入入口，并把手册、说明和 `skills/` 登记进 Release / Prod 交付清单。根目录本机 `mcp.json` 不得进入分发包。

## 修改文件列表

- `TECHNICAL_MANUAL.md`
- `README.md`
- `USER_START_HERE.md`
- `Dockerfile`
- `.dockerignore`
- `scripts/release/package-release.ps1`
- `scripts/dev/make-release.ps1`
- `scripts/release/runtime/publish-prod.ps1`
- `ai-governance/runtime/project-state.yaml`
- `ai-governance/runtime/TASK_CURRENT.md`

## 关键 diff 摘要

- 手册覆盖代码仓与数据仓分离、五个 `src/kb` 模块、分区流转、C 盘符号链接、六个 MCP 工具、三套技能、两级质检和排障。
- 打包脚本在复制后删除根目录 `mcp.json`，并要求手册与三份 `SKILL.md` 存在。Prod 安装前做同样检查。
- 镜像构建把 `TECHNICAL_MANUAL.md`、`README.md`、`USER_START_HERE.md` 和 `skills/` 复制到 `/app`。`.dockerignore` 排除 `mcp.json`。
- 干跑把仓库复制到临时目录后确认上述文件在、根目录 `mcp.json` 不在，然后删除临时目录。没有创建 Release 或 Prod 目录。
- pytest：24 passed，退出码 0。`technical_verification` 仍是 `NOT_RUN`。

## 本轮已读治理文档（路径）

- `README.md`
- `USER_START_HERE.md`
- `ai-governance/runtime/project-state.yaml`
- `ai-governance/runtime/TASK_CURRENT.md`
- 外核 `ai-governance/control-plane/schemas/hash-policy.yaml`
- 外核 `ai-governance/control-plane/state/state-service-contract.md`（原子处理一节）

## 验证记录

- 验证状态：PARTIALLY_VERIFIED
- 项目验证模式：FORMAL
- 模式来源：缺失·待确认安全缺省为 FORMAL
- 实际执行的最低验证门槛：全量 pytest，加上发布脚本解析和临时目录干跑
- 工作目录：`E:\01_Work\01_PersonalProjects\024-KnowledgeBase`
- 实际命令：`.venv\Scripts\python.exe -m pytest -q --tb=line`；PowerShell 解析三个发布脚本；临时目录 robocopy 后检查交付文件并删除该目录
- 退出码：0
- 通过数量：24
- 失败数量：0
- 核心结果摘要：24 passed；三个脚本 PARSE_OK；DRY_RUN_OK
- 未执行项及原因：没有执行 `02_制作Release.bat`，因为工作区在提交前不干净，且正式打包会写入 `E:\01_Work\03_Release`
- 人工验收结果：未验收
- 日志路径：无
- 剩余风险：正式 Release 目录要等工作区干净且操作员确认 `YES-RELEASE` 后才会生成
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
- 剩余复核风险：没有第二人复核手册措辞
- 是否完成独立复核：否
- 是否需要真人复核：否
- 真人复核状态：不适用
- 模型风险：手册参数来自当前源码，后续改阈值时要同步改手册
- 剩余风险：见验证记录

## 人工验收提醒

当前没有功能点锚点。干净工作区上执行 `02_制作Release.bat` 后，检查版本目录里有 `TECHNICAL_MANUAL.md` 和 `skills/`，且没有根目录 `mcp.json`。
