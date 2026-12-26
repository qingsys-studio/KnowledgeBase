"""进程内全文检索。超过 10MB 的文件和二进制文件不进入内存。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from kb.config import CLIP_BUFFER, DAILY_PARTITIONS, MAX_SEARCH_BYTES, SEARCH_DEFAULT_EXCLUDED, TEXT_SUFFIXES
from kb.workspace import iter_files, looks_binary, read_text, relative_posix

_SKIP_NAMES = frozenset({"README.md", "PROFILE.md", "INDEX.md"})


@dataclass(frozen=True)
class SearchHit:
    path: str
    line: int
    snippet: str

    def as_dict(self) -> dict[str, object]:
        return {"path": self.path, "line": self.line, "snippet": self.snippet}


def make_snippet(text: str, start: int, length: int, radius: int = 80) -> str:
    left = max(0, start - radius)
    right = min(len(text), start + length + radius)
    raw = text[left:right]
    relative = start - left
    shown = raw[:relative] + "<<" + raw[relative : relative + length] + ">>" + raw[relative + length :]
    shown = re.sub(r"\s+", " ", shown).strip()
    prefix = "…" if left > 0 else ""
    suffix = "…" if right < len(text) else ""
    return f"{prefix}{shown}{suffix}"


def _zone_rank(path: str) -> int:
    zone = path.split("/", 1)[0] if "/" in path else ""
    if zone in DAILY_PARTITIONS:
        return DAILY_PARTITIONS.index(zone)
    if zone == "99-archive":
        return 90
    return 50


def search_library(
    root: Path,
    query: str,
    limit: int = 20,
    include_archive: bool = False,
) -> dict[str, object]:
    needle = query.strip()
    root_resolved = root.resolve()
    hits: list[SearchHit] = []
    scanned = 0
    skipped_large = 0
    skipped_binary = 0
    if not needle:
        return {
            "query": query,
            "scanned_files": 0,
            "skipped_large": 0,
            "skipped_binary": 0,
            "count": 0,
            "hits": [],
        }
    folded = needle.casefold()
    for path in iter_files(root_resolved):
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        relative = relative_posix(root_resolved, path)
        name = path.name
        if name in _SKIP_NAMES:
            continue
        zone = relative.split("/", 1)[0] if "/" in relative else ""
        if not include_archive and zone in SEARCH_DEFAULT_EXCLUDED:
            continue
        if relative == CLIP_BUFFER or relative.startswith(f"{CLIP_BUFFER}/"):
            continue
        try:
            size = path.stat().st_size
        except OSError:
            continue
        if size > MAX_SEARCH_BYTES:
            skipped_large += 1
            continue
        try:
            with path.open("rb") as handle:
                sample = handle.read(8192)
        except OSError:
            continue
        if looks_binary(sample):
            skipped_binary += 1
            continue
        text = read_text(path)
        if text is None:
            skipped_binary += 1
            continue
        scanned += 1
        position = text.casefold().find(folded)
        if position < 0:
            continue
        line = text.count("\n", 0, position) + 1
        hits.append(
            SearchHit(
                path=relative,
                line=line,
                snippet=make_snippet(text, position, len(needle)),
            )
        )
    hits.sort(key=lambda item: (_zone_rank(item.path), item.path, item.line))
    limited = hits[: max(0, limit)]
    return {
        "query": needle,
        "scanned_files": scanned,
        "skipped_large": skipped_large,
        "skipped_binary": skipped_binary,
        "count": len(hits),
        "hits": [hit.as_dict() for hit in limited],
    }
