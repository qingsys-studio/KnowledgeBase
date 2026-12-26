"""运行配置。知识库根目录与索引写盘开关只从环境变量读取。"""

from __future__ import annotations

import os
from pathlib import Path

CONFIRMED_PARTITION = "01-confirmed"
IDEAS_PARTITION = "02-ideas"
CLIPS_PARTITION = "03-clips"
ARCHIVE_PARTITION = "99-archive"

DAILY_PARTITIONS: tuple[str, ...] = (
    CONFIRMED_PARTITION,
    IDEAS_PARTITION,
    CLIPS_PARTITION,
)
BUSINESS_PARTITIONS = DAILY_PARTITIONS
PARTITIONS: tuple[str, ...] = (*DAILY_PARTITIONS, ARCHIVE_PARTITION)
INDEX_ORDER: tuple[str, ...] = (*DAILY_PARTITIONS, "根目录", ARCHIVE_PARTITION)

INDEX_EXCLUDED: frozenset[str] = frozenset()
SEARCH_DEFAULT_EXCLUDED: frozenset[str] = frozenset({ARCHIVE_PARTITION})
MERGE_SCAN_PARTITIONS = frozenset(DAILY_PARTITIONS)

FRONTMATTER_PARTITIONS = frozenset(DAILY_PARTITIONS)
FRONTMATTER_EXEMPT = frozenset({ARCHIVE_PARTITION})
FRONTMATTER_FIELDS = ("updated", "state")
VALID_STATES = frozenset({"open", "settled", "parked", "done"})
DEFAULT_STATE = {
    CONFIRMED_PARTITION: "settled",
    IDEAS_PARTITION: "open",
    CLIPS_PARTITION: "settled",
}

LEGACY_PARTITIONS = frozenset(
    {
        "00-Inbox",
        "00-Memory-Context",
        "01-Architecture-SOP",
        "02-OpenSource-Radar",
        "03-Project-Archives",
        "04-Career-Commercial",
        "90-Legacy-Reading",
        "_templates",
        "_Quarantine",
        "_Archive",
    }
)

MEMORY_DIR = CONFIRMED_PARTITION
MEMORY_FILES = (
    "local-infra-topology.md",
    "port-registry.md",
    "engineering-redlines.md",
)

DUPLICATE_THRESHOLD = 0.80
STALE_OPEN_DAYS = 14
REVIEW_DEFAULT_DAYS = 14

TEXT_SUFFIXES = frozenset({".md", ".txt"})
MAX_SEARCH_BYTES = 10 * 1024 * 1024


def kb_root() -> Path:
    return Path(os.environ.get("KB_ROOT", "/knowledge"))


def allow_index_write() -> bool:
    return os.environ.get("KB_ALLOW_INDEX_WRITE", "0").strip() == "1"
