"""3×9 矩阵、乐观锁、软警告、14 天规则与适配器开关。"""

from __future__ import annotations

import importlib
from datetime import date
from pathlib import Path

from kb.adapters.cli.main import main
from kb.core import service
from kb.modules.index import generate_index, render_index
from kb.modules.taxonomy import ensure_matrix, load_taxonomy

CATEGORIES = """version: 1
tie_breaker: "低频可照搬的新项目约束/环境底表 → standards；其余见正式表。"
natures:
  01-confirmed: "定论"
  02-ideas: "想法"
  03-clips: "采集"
categories:
  standards:
    label: 环境与规范
    includes: 低频底座
    excludes: 高频踩坑
  dev:
    label: 研发实践
    includes: 技术解法
    excludes: 全局基线
  design:
    label: 项目设计
    includes: 产品方案
    excludes: 纯技术实现
  brand:
    label: 品牌与自媒体
    includes: 个人 IP
    excludes: 客户报价
  business:
    label: 商业与客户
    includes: 履历与客户
    excludes: 投资
  finance:
    label: 投资与交易
    includes: 宏观与交易
    excludes: 业务报价
  life:
    label: 生活
    includes: 家庭日常
    excludes: 通识阅读
  learning:
    label: 个人通识
    includes: 人文科学
    excludes: 干活资料
  general:
    label: 临时兜底
    includes: 偶发杂项
    excludes: 懒得判断的普通资料
"""

CLIP = """---
updated: 2026-12-26
state: settled
---

# 外部摘录

没有链接也没有来源字段。
"""

IDEA = """---
updated: 2026-12-01
state: open
---

# 待验证猜测

MATRIX-IDEA-FIXTURE
"""


def _seed(root: Path) -> None:
    (root / "categories.yaml").write_text(CATEGORIES, encoding="utf-8")
    ensure_matrix(root)


def _use_root(monkeypatch, root: Path) -> None:
    monkeypatch.setenv("KB_ROOT", str(root))
    monkeypatch.setenv("KB_ALLOW_INDEX_WRITE", "1")
    monkeypatch.delenv("KB_SETTINGS", raising=False)


def test_validate_and_sync_category(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)
    _seed(tmp_path)
    table = load_taxonomy(tmp_path)
    assert "standards" in table.category_keys
    for nature in table.natures:
        for key in table.category_keys:
            readme = tmp_path / nature / key / "README.md"
            assert readme.is_file()
            text = readme.read_text(encoding="utf-8")
            assert "三处同步" in text
            assert table.categories[key].includes in text
    result = service.register_category(
        "pets",
        "宠物",
        "家庭宠物护理笔记",
        "工作工程资料",
    )
    assert result["ok"] is True
    for nature in ("01-confirmed", "02-ideas", "03-clips"):
        path = tmp_path / nature / "pets" / "README.md"
        assert path.is_file()
        assert "宠物" in path.read_text(encoding="utf-8")
    dumped = (tmp_path / "categories.yaml").read_text(encoding="utf-8")
    assert "pets:" in dumped
    rejected = service.commit_distill("01-confirmed", "not-a-class", CLIP)
    assert rejected["ok"] is False
    assert "非法二级分类" in rejected["error"]


def test_index_and_search_exclude_readme_profile_buffer(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)
    _seed(tmp_path)
    (tmp_path / "PROFILE.md").write_text("# 画像\nSECRET-PROFILE-TOKEN\n", encoding="utf-8")
    (tmp_path / "00-clip-buffer" / "raw.md").write_text("# 剪藏\nBUFFER-NEEDLE\n", encoding="utf-8")
    (tmp_path / "01-confirmed" / "standards" / "note.md").write_text(
        "---\nupdated: 2026-12-26\nstate: settled\n---\n# 端口登记\nALPHA-MATRIX\n",
        encoding="utf-8",
    )
    markdown = render_index(tmp_path)
    listed = [line for line in markdown.splitlines() if line.startswith("- `")]
    joined = "\n".join(listed)
    assert "01-confirmed/standards/note.md" in joined
    assert "README.md" not in joined
    assert "PROFILE.md" not in joined
    assert "00-clip-buffer" not in joined
    assert "文档数量：1" in markdown
    found = service.search_knowledge("ALPHA-MATRIX")
    assert found["count"] == 1
    assert found["hits"][0]["path"] == "01-confirmed/standards/note.md"
    hidden = service.search_knowledge("BUFFER-NEEDLE")
    assert hidden["count"] == 0
    profile = service.search_knowledge("SECRET-PROFILE-TOKEN")
    assert profile["count"] == 0


