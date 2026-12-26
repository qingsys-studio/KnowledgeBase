"""运行配置。知识库根目录与索引写盘开关只从环境变量读取。"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

CONFIRMED_PARTITION = "01-confirmed"
IDEAS_PARTITION = "02-ideas"
CLIPS_PARTITION = "03-clips"
ARCHIVE_PARTITION = "99-archive"
CLIP_BUFFER = "00-clip-buffer"
NATURES = (CONFIRMED_PARTITION, IDEAS_PARTITION, CLIPS_PARTITION)

DAILY_PARTITIONS: tuple[str, ...] = (
    CONFIRMED_PARTITION,
    IDEAS_PARTITION,
    CLIPS_PARTITION,
)
BUSINESS_PARTITIONS = DAILY_PARTITIONS
PARTITIONS: tuple[str, ...] = (*DAILY_PARTITIONS, ARCHIVE_PARTITION)
INDEX_ORDER: tuple[str, ...] = (*DAILY_PARTITIONS, "根目录", ARCHIVE_PARTITION)

INDEX_EXCLUDED: frozenset[str] = frozenset()
SEARCH_DEFAULT_EXCLUDED: frozenset[str] = frozenset({ARCHIVE_PARTITION, CLIP_BUFFER})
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
MEMORY_SUBDIR = "standards"
MEMORY_FILES = (
    "local-infra-topology.md",
    "port-registry.md",
    "engineering-redlines.md",
)
PROTECTED_NAMES = frozenset(
    {"README.md", "PROFILE.md", "INDEX.md", "categories.yaml", "Dashboard.base"}
)

DUPLICATE_THRESHOLD = 0.80
STALE_OPEN_DAYS = 14
REVIEW_DEFAULT_DAYS = 14

TEXT_SUFFIXES = frozenset({".md", ".txt"})
MAX_SEARCH_BYTES = 10 * 1024 * 1024


def kb_root() -> Path:
    settings = load_settings()
    return settings.kb_root


def allow_index_write() -> bool:
    return os.environ.get("KB_ALLOW_INDEX_WRITE", "0").strip() == "1"


def expose_legacy_mcp_tools() -> bool:
    return os.environ.get("MCP_EXPOSE_LEGACY_TOOLS", "true").strip().lower() != "false"


def cache_dir() -> Path:
    return load_settings().cache_root


def vault_cache_dir(root: Path) -> Path:
    digest = hashlib.sha256(str(root.resolve()).encode("utf-8")).hexdigest()[:16]
    return cache_dir() / digest


@dataclass
class Settings:
    kb_root: Path
    vaults: dict[str, Path] = field(default_factory=dict)
    cache_root: Path = field(default_factory=lambda: Path(".cache") / "kb")


def _engine_root() -> Path:
    return Path(__file__).resolve().parents[2]


def load_settings() -> Settings:
    raw: dict = {}
    configured = os.environ.get("KB_SETTINGS", "").strip()
    candidates = []
    if configured:
        candidates.append(Path(configured))
    candidates.append(_engine_root() / "config" / "settings.yaml")
    for path in candidates:
        if path.is_file():
            loaded = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            if isinstance(loaded, dict):
                raw = loaded
            break
    env_root = os.environ.get("KB_ROOT", "").strip()
    default_root = env_root or str(raw.get("kb_root") or "/knowledge")
    vaults: dict[str, Path] = {}
    listed = raw.get("vaults") or {}
    if isinstance(listed, dict):
        for name, value in listed.items():
            if isinstance(value, str) and value.strip():
                vaults[str(name)] = Path(value)
    cache = raw.get("cache_root") or str(_engine_root() / ".cache" / "kb")
    return Settings(kb_root=Path(default_root), vaults=vaults, cache_root=Path(cache))


def resolve_vault(vault_path: str | None = None) -> Path:
    settings = load_settings()
    if not vault_path:
        return settings.kb_root
    candidate = Path(vault_path)
    allowed = [settings.kb_root.resolve(), *[item.resolve() for item in settings.vaults.values()]]
    resolved = candidate.resolve()
    if resolved not in allowed:
        raise ValueError(f"vault_path 不在白名单: {vault_path}")
    return resolved
