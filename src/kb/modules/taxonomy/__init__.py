"""加载 categories.yaml，校验 (nature, category)，三处同步建夹。"""

from __future__ import annotations

from .schema import (
    CATEGORY_KEY_RE,
    Taxonomy,
    TaxonomyError,
    category_readme,
    ensure_matrix,
    load_taxonomy,
    nature_readme,
    register_category,
    validate_pair,
    write_clip_buffer_readme,
)

__all__ = [
    "CATEGORY_KEY_RE",
    "Taxonomy",
    "TaxonomyError",
    "category_readme",
    "ensure_matrix",
    "load_taxonomy",
    "nature_readme",
    "register_category",
    "validate_pair",
    "write_clip_buffer_readme",
]
