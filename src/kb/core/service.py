"""所有适配器只能调用本模块，禁止直写磁盘 .md。"""

from __future__ import annotations

import hashlib
import re
from datetime import date, datetime, timedelta
from pathlib import Path

from kb.config import (
    ARCHIVE_PARTITION,
    CLIP_BUFFER,
    CONFIRMED_PARTITION,
    DAILY_PARTITIONS,
    PARTITIONS,
    IDEAS_PARTITION,
    LEGACY_PARTITIONS,
    MEMORY_DIR,
    MEMORY_FILES,
    MEMORY_SUBDIR,
    REVIEW_DEFAULT_DAYS,
    STALE_OPEN_DAYS,
    allow_index_write,
    kb_root,
    resolve_vault,
)
from kb.frontmatter import split_frontmatter
from kb.linter import lint_library
from kb.linter.ingest import assess_for_ingest, complete_imported_frontmatter, document_title
from kb.modules.convert import ConvertError, extract_markdown
from kb.modules.index import generate_index as rebuild_index
from kb.modules.policy.review import PolicyError, apply_review_policy
from kb.modules.policy.warnings import collect_soft_warnings
from kb.modules.search import TfidfSearchProvider
from kb.modules.secretary.scan import ScanFinding, format_scan, scan_due
from kb.modules.store import ConflictError, ProtectedPathError, atomic_write, is_protected
from kb.modules.taxonomy import TaxonomyError, load_taxonomy, register_category as taxonomy_register
from kb.modules.taxonomy import validate_pair
from kb.search import search_library
from kb.workspace import decode_text, iter_files, read_text, relative_posix, resolved_inside

_UNSAFE = re.compile(r'[<>:"/\\|?*#^\[\]\x00-\x1f]')
_STEM_MAX_CHARS = 80
_STEM_MAX_BYTES = 180
_STEM_SEPARATORS = ("——", "—", "·", "-", " ", "，", ",", "；", ";", "：", ":")
_STEM_OPENERS = {"（": "）", "(": ")", "【": "】", "「": "」", "『": "』", "“": "”"}
_STEM_TRAIL = "-_·—：:;.。． "
_RESERVED_STEMS = frozenset(
    {"CON", "PRN", "AUX", "NUL", *(f"COM{n}" for n in range(1, 10)), *(f"LPT{n}" for n in range(1, 10))}
)
_RETIRED = (
    "隔离队列已停用。请改用 secretary_scan 或 list_quarantine_queue 查看到期 review 与长期未动的 open 条目；"
    "不要把稿件写回已撤销的 _Quarantine 或 00-Inbox。"
)
_SEARCH = TfidfSearchProvider()


def _root(vault_path: str | None = None) -> Path:
    root = resolve_vault(vault_path) if vault_path else kb_root()
    if not root.is_dir():
        raise FileNotFoundError(f"知识库根目录不可用: {root}")
    return root.resolve()


def _inside(root: Path, relative: str) -> Path | None:
    normalized = relative.replace("\\", "/").strip().lstrip("/")
    if not normalized or ".." in normalized.split("/"):
        return None
    return resolved_inside(root, root / normalized)


def _stem_within_limits(text: str) -> bool:
    return len(text) <= _STEM_MAX_CHARS and len(text.encode("utf-8")) <= _STEM_MAX_BYTES


def _stem_prefix(text: str) -> str:
    chars: list[str] = []
    used = 0
    for char in text:
        encoded = char.encode("utf-8")
        if len(chars) + 1 > _STEM_MAX_CHARS or used + len(encoded) > _STEM_MAX_BYTES:
            break
        chars.append(char)
        used += len(encoded)
    return "".join(chars)


def _trim_stem_tail(text: str) -> str:
    return text.rstrip(_STEM_TRAIL).strip(".")


def _drop_unclosed_brackets(text: str) -> str:
    stack: list[tuple[int, str]] = []
    for index, char in enumerate(text):
        if char in _STEM_OPENERS:
            stack.append((index, char))
            continue
        if stack and char == _STEM_OPENERS[stack[-1][1]]:
            stack.pop()
    if not stack:
        return text
    return _trim_stem_tail(text[: stack[0][0]])


