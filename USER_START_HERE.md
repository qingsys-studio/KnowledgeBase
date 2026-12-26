# USER_START_HERE（外置内核绑定 · Thin Adapter）

> **delivery-dev v2.6.2 / governance template v2.6** · External Production Kernel Binding
>
> 这是项目根的人类首次入口，不是 Agent 执行入口，也不构成授权。
>
> 知识库架构、MCP、轻量头、秘书技能和发布说明见根目录 [`TECHNICAL_MANUAL.md`](TECHNICAL_MANUAL.md)。该文件不构成授权。
>
> 数据仓 `E:\02_Personal\02_Knowledge` 使用 `01-confirmed/`、`02-ideas/`、`03-clips/`、`99-archive/` 四个目录。日常写入不再走隔离区和五字段质检。

## 1. 项目治理模型

本项目使用**外部生产内核绑定（External Production Kernel Binding）**：

- 治理正文（Rules / Skills / Registry / 治理文档）存放在**外部生产内核**，由 `.delivery-dev/project-binding.yaml` 指向；
- 项目内只有**薄适配层**（本文件、`AGENTS.md`）与项目自有运行态，**不保存**完整内核副本；
- 外部内核 **read-only**；内核 `DRIFTED` / `CORRUPT` 时先修复绑定再继续。

## 2. 四个核心对象

- `.delivery-dev/project-binding.yaml`：绑定（内核路径 / 版本 / content_hash / 完整性）；
- `ai-governance/runtime/project-state.yaml`：机器状态唯一权威；
- `ai-governance/runtime/TASK_CURRENT.md`：人类可读投影，不是授权源；
- `ai-governance/contracts/contract-index.yaml`：contracts 版本/hash 索引。

## 3. 选择第一条流程

| 情况 | 入口 |
| --- | --- |
| 新项目、已有资料 | `【项目背景更新】` |
| 已有代码仓库 | `【项目接手评估】` |
| 准备日常功能 | `【门闸】` |
| 需求发生变化 | `【需求变更】` |
| 新对话/换 Agent | `【接手校准】` |

入口通常先只读。业务写盘需要冻结 Gate 和独立 `【授权执行】`。

## 4. 必知红线

- 自然语言不授权；
- Registry、TASK_CURRENT、模型等级和 Review 不授权；
- `【确认需求调整】` 只确认分流；
- `【中止执行】` 不自动回滚；
- Handoff 不继承授权；
- 技术验证与负责人验收互不替代。

## 5. 外部内核入口

打开 `.delivery-dev/project-binding.yaml`，查看 `production_kernel.path`，进入该目录后：

- 读取其 `AGENTS.md`（Agent 根入口）与 `USER_START_HERE.md`（人类入口）；
- 完整 Rules / Skills / Registry 均在该外核内（其 `AGENTS.md` 默认阅读链指向 `.cursor/rules/entry-default.mdc`）。

## 6. 初始化与升级来源

- 本项目由上游 delivery-dev 模板仓库 `scripts/init-project.bat`（或 `init-project.ps1`）以默认**外部生产内核绑定**初始化；
- 已有纳管项目的升级：上游 `scripts/upgrade-governance.bat`；绑定项目切换内核引用：上游 `scripts/binding-switch.bat`。
