"""运行配置。知识库根目录与索引写盘开关只从环境变量读取。"""

from __future__ import annotations

import os
from pathlib import Path

PARTITIONS: tuple[str, ...] = (
    "00-Memory-Context",
    "01-Architecture-SOP",
    "02-OpenSource-Radar",
    "03-Project-Archives",
    "04-Career-Commercial",
    "90-Legacy-Reading",
    "_templates",
)

FRONTMATTER_PARTITIONS = frozenset(PARTITIONS[:5])
FRONTMATTER_EXEMPT = frozenset({"90-Legacy-Reading", "_templates"})
FRONTMATTER_FIELDS = ("title", "category", "status", "updated", "tags")

MEMORY_DIR = "00-Memory-Context"
MEMORY_FILES = (
    "local-infra-topology.md",
    "port-registry.md",
    "engineering-redlines.md",
)

TEXT_SUFFIXES = frozenset({".md", ".txt"})
MAX_SEARCH_BYTES = 10 * 1024 * 1024


def kb_root() -> Path:
    return Path(os.environ.get("KB_ROOT", "/knowledge"))


def allow_index_write() -> bool:
    return os.environ.get("KB_ALLOW_INDEX_WRITE", "0").strip() == "1"
