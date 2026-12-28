# WBS-03B 工程立项预览清单

> 历史记录。文中的治理绑定、`AGENTS.md`、`.delivery-dev/` 和 `ai-governance/` 已从本仓库删除，不再作为现行入口。

- 阶段：`WBS-03B-PREVIEW`
- 勘察日期：2026-12-01
- 落盘位置：`E:\01_Work\01_PersonalProjects\024-KnowledgeBase\docs\WBS-03B-工程立项预览清单.md`
- 落地口令：回复「确认执行」后，只创建第 5 节列出的 DEV 工程。不启动容器，不改知识库正文，不改 `myLedger`，不改 Family OS。

本文件是对话中《WBS-03B 工程立项预览清单》的完整副本。勘察当时 `024-KnowledgeBase` 三处路径都不存在；按第 5 节落地时才创建 DEV 工程。

## 1. 治理内核与可沿用的发布骨架

治理内核在 `000-AIWorkTemplate\delivery-dev-release\delivery-dev-v2.6.2`。`init-project.ps1` 默认做外置内核绑定，不复制整套 Rules/Skills。它写入：

- `.delivery-dev/project-binding.yaml`（`active: true`，`status: BOUND`，`authority_mode: EXTERNAL_BINDING`）
- 薄适配层 `AGENTS.md`、`USER_START_HERE.md`、`ai-governance/GOVERNANCE_VERSION.md`
- `ai-governance/runtime/project-state.yaml`、`ai-governance/contracts/contract-index.yaml`
- 运行态目录及各自的 `README.md`
- 空的 `docs/README.md`

`-IncludeScaffold` 已弃用。模板里的 `client/`、`server/` 不会被复制，也不作为 `024` 的业务工作区。业务目录不由 init 创建；内核要求先登记工作区，再经 `FP-00-01-01`、门闸和授权。第 5 节把这次立项口令写成一份预先列明的骨架清单，避免 init 悄悄多建目录。

`023-SkillBase` 与 `019-StreamDistribution` 都没有 `.delivery-dev`。可沿用的是发布流转，不是治理缺口。

| 环节 | 023-SkillBase | 019-StreamDistribution | 024 采用 |
|---|---|---|---|
| DEV | `01_PersonalProjects\023-SkillBase`，宿主 Node，`127.0.0.1:3850` | 同层编号目录，Compose 开发口 `127.0.0.1:8085` | 编号目录 + 单容器，`127.0.0.1:3860` |
| Release | `03_Release\01_Personal\023-SkillBase\vX.Y.Z`，干净 Git、不覆盖已有版本 | `03_Release\01_Personal\stream-distribution\X.Y.Z`，源码包，不带镜像和密钥 | 编号目录 + `vX.Y.Z` 源码包 |
| PROD | `04_Prod\...\023-SkillBase\`，版本目录 + `current.txt` + `data\`，首次允许创建 | `04_Prod\...\019-StreamDistribution\`，扁平目录；发布脚本拒绝新建 Prod | 编号目录；首次允许创建；Compose、`.env`、数据挂载在升级时保留 |
| 入口 | `01_提交GitHub.bat` → `02_制作Release.bat` → Release 内 `03_发布Prod.bat` | 同一套三步 | 同一套三步 |

`024` 用 Python 单容器，对齐 019 的镜像发布方式；版本目录和「首次可以创建 Prod」对齐 023。`3840` / `3850` 继续专属于 SkillBase。

## 2. 端口与下游挂载复核

`port-registry.md` 已复核到 `8092`（`stream-distribution-prod`），没有 `8093` 和 `3860`。登记规则是先入表，再改项目配置。本次不改这张表。

现场结果（2026-12-01 勘察）：

| 检查 | 结果 |
|---|---|
| `docker ps -a` | 无容器发布 `8093` 或 `3860`。相邻口仍是 `8091` myLedger Web、`8092` Stream Distribution |
| TCP / UDP | `8093`、`3860` 无套接字 |
| 对照 | `3840` 仍由宿主进程占用；`8091`、`8092`、`7580` 仍由 Docker 占用 |

`myledger-prod-api` 勘察时镜像 `myledger-api:1.2.7`，工作目录 `/app`，`Mounts=[]`。唯一命名卷在 `myledger-db`。文件头写明固定镜像、不构建、不挂 DEV 目录。增加下面这一行在 Compose 语法上成立，并且 `:ro` 与知识库契约一致：

```yaml
volumes:
  - E:/02_Personal/02_Knowledge/00-Memory-Context:/app/memory-context:ro
