"""按分区生成 INDEX.md。写盘仅在 KB_ALLOW_INDEX_WRITE=1 时发生。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from kb.config import INDEX_ORDER, PARTITIONS, TEXT_SUFFIXES, allow_index_write
from kb.frontmatter import split_frontmatter
from kb.workspace import iter_files, read_text_head, relative_posix

_HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class IndexDocument:
    path: str
    title: str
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


def collect_documents(root: Path) -> dict[str, list[IndexDocument]]:
    grouped: dict[str, list[IndexDocument]] = {name: [] for name in PARTITIONS}
    grouped["根目录"] = []
    root_resolved = root.resolve()
    for path in iter_files(root_resolved):
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        relative = relative_posix(root_resolved, path)
        if relative == "INDEX.md":
            continue
        zone = relative.split("/", 1)[0] if "/" in relative else "根目录"
        if zone not in grouped:
            grouped.setdefault("其他", [])
            zone = "其他"
        head = read_text_head(path)
        title = extract_title(head, path)
        updated, state, review = _meta(head)
        grouped[zone].append(IndexDocument(relative, title, updated, state, review))
    for documents in grouped.values():
        documents.sort(key=lambda item: item.path)
    return grouped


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
    grouped = collect_documents(root)
    lines = [
        "# 知识库索引",
        "",
        f"- 生成时间：{moment.isoformat(timespec='seconds')}",
        "- 范围：`01-confirmed`、`02-ideas`、`03-clips`、根目录；`99-archive` 沉底，默认不进日常检索",
        "- 本文件由 024-KnowledgeBase 生成，不修改笔记正文",
        "",
    ]
    ordered = list(INDEX_ORDER)
    if grouped.get("其他"):
        ordered.append("其他")
    for zone in ordered:
        documents = grouped.get(zone, [])
        zone_dir = root / zone if zone in PARTITIONS else None
        lines.append(f"## {zone}")
        lines.append("")
        lines.append(f"- 文档数量：{len(documents)}")
        if zone_dir is not None and not zone_dir.is_dir():
            lines.append("- 分区目录不存在")
        for document in documents:
            lines.append(_format_entry(document))
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def index_target(root: Path) -> Path:
    """索引只允许落在知识库根目录的 INDEX.md，不能写进分区目录。"""
    root_resolved = root.resolve()
    target = (root_resolved / "INDEX.md").resolve()
    if target.name != "INDEX.md" or target.parent != root_resolved:
        raise OSError("索引只允许写入知识库根目录的 INDEX.md")
    return target


def generate_index(root: Path, allow_write: bool | None = None) -> IndexResult:
    """生成索引文本。allow_write 为假时不打开 INDEX.md。"""
    markdown = render_index(root)
    write = allow_index_write() if allow_write is None else allow_write
    if write:
        target = index_target(root)
        with target.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(markdown)
    return IndexResult(markdown=markdown, written=bool(write), target="INDEX.md")
