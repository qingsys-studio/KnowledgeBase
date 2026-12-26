"""知识库 MCP 的文件动作。工具层只做参数转发。"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from pathlib import Path

from kb.config import (
    DAILY_PARTITIONS,
    IDEAS_PARTITION,
    LEGACY_PARTITIONS,
    STALE_OPEN_DAYS,
    allow_index_write,
    kb_root,
)
from kb.frontmatter import split_frontmatter
from kb.indexer import generate_index
from kb.linter.ingest import (
    assess_for_ingest,
    complete_frontmatter,
    complete_imported_frontmatter,
    document_title,
)
from kb.mcp.convert import ConvertError, extract_markdown
from kb.search import search_library
from kb.workspace import iter_files, read_text, relative_posix, resolved_inside

_UNSAFE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_RETIRED = (
    "隔离队列已停用。请改用 list_quarantine_queue 查看到期 review 与长期未动的 open 条目；"
    "不要把稿件写回已撤销的 _Quarantine 或 00-Inbox。"
)


def _root() -> Path:
    root = kb_root()
    if not root.is_dir():
        raise FileNotFoundError(f"知识库根目录不可用: {root}")
    return root.resolve()


def _inside(root: Path, relative: str) -> Path | None:
    normalized = relative.replace("\\", "/").strip().lstrip("/")
    if not normalized or ".." in normalized.split("/"):
        return None
    return resolved_inside(root, root / normalized)


def _safe_stem(title: str) -> str:
    cleaned = _UNSAFE.sub("-", title).strip().strip(".")
    cleaned = re.sub(r"\s+", "-", cleaned)
    cleaned = cleaned[:40].strip("-.")
    return cleaned or "note"


def _allocate(directory: Path, stem: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    candidate = directory / f"{stem}.md"
    if not candidate.exists():
        return candidate
    for number in range(2, 100):
        alternative = directory / f"{stem}-{number}.md"
        if not alternative.exists():
            return alternative
    raise OSError(f"无法分配文件名: {stem}")


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text if text.endswith("\n") else text + "\n")


def _refresh_index(root: Path) -> bool:
    result = generate_index(root)
    return result.written


def _as_date(value: object) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str) and _ISO_DATE.fullmatch(value.strip()):
        return date.fromisoformat(value.strip())
    return None


def _category_error(category: str) -> dict[str, object] | None:
    if category in DAILY_PARTITIONS:
        return None
    allowed = "、".join(DAILY_PARTITIONS)
    if category in LEGACY_PARTITIONS:
        message = f"分区 {category} 已撤销，不能写入。请改用：{allowed}"
    else:
        message = f"分区不在三个日常分区内: {category}。请改用：{allowed}"
    return {
        "ok": False,
        "accepted": False,
        "status": "ERROR",
        "written": False,
        "error": message,
        "category": category,
    }


def search_knowledge(query: str, limit: int = 20) -> dict[str, object]:
    root = _root()
    limit = max(1, min(limit, 50))
    result = search_library(root, query, limit=limit, include_archive=False)
    hits = result.get("hits")
    if not isinstance(hits, list):
        hits = []
    return {
        "query": result.get("query", query),
        "count": result.get("count", len(hits)),
        "scanned_files": result.get("scanned_files", 0),
        "hits": hits,
        "next": "用 read_knowledge 按 path 读取原文；全局索引路径是 INDEX.md。99-archive 默认不进日常检索。",
    }


def read_knowledge(path: str) -> dict[str, object]:
    root = _root()
    target = _inside(root, path)
    if target is None or not target.is_file():
        return {"ok": False, "error": f"笔记不存在或越出知识库: {path}"}
    text = read_text(target)
    if text is None:
        return {"ok": False, "error": f"无法按文本读取: {path}"}
    return {
        "ok": True,
        "path": relative_posix(root, target),
        "title": document_title(text, target.stem),
        "content": text,
    }


def _resolve_input_file(root: Path, chosen: str) -> Path:
    path = Path(chosen)
    if path.is_file():
        return path
    located = _inside(root, chosen)
    if located is not None and located.is_file():
        return located
    raise ConvertError(f"校验失败：找不到文件 {chosen}")


def ingest_document(
    category: str,
    raw_markdown: str = "",
    source_path: str = "",
    file_path: str = "",
) -> dict[str, object]:
    root = _root()
    chosen_category = category.strip()
    rejected = _category_error(chosen_category)
    if rejected is not None:
        return rejected
    chosen = file_path.strip() or source_path.strip()
    origin = ""
    try:
        if raw_markdown.strip():
            text = raw_markdown
        else:
            if not chosen:
                raise ConvertError("需要 raw_markdown、file_path 或 source_path")
            path = _resolve_input_file(root, chosen)
            text = extract_markdown(path)
            origin = str(path.resolve())
            if path.suffix.lower() != ".md":
                text = complete_imported_frontmatter(
                    text, category=chosen_category, source_name=path.name
                )
    except (FileNotFoundError, ValueError) as exc:
        return {"ok": False, "status": "ERROR", "error": str(exc)}

    prepared = complete_frontmatter(text, category=chosen_category)
    report = assess_for_ingest(prepared, root)
    result = report.as_dict()
    result["ok"] = report.status != "ERROR"
    result["category"] = chosen_category
    result["source_path"] = origin
    result["allow_index_write"] = allow_index_write()
    if report.status == "ERROR":
        result["written"] = False
        result["error"] = "；".join(report.hard_failures) or "入库失败"
        return result
    if report.status == "MERGE_CANDIDATE":
        result["written"] = False
        result["index_written"] = False
        result["next"] = "先 read_knowledge 读取 duplicate_of，合并更新同主题文件，不要另起重复稿。"
        return result

    stem = _safe_stem(report.title)
    destination = _allocate(root / chosen_category, stem)
    _write(destination, prepared)
    written = _refresh_index(root)
    result.update(
        {
            "written": True,
            "path": relative_posix(root, destination),
            "index_written": written,
            "index_target": "INDEX.md",
        }
    )
    return result


def list_quarantine_queue() -> dict[str, object]:
    root = _root()
    today = date.today()
    stale_before = today - timedelta(days=STALE_OPEN_DAYS)
    items: list[dict[str, object]] = []
    for path in iter_files(root):
        if path.suffix.lower() != ".md":
            continue
        relative = relative_posix(root, path)
        zone = relative.split("/", 1)[0] if "/" in relative else ""
        if zone not in DAILY_PARTITIONS:
            continue
        text = read_text(path)
        if text is None:
            continue
        parsed = split_frontmatter(text)
        data = parsed.data if parsed.present and not parsed.invalid else {}
        state = str(data.get("state") or "").strip()
        review = _as_date(data.get("review"))
        updated = _as_date(data.get("updated"))
        reasons: list[str] = []
        if review is not None and review <= today and state == "open":
            reasons.append("review 已到期")
        if state == "open" and updated is not None and updated <= stale_before:
            reasons.append(f"open 超过 {STALE_OPEN_DAYS} 天未更新")
        if zone == IDEAS_PARTITION and state == "open" and review is None and updated is not None and updated <= stale_before:
            if "open 超过" not in "".join(reasons):
                reasons.append(f"open 超过 {STALE_OPEN_DAYS} 天未更新")
        if not reasons:
            continue
        items.append(
            {
                "id": relative,
                "title": document_title(text, path.stem),
                "path": relative,
                "state": state or "",
                "updated": updated.isoformat() if updated else "",
                "review": review.isoformat() if review else "",
                "summary": "；".join(reasons),
                "category": zone,
                "status": "OPEN_REVIEW",
            }
        )
    items.sort(key=lambda item: (str(item.get("review") or "9999-99-99"), str(item.get("path"))))
    return {
        "ok": True,
        "count": len(items),
        "items": items,
        "note": "隔离队列已改为待办复查：列出到期 review 与长期未动的 open 条目。只建议，不自动改状态或归档。",
    }


def resolve_quarantine_downgrade(queue_id: str) -> dict[str, object]:
    return {
        "ok": False,
        "status": "RETIRED",
        "queue_id": queue_id,
        "error": _RETIRED,
        "written": False,
    }


def resolve_quarantine_revise(queue_id: str, revised_markdown: str) -> dict[str, object]:
    return {
        "ok": False,
        "status": "RETIRED",
        "queue_id": queue_id,
        "error": _RETIRED,
        "written": False,
        "revised_ignored": bool(revised_markdown.strip()),
    }