def test_optimistic_lock_conflict(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)
    _seed(tmp_path)
    first = service.commit_distill("01-confirmed", "dev", CLIP.replace("外部摘录", "锁测试甲"))
    assert first["written"] is True
    second = service.commit_distill(
        "01-confirmed",
        "dev",
        CLIP.replace("外部摘录", "锁测试乙"),
        target_path=first["path"],
        expected_hash="0" * 64,
    )
    assert second["status"] == "CONFLICT"
    assert second["written"] is False
    text = (tmp_path / first["path"]).read_text(encoding="utf-8")
    assert "锁测试甲" in text


def test_soft_warnings_and_review_policy(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)
    _seed(tmp_path)
    today = date(2026, 12, 26)
    prepared = service.prepare_distill("03-clips", "dev", CLIP)
    assert "clip_missing_source" in prepared["warnings"]
    assert "demo_missing_license" in prepared["warnings"]
    created = service.commit_distill("02-ideas", "design", IDEA, today=today)
    text = (tmp_path / created["path"]).read_text(encoding="utf-8")
    assert "review: 2027-01-09" in text
    later = service.commit_distill(
        "02-ideas",
        "design",
        text.replace("待验证猜测", "仍待验证"),
        target_path=created["path"],
        today=date(2027, 1, 20),
    )
    updated = (tmp_path / later["path"]).read_text(encoding="utf-8")
    assert "review: 2027-02-03" in updated
    parked = service.commit_distill(
        "02-ideas",
        "design",
        updated.replace("state: open", "state: parked"),
        target_path=later["path"],
        today=date(2027, 1, 20),
    )
    closed = (tmp_path / parked["path"]).read_text(encoding="utf-8")
    assert "state: parked" in closed
    assert "review:" not in closed.split("---", 2)[1]


def test_memory_context_prefers_standards(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)
    _seed(tmp_path)
    (tmp_path / "01-confirmed" / "local-infra-topology.md").write_text("root-copy\n", encoding="utf-8")
    (tmp_path / "01-confirmed" / "standards" / "local-infra-topology.md").write_text("std-copy\n", encoding="utf-8")
    (tmp_path / "01-confirmed" / "standards" / "port-registry.md").write_text("ports\n", encoding="utf-8")
    (tmp_path / "01-confirmed" / "engineering-redlines.md").write_text("red\n", encoding="utf-8")
    payload = service.get_memory_context()
    by_name = {item["name"]: item for item in payload["files"]}
    assert by_name["local-infra-topology.md"]["content"].replace("\r\n", "\n") == "std-copy\n"
    assert by_name["local-infra-topology.md"]["relative_path"] == "01-confirmed/standards/local-infra-topology.md"
    assert by_name["port-registry.md"]["exists"] is True
    assert by_name["engineering-redlines.md"]["relative_path"] == "01-confirmed/engineering-redlines.md"


def test_legacy_tools_can_be_hidden(monkeypatch) -> None:
    import kb.adapters.mcp.server as server

    monkeypatch.setenv("MCP_EXPOSE_LEGACY_TOOLS", "false")
    try:
        importlib.reload(server)
        names = {tool.name for tool in server.mcp._tool_manager.list_tools()}
        assert names == {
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
        }
    finally:
        monkeypatch.setenv("MCP_EXPOSE_LEGACY_TOOLS", "true")
        importlib.reload(server)


def test_secretary_check_due_cli(tmp_path: Path, monkeypatch, capsys) -> None:
    _use_root(monkeypatch, tmp_path)
    _seed(tmp_path)
    (tmp_path / "02-ideas" / "design" / "old.md").write_text(
        "---\nupdated: 2026-12-01\nstate: open\nreview: 2026-12-10\n---\n# 过期想法\n",
        encoding="utf-8",
    )
    (tmp_path / "01-confirmed" / "general" / "a.md").write_text(
        "---\nupdated: 2026-12-26\nstate: settled\ntitle: 同题\n---\n# 同题\n",
        encoding="utf-8",
    )
    (tmp_path / "02-ideas" / "general" / "b.md").write_text(
        "---\nupdated: 2026-12-26\nstate: open\ntitle: 同题\n---\n# 同题\n",
        encoding="utf-8",
    )
    assert main(["secretary", "check-due"]) == 0
    out = capsys.readouterr().out
    assert "due_review" in out
    assert "stale_open" in out
    assert "general_cluster" in out
    scan = service.secretary_scan(today=date(2026, 12, 26))
    kinds = {item["kind"] for item in scan["items"]}
    assert "due_review" in kinds
    assert "general_cluster" in kinds
