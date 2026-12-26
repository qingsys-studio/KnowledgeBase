"""INDEX.md 生成测试。全部使用 tmp_path，不接触真实知识库。"""

from pathlib import Path

from kb.cli import main
from kb.indexer import generate_index


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def test_index_lists_zones_without_writing(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("KB_ALLOW_INDEX_WRITE", "0")
    _write(
        tmp_path / "01-confirmed" / "local.md",
        "---\nupdated: 2026-12-11\nstate: settled\n---\n# 拓扑\n",
    )
    _write(tmp_path / "INDEX.md", "KEEP\n")

    result = generate_index(tmp_path)

    assert result.written is False
    assert "01-confirmed" in result.markdown
    assert "文档数量：1" in result.markdown
    assert "拓扑" in result.markdown
    assert "updated: 2026-12-11" in result.markdown
    assert "state: settled" in result.markdown
    assert "02-ideas" in result.markdown
    assert "分区目录不存在" in result.markdown
    assert (tmp_path / "INDEX.md").read_text(encoding="utf-8") == "KEEP\n"


def test_index_writes_only_when_enabled(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("KB_ALLOW_INDEX_WRITE", "1")
    _write(tmp_path / "01-confirmed" / "sop.md", "# 规程\n")

    result = generate_index(tmp_path)

    assert result.written is True
    assert (tmp_path / "INDEX.md").read_text(encoding="utf-8") == result.markdown
    assert "规程" in result.markdown


def test_index_sinks_archive_and_lists_daily_zones(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("KB_ALLOW_INDEX_WRITE", "0")
    _write(tmp_path / "02-ideas" / "later.md", "---\nupdated: 2026-12-11\nstate: open\nreview: 2026-12-25\n---\n# 待验证\n")
    _write(tmp_path / "99-archive" / "old.md", "---\nupdated: 2026-12-01\nstate: done\n---\n# 冷备\n")

    result = generate_index(tmp_path)

    assert "02-ideas/later.md" in result.markdown
    assert "review: 2026-12-25" in result.markdown
    assert "99-archive/old.md" in result.markdown
    assert result.markdown.index("## 01-confirmed") < result.markdown.index("## 02-ideas")
    assert result.markdown.index("## 03-clips") < result.markdown.index("## 根目录")
    assert result.markdown.index("## 根目录") < result.markdown.index("## 99-archive")


def test_cli_index_respects_write_switch(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setenv("KB_ROOT", str(tmp_path))
    monkeypatch.setenv("KB_ALLOW_INDEX_WRITE", "0")
    _write(tmp_path / "03-clips" / "career.md", "# 职业材料\n")

    assert main(["index"]) == 0
    captured = capsys.readouterr()
    assert "职业材料" in captured.out
    assert "未写入 INDEX.md" in captured.err
    assert not (tmp_path / "INDEX.md").exists()
