# 024-KnowledgeBase

无头知识库服务，版本 `0.1.0`。人类编辑在 Obsidian 中完成。本工程只提供 Python API 与 CLI，不提供 HTML 页面。

架构、MCP 工具、轻量头、技能和发布排障见根目录 [`TECHNICAL_MANUAL.md`](TECHNICAL_MANUAL.md)。

- 开发地址：`http://127.0.0.1:3860`
- 知识库挂载：`E:/02_Personal/02_Knowledge` → `/knowledge:ro`
- 开发环境写开关：`KB_ALLOW_INDEX_WRITE=0`。索引接口只返回 Markdown，不写 `INDEX.md`
- 治理内核：外置绑定，见 `.delivery-dev/project-binding.yaml`

数据仓按四个目录组织：`01-confirmed/`、`02-ideas/`、`03-clips/`、`99-archive/`。根目录保留 `INDEX.md`。

## 接口

- `GET /api/health`
- `POST /api/index`
- `GET /api/lint`
- `GET /api/search?q=`
- `GET /api/notes/{note_path}`
- `GET /api/memory-context`

`GET /api/memory-context` 读取 `01-confirmed/` 下的 `local-infra-topology.md`、`port-registry.md`、`engineering-redlines.md`。

## 命令

在设置 `KB_ROOT` 后执行：

```text
python -m kb.cli index
python -m kb.cli lint
python -m kb.cli search 关键词
```

## 开发容器

只在本目录执行。不要把这条 Compose 用到其他正在运行的项目上。

```text
docker compose up -d --build
```

开发挂载是只读的，`KB_ALLOW_INDEX_WRITE=0`。

## 发布

DEV、Release、PROD 分开放：

- DEV：`E:\01_Work\01_PersonalProjects\024-KnowledgeBase`
- Release：`E:\01_Work\03_Release\01_Personal\024-KnowledgeBase\vX.Y.Z`
- PROD：`E:\01_Work\04_Prod\01_Personal\024-KnowledgeBase`

`01_提交GitHub.bat` 检查工作区。没有 origin 时跳过推送。`02_制作Release.bat` 按 `VERSION` 做源码包。Release 包里的 `scripts\release\runtime\03_发布Prod.bat` 首次会创建 PROD 目录，写入 `current.txt`，并只启动 `knowledge-base-prod`。生产端口是 `127.0.0.1:8093`。生产环境允许重写知识库根目录的 `INDEX.md`。
