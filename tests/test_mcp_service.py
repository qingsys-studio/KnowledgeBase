"""MCP 服务动作。全部使用临时目录，不接触真实知识库。"""

import json
from pathlib import Path

from kb.mcp import service

PASSING = """---
title: 只读挂载导致索引不落盘
category: 01-Architecture-SOP
status: active
updated: 2026-12-11
tags:
  - docker
  - index
---

# 只读挂载导致索引不落盘

## 根因

开发容器把知识库挂到 `/knowledge:ro`，同时 `KB_ALLOW_INDEX_WRITE=0`。Python 3.12 服务在 127.0.0.1:3860 上仍能返回索引文本，但 `generate_index` 不会打开根目录的 `INDEX.md`。根因是写开关关闭，不是索引器算错标题。MCP-SERVICE-FIXTURE-ALPHA 用来避开与其他卡片重复。

## 处理

1. 本地 MCP 把 `KB_ALLOW_INDEX_WRITE` 设为 1，并让 `KB_ROOT` 指向知识库目录本身。
2. 运行 `.venv` 里的 `python.exe -m kb.mcp.server`。
3. 入库成功后核对 `INDEX.md` 出现新标题。

**结论：开发容器保持只读；要刷新索引时走本机 MCP，并显式打开写开关。**

## 适用与验证

适用于 024-KnowledgeBase 0.1.0。验证条件是索引文件里能看到新卡片路径，且笔记正文未被索引器改写。
"""

SHORT = """---
title: 空洞草稿
tags:
  - draft
---

综上所述，赋能抓手闭环。
"""


def _use_root(monkeypatch, root: Path) -> None:
    monkeypatch.setenv("KB_ROOT", str(root))
    monkeypatch.setenv("KB_ALLOW_INDEX_WRITE", "1")


def test_ingest_promotes_and_refreshes_index(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)

    result = service.ingest_document("01-Architecture-SOP", PASSING)

    assert result["status"] == "ACCEPTED"
    assert result["score"] >= 7
    assert result["index_written"] is True
    written = tmp_path / result["path"]
    assert written.is_file()
    index = (tmp_path / "INDEX.md").read_text(encoding="utf-8")
    assert result["path"] in index
    assert "只读挂载导致索引不落盘" in index
    assert "_Quarantine/" not in index
    assert "_Archive/" not in index


def test_ingest_quarantines_short_note_and_downgrades(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)

    rejected = service.ingest_document("02-OpenSource-Radar", SHORT)
    assert rejected["status"] == "PENDING_REVIEW"
    queue_id = rejected["queue_id"]
    meta = tmp_path / rejected["meta_path"]
    assert meta.is_file()
    payload = json.loads(meta.read_text(encoding="utf-8"))
    assert payload["status"] == "PENDING_REVIEW"
    assert payload["score"] < 7

    listed = service.list_quarantine_queue()
    assert listed["count"] == 1
    assert listed["items"][0]["id"] == queue_id

    moved = service.resolve_quarantine_downgrade(queue_id)
    assert moved["ok"] is True
    assert moved["path"].startswith("00-Inbox/")
    inbox = (tmp_path / moved["path"]).read_text(encoding="utf-8")
    assert "status: downgraded" in inbox
    assert not meta.exists()
    assert not (tmp_path / "_Quarantine" / f"{queue_id}.md").exists()


def test_revise_promotes_when_the_rewrite_passes(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)
    rejected = service.ingest_document("01-Architecture-SOP", SHORT)
    queue_id = rejected["queue_id"]

    revised = service.resolve_quarantine_revise(queue_id, PASSING.replace("MCP-SERVICE-FIXTURE-ALPHA", "MCP-SERVICE-FIXTURE-BETA"))

    assert revised["status"] == "ACCEPTED"
    assert revised["quarantine_cleared"] is True
    assert (tmp_path / revised["path"]).is_file()
    assert not (tmp_path / "_Quarantine" / f"{queue_id}.md").exists()
    assert "只读挂载导致索引不落盘" in (tmp_path / "INDEX.md").read_text(encoding="utf-8")


def test_server_registers_the_six_tools() -> None:
    from kb.mcp.server import mcp

    names = {tool.name for tool in mcp._tool_manager.list_tools()}
    assert names == {
        "search_knowledge",
        "read_knowledge",
        "ingest_document",
        "list_quarantine_queue",
        "resolve_quarantine_downgrade",
        "resolve_quarantine_revise",
    }


def test_missing_category_and_updated_are_filled(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)
    raw = PASSING.replace("category: 01-Architecture-SOP\n", "").replace("updated: 2026-12-11\n", "")
    raw = raw.replace("MCP-SERVICE-FIXTURE-ALPHA", "MCP-SERVICE-FIXTURE-GAMMA")

    result = service.ingest_document("03-Project-Archives", raw)

    assert result["status"] == "ACCEPTED"
    text = (tmp_path / result["path"]).read_text(encoding="utf-8")
    assert "category: 03-Project-Archives" in text
    assert "updated:" in text
    assert "status: active" in text
