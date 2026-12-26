"""命令行入口：index、lint、search、secretary check-due。"""

from __future__ import annotations

import argparse
import sys

from kb.config import kb_root
from kb.core import service


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kb", description="024-KnowledgeBase 无头工具")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("index", help="生成 INDEX.md；写开关关闭时只输出文本")
    commands.add_parser("lint", help="检查轻量头 updated/state/review 与相对链接")
    search = commands.add_parser("search", help="在内存中检索 Markdown 与文本")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=20)
    secretary = commands.add_parser("secretary", help="零 Token 秘书巡检")
    secretary_commands = secretary.add_subparsers(dest="secretary_command", required=True)
    secretary_commands.add_parser("check-due", help="输出到期 review、长期未动 open 与 general 聚集")
    args = parser.parse_args(argv)

    root = kb_root()
    if not root.is_dir():
        print(f"知识库根目录不可用: {root}", file=sys.stderr)
        return 2

    if args.command == "index":
        result = service.build_index()
        sys.stdout.write(str(result["markdown"]))
        if result["written"]:
            print(f"已写入 {result['path']}", file=sys.stderr)
        else:
            print("KB_ALLOW_INDEX_WRITE=0，未写入 INDEX.md", file=sys.stderr)
        return 0

    if args.command == "lint":
        report = service.lint()
        for finding in list(report["errors"]) + list(report["warnings"]):
            print(f"{finding['severity']}\t{finding['path']}\t{finding['code']}\t{finding['message']}")
        print(f"错误 {report['error_count']}，警告 {report['warning_count']}")
        return 1 if report["error_count"] else 0

    if args.command == "secretary":
        text = service.secretary_check_due_text()
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
        return 0

    if args.limit < 1:
        print("limit 必须大于 0", file=sys.stderr)
        return 2
    result = service.search_knowledge(args.query, args.limit)
    hits = result["hits"]
    if not isinstance(hits, list):
        return 2
    for hit in hits:
        print(f"{hit['path']}:{hit.get('line', 0)}: {hit['snippet']}")
    print(f"匹配 {result['count']}，扫描 {result.get('scanned_files', 0)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
