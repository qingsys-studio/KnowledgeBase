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
    _write(tmp_path / "00-Memory-Context" / "local.md", "---\ntitle: 拓扑\n---\n# 忽略\n")
    _write(tmp_path / "_templates" / "memory-note.md", "# 记忆模板\n")
    _write(tmp_path / "INDEX.md", "KEEP\n")

    result = generate_index(tmp_path)

    assert result.written is False
    assert "00-Memory-Context" in result.markdown
    assert "_templates" in result.markdown
    assert "文档数量：1" in result.markdown
    assert "拓扑" in result.markdown
    assert "记忆模板" in result.markdown
    assert "02-OpenSource-Radar" in result.markdown
    assert "分区目录不存在" in result.markdown
    assert (tmp_path / "INDEX.md").read_text(encoding="utf-8") == "KEEP\n"


def test_index_writes_only_when_enabled(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("KB_ALLOW_INDEX_WRITE", "1")
    _write(tmp_path / "01-Architecture-SOP" / "sop.md", "# 规程\n")

    result = generate_index(tmp_path)

    assert result.written is True
    assert (tmp_path / "INDEX.md").read_text(encoding="utf-8") == result.markdown
    assert "规程" in result.markdown


def test_index_registers_inbox_and_skips_holding_zones(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("KB_ALLOW_INDEX_WRITE", "0")
    _write(tmp_path / "00-Inbox" / "later.md", "---\ntitle: 待分拣\n---\n# 待分拣\n")
    _write(tmp_path / "_Quarantine" / "Q1.md", "---\ntitle: 隔离稿\n---\n# 隔离\n")
    _write(tmp_path / "_Archive" / "old.md", "---\ntitle: 冷备\n---\n# 冷备\n")

    result = generate_index(tmp_path)

    assert "00-Inbox/later.md" in result.markdown
    assert "待分拣" in result.markdown
    assert "_Quarantine/Q1.md" not in result.markdown
    assert "隔离稿" not in result.markdown
    assert "_Archive/old.md" not in result.markdown
    assert "冷备" not in result.markdown


def test_cli_index_respects_write_switch(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setenv("KB_ROOT", str(tmp_path))
    monkeypatch.setenv("KB_ALLOW_INDEX_WRITE", "0")
    _write(tmp_path / "04-Career-Commercial" / "career.md", "# 职业材料\n")

    assert main(["index"]) == 0
    captured = capsys.readouterr()
    assert "职业材料" in captured.out
    assert "未写入 INDEX.md" in captured.err
    assert not (tmp_path / "INDEX.md").exists()
