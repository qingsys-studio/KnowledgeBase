"""Frontmatter 与相对链接校验。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from urllib.parse import unquote

from kb.config import (
    FRONTMATTER_EXEMPT,
    FRONTMATTER_FIELDS,
    FRONTMATTER_PARTITIONS,
    MAX_SEARCH_BYTES,
)
from kb.frontmatter import split_frontmatter
from kb.workspace import iter_files, looks_binary, read_text, relative_posix

_LINK = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
_FENCE = re.compile(r"```.*?```", re.DOTALL)
_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_EXTERNAL = ("http://", "https://", "mailto:", "ftp://", "data:")


@dataclass(frozen=True)
class Finding:
    severity: str
    path: str
    code: str
    message: str

    def as_dict(self) -> dict[str, str]:
        return {
            "severity": self.severity,
            "path": self.path,
            "code": self.code,
            "message": self.message,
        }


@dataclass(frozen=True)
class LintReport:
    scanned_files: int
    findings: list[Finding]

    @property
    def errors(self) -> list[Finding]:
        return [item for item in self.findings if item.severity == "error"]

    @property
    def warnings(self) -> list[Finding]:
        return [item for item in self.findings if item.severity == "warning"]


def _zone(relative: str) -> str | None:
    if "/" not in relative:
        return None
    return relative.split("/", 1)[0]


def _is_iso_date(value: object) -> bool:
    if isinstance(value, datetime):
        return True
    if isinstance(value, date):
        return True
    return isinstance(value, str) and bool(_ISO_DATE.fullmatch(value.strip()))


def _check_frontmatter(relative: str, text: str) -> list[Finding]:
    zone = _zone(relative)
    if zone is None or zone in FRONTMATTER_EXEMPT or zone not in FRONTMATTER_PARTITIONS:
        return []
    parsed = split_frontmatter(text)
    findings: list[Finding] = []
    if parsed.invalid:
        findings.append(
            Finding("error", relative, "invalid_frontmatter", "YAML Frontmatter 无法解析")
        )
        return findings
    if not parsed.present:
        for field in FRONTMATTER_FIELDS:
            findings.append(
                Finding("error", relative, "missing_frontmatter", f"缺少必填字段 {field}")
            )
        return findings
    for field in FRONTMATTER_FIELDS:
        value = parsed.data.get(field)
        if field == "tags":
            if not isinstance(value, list) or not value or not all(isinstance(item, str) and item.strip() for item in value):
                findings.append(
                    Finding("error", relative, "missing_frontmatter", "缺少必填字段 tags")
                )
            continue
        if not isinstance(value, str) or not value.strip():
            if field == "updated" and _is_iso_date(value):
                continue
            findings.append(
                Finding("error", relative, "missing_frontmatter", f"缺少必填字段 {field}")
            )
    updated = parsed.data.get("updated")
    if "updated" in parsed.data and updated not in (None, "") and not _is_iso_date(updated):
        findings.append(
            Finding("warning", relative, "updated_not_iso_date", "updated 不是 YYYY-MM-DD")
        )
    return findings


def _link_target(raw: str) -> str | None:
    target = raw.strip()
    if not target:
        return None
    if target.startswith("<") and ">" in target:
        target = target[1 : target.index(">")].strip()
    else:
        match = re.match(r"^(\S+)(?:\s+(['\"]).*)?$", target)
        if match:
            target = match.group(1)
    target = unquote(target).strip()
    if not target or target.startswith("#"):
        return None
    lowered = target.lower()
    if lowered.startswith(_EXTERNAL) or "://" in target:
        return None
    path_part = target.split("#", 1)[0].split("?", 1)[0].strip()
    if not path_part:
        return None
    if re.match(r"^[A-Za-z]:", path_part) or path_part.startswith(("/", "\\")):
        return None
    return path_part


def _check_links(path: Path, text: str, relative: str) -> list[Finding]:
    body = split_frontmatter(text).body
    body = _FENCE.sub("", body)
    findings: list[Finding] = []
    for match in _LINK.finditer(body):
        target = _link_target(match.group(1))
        if target is None:
            continue
        destination = (path.parent / target).resolve()
        if destination.exists():
            if destination.is_dir():
                findings.append(
                    Finding(
                        "warning",
                        relative,
                        "link_is_directory",
                        f"链接指向目录：{target}",
                    )
                )
            continue
        findings.append(
            Finding("error", relative, "broken_link", f"相对链接不存在：{target}")
        )
    return findings


def lint_library(root: Path) -> LintReport:
    root_resolved = root.resolve()
    findings: list[Finding] = []
    scanned = 0
    for path in iter_files(root_resolved):
        if path.suffix.lower() != ".md":
            continue
        scanned += 1
        relative = relative_posix(root_resolved, path)
        try:
            size = path.stat().st_size
        except OSError as exc:
            findings.append(Finding("error", relative, "unreadable", str(exc)))
            continue
        if size > MAX_SEARCH_BYTES:
            findings.append(
                Finding("warning", relative, "file_too_large", "超过 10MB，仅跳过正文校验")
            )
            continue
        try:
            sample = path.read_bytes()
        except OSError as exc:
            findings.append(Finding("error", relative, "unreadable", str(exc)))
            continue
        if looks_binary(sample[:8192]):
            findings.append(Finding("warning", relative, "binary_file", "按二进制文件跳过"))
            continue
        text = read_text(path)
        if text is None:
            findings.append(Finding("warning", relative, "undecodable", "无法按文本解码"))
            continue
        findings.extend(_check_frontmatter(relative, text))
        findings.extend(_check_links(path, text, relative))
    return LintReport(scanned_files=scanned, findings=findings)
