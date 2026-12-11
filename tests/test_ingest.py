"""入库质检：硬规则、套话占比、含金量与查重。"""

from pathlib import Path

from kb.linter.ingest import assess_for_ingest, net_hanzi

PASSING = """---
title: pytest 找不到 kb 包的根因
category: 01-Architecture-SOP
status: active
updated: 2026-12-11
tags:
  - pytest
  - python
---

# pytest 找不到 kb 包

## 根因

Python 3.12.10 在仓库根执行系统解释器时，收集阶段抛出 `ModuleNotFoundError: No module named 'kb'`。根因是进程没有读取 `pyproject.toml` 里的 `pythonpath = ["src"]`，`src/kb` 不在模块搜索路径中。KB-E2E-PHASE1-20261211-INGEST 只作为本次卡片的唯一锚点。

## 处理

1. 改用仓库 `.venv` 的 `python.exe -m pytest`。
2. 核对 `pyproject.toml` 仍包含 `pythonpath = ["src"]`。
3. 看到退出码 0 后再继续提交。

**结论：收集失败时先核对解释器是仓库 .venv，再确认 pythonpath 指向 src，不要改业务分区目录名。**

## 复用条件

适用于 024-KnowledgeBase 0.1.0 的本地测试。验证方式是在仓库根运行 `.venv` 的 pytest，返回码为 0。
"""

SHORT = """---
title: 随手感想
category: 01-Architecture-SOP
status: active
updated: 2026-12-11
tags:
  - fluff
---

## 感想

在当今快速发展的时代，赋能、抓手、闭环。综上所述，高质量发展具有重要意义。
"""


def test_passing_note_clears_both_gates(tmp_path: Path) -> None:
    report = assess_for_ingest(PASSING, tmp_path)

    assert report.hard_failures == []
    assert report.net_hanzi >= 80
    assert report.fluff_ratio <= 0.20
    assert report.score >= 7
    assert report.accepted is True
    assert report.status == "ACCEPTED"


def test_short_fluff_is_rejected() -> None:
    report = assess_for_ingest(SHORT)

    assert report.accepted is False
    assert report.status == "PENDING_REVIEW"
    assert any("低于 80" in item for item in report.hard_failures)
    assert report.fluff_ratio > 0.20
    assert any("空洞套话" in item for item in report.defects)


def test_duplicate_returns_existing_path(tmp_path: Path) -> None:
    target = tmp_path / "01-Architecture-SOP" / "existing.md"
    target.parent.mkdir(parents=True)
    target.write_text(PASSING, encoding="utf-8")

    report = assess_for_ingest(PASSING, tmp_path)

    assert report.status == "DUPLICATE"
    assert report.duplicate_of == "01-Architecture-SOP/existing.md"
    assert report.accepted is False


def test_code_blocks_and_urls_do_not_count_as_hanzi() -> None:
    body = "正文甲乙丙\n```\n汉字不应计入代码块\n```\nhttps://example.com/汉字\n"
    assert net_hanzi(body) == 5
