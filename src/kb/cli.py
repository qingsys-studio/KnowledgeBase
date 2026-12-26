"""命令行入口：index、lint、search。"""

from __future__ import annotations

import argparse
import sys

from kb.config import kb_root
from kb.indexer import generate_index
from kb.linter import lint_library
from kb.search import search_library


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kb", description="024-KnowledgeBase 无头工具")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("index", help="生成 INDEX.md；写开关关闭时只输出文本")
    commands.add_parser("lint", help="检查轻量头 updated/state/review 与相对链接")
    search = commands.add_parser("search", help="在内存中检索 Markdown 与文本")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=20)
    args = parser.parse_args(argv)

    root = kb_root()
    if not root.is_dir():
        print(f"知识库根目录不可用: {root}", file=sys.stderr)
        return 2

    if args.command == "index":
        result = generate_index(root)
        sys.stdout.write(result.markdown)
        if result.written:
            print(f"已写入 {result.target}", file=sys.stderr)
        else:
            print("KB_ALLOW_INDEX_WRITE=0，未写入 INDEX.md", file=sys.stderr)
        return 0

    if args.command == "lint":
        report = lint_library(root)
        for finding in report.findings:
            print(f"{finding.severity}\t{finding.path}\t{finding.code}\t{finding.message}")
        print(f"错误 {len(report.errors)}，警告 {len(report.warnings)}")
        return 1 if report.errors else 0

    if args.limit < 1:
        print("limit 必须大于 0", file=sys.stderr)
        return 2
    result = search_library(root, args.query, args.limit)
    hits = result["hits"]
    if not isinstance(hits, list):
        return 2
    for hit in hits:
        print(f"{hit['path']}:{hit['line']}: {hit['snippet']}")
    print(f"匹配 {result['count']}，扫描 {result['scanned_files']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
