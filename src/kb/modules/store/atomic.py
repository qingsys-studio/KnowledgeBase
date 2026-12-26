"""临时文件替换写入，并用 mtime 或内容哈希做乐观锁。"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

from kb.workspace import relative_posix, resolved_inside

PROTECTED_NAMES = frozenset(
    {"README.md", "PROFILE.md", "INDEX.md", "categories.yaml", "Dashboard.base"}
)
PROTECTED_PREFIXES = ("99-archive/", "00-clip-buffer/")


class ProtectedPathError(PermissionError):
    """普通入库不得覆盖受保护路径。"""


class ConflictError(FileExistsError):
    """mtime 或哈希与 expected 不一致。"""


def is_protected(root: Path, path: Path) -> bool:
    relative = relative_posix(root, path)
    name = path.name
    if name in PROTECTED_NAMES:
        return True
    return any(relative == prefix.rstrip("/") or relative.startswith(prefix) for prefix in PROTECTED_PREFIXES)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _hash_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def atomic_write(
    root: Path,
    path: Path,
    text: str,
    *,
    expected_mtime: float | None = None,
    expected_hash: str | None = None,
    allow_protected: bool = False,
) -> Path:
    root_resolved = root.resolve()
    target = resolved_inside(root_resolved, path)
    if target is None:
        raise ProtectedPathError(f"路径越出知识库: {path}")
    if not allow_protected and is_protected(root_resolved, target):
        raise ProtectedPathError(f"受保护路径不可被普通入库覆盖: {relative_posix(root_resolved, target)}")
    payload = text if text.endswith("\n") else text + "\n"
    data = payload.encode("utf-8")
    if target.exists():
        current = target.read_bytes()
        if expected_mtime is not None and abs(target.stat().st_mtime - expected_mtime) > 1e-6:
            raise ConflictError("expected_mtime 不匹配，拒绝覆盖")
        if expected_hash is not None and _hash_bytes(current) != expected_hash:
            raise ConflictError("内容哈希不匹配，拒绝覆盖")
    elif expected_mtime is not None or expected_hash is not None:
        raise ConflictError("目标不存在，但提供了乐观锁期望值")
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    try:
        tmp.write_bytes(data)
        os.replace(tmp, target)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
    return target
