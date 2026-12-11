"""知识库 MCP 的文件动作。工具层只做参数转发。"""

from __future__ import annotations

import json
import re
import secrets
from datetime import datetime
from pathlib import Path

from kb.config import (
    BUSINESS_PARTITIONS,
    INDEX_EXCLUDED,
    INBOX_PARTITION,
    QUARANTINE_PARTITION,
    allow_index_write,
    kb_root,
)
from kb.indexer import generate_index
from kb.linter.ingest import (
    assess_for_ingest,
    complete_frontmatter,
    complete_imported_frontmatter,
    document_title,
    force_status,
)
from kb.mcp.convert import ConvertError, extract_markdown
from kb.search import search_library
from kb.workspace import read_text, relative_posix, resolved_inside

_QUEUE_ID = re.compile(r"^Q\d{8}-\d{6}-[0-9a-f]{6}$")
_UNSAFE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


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


def _new_queue_id() -> str:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return f"Q{stamp}-{secrets.token_hex(3)}"


def _valid_queue_id(queue_id: str) -> bool:
    return bool(_QUEUE_ID.fullmatch(queue_id.strip()))


def _quarantine_paths(root: Path, queue_id: str) -> tuple[Path, Path]:
    folder = root / QUARANTINE_PARTITION
    return folder / f"{queue_id}.md", folder / f"{queue_id}.meta.json"


def _refresh_index(root: Path) -> bool:
    result = generate_index(root)
    return result.written


