"""轻量入库：补齐 updated/state，相似文档只返回合并候选。"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

from kb.config import (
    DEFAULT_STATE,
    DUPLICATE_THRESHOLD,
    IDEAS_PARTITION,
    MAX_SEARCH_BYTES,
    MERGE_SCAN_PARTITIONS,
    REVIEW_DEFAULT_DAYS,
    TEXT_SUFFIXES,
    VALID_STATES,
)
from kb.frontmatter import split_frontmatter
from kb.workspace import iter_files, read_text, relative_posix

_HAN = re.compile(r"[\u4e00-\u9fff]")
_FENCE = re.compile(r"```.*?```", re.DOTALL)
_INLINE = re.compile(r"`[^`\n]+`")
_URL = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_FIELD_ORDER = ("updated", "state", "review")


@dataclass
class GateReport:
    accepted: bool
    status: str
    score: float = 0.0
    net_hanzi: int = 0
    fluff_ratio: float = 0.0
    dimensions: dict[str, float] = field(default_factory=dict)
    hard_failures: list[str] = field(default_factory=list)
    defects: list[str] = field(default_factory=list)
    duplicate_of: str | None = None
    candidates: list[dict[str, object]] = field(default_factory=list)
    title: str = ""

    def as_dict(self) -> dict[str, object]:
        return {
            "accepted": self.accepted,
            "status": self.status,
            "score": self.score,
            "net_hanzi": self.net_hanzi,
            "fluff_ratio": round(self.fluff_ratio, 4),
            "dimensions": self.dimensions,
            "hard_failures": list(self.hard_failures),
            "defects": list(self.defects),
            "duplicate_of": self.duplicate_of,
            "candidates": list(self.candidates),
            "title": self.title,
        }


def net_hanzi(text: str) -> int:
    """剔除代码块、行内代码和 URL 后统计汉字。标点不计入汉字。"""
    cleaned = _URL.sub(" ", _INLINE.sub(" ", _FENCE.sub(" ", text)))
    return len(_HAN.findall(cleaned))


def _is_iso_date(value: object) -> bool:
    if isinstance(value, datetime):
        return True
    if isinstance(value, date):
        return True
    return isinstance(value, str) and bool(_ISO_DATE.fullmatch(value.strip()))


def _as_iso(value: object) -> str | None:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, str) and _ISO_DATE.fullmatch(value.strip()):
        return value.strip()
    return None


def _scalar(value: object) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value).strip()
    if re.search(r"[:#\[\]{}&*!|>%@`'\"]|^\s|\s$", text) or text.lower() in {"", "true", "false", "null", "yes", "no"}:
        escaped = text.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return text


def render_frontmatter(data: dict[str, object]) -> str:
    lines = ["---"]
    seen: set[str] = set()
    for key in _FIELD_ORDER:
        if key not in data or data[key] in (None, ""):
            continue
        seen.add(key)
        lines.append(f"{key}: {_scalar(data[key])}")
    for key, value in data.items():
        if key in seen or value in (None, ""):
            continue
        if key == "tags" and isinstance(value, list):
            lines.append("tags:")
            for item in value:
                lines.append(f"  - {_scalar(item)}")
            continue
        lines.append(f"{key}: {_scalar(value)}")
    lines.append("---")
    return "\n".join(lines)


def default_review_date(today: date | None = None) -> str:
    moment = today or date.today()
    return (moment + timedelta(days=REVIEW_DEFAULT_DAYS)).isoformat()


def complete_imported_frontmatter(text: str, *, category: str, source_name: str) -> str:
    """导入稿补齐轻量头。已有 updated/state/review 保持不变。"""
    return complete_frontmatter(text, category=category, source_name=source_name)


def complete_frontmatter(
    text: str,
    *,
    category: str,
    status: str | None = None,
    updated: str | None = None,
    source_name: str = "",
    apply_review_default: bool = True,
) -> str:
    """只补缺失的 updated、state；想法区新建时可补默认 review。"""
    parsed = split_frontmatter(text)
    if parsed.invalid:
        return text
    data: dict[str, object] = dict(parsed.data) if parsed.present else {}
    if data.get("updated") in (None, ""):
        data["updated"] = updated or date.today().isoformat()
    elif _as_iso(data.get("updated")):
        data["updated"] = _as_iso(data.get("updated"))
    current_state = data.get("state")
    if not isinstance(current_state, str) or current_state.strip() not in VALID_STATES:
        legacy = data.get("status")
        if isinstance(legacy, str) and legacy.strip() in VALID_STATES:
            data["state"] = legacy.strip()
        else:
            data["state"] = status if status in VALID_STATES else DEFAULT_STATE.get(category, "settled")
    state = str(data.get("state"))
    if state in {"settled", "parked", "done"}:
        data.pop("review", None)
    elif (
        apply_review_default
        and category == IDEAS_PARTITION
        and state == "open"
        and data.get("review") in (None, "")
    ):
        data["review"] = default_review_date()
    elif data.get("review") not in (None, "") and _as_iso(data.get("review")):
        data["review"] = _as_iso(data.get("review"))
    if source_name and "source" not in data:
        data["source"] = source_name
    body = parsed.body if parsed.present else text
    if body and not body.startswith("\n"):
        body = "\n" + body
    return render_frontmatter(data) + body


def force_status(text: str, status: str) -> str:
    parsed = split_frontmatter(text)
    data: dict[str, object] = dict(parsed.data) if parsed.present and not parsed.invalid else {}
    if status in VALID_STATES:
        data["state"] = status
        if status in {"settled", "parked", "done"}:
            data.pop("review", None)
    body = parsed.body if parsed.present else text
    if body and not body.startswith("\n"):
        body = "\n" + body
    return render_frontmatter(data) + body


def document_title(text: str, fallback: str = "未命名笔记") -> str:
    parsed = split_frontmatter(text)
    title = parsed.data.get("title") if parsed.present and not parsed.invalid else None
    if isinstance(title, str) and title.strip():
        return title.strip()
    source = parsed.body if parsed.present else text
    match = re.search(r"^#{1,6}\s+(.+?)\s*$", source, re.MULTILINE)
    if match:
        return match.group(1).strip()
    return fallback


def _tokens(text: str) -> dict[str, int]:
    chars = [char for char in text if "\u4e00" <= char <= "\u9fff" or char.isalnum()]
    counts: dict[str, int] = {}
    if len(chars) < 2:
        for char in chars:
            counts[char] = counts.get(char, 0) + 1
        return counts
    for index in range(len(chars) - 1):
        gram = chars[index] + chars[index + 1]
        counts[gram] = counts.get(gram, 0) + 1
    return counts


def _cosine(left: dict[str, int], right: dict[str, int], idf_of) -> float:
    dot = left_norm = right_norm = 0.0
    for term in set(left) | set(right):
        weight_left = left.get(term, 0) * idf_of(term)
        weight_right = right.get(term, 0) * idf_of(term)
        dot += weight_left * weight_right
        left_norm += weight_left * weight_left
        right_norm += weight_right * weight_right
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return dot / math.sqrt(left_norm * right_norm)


def _library_bodies(root: Path) -> list[tuple[str, str]]:
    documents: list[tuple[str, str]] = []
    root_resolved = root.resolve()
    if not root_resolved.is_dir():
        return documents
    for path in iter_files(root_resolved):
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        relative = relative_posix(root_resolved, path)
        zone = relative.split("/", 1)[0] if "/" in relative else ""
        if zone not in MERGE_SCAN_PARTITIONS:
            continue
        try:
            if path.stat().st_size > MAX_SEARCH_BYTES:
                continue
        except OSError:
            continue
        text = read_text(path)
        if text is None:
            continue
        parsed = split_frontmatter(text)
        body = parsed.body if parsed.present else text
        documents.append((relative, _FENCE.sub(" ", body)))
    return documents


def find_duplicate(body: str, root: Path | None) -> tuple[str | None, float, list[dict[str, object]]]:
    if root is None:
        return None, 0.0, []
    library = _library_bodies(root)
    if not library:
        return None, 0.0, []
    document_frequency: dict[str, int] = {}
    vectors = []
    for relative, text in library:
        counts = _tokens(text)
        vectors.append((relative, counts))
        for term in counts:
            document_frequency[term] = document_frequency.get(term, 0) + 1
    total = len(vectors)
    query = _tokens(_FENCE.sub(" ", body))

    def idf_of(term: str) -> float:
        return math.log((total + 1) / (document_frequency.get(term, 0) + 1)) + 1.0

    ranked: list[dict[str, object]] = []
    best_path: str | None = None
    best_score = 0.0
    for relative, counts in vectors:
        score = _cosine(query, counts, idf_of)
        if score >= DUPLICATE_THRESHOLD:
            ranked.append({"path": relative, "similarity": round(score, 4)})
        if score > best_score:
            best_score = score
            best_path = relative
    ranked.sort(key=lambda item: float(item["similarity"]), reverse=True)
    if ranked:
        return str(ranked[0]["path"]), float(ranked[0]["similarity"]), ranked
    return None, best_score, []


def assess_for_ingest(text: str, library_root: Path | None = None) -> GateReport:
    parsed = split_frontmatter(text)
    body = parsed.body if parsed.present and not parsed.invalid else text
    hard: list[str] = []
    if parsed.invalid:
        hard.append("YAML Frontmatter 无法解析")
    count = net_hanzi(body)
    duplicate_of, similarity, candidates = find_duplicate(body, library_root)
    title = document_title(text)
    if hard:
        return GateReport(
            accepted=False,
            status="ERROR",
            net_hanzi=count,
            hard_failures=hard,
            defects=hard,
            title=title,
        )
    if duplicate_of is not None:
        return GateReport(
            accepted=False,
            status="MERGE_CANDIDATE",
            net_hanzi=count,
            defects=[f"与已有文档相似度 {similarity:.0%}，请合并更新：{duplicate_of}"],
            duplicate_of=duplicate_of,
            candidates=candidates,
            title=title,
        )
    return GateReport(
        accepted=True,
        status="ACCEPTED",
        net_hanzi=count,
        title=title,
    )