def _cut_stem(text: str) -> str:
    if _stem_within_limits(text):
        return text
    prefix = _stem_prefix(text)
    cut_at = -1
    for separator in _STEM_SEPARATORS:
        found = prefix.rfind(separator)
        if found > cut_at:
            cut_at = found
    if cut_at > 0:
        bounded = _trim_stem_tail(prefix[:cut_at])
        if bounded:
            return _drop_unclosed_brackets(bounded)
    return _drop_unclosed_brackets(_trim_stem_tail(prefix))


def _safe_stem(title: str) -> str:
    cleaned = _UNSAFE.sub("-", title or "").strip().strip(".")
    cleaned = re.sub(r"\s+", "-", cleaned)
    cleaned = cleaned.strip("-.")
    cleaned = _cut_stem(cleaned)
    cleaned = _trim_stem_tail(cleaned)
    if cleaned.upper() in _RESERVED_STEMS:
        cleaned = f"{cleaned}-note"
    return cleaned or "note"


def _candidate_path(directory: Path, stem: str) -> Path:
    candidate = directory / f"{stem}.md"
    if not candidate.exists():
        return candidate
    for number in range(2, 100):
        alternative = directory / f"{stem}-{number}.md"
        if not alternative.exists():
            return alternative
    raise OSError(f"无法分配文件名: {stem}")


def _allocate(directory: Path, stem: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    return _candidate_path(directory, stem)


def _preview_new_path(root: Path, nature: str, category: str, title: str) -> str:
    destination = _candidate_path(root / nature / category, _safe_stem(title))
    return f"{nature}/{category}/{destination.name}"


def _refresh_index(root: Path) -> bool:
    result = rebuild_index(root)
    return result.written


def _fail(message: str, **extra: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "ok": False,
        "accepted": False,
        "status": "ERROR",
        "written": False,
        "error": message,
    }
    payload.update(extra)
    return payload


def _nature_error(nature: str) -> dict[str, object] | None:
    if nature in DAILY_PARTITIONS:
        return None
    allowed = "、".join(DAILY_PARTITIONS)
    if nature in LEGACY_PARTITIONS:
        message = f"分区 {nature} 已撤销，不能写入。请改用：{allowed}"
    else:
        message = f"非法一级性质: {nature}。请改用：{allowed}"
    return _fail(message, category=nature, nature=nature)


def _pair_error(root: Path, nature: str, category: str) -> dict[str, object] | None:
    rejected = _nature_error(nature)
    if rejected is not None:
        return rejected
    if not category:
        return None
    try:
        table = load_taxonomy(root)
        validate_pair(table, nature, category)
    except TaxonomyError as exc:
        return _fail(str(exc), nature=nature, category=category)
    return None


def get_schema(vault_path: str | None = None) -> dict[str, object]:
    root = _root(vault_path)
    try:
        table = load_taxonomy(root)
    except TaxonomyError as exc:
        return _fail(str(exc))
    return {
        "ok": True,
        "version": table.version,
        "tie_breaker": table.tie_breaker,
        "natures": dict(table.natures),
        "categories": {
            key: {"label": item.label, "includes": item.includes, "excludes": item.excludes}
            for key, item in table.categories.items()
        },
    }


def recall(query: str, limit: int = 8, vault_path: str | None = None) -> dict[str, object]:
    root = _root(vault_path)
    hits = _SEARCH.search(root, query, limit=max(1, min(limit, 20)))
    grouped = {name: [] for name in DAILY_PARTITIONS}
    for hit in hits:
        bucket = grouped.get(hit.partition, None)
        if bucket is None:
            continue
        bucket.append({"path": hit.path, "score": round(hit.score, 4), "snippet": hit.snippet})
    return {
        "ok": True,
        "query": query,
        "count": len(hits),
        "layers": grouped,
        "hits": [{"path": hit.path, "score": round(hit.score, 4), "snippet": hit.snippet} for hit in hits],
        "next": "按 01-confirmed → 02-ideas → 03-clips 分层阅读；采集只作外部参考。",
    }


def search_knowledge(
    query: str,
    limit: int = 20,
    vault_path: str | None = None,
) -> dict[str, object]:
    root = _root(vault_path)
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
        "next": "用 read_knowledge 按 path 读取原文；全局索引路径是 INDEX.md。99-archive 与 00-clip-buffer 默认不进日常检索。",
    }


