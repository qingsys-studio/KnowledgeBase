"""采集类软警告：缺来源、缺协议、视频混写定论。"""

from __future__ import annotations

import re

from kb.frontmatter import split_frontmatter

_URL = re.compile(r"https?://|www\.", re.I)
_LICENSE = re.compile(r"MIT|Apache|GPL|BSD|许可证|协议|license", re.I)
_CLAIM = re.compile(r"已经证明|业界最佳|一定能|保证收益|官方认证")


def collect_soft_warnings(text: str, *, nature: str, category: str) -> list[str]:
    warnings: list[str] = []
    parsed = split_frontmatter(text)
    body = parsed.body if parsed.present else text
    blob = f"{text}\n{category}"
    if nature == "03-clips":
        has_source_field = "source" in (parsed.data or {})
        has_source_line = bool(re.search(r"^来源\s*[:：]", body, re.M))
        if not has_source_field and not _URL.search(body) and not has_source_line:
            warnings.append("clip_missing_source")
        if category == "dev" and not _LICENSE.search(blob):
            warnings.append("demo_missing_license")
        if _CLAIM.search(body) and ("视频" in body or "up主" in body.lower() or "运营" in body):
            warnings.append("ops_video_mixes_claims")
    return warnings
