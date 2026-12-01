# 024-KnowledgeBase

无头知识库服务，版本 `0.1.0`。人类编辑在 Obsidian 中完成。本工程只提供 Python API 与 CLI，不提供 HTML 页面。

- 开发地址：`http://127.0.0.1:3860`
- 知识库挂载：`E:/02_Personal/02_Knowledge` → `/knowledge:ro`
- 开发环境写开关：`KB_ALLOW_INDEX_WRITE=0`。索引接口只返回 Markdown，不写 `INDEX.md`
- 治理内核：外置绑定，见 `.delivery-dev/project-binding.yaml`

## 接口

- `GET /api/health`
- `POST /api/index`
- `GET /api/lint`
- `GET /api/search?q=`
- `GET /api/notes/{note_path}`
- `GET /api/memory-context`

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
