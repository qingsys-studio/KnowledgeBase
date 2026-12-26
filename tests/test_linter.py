"""轻量头与断链测试。"""

from pathlib import Path

from kb.linter import lint_library

FRONTMATTER = """---
updated: 2026-12-01
state: settled
---
"""


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def test_frontmatter_links_and_exemptions(tmp_path: Path) -> None:
    _write(
        tmp_path / "01-confirmed" / "good.md",
        FRONTMATTER + "\n见 [同级](peer.md#part)、[外链](https://example.com) 与 [锚点](#local)。\n",
    )
    _write(tmp_path / "01-confirmed" / "peer.md", FRONTMATTER + "\n# 同级\n")
    _write(tmp_path / "01-confirmed" / "bad.md", "# 缺元数据\n见 [缺失](missing.md)\n")
    _write(
        tmp_path / "03-clips" / "dated.md",
        FRONTMATTER.replace("updated: 2026-12-01", "updated: soon") + "\n# 日期\n",
    )
    _write(tmp_path / "99-archive" / "legacy.md", "# 旧文\n见 [缺失](missing.md)\n")
    _write(tmp_path / "02-ideas" / "idea.md", "---\nupdated: 2026-12-01\nstate: open\nreview: soon\n---\n# 想法\n")

    report = lint_library(tmp_path)
    by_path: dict[str, list[str]] = {}
    for finding in report.findings:
        by_path.setdefault(finding.path, []).append(finding.code)

    assert "missing_frontmatter" not in by_path.get("01-confirmed/good.md", [])
    assert "broken_link" not in by_path.get("01-confirmed/good.md", [])
    assert "missing_frontmatter" in by_path["01-confirmed/bad.md"]
    assert "broken_link" in by_path["01-confirmed/bad.md"]
    assert by_path["03-clips/dated.md"] == ["updated_not_iso_date"]
    assert by_path["99-archive/legacy.md"] == ["broken_link"]
    assert "review_not_iso_date" in by_path["02-ideas/idea.md"]
    assert report.errors
    assert report.warnings
