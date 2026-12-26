"""零 Token 确定性巡检。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from kb.config import NATURES, REVIEW_DEFAULT_DAYS
from kb.frontmatter import split_frontmatter
from kb.modules.index.build import SKIP_NAMES, SKIP_PREFIXES
from kb.workspace import iter_files, relative_posix


@dataclass(frozen=True)
class ScanFinding:
    kind: str
    path: str
    detail: str


def _as_date(value: object) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str) and len(value) >= 10:
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None
    return None


def scan_due(root: Path, *, today: date | None = None) -> list[ScanFinding]:
    moment = today or date.today()
    findings: list[ScanFinding] = []
    general_titles: dict[str, list[str]] = {}
    stale_days = timedelta(days=REVIEW_DEFAULT_DAYS)
    for path in iter_files(root.resolve()):
        if path.suffix.lower() != ".md":
            continue
        relative = relative_posix(root.resolve(), path)
        name = path.name
        if name in SKIP_NAMES:
            continue
        if any(relative == prefix.rstrip("/") or relative.startswith(prefix) for prefix in SKIP_PREFIXES):
            continue
        if relative.startswith("99-archive/"):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        parsed = split_frontmatter(text)
        data = parsed.data if parsed.present and not parsed.invalid else {}
        state = str(data.get("state") or "").strip()
        review = _as_date(data.get("review"))
        updated = _as_date(data.get("updated"))
        nature = relative.split("/", 1)[0]
        title = str(data.get("title") or path.stem).strip()
        if review and review <= moment and state == "open":
            findings.append(ScanFinding("due_review", relative, f"review={review.isoformat()}"))
        if state == "open" and updated and moment - updated >= stale_days:
            findings.append(ScanFinding("stale_open", relative, f"updated={updated.isoformat()} 超过 {REVIEW_DEFAULT_DAYS} 天未动"))
        if "/general/" in f"/{relative}" or relative.split("/")[1:2] == ["general"]:
            general_titles.setdefault(title, []).append(relative)
        if parsed.present and not parsed.invalid:
            body = parsed.body
            if "state: parked" in body.lower() and state == "open":
                findings.append(ScanFinding("state_conflict", relative, "头尾状态冲突"))
    for title, paths in general_titles.items():
        if len(paths) >= 2:
            findings.append(
                ScanFinding(
                    "general_cluster",
                    paths[0],
                    f"general 同主题「{title}」已有 {len(paths)} 篇，可提议升为正式类",
                )
            )
    findings.sort(key=lambda item: (item.kind, item.path))
    return findings


def format_scan(findings: list[ScanFinding]) -> str:
    if not findings:
        return "秘书巡检：无到期 review、无超过 14 天未动的 open、无 general 聚集。"
    lines = ["秘书巡检："]
    for item in findings:
        lines.append(f"- [{item.kind}] `{item.path}` — {item.detail}")
    return "\n".join(lines) + "\n"