def read_knowledge(path: str, vault_path: str | None = None) -> dict[str, object]:
    root = _root(vault_path)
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


def _prepare_text(
    root: Path,
    nature: str,
    category: str,
    raw_markdown: str,
    *,
    file_path: str = "",
    source_path: str = "",
    review: str | None = None,
    is_new: bool = True,
    today: date | None = None,
) -> tuple[str, str, list[str]]:
    chosen = file_path.strip() or source_path.strip()
    origin = ""
    if raw_markdown.strip():
        text = raw_markdown
    else:
        if not chosen:
            raise ConvertError("需要 raw_markdown、file_path 或 source_path")
        path = Path(chosen)
        if not path.is_file():
            located = _inside(root, chosen)
            if located is None or not located.is_file():
                raise ConvertError(f"校验失败：找不到文件 {chosen}")
            path = located
        text = extract_markdown(path)
        origin = str(path.resolve())
        if path.suffix.lower() != ".md":
            text = complete_imported_frontmatter(text, category=nature, source_name=path.name)
    prepared = apply_review_policy(
        text,
        nature=nature,
        requested_review=review,
        today=today,
        is_new=is_new,
    )
    warnings = collect_soft_warnings(prepared, nature=nature, category=category)
    return prepared, origin, warnings


def prepare_distill(
    nature: str,
    category: str,
    raw_markdown: str = "",
    source_path: str = "",
    file_path: str = "",
    review: str | None = None,
    vault_path: str | None = None,
    today: date | None = None,
) -> dict[str, object]:
    root = _root(vault_path)
    rejected = _pair_error(root, nature.strip(), category.strip())
    if rejected is not None:
        return rejected
    try:
        prepared, origin, warnings = _prepare_text(
            root,
            nature.strip(),
            category.strip(),
            raw_markdown,
            file_path=file_path,
            source_path=source_path,
            review=review,
            is_new=True,
            today=today,
        )
    except (FileNotFoundError, PolicyError, ConvertError, ValueError) as exc:
        return _fail(str(exc), nature=nature, category=category)
    report = assess_for_ingest(prepared, root)
    result = report.as_dict()
    result.update(
        {
            "ok": report.status != "ERROR",
            "written": False,
            "nature": nature.strip(),
            "category": category.strip(),
            "source_path": origin,
            "warnings": warnings,
            "prepared_markdown": prepared,
        }
    )
    if report.status == "ACCEPTED":
        result["path"] = _preview_new_path(root, nature.strip(), category.strip(), report.title)
    return result


