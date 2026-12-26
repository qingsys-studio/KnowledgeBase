"""原子写与受保护路径。"""

from __future__ import annotations

from .atomic import (
    ConflictError,
    ProtectedPathError,
    atomic_write,
    is_protected,
    read_text,
)

__all__ = [
    "ConflictError",
    "ProtectedPathError",
    "atomic_write",
    "is_protected",
    "read_text",
]
