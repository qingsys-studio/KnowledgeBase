"""Frontmatter 与断链测试。"""

from pathlib import Path

from kb.linter import lint_library

FRONTMATTER = """---
title: 合格笔记
category: note
status: active
updated: 2026-12-01
tags:
  - demo
---
"""


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def test_frontmatter_links_and_exemptions(tmp_path: Path) -> None:
    _write(
        tmp_path / "01-Architecture-SOP" / "good.md",
        FRONTMATTER + "\n见 [同级](peer.md#part)、[外链](https://example.com) 与 [锚点](#local)。\n",
    )
    _write(tmp_path / "01-Architecture-SOP" / "peer.md", FRONTMATTER + "\n# 同级\n")
    _write(tmp_path / "01-Architecture-SOP" / "bad.md", "# 缺元数据\n见 [缺失](missing.md)\n")
    _write(
        tmp_path / "02-OpenSource-Radar" / "dated.md",
        FRONTMATTER.replace("updated: 2026-12-01", "updated: soon") + "\n# 日期\n",
    )
    _write(tmp_path / "90-Legacy-Reading" / "legacy.md", "# 旧文\n见 [缺失](missing.md)\n")
    _write(tmp_path / "_templates" / "memory-note.md", "# 模板\n")
    _write(tmp_path / "00-Inbox" / "buffer.md", "# 收件箱没有元数据\n")
    _write(tmp_path / "_Quarantine" / "held.md", "# 隔离区没有元数据\n")
    _write(tmp_path / "_Archive" / "cold.md", "# 归档区没有元数据\n")

    report = lint_library(tmp_path)
    by_path: dict[str, list[str]] = {}
    for finding in report.findings:
        by_path.setdefault(finding.path, []).append(finding.code)

    assert "missing_frontmatter" not in by_path.get("01-Architecture-SOP/good.md", [])
    assert "broken_link" not in by_path.get("01-Architecture-SOP/good.md", [])
    assert "missing_frontmatter" in by_path["01-Architecture-SOP/bad.md"]
    assert "broken_link" in by_path["01-Architecture-SOP/bad.md"]
    assert by_path["02-OpenSource-Radar/dated.md"] == ["updated_not_iso_date"]
    assert by_path["90-Legacy-Reading/legacy.md"] == ["broken_link"]
    assert "_templates/memory-note.md" not in by_path
    assert "00-Inbox/buffer.md" not in by_path
    assert "_Quarantine/held.md" not in by_path
    assert "_Archive/cold.md" not in by_path
    assert report.errors
    assert report.warnings
