"""兼容旧导入。"""

from kb.adapters.http.app import app, require_root, resolve_note_path

__all__ = ["app", "require_root", "resolve_note_path"]
