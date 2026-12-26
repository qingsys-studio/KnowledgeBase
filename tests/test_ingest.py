"""轻量入库：缺字段可补齐，相似稿返回合并候选。"""

from pathlib import Path

from kb.linter.ingest import assess_for_ingest, complete_frontmatter, net_hanzi

PASSING = """---
updated: 2026-12-11
state: settled
---

# pytest 找不到 kb 包

收集失败时先核对解释器是仓库 .venv。
"""

SHORT = """---
updated: 2026-12-11
state: open
---

随手感想。
"""


def test_short_note_is_accepted(tmp_path: Path) -> None:
    report = assess_for_ingest(SHORT, tmp_path)

    assert report.accepted is True
    assert report.status == "ACCEPTED"
    assert report.hard_failures == []


def test_duplicate_returns_merge_candidate(tmp_path: Path) -> None:
    target = tmp_path / "01-confirmed" / "existing.md"
    target.parent.mkdir(parents=True)
    target.write_text(PASSING, encoding="utf-8")

    report = assess_for_ingest(PASSING, tmp_path)

    assert report.status == "MERGE_CANDIDATE"
    assert report.duplicate_of == "01-confirmed/existing.md"
    assert report.accepted is False
    assert report.candidates


def test_archive_is_not_used_for_merge(tmp_path: Path) -> None:
    target = tmp_path / "99-archive" / "old.md"
    target.parent.mkdir(parents=True)
    target.write_text(PASSING, encoding="utf-8")

    report = assess_for_ingest(PASSING, tmp_path)

    assert report.status == "ACCEPTED"
    assert report.duplicate_of is None


def test_complete_frontmatter_fills_light_fields() -> None:
    text = complete_frontmatter("# 只有正文\n", category="02-ideas")

    assert "updated:" in text
    assert "state: open" in text
    assert "review:" in text


def test_code_blocks_and_urls_do_not_count_as_hanzi() -> None:
    body = "正文甲乙丙\n```\n汉字不应计入代码块\n```\nhttps://example.com/汉字\n"
    assert net_hanzi(body) == 5
