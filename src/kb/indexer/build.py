"""按分区生成 INDEX.md。写盘仅在 KB_ALLOW_INDEX_WRITE=1 时发生。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from kb.config import INDEX_EXCLUDED, PARTITIONS, TEXT_SUFFIXES, allow_index_write
from kb.frontmatter import split_frontmatter
from kb.workspace import iter_files, read_text_head, relative_posix

_HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class IndexDocument:
    path: str
    title: str


@dataclass(frozen=True)
class IndexResult:
    markdown: str
    written: bool
    target: str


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
        if zone in INDEX_EXCLUDED:
            continue
        if zone not in grouped:
            grouped.setdefault("其他", [])
            zone = "其他"
        title = extract_title(read_text_head(path), path)
        grouped[zone].append(IndexDocument(relative, title))
    for documents in grouped.values():
        documents.sort(key=lambda item: item.path)
    return grouped


def render_index(root: Path, generated_at: datetime | None = None) -> str:
    moment = generated_at or datetime.now().astimezone()
    grouped = collect_documents(root)
    lines = [
        "# 知识库索引",
        "",
        f"- 生成时间：{moment.isoformat(timespec='seconds')}",
        "- 范围：`00-Inbox`、五个业务分区、`90-Legacy-Reading` 与 `_templates`；不含 `_Quarantine` 与 `_Archive`",
        "- 本文件由 024-KnowledgeBase 生成，不修改笔记正文",
        "",
    ]
    ordered = [*PARTITIONS, "根目录"]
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
            lines.append(f"- `{document.path}` — {document.title}")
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