```

它当时不会被程序读到。助手只按 `ASSISTANT_SYSTEM_PROMPT_PATH` 读一个文件；路径为空、指向目录或读失败时，都回退到内置提示词。因此这条挂载要等 myLedger 自己增加目录读取后才有行为变化。变更时只重建 `myledger-prod-api`，禁止 `docker compose down -v` 和 `docker volume rm`。这不属于「确认执行」。

Family OS 勘察时在跑的是 PoC，不是 `05_Infra\family-os-runtime`。后者仍是 v0.1 基线，Caddy 默认口 `8088`，`sites-enabled` 为空，文档状态为尚未改动生产。

现行入口：

- 注册表：`015-FamilyOS\registry-poc\apps.json`
- 网关：`familyos-gateway-poc`，`127.0.0.1:7580`，反代 `host.docker.internal:<upstreamPort>`
- 门户：`familyos-homarr-poc`，`127.0.0.1:7575`
- 已登记：ledger `8091`、bank `8090`、history `5180`、browsekit `3000`、publish `8092`

新服务先独立监听，再追加注册表条目，然后 `Invoke-FamilyOSGateway.ps1 -Mode Plan`，确认后再 `Apply`。Homarr 同步要求已有 `homarrAppId`，不能靠同步脚本新建卡片。

## 3. 拟建目录树

DEV 根：`E:\01_Work\01_PersonalProjects\024-KnowledgeBase\`

```text
024-KnowledgeBase\
  AGENTS.md                          # init 薄适配层
  USER_START_HERE.md
  ai-governance\GOVERNANCE_VERSION.md
  .delivery-dev\
    project-binding.yaml             # 指向 delivery-dev v2.6.2 外置内核
  ai-governance\
    runtime\project-state.yaml
    runtime\inbox\receipts\README.md
    runtime\inbox\plans\README.md
    runtime\merged\by-day\README.md
    contracts\contract-index.yaml
    gates\README.md
    verification\README.md
    reviews\README.md
    milestones\README.md
  docs\
    README.md
    WBS-03B-工程立项预览清单.md       # 本清单落盘副本，作为原始材料

  README.md
  VERSION                            # 0.1.0
  .gitignore
  .env.example
  Dockerfile
  docker-compose.yml                 # DEV：127.0.0.1:3860:8000
  pyproject.toml
  requirements.txt
  src\kb\
    __init__.py
    cli.py
    indexer\                         # INDEX.md
    linter\                          # Frontmatter、断链
    search\                          # 进程内全文索引
    api\                             # HTTP
  web\
    index.html
    app.js
    styles.css
  tests\
    test_indexer.py
    test_linter.py
    test_search.py
    test_api.py
  scripts\
    dev\Dev-KnowledgeBase.ps1
    dev\git-publish.ps1
    dev\make-release.ps1
    dev\confirm-yn.ps1
    release\package-release.ps1
    release\resolve-release-version.ps1
    release\checksum-manifest.ps1
    release\runtime\03_发布Prod.bat
    release\runtime\publish-prod.ps1
    release\runtime\confirm-yn.ps1
  01_提交GitHub.bat
  02_制作Release.bat
```

「确认执行」只放空模块、接口说明和发布脚本骨架，不实现索引、校验和检索逻辑。Release 与 Prod 目录留到第一次正式发布再创建。

后续拓扑：

```text
DEV      E:\01_Work\01_PersonalProjects\024-KnowledgeBase
         127.0.0.1:3860
Release  E:\01_Work\03_Release\01_Personal\024-KnowledgeBase\vX.Y.Z
PROD     E:\01_Work\04_Prod\01_Personal\024-KnowledgeBase
         127.0.0.1:8093 -> 容器 8000
         挂载 E:\02_Personal\02_Knowledge\ -> /knowledge
