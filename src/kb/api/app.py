"""只读 HTTP 接口。不提供页面，也不在写开关关闭时落盘。"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from urllib.parse import unquote

from fastapi import FastAPI, HTTPException, Query

from kb import __version__
from kb.config import (
    MAX_SEARCH_BYTES,
    MEMORY_DIR,
    MEMORY_FILES,
    TEXT_SUFFIXES,
    allow_index_write,
    kb_root,
)
from kb.indexer import generate_index
from kb.linter import lint_library
from kb.search import search_library
from kb.workspace import decode_text, looks_binary, relative_posix

app = FastAPI(title="024-KnowledgeBase", version=__version__)

_DRIVE = re.compile(r"^[A-Za-z]:")


def require_root() -> Path:
    root = kb_root()
    if not root.is_dir():
        raise HTTPException(status_code=503, detail=f"知识库根目录不可用: {root}")
    return root


def resolve_note_path(root: Path, note_path: str) -> Path:
    """只接受根目录内的相对路径，拒绝绝对路径与 `..`。"""
    normalized = unquote(note_path or "").replace("\\", "/").strip()
    if not normalized or "\x00" in normalized:
        raise HTTPException(status_code=400, detail="path traversal rejected")
    if normalized.startswith(("/", "\\")) or _DRIVE.match(normalized):
        raise HTTPException(status_code=400, detail="path traversal rejected")
    parts: list[str] = []
    for part in normalized.split("/"):
        if part in ("", "."):
            continue
        if part == ".." or _DRIVE.match(part) or part.startswith("\\") or "\x00" in part:
            raise HTTPException(status_code=400, detail="path traversal rejected")
        parts.append(part)
    if not parts:
        raise HTTPException(status_code=400, detail="path traversal rejected")
    root_resolved = root.resolve()
    candidate = root_resolved.joinpath(*parts)
    try:
        resolved = candidate.resolve()
        resolved.relative_to(root_resolved)
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="path traversal rejected") from exc
    if resolved.suffix.lower() not in TEXT_SUFFIXES:
        raise HTTPException(status_code=415, detail="unsupported note type")
    if not resolved.is_file():
        raise HTTPException(status_code=404, detail="note not found")
    return resolved


@app.get("/api/health")
def health() -> dict[str, object]:
    root = kb_root()
    exists = root.is_dir()
    return {
        "status": "ok" if exists else "degraded",
        "service": "knowledge-base",
        "version": __version__,
        "kb_root": str(root),
        "kb_root_exists": exists,
        "allow_index_write": allow_index_write(),
    }


@app.post("/api/index")
def build_index() -> dict[str, object]:
    root = require_root()
    try:
        result = generate_index(root)
    except OSError as exc:
        raise HTTPException(status_code=403, detail=f"索引未写入: {exc}") from exc
    return {
        "written": result.written,
        "path": result.target,
        "allow_index_write": allow_index_write(),
        "markdown": result.markdown,
    }


@app.get("/api/lint")
def lint() -> dict[str, object]:
    report = lint_library(require_root())
    return {
        "scanned_files": report.scanned_files,
        "error_count": len(report.errors),
        "warning_count": len(report.warnings),
        "errors": [item.as_dict() for item in report.errors],
        "warnings": [item.as_dict() for item in report.warnings],
    }


@app.get("/api/search")
def search(q: str = Query(...), limit: int = Query(20)) -> dict[str, object]:
    if not q.strip():
        raise HTTPException(status_code=400, detail="query is empty")
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=400, detail="limit out of range")
    return search_library(require_root(), q, limit)


@app.get("/api/notes/{note_path:path}")
def read_note(note_path: str) -> dict[str, object]:
    root = require_root()
    path = resolve_note_path(root, note_path)
    try:
        size = path.stat().st_size
        if size > MAX_SEARCH_BYTES:
            raise HTTPException(status_code=413, detail="note exceeds 10MB")
        data = path.read_bytes()
    except OSError as exc:
        raise HTTPException(status_code=404, detail="note not found") from exc
    if looks_binary(data[:8192]):
        raise HTTPException(status_code=415, detail="binary note rejected")
    text = decode_text(data)
    if text is None:
        raise HTTPException(status_code=415, detail="undecodable note")
    return {"path": relative_posix(root, path), "content": text}


@app.get("/api/memory-context")
def memory_context() -> dict[str, object]:
    root = require_root().resolve()
    files: list[dict[str, object]] = []
    for name in MEMORY_FILES:
        relative = f"{MEMORY_DIR}/{name}"
        path = (root / MEMORY_DIR / name).resolve()
        try:
            path.relative_to(root)
        except ValueError:
            files.append(_missing_memory(name, relative))
            continue
        if not path.is_file():
            files.append(_missing_memory(name, relative))
            continue
        try:
            data = path.read_bytes()
        except OSError:
            files.append(_missing_memory(name, relative))
            continue
        text = decode_text(data)
        files.append(
            {
                "name": name,
                "relative_path": relative,
                "exists": True,
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "content": text if text is not None else "",
            }
        )
    return {"directory": MEMORY_DIR, "files": files}


def _missing_memory(name: str, relative: str) -> dict[str, object]:
    return {
        "name": name,
        "relative_path": relative,
        "exists": False,
        "bytes": 0,
        "sha256": None,
        "content": None,
    }
