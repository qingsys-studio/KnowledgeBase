"""兼容旧导入。真实实现在 kb.core.service。"""

from kb.core.service import (
    ingest_document,
    list_quarantine_queue,
    read_knowledge,
    resolve_quarantine_downgrade,
    resolve_quarantine_revise,
    search_knowledge,
)

__all__ = [
    "ingest_document",
    "list_quarantine_queue",
    "read_knowledge",
    "resolve_quarantine_downgrade",
    "resolve_quarantine_revise",
    "search_knowledge",
]