```

DEV 同样挂载这棵知识树，但使用 `:ro`。V0.1 只有 PROD 允许写回，且只允许重写根上的 `INDEX.md`。笔记正文、`00` 的三个契约文件名、`.gitignore` 都不由引擎改写。

## 4. V0.1.0 MVP

纳入：

| 能力 | 边界 |
|---|---|
| `INDEX.md` 生成 | CLI `kb index` 与 `POST /api/index`。只重写顶层一行一目录的索引，不改各层笔记 |
| Frontmatter / 断链 | CLI `kb lint` 与 `GET /api/lint`。`00`–`04` 的新文档检查 `title`、`category`、`status`、`updated`、`tags`。`90-Legacy-Reading` 与 `_templates` 只报断链，不因缺 Frontmatter 失败 |
| 全文检索 | `GET /api/search?q=`。启动时把 `.md`、`.txt` 扫进进程内存。跳过二进制和超过 10 MB 的文件，因此约 1.7 GB 的 `天涯\` 不进内存 |
| 阅读页 | `GET /` 提供搜索框和 Markdown 阅读；`GET /api/notes/{path}` 只返回挂载根内的相对路径 |
| 健康检查 | `GET /api/health` |

明确不做：数据库、登录、编辑器、向量检索、自动把 SOP 推进 `00` 或 SkillBase、改 myLedger 镜像、改 Family OS 注册表。

## 5. 「确认执行」的落地范围

只做这四步：

1. 创建 `E:\01_Work\01_PersonalProjects\024-KnowledgeBase\`。
2. 运行 `init-project.ps1 -TargetPath <该目录>`，使用默认外置绑定，不传 `-LegacyEmbedded`，不传 `-IncludeScaffold`。
3. 写入第 3 节业务骨架的空文件。Compose 只声明端口和挂载，不执行 `docker compose up`。
4. 把本清单写入 `docs\WBS-03B-工程立项预览清单.md`。

仍然不动：

- `E:\02_Personal\02_Knowledge\`，包括 `port-registry.md`
- `myledger\docker-compose.yml` 与 `myledger-prod-api`
- `015-FamilyOS` 注册表、Nginx、Homarr
- `family-os-runtime`
- Release / Prod 目录、Git 提交、容器启动

## 6. 部署拓扑与联动接口

PROD Compose 草案（不在本次创建）：

```yaml
services:
  knowledge-base:
    build: .
    container_name: knowledge-base-prod
    restart: unless-stopped
    ports:
      - "127.0.0.1:8093:8000"
    volumes:
      - E:/02_Personal/02_Knowledge:/knowledge
    environment:
      KB_ROOT: /knowledge
      KB_BIND: 0.0.0.0
      KB_PORT: "8000"
      KB_ALLOW_INDEX_WRITE: "1"
```

DEV 对应 `127.0.0.1:3860:8000`，同一数据路径改为 `:ro`，`KB_ALLOW_INDEX_WRITE=0`。容器内不保存知识副本。

myLedger 联动分两段：

- V0.1 由 `024` 提供只读聚合：`GET /api/memory-context`，返回 `local-infra-topology.md`、`port-registry.md`、`engineering-redlines.md` 的正文与哈希。myLedger 仍用自己的内置提示词，不必为了立项改生产容器。
- 后续若启用目录挂载，目标是 `/app/memory-context`，模式 `:ro`。读取逻辑要逐个读这三个文件名；把环境变量指到目录上会静默回退，不能当作接入完成。

Family OS 联动在 `024` 独立访问 `http://127.0.0.1:8093/` 通过之后再做。预留注册项：

```json
{
  "id": "knowledge",
  "name": "Knowledge Base",
  "description": "知识库索引、校验与阅读",
  "upstreamPort": 8093,
  "enabled": true,
  "iconUrl": "",
  "homarrAppId": ""
}
```

网关域名将是 `knowledge.familyos.test:7580`，上游 `host.docker.internal:8093`。直连口保持可用，撤下注册表和路由时不停止 `024`。`family-os-runtime` 的边缘网络留到该基线真正接替 PoC 之后，V0.1 不把 `knowledge-base-prod` 加入 `family-os-edge`。
