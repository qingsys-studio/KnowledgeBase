"""入库文件名清洗、截断与预览路径一致性。"""

from __future__ import annotations

from pathlib import Path

from kb.core.service import _safe_stem, commit_distill, prepare_distill
from kb.modules.taxonomy import ensure_matrix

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
    excludes: 业务报价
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

REGRESSION_TITLE = "落日之后 · After Sunset——单文件 3D 城市（GPT-6.3 Astra in Codex）"


def _seed(root: Path) -> None:
    (root / "categories.yaml").write_text(CATEGORIES, encoding="utf-8")
    ensure_matrix(root)


def _use_root(monkeypatch, root: Path) -> None:
    monkeypatch.setenv("KB_ROOT", str(root))
    monkeypatch.setenv("KB_ALLOW_INDEX_WRITE", "1")
    monkeypatch.delenv("KB_SETTINGS", raising=False)


def _note(title: str) -> str:
    return (
        "---\nupdated: 2026-12-28\nstate: settled\nsource: https://example.com/clip\n---\n\n"
        f"# {title}\n\nFILENAME-FIXTURE\n"
    )


def test_regression_title_keeps_version_and_closed_brackets() -> None:
    stem = _safe_stem(REGRESSION_TITLE)

    assert "6.3" in stem
    assert "Astra" in stem
    assert "（" not in stem or "）" in stem
    assert not stem.endswith("（")
    assert "GPT-在-Co" not in stem
    assert stem == "落日之后-·-After-Sunset——单文件-3D-城市（GPT-6.3-Astra-in-Codex）"


def test_long_mixed_title_respects_limits_and_cleans_brackets() -> None:
    title = (
        "超长中英混排标题 Alpha Beta Gamma Delta——"
        "第二段说明文字继续拉长以便触发上限，并且在尾部留下未完成括号"
        "（GPT-6.3 Astra in Codex 以及更多英文单词 VersionNumber）"
    )
    stem = _safe_stem(title)

    assert len(stem) <= 80
    assert len(stem.encode("utf-8")) <= 180
    assert stem.count("（") == stem.count("）")
    assert stem.count("(") == stem.count(")")
    assert not stem.endswith(("（", "(", "-", "·", "—", "：", ":", " "))
    assert "6.3" in stem or "——" in stem or "-" in stem


def test_short_title_stays_intact() -> None:
    assert _safe_stem("端口登记") == "端口登记"
    assert _safe_stem("After Sunset") == "After-Sunset"
    assert not _safe_stem("After Sunset").endswith("-")


def test_windows_obsidian_illegal_chars_and_reserved_names() -> None:
    stem = _safe_stem('笔记<>:"/\\|?*#^[] 标题. ')
    assert all(char not in stem for char in '<>:"/\\|?*#^[]')
    assert not stem.endswith((" ", "."))
    assert _safe_stem("CON") == "CON-note"
    assert _safe_stem("com1") == "com1-note"
    assert _safe_stem("LPT9") == "LPT9-note"
    assert _safe_stem("   ") == "note"
    assert _safe_stem("...") == "note"


def test_prepare_preview_path_matches_commit(tmp_path: Path, monkeypatch) -> None:
    _use_root(monkeypatch, tmp_path)
    _seed(tmp_path)
    raw = _note(REGRESSION_TITLE)

    prepared = prepare_distill("03-clips", "dev", raw)
    committed = commit_distill("03-clips", "dev", raw)

    assert prepared["ok"] is True
    assert committed["written"] is True
    assert prepared["path"] == committed["path"]
    assert prepared["path"].endswith(
        "落日之后-·-After-Sunset——单文件-3D-城市（GPT-6.3-Astra-in-Codex）.md"
    )
    assert (tmp_path / committed["path"]).is_file()
