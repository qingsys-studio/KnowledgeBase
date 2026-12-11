"""运行配置。知识库根目录与索引写盘开关只从环境变量读取。"""

from __future__ import annotations

import os
from pathlib import Path

INBOX_PARTITION = "00-Inbox"
BUSINESS_PARTITIONS: tuple[str, ...] = (
    "00-Memory-Context",
    "01-Architecture-SOP",
    "02-OpenSource-Radar",
    "03-Project-Archives",
    "04-Career-Commercial",
)
LEGACY_PARTITIONS: tuple[str, ...] = ("90-Legacy-Reading", "_templates")
PARTITIONS: tuple[str, ...] = (INBOX_PARTITION, *BUSINESS_PARTITIONS, *LEGACY_PARTITIONS)

QUARANTINE_PARTITION = "_Quarantine"
ARCHIVE_PARTITION = "_Archive"
INDEX_EXCLUDED = frozenset({QUARANTINE_PARTITION, ARCHIVE_PARTITION})

FRONTMATTER_PARTITIONS = frozenset(BUSINESS_PARTITIONS)
FRONTMATTER_EXEMPT = frozenset({*LEGACY_PARTITIONS, *INDEX_EXCLUDED})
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
