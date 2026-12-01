"""六个 HTTP 接口与路径穿越防护。"""

import hashlib
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from kb.api.app import app, resolve_note_path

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


@pytest.fixture
def kb_root(tmp_path: Path, monkeypatch) -> Path:
    root = tmp_path / "kb"
    root.mkdir()
    monkeypatch.setenv("KB_ROOT", str(root))
    monkeypatch.setenv("KB_ALLOW_INDEX_WRITE", "0")
    _write(root / "00-Memory-Context" / "local-infra-topology.md", "topology-v1\n")
    _write(root / "00-Memory-Context" / "port-registry.md", "ports-v1\n")
    _write(root / "00-Memory-Context" / "engineering-redlines.md", "redlines-v1\n")
    _write(
        root / "01-Architecture-SOP" / "guide.md",
        FRONTMATTER + "\n监听 127.0.0.1。\n见 [缺失](missing.md)\n",
    )
    _write(root / "notes" / "hello.md", "笔记正文\n")
    (tmp_path / "secret.txt").write_text("TOP-SECRET-TOKEN", encoding="utf-8")
    return root


def test_six_endpoints(kb_root: Path) -> None:
    client = TestClient(app)

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["allow_index_write"] is False
    assert health.json()["kb_root_exists"] is True

    indexed = client.post("/api/index")
    assert indexed.status_code == 200
    assert indexed.json()["written"] is False
    assert "00-Memory-Context" in indexed.json()["markdown"]
    assert not (kb_root / "INDEX.md").exists()

    linted = client.get("/api/lint")
    assert linted.status_code == 200
    body = linted.json()
    assert body["error_count"] >= 1
    assert body["warning_count"] >= 0
    assert any(item["code"] == "broken_link" for item in body["errors"])

    found = client.get("/api/search", params={"q": "127.0.0.1"})
    assert found.status_code == 200
    assert found.json()["count"] == 1
    assert found.json()["hits"][0]["path"] == "01-Architecture-SOP/guide.md"

    note = client.get("/api/notes/notes/hello.md")
    assert note.status_code == 200
    assert note.json()["content"] == "笔记正文\n"

    memory = client.get("/api/memory-context")
    assert memory.status_code == 200
    files = memory.json()["files"]
    assert [item["name"] for item in files] == [
        "local-infra-topology.md",
        "port-registry.md",
        "engineering-redlines.md",
    ]
    for item in files:
        raw = (kb_root / item["relative_path"]).read_bytes()
        assert item["exists"] is True
        assert item["sha256"] == hashlib.sha256(raw).hexdigest()
        assert item["content"] == raw.decode("utf-8")


def test_path_traversal_is_rejected(kb_root: Path) -> None:
    with pytest.raises(HTTPException) as escaped:
        resolve_note_path(kb_root, "../secret.txt")
    assert escaped.value.status_code == 400

    with pytest.raises(HTTPException) as nested:
        resolve_note_path(kb_root, "notes/../../secret.txt")
    assert nested.value.status_code == 400

    client = TestClient(app)
    response = client.get("/api/notes/%2e%2e/secret.txt")
    assert response.status_code == 400
    assert "TOP-SECRET-TOKEN" not in response.text
    assert client.get("/api/notes/notes/hello.md").status_code == 200
