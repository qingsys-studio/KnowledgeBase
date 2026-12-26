"""只读 HTTP 接口。业务一律走 core.service。"""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote

from fastapi import FastAPI, HTTPException, Query

from kb import __version__
from kb.config import TEXT_SUFFIXES, allow_index_write, kb_root
from kb.core import service
from kb.workspace import relative_posix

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
    require_root()
    try:
        return service.build_index()
    except OSError as exc:
        raise HTTPException(status_code=403, detail=f"索引未写入: {exc}") from exc


@app.get("/api/lint")
def lint() -> dict[str, object]:
    require_root()
    return service.lint()


@app.get("/api/search")
def search(q: str = Query(...), limit: int = Query(20)) -> dict[str, object]:
    if not q.strip():
        raise HTTPException(status_code=400, detail="query is empty")
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=400, detail="limit out of range")
    return service.search_knowledge(q, limit)


@app.get("/api/notes/{note_path:path}")
def read_note(note_path: str) -> dict[str, object]:
    root = require_root()
    path = resolve_note_path(root, note_path)
    loaded = service.read_knowledge(relative_posix(root, path))
    if not loaded.get("ok"):
        raise HTTPException(status_code=404, detail=str(loaded.get("error") or "note not found"))
    return {"path": loaded["path"], "content": loaded["content"]}


@app.get("/api/memory-context")
def memory_context() -> dict[str, object]:
    require_root()
    return service.get_memory_context()
