"""02-ideas 的 review 日期规则。"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from kb.config import IDEAS_PARTITION, REVIEW_DEFAULT_DAYS
from kb.frontmatter import split_frontmatter
from kb.linter.ingest import complete_frontmatter, render_frontmatter

_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_RELATIVE = re.compile(
    r"^(今天|今日)?\s*\+?\s*(\d+)\s*(天|日|周|星期|个月|月)$"
)
CLOSED = frozenset({"settled", "parked", "done"})


class PolicyError(ValueError):
    """日期或状态不合法。"""


def parse_relative_date(text: str, *, today: date | None = None) -> date:
    moment = today or date.today()
    raw = text.strip()
    if _ISO.fullmatch(raw):
        return date.fromisoformat(raw)
    if raw in {"今天", "今日"}:
        return moment
    match = _RELATIVE.fullmatch(raw)
    if not match:
        raise PolicyError(f"非法日期格式: {text}")
    amount = int(match.group(2))
    unit = match.group(3)
    if unit in {"天", "日"}:
        return moment + timedelta(days=amount)
    if unit in {"周", "星期"}:
        return moment + timedelta(days=amount * 7)
    return moment + timedelta(days=amount * 30)


def _as_date(value: object) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str) and _ISO.fullmatch(value.strip()):
        return date.fromisoformat(value.strip())
    return None


def apply_review_policy(
    text: str,
    *,
    nature: str,
    requested_review: str | None = None,
    today: date | None = None,
    is_new: bool = True,
) -> str:
    moment = today or date.today()
    parsed = split_frontmatter(text)
    data = dict(parsed.data) if parsed.present and not parsed.invalid else {}
    state = str(data.get("state") or "").strip()
    if requested_review:
        try:
            data["review"] = parse_relative_date(requested_review, today=moment).isoformat()
        except PolicyError:
            if not _ISO.fullmatch(requested_review.strip()):
                raise
            data["review"] = requested_review.strip()
    if state in CLOSED:
        data.pop("review", None)
    elif nature == IDEAS_PARTITION and state in {"", "open"}:
        existing = _as_date(data.get("review"))
        if requested_review:
            pass
        elif is_new or existing is None:
            data["review"] = (moment + timedelta(days=REVIEW_DEFAULT_DAYS)).isoformat()
        elif existing <= moment:
            data["review"] = (moment + timedelta(days=REVIEW_DEFAULT_DAYS)).isoformat()
    body = parsed.body if parsed.present else text
    if body and not body.startswith("\n"):
        body = "\n" + body
    if not parsed.present or parsed.invalid:
        filled = complete_frontmatter(text, category=nature)
        return apply_review_policy(
            filled,
            nature=nature,
            requested_review=requested_review,
            today=moment,
            is_new=is_new,
        )
    return render_frontmatter(data) + body
