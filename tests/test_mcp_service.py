"""MCP 服务动作。全部使用临时目录，不接触真实知识库。"""

from pathlib import Path

from kb.mcp import service

PASSING = """---
updated: 2026-12-11
state: settled
---

# 只读挂载导致索引不落盘

开发容器把知识库挂到只读后，索引接口仍返回文本。MCP-SERVICE-FIXTURE-ALPHA
"""

SHORT = """---
state: open
---

空洞草稿也可以入库。
"""


def _use_root(monkeypatch, root: Path) -> None:
    monkeypatch.setenv("KB_ROOT", str(root))
    monkeypatch.setenv("KB_ALLOW_INDEX_WRITE", "1")


def test_ingest_writes_and_refreshes_index(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)

    result = service.ingest_document("01-confirmed", PASSING)

    assert result["status"] == "ACCEPTED"
    assert result["written"] is True
    assert result["index_written"] is True
    written = tmp_path / result["path"]
    assert written.is_file()
    index = (tmp_path / "INDEX.md").read_text(encoding="utf-8")
    assert result["path"] in index
    assert "只读挂载导致索引不落盘" in index
    assert "updated:" in index
    assert "state: settled" in index
    assert "99-archive" in index


def test_ingest_accepts_short_note(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)

    result = service.ingest_document("02-ideas", SHORT)

    assert result["status"] == "ACCEPTED"
    assert result["written"] is True
    text = (tmp_path / result["path"]).read_text(encoding="utf-8")
    assert "state: open" in text
    assert "review:" in text


def test_legacy_category_is_rejected(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)

    result = service.ingest_document("01-Architecture-SOP", PASSING)

    assert result["status"] == "ERROR"
    assert result["written"] is False
    assert "已撤销" in result["error"]
    assert not (tmp_path / "01-Architecture-SOP").exists()


def test_retired_quarantine_tools_do_not_write(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)

    listed = service.list_quarantine_queue()
    assert listed["ok"] is True
    assert listed["count"] == 0

    downgraded = service.resolve_quarantine_downgrade("Q20261211-000000-abcdef")
    assert downgraded["ok"] is False
    assert downgraded["status"] == "RETIRED"
    assert not (tmp_path / "00-Inbox").exists()

    revised = service.resolve_quarantine_revise("Q20261211-000000-abcdef", PASSING)
    assert revised["ok"] is False
    assert revised["status"] == "RETIRED"


def test_server_registers_core_and_legacy_tools(monkeypatch) -> None:
    monkeypatch.delenv("MCP_EXPOSE_LEGACY_TOOLS", raising=False)
    import importlib

    import kb.adapters.mcp.server as server

    importlib.reload(server)
    names = {tool.name for tool in server.mcp._tool_manager.list_tools()}
    assert {
        "get_schema",
        "recall",
        "prepare_distill",
        "commit_distill",
        "secretary_scan",
        "register_category",
        "get_memory_context",
        "list_buffer",
        "read_buffer",
        "read_note",
        "search_knowledge",
        "read_knowledge",
        "ingest_document",
        "list_quarantine_queue",
        "resolve_quarantine_downgrade",
        "resolve_quarantine_revise",
    } <= names


def test_missing_updated_and_state_are_filled(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)
    raw = "# 只有标题\n\nMCP-SERVICE-FIXTURE-GAMMA\n"

    result = service.ingest_document("03-clips", raw)

    assert result["status"] == "ACCEPTED"
    text = (tmp_path / result["path"]).read_text(encoding="utf-8")
    assert "updated:" in text
    assert "state: settled" in text
    assert "review:" not in text
