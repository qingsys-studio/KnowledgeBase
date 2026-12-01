"""只读遍历知识库。解析后的路径必须仍落在根目录内。"""

from __future__ import annotations

from pathlib import Path


def resolved_inside(root: Path, path: Path) -> Path | None:
    root_resolved = root.resolve()
    try:
        candidate = path.resolve()
        candidate.relative_to(root_resolved)
    except (OSError, ValueError):
        return None
    return candidate


def iter_files(root: Path):
    """深度优先遍历根目录内的普通文件，跳过隐藏目录与隐藏文件。"""
    root_resolved = root.resolve()
    if not root_resolved.is_dir():
        return
    for dirpath, dirnames, filenames in os_walk(root_resolved):
        dirnames[:] = sorted(name for name in dirnames if not name.startswith("."))
        for name in sorted(filenames):
            if name.startswith("."):
                continue
            candidate = resolved_inside(root_resolved, Path(dirpath) / name)
            if candidate is not None and candidate.is_file():
                yield candidate


def os_walk(root: Path):
    import os

    yield from os.walk(root)


def looks_binary(sample: bytes) -> bool:
    return b"\x00" in sample


def decode_text(data: bytes) -> str | None:
    if looks_binary(data[:8192]):
        return None
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return None


def read_text(path: Path) -> str | None:
    try:
        return decode_text(path.read_bytes())
    except OSError:
        return None


def read_text_head(path: Path, limit: int = 16384) -> str | None:
    try:
        with path.open("rb") as handle:
            return decode_text(handle.read(limit))
    except OSError:
        return None


def relative_posix(root: Path, path: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()
