"""兼容旧导入：实际实现在 modules.index。"""

from kb.modules.index.build import (
    IndexDocument,
    IndexResult,
    collect_documents,
    extract_title,
    generate_index,
    render_index,
)

__all__ = [
    "IndexDocument",
    "IndexResult",
    "collect_documents",
    "extract_title",
    "generate_index",
    "render_index",
]