def commit_distill(
    nature: str,
    category: str,
    raw_markdown: str = "",
    source_path: str = "",
    file_path: str = "",
    review: str | None = None,
    target_path: str = "",
    expected_mtime: float | None = None,
    expected_hash: str | None = None,
    vault_path: str | None = None,
    today: date | None = None,
) -> dict[str, object]:
    root = _root(vault_path)
    nature_key = nature.strip()
    category_key = category.strip()
    rejected = _pair_error(root, nature_key, category_key)
    if rejected is not None:
        return rejected
    if not category_key:
        return _fail("commit_distill 需要二级分类", nature=nature_key)
    existing = _inside(root, target_path) if target_path.strip() else None
    is_new = existing is None or not existing.is_file()
    try:
        prepared, origin, warnings = _prepare_text(
            root,
            nature_key,
            category_key,
            raw_markdown,
            file_path=file_path,
            source_path=source_path,
            review=review,
            is_new=is_new,
            today=today,
        )
    except (FileNotFoundError, PolicyError, ConvertError, ValueError) as exc:
        return _fail(str(exc), nature=nature_key, category=category_key)
    report = assess_for_ingest(prepared, root)
    result = report.as_dict()
    result.update(
        {
            "ok": report.status != "ERROR",
            "nature": nature_key,
            "category": category_key,
            "source_path": origin,
            "allow_index_write": allow_index_write(),
            "warnings": warnings,
        }
    )
    if report.status == "ERROR":
        result["written"] = False
        result["error"] = "；".join(report.hard_failures) or "入库失败"
        return result
    relative_existing = relative_posix(root, existing) if existing is not None and existing.is_file() else ""
    if report.status == "MERGE_CANDIDATE" and report.duplicate_of != relative_existing:
        result["written"] = False
        result["index_written"] = False
        result["next"] = "先 read_knowledge 读取 duplicate_of，合并更新同主题文件，不要另起重复稿。"
        return result
    destination = existing if existing is not None and existing.is_file() else _allocate(
        root / nature_key / category_key, _safe_stem(report.title)
    )
    try:
        atomic_write(
            root,
            destination,
            prepared,
            expected_mtime=expected_mtime,
            expected_hash=expected_hash,
        )
    except ProtectedPathError as exc:
        return _fail(str(exc), nature=nature_key, category=category_key)
    except ConflictError as exc:
        return {
            "ok": False,
            "accepted": False,
            "status": "CONFLICT",
            "written": False,
            "error": str(exc),
            "nature": nature_key,
            "category": category_key,
        }
    written = _refresh_index(root)
    result.update(
        {
            "ok": True,
            "written": True,
            "path": relative_posix(root, destination),
            "index_written": written,
            "index_target": "INDEX.md",
        }
    )
    return result


def ingest_document(
    category: str,
    raw_markdown: str = "",
    source_path: str = "",
    file_path: str = "",
    vault_path: str | None = None,
    today: date | None = None,
) -> dict[str, object]:
    root = _root(vault_path)
    nature = category.strip()
    rejected = _nature_error(nature)
    if rejected is not None:
        return rejected
    try:
        prepared, origin, warnings = _prepare_text(
            root,
            nature,
            "",
            raw_markdown,
            file_path=file_path,
            source_path=source_path,
            today=today,
            is_new=True,
        )
    except (FileNotFoundError, PolicyError, ConvertError, ValueError) as exc:
        return _fail(str(exc), category=nature)
    report = assess_for_ingest(prepared, root)
    result = report.as_dict()
    result.update(
        {
            "ok": report.status != "ERROR",
            "category": nature,
            "source_path": origin,
            "allow_index_write": allow_index_write(),
            "warnings": warnings,
        }
    )
    if report.status == "ERROR":
        result["written"] = False
        result["error"] = "；".join(report.hard_failures) or "入库失败"
        return result
    if report.status == "MERGE_CANDIDATE":
        result["written"] = False
        result["index_written"] = False
        result["next"] = "先 read_knowledge 读取 duplicate_of，合并更新同主题文件，不要另起重复稿。"
        return result
    destination = _allocate(root / nature, _safe_stem(report.title))
    try:
        atomic_write(root, destination, prepared)
    except ProtectedPathError as exc:
        return _fail(str(exc), category=nature)
    except ConflictError as exc:
        return _fail(str(exc), category=nature, status="CONFLICT")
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


def secretary_scan(vault_path: str | None = None, today: date | None = None) -> dict[str, object]:
    root = _root(vault_path)
    findings = scan_due(root, today=today)
    items = [
        {"kind": item.kind, "path": item.path, "detail": item.detail, "id": item.path}
        for item in findings
    ]
    return {
        "ok": True,
        "count": len(items),
        "items": items,
        "text": format_scan(findings),
        "note": "只建议，不自动改状态或归档。",
    }


def list_quarantine_queue(vault_path: str | None = None) -> dict[str, object]:
    scan = secretary_scan(vault_path)
    items: list[dict[str, object]] = []
    for item in scan["items"]:
        if not isinstance(item, dict):
            continue
        kind = str(item.get("kind") or "")
        if kind not in {"due_review", "stale_open"}:
            continue
        path = str(item.get("path") or "")
        items.append(
            {
                "id": path,
                "title": Path(path).stem,
                "path": path,
                "summary": str(item.get("detail") or ""),
                "status": "OPEN_REVIEW",
                "category": path.split("/", 1)[0],
            }
        )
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


