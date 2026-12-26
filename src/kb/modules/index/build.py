"""按 3×9 重建 INDEX.md。排除 README/PROFILE/Dashboard/buffer。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from kb.config import NATURES, allow_index_write
from kb.frontmatter import split_frontmatter
from kb.modules.taxonomy import load_taxonomy
from kb.workspace import iter_files, read_text_head, relative_posix

_HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*$", re.MULTILINE)
SKIP_NAMES = frozenset({"README.md", "PROFILE.md", "INDEX.md", "Dashboard.base", "categories.yaml"})
SKIP_PREFIXES = ("00-clip-buffer/",)


@dataclass(frozen=True)
class IndexDocument:
    path: str
    title: str
    nature: str
    category: str
    updated: str
    state: str
    review: str


@dataclass(frozen=True)
class IndexResult:
    markdown: str
    written: bool
    target: str


def _as_text(value: object) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, str):
        return value.strip()
    return ""


def extract_title(text: str | None, path: Path) -> str:
    if text:
        parsed = split_frontmatter(text)
        title = parsed.data.get("title") if parsed.present and not parsed.invalid else None
        if isinstance(title, str) and title.strip():
            return title.strip()
        source = parsed.body if parsed.present else text
        match = _HEADING.search(source)
        if match:
            return match.group(1).strip()
    return path.stem


def _meta(text: str | None) -> tuple[str, str, str]:
    if not text:
        return "", "", ""
    parsed = split_frontmatter(text)
    if not parsed.present or parsed.invalid:
        return "", "", ""
    return (
        _as_text(parsed.data.get("updated")),
        _as_text(parsed.data.get("state")),
        _as_text(parsed.data.get("review")),
    )


def _skip(relative: str) -> bool:
    name = relative.rsplit("/", 1)[-1]
    if name in SKIP_NAMES:
        return True
    return any(relative == prefix.rstrip("/") or relative.startswith(prefix) for prefix in SKIP_PREFIXES)


def collect_documents(root: Path) -> list[IndexDocument]:
    documents: list[IndexDocument] = []
    root_resolved = root.resolve()
    for path in iter_files(root_resolved):
        if path.suffix.lower() not in {".md", ".txt"}:
            continue
        relative = relative_posix(root_resolved, path)
        if _skip(relative):
            continue
        parts = relative.split("/")
        nature = parts[0] if parts else "根目录"
        category = parts[1] if len(parts) >= 3 else ""
        if nature in NATURES and len(parts) == 2:
            category = ""
        head = read_text_head(path)
        title = extract_title(head, path)
        updated, state, review = _meta(head)
        documents.append(IndexDocument(relative, title, nature, category, updated, state, review))
    documents.sort(key=lambda item: item.path)
    return documents


def _format_entry(document: IndexDocument) -> str:
    bits = [f"`{document.path}` — {document.title}"]
    meta = []
    if document.updated:
        meta.append(f"updated: {document.updated}")
    if document.state:
        meta.append(f"state: {document.state}")
    if document.review:
        meta.append(f"review: {document.review}")
    if meta:
        bits.append("（" + " · ".join(meta) + "）")
    return "- " + " ".join(bits)


def render_index(root: Path, generated_at: datetime | None = None) -> str:
    moment = generated_at or datetime.now().astimezone()
    documents = collect_documents(root)
    try:
        taxonomy = load_taxonomy(root)
        nature_labels = taxonomy.natures
        category_order = list(taxonomy.category_keys)
        category_labels = {key: item.label for key, item in taxonomy.categories.items()}
        tie = taxonomy.tie_breaker
    except Exception:
        nature_labels = {name: name for name in NATURES}
        category_order = []
        category_labels = {}
        tie = ""
    lines = [
        "# 知识库索引",
        "",
        f"- 生成时间：{moment.isoformat(timespec='seconds')}",
        "- 范围：3×9 对称矩阵；`99-archive` 沉底；`00-clip-buffer`、README、PROFILE、Dashboard 不计数",
        "- 本文件由 024-KnowledgeBase 生成，不修改笔记正文",
        "",
        "## 领域对照",
        "",
    ]
    if tie:
        lines.append(f"- 并列时：{tie}")
        lines.append("")
    for nature in NATURES:
        lines.append(f"- `{nature}` — {nature_labels.get(nature, '')}")
    for key in category_order:
        lines.append(f"- `{key}` — {category_labels.get(key, key)}")
    lines.append("")

    def emit_nature(nature: str) -> None:
        subset = [item for item in documents if item.nature == nature]
        lines.append(f"## {nature}")
        lines.append("")
        lines.append(f"- 文档数量：{len(subset)}")
        grouped: dict[str, list[IndexDocument]] = {}
        for item in subset:
            grouped.setdefault(item.category or "未分类", []).append(item)
        order = [key for key in category_order if key in grouped]
        if "未分类" in grouped:
            order.append("未分类")
        for extra in grouped:
            if extra not in order:
                order.append(extra)
        for key in order:
            label = category_labels.get(key, key)
            lines.append(f"### {key} · {label}" if key != "未分类" else "### 未分类")
            for document in grouped[key]:
                lines.append(_format_entry(document))
        lines.append("")

    for nature in NATURES:
        emit_nature(nature)

    others = [item for item in documents if item.nature not in {*NATURES, "99-archive"}]
    lines.append("## 根目录")
    lines.append("")
    lines.append(f"- 文档数量：{len(others)}")
    for document in others:
        lines.append(_format_entry(document))
    lines.append("")

    archived = [item for item in documents if item.nature == "99-archive"]
    lines.append("## 99-archive")
    lines.append("")
    lines.append(f"- 文档数量：{len(archived)}")
    for document in archived:
        lines.append(_format_entry(document))
    lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def generate_index(root: Path, allow_write: bool | None = None) -> IndexResult:
    markdown = render_index(root)
    write = allow_index_write() if allow_write is None else allow_write
    if write:
        target = (root.resolve() / "INDEX.md").resolve()
        if target.name != "INDEX.md" or target.parent != root.resolve():
            raise OSError("索引只允许写入知识库根目录的 INDEX.md")
        target.write_text(markdown, encoding="utf-8", newline="\n")
    return IndexResult(markdown=markdown, written=bool(write), target="INDEX.md")
