"""缓冲夹只读工具。全部使用临时目录，不接触真实知识库。"""

from __future__ import annotations

import os
from pathlib import Path

from kb.core import service


def _use_root(monkeypatch, root: Path) -> None:
    monkeypatch.setenv("KB_ROOT", str(root))
    monkeypatch.delenv("KB_SETTINGS", raising=False)


def _buffer(root: Path) -> Path:
    path = root / "00-clip-buffer"
    path.mkdir(parents=True, exist_ok=True)
    return path


def test_list_buffer_skips_readme_and_reads_frontmatter(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)
    buffer = _buffer(tmp_path)
    (buffer / "README.md").write_text("# 说明\n不要列出\n", encoding="utf-8")
    (buffer / ".hidden.md").write_text("# 隐藏\n", encoding="utf-8")
    older = buffer / "older.md"
    newer = buffer / "newer.md"
    older.write_text("---\ntitle: 旧剪藏\nsource: https://old.example\n---\n旧正文\n", encoding="utf-8")
    newer.write_text("---\ntitle: 新剪藏\nsource: https://new.example\n---\n新正文\n", encoding="utf-8")
    os.utime(older, (1_700_000_000, 1_700_000_000))
    os.utime(newer, (1_800_000_000, 1_800_000_000))

    listed = service.list_buffer()

    assert listed["ok"] is True
    assert listed["count"] == 2
    assert listed["truncated"] is False
    names = [item["filename"] for item in listed["files"]]
    assert names == ["newer.md", "older.md"]
    assert "README.md" not in names
    assert listed["files"][0]["title"] == "新剪藏"
    assert listed["files"][0]["source"] == "https://new.example"
    assert listed["files"][0]["size_bytes"] == newer.stat().st_size
    assert listed["files"][1]["title"] == "旧剪藏"


def test_list_buffer_missing_directory(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)

    listed = service.list_buffer()

    assert listed["ok"] is False
    assert "00-clip-buffer 不存在" in listed["error"]


def test_read_buffer_chinese_and_space_filename(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)
    buffer = _buffer(tmp_path)
    name = "中文 剪藏.md"
    (buffer / name).write_text(
        "---\ntitle: 中文标题\nsource: https://example.com/a\nauthor: 作者\n"
        "published: 2026-12-01\ncreated: 2026-12-02\ndescription: 摘要\ntags:\n  - clip\n---\n"
        "正文一段\n",
        encoding="utf-8",
    )

    result = service.read_buffer(name)

    assert result["ok"] is True
    assert result["filename"] == name
    assert result["frontmatter"]["title"] == "中文标题"
    assert result["frontmatter"]["source"] == "https://example.com/a"
    assert result["frontmatter"]["author"] == "作者"
    assert result["frontmatter"]["tags"] == ["clip"]
    assert result["frontmatter"]["published"] == "2026-12-01"
    assert "正文一段" in result["body"]
    assert result["truncated"] is False
    assert result["next_offset"] is None


def test_read_buffer_rejects_escape_paths(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)
    buffer = _buffer(tmp_path)
    outside = tmp_path / "secret.md"
    outside.write_text("不该读到\n", encoding="utf-8")
    nested = buffer / "sub"
    nested.mkdir()
    (nested / "inside.md").write_text("子目录\n", encoding="utf-8")

    parent = service.read_buffer("../secret.md")
    nested_path = service.read_buffer("sub/inside.md")
    windows_sep = service.read_buffer("sub\\inside.md")
    empty = service.read_buffer("   ")

    assert parent["ok"] is False
    assert nested_path["ok"] is False
    assert windows_sep["ok"] is False
    assert empty["ok"] is False


def test_read_buffer_blocks_symlink_escape(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)
    buffer = _buffer(tmp_path)
    outside = tmp_path / "outside.md"
    outside.write_text("越界内容\n", encoding="utf-8")
    link = buffer / "escape.md"
    try:
        link.symlink_to(outside)
    except OSError:
        link.write_text("占位\n", encoding="utf-8")
        original_resolve = Path.resolve

        def fake_resolve(self: Path, *args, **kwargs):
            if self.name == "escape.md" and self.parent == buffer:
                return original_resolve(outside)
            return original_resolve(self, *args, **kwargs)

        monkeypatch.setattr(Path, "resolve", fake_resolve)

    result = service.read_buffer("escape.md")

    assert result["ok"] is False
    assert "越出缓冲夹" in result["error"]


def test_read_buffer_cleans_base64_and_svg(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)
    buffer = _buffer(tmp_path)
    (buffer / "media.md").write_text(
        "前文\n\n\n\n"
        "![图](data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAAB)\n"
        "<svg xmlns='http://www.w3.org/2000/svg'><rect width='1' height='1'/></svg>\n"
        "后文\n",
        encoding="utf-8",
    )

    result = service.read_buffer("media.md")

    assert result["ok"] is True
    assert "[已省略内联图片]" in result["body"]
    assert "[已省略内嵌 SVG]" in result["body"]
    assert "data:image/png;base64" not in result["body"]
    assert "<svg" not in result["body"]
    assert "\n\n\n" not in result["body"]
    assert result["cleaned_stats"]["omitted_base64_images"] == 1
    assert result["cleaned_stats"]["omitted_svgs"] == 1
    assert result["frontmatter"]["title"] is None


def test_read_buffer_offset_and_max_chars(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)
    buffer = _buffer(tmp_path)
    body = "ABCDEFGHIJ" * 80
    (buffer / "slice.md").write_text(body, encoding="utf-8")

    first = service.read_buffer("slice.md", max_chars=500, offset=0)
    second = service.read_buffer("slice.md", max_chars=500, offset=first["next_offset"])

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