def register_category(
    key: str,
    label: str,
    includes: str,
    excludes: str,
    vault_path: str | None = None,
) -> dict[str, object]:
    root = _root(vault_path)
    try:
        table = taxonomy_register(root, key, label, includes, excludes)
    except TaxonomyError as exc:
        return _fail(str(exc))
    return {
        "ok": True,
        "key": key,
        "categories": list(table.category_keys),
        "synced_natures": list(DAILY_PARTITIONS),
    }


def _find_memory_file(root: Path, name: str) -> Path | None:
    preferred = root / CONFIRMED_PARTITION / MEMORY_SUBDIR / name
    if preferred.is_file():
        return preferred
    confirmed = root / CONFIRMED_PARTITION
    if not confirmed.is_dir():
        return None
    matches = sorted(path for path in confirmed.rglob(name) if path.is_file())
    return matches[0] if matches else None


def get_memory_context(vault_path: str | None = None) -> dict[str, object]:
    root = _root(vault_path)
    files: list[dict[str, object]] = []
    for name in MEMORY_FILES:
        path = _find_memory_file(root, name)
        if path is None:
            files.append(
                {
                    "name": name,
                    "relative_path": f"{CONFIRMED_PARTITION}/{MEMORY_SUBDIR}/{name}",
                    "exists": False,
                    "bytes": 0,
                    "sha256": None,
                    "content": None,
                }
            )
            continue
        data = path.read_bytes()
        text = decode_text(data)
        files.append(
            {
                "name": name,
                "relative_path": relative_posix(root, path),
                "exists": True,
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "content": text if text is not None else "",
            }
        )
    return {"directory": f"{MEMORY_DIR}/{MEMORY_SUBDIR}", "files": files}


_BUFFER_HEAD_BYTES = 16384
_BUFFER_FM_READ_KEYS = ("title", "source", "author", "published", "created", "description", "tags")
_BASE64_IMAGE = re.compile(r"data:image/[A-Za-z0-9.+-]+;base64,[A-Za-z0-9+/=\s]+", re.IGNORECASE)
_INLINE_SVG = re.compile(r"<svg\b[^>]*>.*?</svg>", re.IGNORECASE | re.DOTALL)
_MULTI_BLANK = re.compile(r"\n{3,}")


def _clamp_bound(value: int, lower: int, upper: int) -> int:
    return max(lower, min(int(value), upper))


def _modified_at(path: Path) -> str:
    return datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")


def _decode_utf8(data: bytes) -> str:
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    return data.decode("utf-8", errors="replace")


def _frontmatter_value(data: dict, key: str) -> object:
    if key not in data:
        return None
    value = data[key]
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    if isinstance(value, date):
        return value.isoformat()
    return value


def _buffer_root(vault_path: str | None = None) -> tuple[Path, Path] | dict[str, object]:
    root = _root(vault_path)
    buffer = root / CLIP_BUFFER
    if not buffer.is_dir():
        return {
            "ok": False,
            "error": "缓冲夹 00-clip-buffer 不存在，无法读取剪藏文件。",
        }
    return root, buffer.resolve()


def _read_buffer_head(path: Path) -> str:
    with path.open("rb") as handle:
        return _decode_utf8(handle.read(_BUFFER_HEAD_BYTES))


def _list_frontmatter(path: Path) -> tuple[object, object]:
    parsed = split_frontmatter(_read_buffer_head(path))
    data = parsed.data if parsed.present and not parsed.invalid else {}
    return _frontmatter_value(data, "title"), _frontmatter_value(data, "source")


