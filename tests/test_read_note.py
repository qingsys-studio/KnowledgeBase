"""正式目录只读全文工具。全部使用临时目录，不接触真实知识库。"""

from __future__ import annotations

from pathlib import Path

from kb.core import service


def _use_root(monkeypatch, root: Path) -> None:
    monkeypatch.setenv("KB_ROOT", str(root))
    monkeypatch.delenv("KB_SETTINGS", raising=False)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_read_note_reads_partitions_and_root_files(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)
    samples = {
        "01-confirmed/dev/端口 登记.md": "---\ntitle: 端口登记\n---\n确认正文\n",
        "02-ideas/design/草稿.md": "---\ntitle: 草稿\nstate: open\n---\n想法正文\n",
        "03-clips/dev/采集.md": "---\ntitle: 采集\nsource: https://example.com\n---\n采集正文\n",
        "99-archive/旧档.md": "# 旧档\n归档正文\n",
        "INDEX.md": "# INDEX\n索引正文\n",
        "PROFILE.md": "# PROFILE\n画像正文\n",
        "README.md": "# README\n说明正文\n",
    }
    for relative, text in samples.items():
        _write(tmp_path / relative, text)

    confirmed = service.read_note("01-confirmed\\dev\\端口 登记.md")
    ideas = service.read_note("02-ideas/design/草稿.md")
    clips = service.read_note("03-clips/dev/采集.md")
    archive = service.read_note("99-archive/旧档.md")
    index = service.read_note("INDEX.md")
    profile = service.read_note("PROFILE.md")

    assert confirmed["ok"] is True
    assert confirmed["path"] == "01-confirmed/dev/端口 登记.md"
    assert confirmed["frontmatter"]["title"] == "端口登记"
    assert "确认正文" in confirmed["body"]
    assert ideas["ok"] is True and "想法正文" in ideas["body"]
    assert clips["frontmatter"]["source"] == "https://example.com"
    assert archive["ok"] is True and "归档正文" in archive["body"]
    assert index["ok"] is True and "索引正文" in index["body"]
    assert profile["ok"] is True and "画像正文" in profile["body"]
    assert confirmed["truncated"] is False
    assert confirmed["next_offset"] is None


def test_read_note_rejects_buffer_escape_hidden_and_non_markdown(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)
    _write(tmp_path / "00-clip-buffer" / "raw.md", "# 剪藏\n")
    _write(tmp_path / "01-confirmed" / "dev" / "ok.md", "# 可读\n")
    _write(tmp_path / ".obsidian" / "app.md", "# 隐藏\n")
    _write(tmp_path / "categories.yaml", "version: 1\n")
    outside = tmp_path.parent / "outside-note.md"
    outside.write_text("越界\n", encoding="utf-8")

    buffer = service.read_note("00-clip-buffer/raw.md")
    parent = service.read_note("../outside-note.md")
    absolute = service.read_note(str((tmp_path / "01-confirmed" / "dev" / "ok.md").resolve()))
    hidden = service.read_note(".obsidian/app.md")
    yaml_file = service.read_note("categories.yaml")
    missing = service.read_note("01-confirmed/dev/没有这篇.md")

    link = tmp_path / "01-confirmed" / "dev" / "escape.md"
    try:
        link.symlink_to(outside)
        escaped = service.read_note("01-confirmed/dev/escape.md")
    except OSError:
        original_resolve = Path.resolve

        def fake_resolve(self: Path, *args, **kwargs):
            if self.name == "escape.md":
                return original_resolve(outside)
            return original_resolve(self, *args, **kwargs)

        monkeypatch.setattr(Path, "resolve", fake_resolve)
        _write(link, "占位\n")
        escaped = service.read_note("01-confirmed/dev/escape.md")

    assert buffer["ok"] is False and "read_buffer" in buffer["error"]
    assert parent["ok"] is False
    assert absolute["ok"] is False
    assert hidden["ok"] is False
    assert yaml_file["ok"] is False
    assert missing["ok"] is False and "笔记不存在" in missing["error"]
    assert escaped["ok"] is False


def test_read_note_offset_and_max_chars(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)
    body = "ABCDEFGHIJ" * 80
    _write(tmp_path / "01-confirmed" / "dev" / "slice.md", body)

    first = service.read_note("01-confirmed/dev/slice.md", max_chars=500, offset=0)
    second = service.read_note(
        "01-confirmed/dev/slice.md",
        max_chars=500,
        offset=first["next_offset"],
    )

    assert first["ok"] is True
    assert first["returned_chars"] == 500
    assert first["truncated"] is True
    assert first["next_offset"] == 500
    assert first["body"] == body[:500]
    assert first["total_chars"] == len(body)
    assert second["offset"] == 500
    assert second["body"] == body[500:800]
    assert second["truncated"] is False
    assert second["next_offset"] is None
