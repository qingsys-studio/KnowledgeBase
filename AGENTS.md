# AGENTS（外置内核绑定 · Thin Adapter）

> **delivery-dev v2.6.2 · governance template v2.6** · External Production Kernel Binding
>
> 本文件是**导航桥（thin adapter）**，不是第二套治理规则。治理正文（Rules / Skills / Registry / 治理文档）一律存放在**外部生产内核**，经绑定读取。

## Agent 第一动作（必须）

先读取 `.delivery-dev/project-binding.yaml`：

| 字段 | 含义 |
| --- | --- |
| `active` / `binding_version` | 绑定是否生效 |
| `production_kernel.path` | **外部生产内核绝对路径**（本绑定指向的内核源） |
| `production_kernel.release_id` / `version` / `content_hash` | 内核发布身份与内容指纹 |
| `production_kernel.status` | 内核状态（必须为 `BOUND`） |
| `integrity.status` | 绑定完整性（必须为 `PASS`） |

内核 `DRIFTED` / `CORRUPT`，或 `integrity.status` 非 `PASS` 时：**立即停止**，不得写入本项目治理状态；先在上游 delivery-dev 模板仓库用 `scripts/binding-switch.bat` 或 `scripts/upgrade-governance.ps1 -BindingOnly` 修复绑定，再继续。

## 本项目自有治理对象（项目根，非外核）

- `ai-governance/runtime/project-state.yaml`：机器状态唯一权威（`dev-task-current` 唯一物理写入者）；
- `ai-governance/runtime/TASK_CURRENT.md`：可重建投影，只读，不是授权源；
- `ai-governance/contracts/contract-index.yaml`：canonical contracts 的版本/hash 索引；
- `docs/`：原始材料输入目录。

## 进入外部内核 canonical 入口

1. 以 `production_kernel.path` 定位外部生产内核（**read-only**）；
2. 读取 `<kernel>/AGENTS.md`（外核根 Agent 入口）；
3. 其默认阅读链唯一权威为 `<kernel>/.cursor/rules/entry-default.mdc`；
4. Rules / Skills / Registry / 治理文档一律以外核为准（如 `<kernel>/.cursor/rules/`、`<kernel>/.cursor/skills/`、`<kernel>/ai-governance/workflow-registry/registry-meta.yaml`）。

## 边界

- 本项目 `AGENTS.md` 只做导航：**不维护第二份编号式阅读链**，不复制外核 rules/skills/registry；
- 外部生产内核 **read-only**；本项目写盘仅限项目自有对象（project-state / receipts / gates / docs 等）；
- 自然语言、本文件、Registry、TASK_CURRENT 均不构成写盘授权；业务写盘需要冻结 Gate + 独立 `【授权执行】`。
