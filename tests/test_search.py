"""全文检索测试。超过 10MB 的文件不得进入结果。"""

from pathlib import Path

from kb.search import search_library


def test_search_highlights_keyword(tmp_path: Path) -> None:
    (tmp_path / "notes.md").write_text("前文\n这里有 ALPHA-SEARCH 标记\n", encoding="utf-8")

    result = search_library(tmp_path, "alpha-search")

    assert result["count"] == 1
    hit = result["hits"][0]
    assert hit["path"] == "notes.md"
    assert hit["line"] == 2
    assert "<<ALPHA-SEARCH>>" in hit["snippet"]


def test_search_skips_files_over_10mb_and_binary(tmp_path: Path) -> None:
    big = tmp_path / "big.txt"
    with big.open("wb") as handle:
        handle.write(b"NEEDLE-LARGE at start")
        handle.truncate(10 * 1024 * 1024 + 1)
    (tmp_path / "bin.txt").write_bytes(b"NEEDLE-BIN\x00hidden")
    (tmp_path / "ok.txt").write_text("NEEDLE-BIN visible", encoding="utf-8")

    large = search_library(tmp_path, "NEEDLE-LARGE")
    binary = search_library(tmp_path, "NEEDLE-BIN")

    assert big.stat().st_size > 10 * 1024 * 1024
    assert large["skipped_large"] == 1
    assert large["count"] == 0
    assert binary["skipped_binary"] == 1
    assert binary["count"] == 1
    assert binary["hits"][0]["path"] == "ok.txt"