def _clean_buffer_body(body: str) -> tuple[str, dict[str, int]]:
    images = _BASE64_IMAGE.findall(body)
    without_images = _BASE64_IMAGE.sub("[已省略内联图片]", body)
    svgs = _INLINE_SVG.findall(without_images)
    without_svgs = _INLINE_SVG.sub("[已省略内嵌 SVG]", without_images)
    cleaned = _MULTI_BLANK.sub("\n\n", without_svgs)
    return cleaned, {
        "omitted_base64_images": len(images),
        "omitted_svgs": len(svgs),
    }


def _buffer_filename_error(filename: str) -> str | None:
    if filename is None or not str(filename).strip():
        return "文件名不能为空。"
    name = str(filename)
    if "\0" in name:
        return "文件名包含非法空字符。"
    if "/" in name or "\\" in name:
        return "文件名必须是纯文件名，不能包含路径分隔符。"
    if ".." in name:
        return "文件名不能包含 '..'。"
    candidate = Path(name)
    if candidate.is_absolute() or bool(candidate.drive) or name.startswith("\\\\"):
        return "文件名不能是绝对路径。"
    if name.lower() == "readme.md":
        return "不能读取缓冲夹中的 README.md。"
    if not name.lower().endswith(".md"):
        return "只能读取缓冲夹中的 .md 文件。"
    return None


def list_buffer(limit: int = 20, vault_path: str | None = None) -> dict[str, object]:
    located = _buffer_root(vault_path)
    if isinstance(located, dict):
        return located
    _root_path, buffer = located
    limit = _clamp_bound(limit, 1, 50)
    entries: list[tuple[float, str, Path]] = []
    for path in buffer.iterdir():
        name = path.name
        if name.startswith(".") or name.lower() == "readme.md":
            continue
        if path.suffix.lower() != ".md":
            continue
        resolved = resolved_inside(buffer, path)
        if resolved is None or not resolved.is_file():
            continue
        if resolved.suffix.lower() != ".md" or resolved.name.lower() == "readme.md":
            continue
        entries.append((resolved.stat().st_mtime, resolved.name, resolved))
    entries.sort(key=lambda item: (item[0], item[1]), reverse=True)
    truncated = len(entries) > limit
    files: list[dict[str, object]] = []
    for _mtime, _name, path in entries[:limit]:
        title, source = _list_frontmatter(path)
        files.append(
            {
                "filename": path.name,
                "size_bytes": path.stat().st_size,
                "modified_at": _modified_at(path),
                "title": title,
                "source": source,
            }
        )
    return {
        "ok": True,
        "count": len(files),
        "truncated": truncated,
        "files": files,
    }


def read_buffer(
    filename: str,
    max_chars: int = 12000,
    offset: int = 0,
    vault_path: str | None = None,
) -> dict[str, object]:
    rejected = _buffer_filename_error(filename)
    if rejected is not None:
        return {"ok": False, "error": rejected}
    if int(offset) < 0:
        return {"ok": False, "error": "offset 必须大于等于 0。"}
    located = _buffer_root(vault_path)
    if isinstance(located, dict):
        return located
    _root_path, buffer = located
    target = buffer / str(filename)
    resolved = resolved_inside(buffer, target)
    if resolved is None:
        return {"ok": False, "error": f"文件越出缓冲夹 00-clip-buffer: {filename}"}
    if not resolved.is_file():
        return {"ok": False, "error": f"缓冲夹中找不到文件: {filename}"}
    if resolved.suffix.lower() != ".md" or resolved.name.lower() == "readme.md":
        return {"ok": False, "error": "只能读取缓冲夹中的非 README Markdown 文件。"}
    payload = _read_markdown_slice(resolved, max_chars, offset)
    payload.update({"ok": True, "filename": resolved.name})
    return payload


_NOTE_ROOT_FILES = frozenset({"index.md", "profile.md", "readme.md"})
_NOTE_PARTITIONS = frozenset(PARTITIONS)