def _write_meta(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def _meta_payload(queue_id: str, category: str, report_dict: dict[str, object]) -> dict[str, object]:
    return {
        "id": queue_id,
        "title": report_dict.get("title") or "未命名笔记",
        "score": report_dict.get("score"),
        "status": "PENDING_REVIEW",
        "category": category,
        "net_hanzi": report_dict.get("net_hanzi"),
        "fluff_ratio": report_dict.get("fluff_ratio"),
        "dimensions": report_dict.get("dimensions"),
        "hard_failures": report_dict.get("hard_failures"),
        "defects": report_dict.get("defects"),
        "duplicate_of": report_dict.get("duplicate_of"),
        "source_path": report_dict.get("source_path") or "",
        "updated": datetime.now().astimezone().isoformat(timespec="seconds"),
    }


def _route(
    root: Path,
    category: str,
    text: str,
    queue_id: str | None = None,
    source_path: str = "",
) -> dict[str, object]:
    prepared = complete_frontmatter(text, category=category)
    if category not in BUSINESS_PARTITIONS:
        report = assess_for_ingest(prepared, root)
        payload = report.as_dict()
        payload["defects"] = [*payload["defects"], f"分区不在五个业务分区内: {category}"]
        payload["hard_failures"] = [*payload["hard_failures"], f"分区不在五个业务分区内: {category}"]
        payload["accepted"] = False
        payload["status"] = "PENDING_REVIEW"
        payload["source_path"] = source_path
        return _quarantine(root, category, prepared, payload, queue_id)

    report = assess_for_ingest(prepared, root)
    if report.status == "DUPLICATE":
        result = report.as_dict()
        result["written"] = False
        result["index_written"] = False
        result["category"] = category
        result["source_path"] = source_path
        return result
    if report.accepted:
        stem = _safe_stem(report.title)
        destination = _allocate(root / category, stem)
        _write(destination, prepared)
        written = _refresh_index(root)
        result = report.as_dict()
        result.update(
            {
                "written": True,
                "path": relative_posix(root, destination),
                "index_written": written,
                "index_target": "INDEX.md",
                "category": category,
                "allow_index_write": allow_index_write(),
                "source_path": source_path,
            }
        )
        return result
    payload = report.as_dict()
    payload["source_path"] = source_path
    return _quarantine(root, category, prepared, payload, queue_id)


def _quarantine(
    root: Path,
    category: str,
    text: str,
    report_dict: dict[str, object],
    queue_id: str | None,
) -> dict[str, object]:
    queue = queue_id if queue_id and _valid_queue_id(queue_id) else _new_queue_id()
    note_path, meta_path = _quarantine_paths(root, queue)
    _write(note_path, text)
    meta = _meta_payload(queue, category, report_dict)
    _write_meta(meta_path, meta)
    return {
        "accepted": False,
        "status": "PENDING_REVIEW",
        "queue_id": queue,
        "path": relative_posix(root, note_path),
        "meta_path": relative_posix(root, meta_path),
        "title": meta["title"],
        "score": meta["score"],
        "defects": meta["defects"],
        "hard_failures": meta["hard_failures"],
        "category": category,
        "written": True,
        "index_written": False,
    }


def search_knowledge(query: str, limit: int = 20) -> dict[str, object]:
    root = _root()
    limit = max(1, min(limit, 50))
    result = search_library(root, query, limit=limit * 5)
    hits = result.get("hits")
    if not isinstance(hits, list):
        hits = []
    visible = []
    for hit in hits:
        path = str(hit.get("path", ""))
        zone = path.split("/", 1)[0] if "/" in path else ""
        if zone in INDEX_EXCLUDED:
            continue
        visible.append(hit)
        if len(visible) >= limit:
            break
    return {
        "query": result.get("query", query),
        "count": len(visible),
        "scanned_files": result.get("scanned_files", 0),
        "hits": visible,
        "next": "用 read_knowledge 按 path 读取原文；全局索引路径是 INDEX.md",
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
                text = complete_imported_frontmatter(text, category=category.strip(), source_name=path.name)
    except (FileNotFoundError, ValueError) as exc:
        return {"ok": False, "status": "ERROR", "error": str(exc)}
    result = _route(root, category.strip(), text, source_path=origin)
    result["ok"] = True
    return result


def list_quarantine_queue() -> dict[str, object]:
    root = _root()
    folder = root / QUARANTINE_PARTITION
    items: list[dict[str, object]] = []
    if folder.is_dir():
        for meta_path in sorted(folder.glob("*.meta.json")):
            try:
                payload = json.loads(meta_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(payload, dict):
                continue
            defects = payload.get("defects")
            summary = ""
            if isinstance(defects, list):
                summary = "；".join(str(item) for item in defects[:3])
            items.append(
                {
                    "id": payload.get("id") or meta_path.name.removesuffix(".meta.json"),
                    "title": payload.get("title") or "",
                    "score": payload.get("score"),
                    "summary": summary,
                    "category": payload.get("category") or "",
                    "status": payload.get("status") or "PENDING_REVIEW",
                }
            )
    return {"ok": True, "count": len(items), "items": items}


def resolve_quarantine_downgrade(queue_id: str) -> dict[str, object]:
    if not _valid_queue_id(queue_id):
        return {"ok": False, "error": "队列 ID 无效"}
    root = _root()
    note_path, meta_path = _quarantine_paths(root, queue_id)
    if not note_path.is_file():
        return {"ok": False, "error": f"隔离队列中没有 {queue_id}"}
    text = read_text(note_path)
    if text is None:
        return {"ok": False, "error": f"无法读取隔离稿 {queue_id}"}
    downgraded = force_status(text, "downgraded")
    title = document_title(downgraded, queue_id)
    destination = _allocate(root / INBOX_PARTITION, f"{queue_id}-{_safe_stem(title)}")
    _write(destination, downgraded)
    note_path.unlink()
    if meta_path.is_file():
        meta_path.unlink()
    return {
        "ok": True,
        "status": "downgraded",
        "queue_id": queue_id,
        "path": relative_posix(root, destination),
        "meta_removed": True,
    }


def resolve_quarantine_revise(queue_id: str, revised_markdown: str) -> dict[str, object]:
    if not _valid_queue_id(queue_id):
        return {"ok": False, "error": "队列 ID 无效"}
    if not revised_markdown.strip():
        return {"ok": False, "error": "revised_markdown 为空"}
    root = _root()
    note_path, meta_path = _quarantine_paths(root, queue_id)
    if not note_path.is_file() and not meta_path.is_file():
        return {"ok": False, "error": f"隔离队列中没有 {queue_id}"}
    category = ""
    if meta_path.is_file():
        try:
            payload = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            payload = {}
        if isinstance(payload, dict) and isinstance(payload.get("category"), str):
            category = payload["category"]
    if category not in BUSINESS_PARTITIONS:
        category = BUSINESS_PARTITIONS[0]
    result = _route(root, category, revised_markdown, queue_id=queue_id, source_path="")
    if result.get("status") == "ACCEPTED":
        if note_path.is_file():
            note_path.unlink()
        if meta_path.is_file():
            meta_path.unlink()
        result["queue_id"] = queue_id
        result["quarantine_cleared"] = True
        result["ok"] = True
        return result
    if result.get("status") == "DUPLICATE":
        held = _quarantine(
            root,
            category,
            complete_frontmatter(revised_markdown, category=category),
            result,
            queue_id,
        )
        held["ok"] = True
        held["duplicate_of"] = result.get("duplicate_of")
        held["quarantine_cleared"] = False
        return held
    result["queue_id"] = queue_id
    result["quarantine_cleared"] = False
    result["ok"] = True
    return result