def _read_markdown_slice(path: Path, max_chars: int, offset: int) -> dict[str, object]:
    text = _decode_utf8(path.read_bytes())
    parsed = split_frontmatter(text)
    data = parsed.data if parsed.present and not parsed.invalid else {}
    body, cleaned_stats = _clean_buffer_body(parsed.body)
    max_chars = _clamp_bound(max_chars, 500, 30000)
    start = int(offset)
    sliced = body[start : start + max_chars]
    total_chars = len(body)
    truncated = start + len(sliced) < total_chars
    return {
        "size_bytes": path.stat().st_size,
        "modified_at": _modified_at(path),
        "frontmatter": {key: _frontmatter_value(data, key) for key in _BUFFER_FM_READ_KEYS},
        "body": sliced,
        "total_chars": total_chars,
        "offset": start,
        "returned_chars": len(sliced),
        "truncated": truncated,
        "next_offset": (start + len(sliced)) if truncated else None,
        "cleaned_stats": cleaned_stats,
    }


def _note_path_error(path: str) -> str | None:
    if path is None or not str(path).strip():
        return "路径不能为空。"
    raw = str(path)
    if "\0" in raw:
        return "路径包含非法空字符。"
    normalized = raw.replace("\\", "/").strip()
    candidate = Path(raw)
    if (
        candidate.is_absolute()
        or bool(candidate.drive)
        or normalized.startswith("/")
        or raw.startswith("\\\\")
    ):
        return "路径不能是绝对路径。"
    parts = [part for part in normalized.split("/") if part not in ("", ".")]
    if not parts:
        return "路径不能为空。"
    if any(part == ".." for part in parts):
        return "路径不能包含 '..'。"
    if any(part.startswith(".") for part in parts):
        return "不能读取隐藏文件或目录。"
    if parts[0] == CLIP_BUFFER:
        return "00-clip-buffer 中的剪藏请改用 read_buffer 读取。"
    if parts[-1].lower() == "categories.yaml":
        return "不能读取 categories.yaml。"
    if not parts[-1].lower().endswith(".md"):
        return "只能读取 Markdown 文件。"
    if len(parts) == 1:
        if parts[0].lower() not in _NOTE_ROOT_FILES:
            return "根目录只允许读取 INDEX.md、PROFILE.md 或 README.md。"
        return None
    if parts[0] not in _NOTE_PARTITIONS:
        return "只能读取 01-confirmed、02-ideas、03-clips、99-archive 下的笔记，或根目录 INDEX.md、PROFILE.md、README.md。"
    return None


def read_note(
    path: str,
    max_chars: int = 12000,
    offset: int = 0,
    vault_path: str | None = None,
) -> dict[str, object]:
    rejected = _note_path_error(path)
    if rejected is not None:
        return {"ok": False, "error": rejected}
    if int(offset) < 0:
        return {"ok": False, "error": "offset 必须大于等于 0。"}
    root = _root(vault_path)
    normalized = str(path).replace("\\", "/").strip()
    target = root / Path(*[part for part in normalized.split("/") if part not in ("", ".")])
    resolved = resolved_inside(root, target)
    if resolved is None:
        return {"ok": False, "error": f"路径越出知识库: {path}"}
    relative = relative_posix(root, resolved)
    relocated = _note_path_error(relative)
    if relocated is not None:
        return {"ok": False, "error": relocated}
    if not resolved.is_file():
        return {"ok": False, "error": f"笔记不存在: {relative}"}
    payload = _read_markdown_slice(resolved, max_chars, offset)
    payload.update({"ok": True, "path": relative})
    return payload


def build_index(vault_path: str | None = None) -> dict[str, object]:
    root = _root(vault_path)
    result = rebuild_index(root)
    return {
        "written": result.written,
        "path": result.target,
        "allow_index_write": allow_index_write(),
        "markdown": result.markdown,
    }


def lint(vault_path: str | None = None) -> dict[str, object]:
    report = lint_library(_root(vault_path))
    return {
        "scanned_files": report.scanned_files,
        "error_count": len(report.errors),
        "warning_count": len(report.warnings),
        "errors": [item.as_dict() for item in report.errors],
        "warnings": [item.as_dict() for item in report.warnings],
    }


def secretary_check_due_text(vault_path: str | None = None, today: date | None = None) -> str:
    return str(secretary_scan(vault_path, today=today)["text"])
