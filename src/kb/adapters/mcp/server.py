"""qingsys-kb：本地 stdio MCP。日志只走 stderr。"""

from __future__ import annotations

import logging
import sys

from mcp.server.mcpserver import MCPServer

from kb.config import expose_legacy_mcp_tools
from kb.core import service

logging.basicConfig(stream=sys.stderr, level=logging.INFO, force=True)
LOGGER = logging.getLogger("qingsys-kb")
LOGGER.propagate = False
if not LOGGER.handlers:
    handler = logging.StreamHandler(sys.stderr)
    LOGGER.addHandler(handler)


def build_server() -> MCPServer:
    mcp = MCPServer("qingsys-kb")

    @mcp.tool()
    def get_schema() -> dict:
        """返回 categories.yaml 中的 3×9 性质、分类与并列规则。"""
        return service.get_schema()

    @mcp.tool()
    def recall(query: str, limit: int = 8) -> dict:
        """按定论 → 想法 → 采集分层检索。默认排除归档、缓冲夹与 README/PROFILE。"""
        return service.recall(query, limit)

    @mcp.tool()
    def prepare_distill(
        nature: str,
        category: str,
        raw_markdown: str = "",
        source_path: str = "",
        file_path: str = "",
        review: str = "",
    ) -> dict:
        """入库前校验分类、补 review、给出软警告与合并候选，不写盘。"""
        return service.prepare_distill(
            nature,
            category,
            raw_markdown,
            source_path,
            file_path,
            review=review or None,
        )

    @mcp.tool()
    def commit_distill(
        nature: str,
        category: str,
        raw_markdown: str = "",
        source_path: str = "",
        file_path: str = "",
        review: str = "",
        target_path: str = "",
        expected_mtime: float | None = None,
        expected_hash: str = "",
    ) -> dict:
        """写入 3×9 矩阵。适配器不得绕过本工具直写 .md。"""
        return service.commit_distill(
            nature,
            category,
            raw_markdown,
            source_path,
            file_path,
            review=review or None,
            target_path=target_path,
            expected_mtime=expected_mtime,
            expected_hash=expected_hash or None,
        )

    @mcp.tool()
    def secretary_scan() -> dict:
        """零 Token 巡检：到期 review、长期未动 open、general 聚集、头尾冲突。"""
        return service.secretary_scan()

    @mcp.tool()
    def register_category(key: str, label: str, includes: str, excludes: str) -> dict:
        """登记新二级类：写 categories.yaml，并在三个一级目录同步建夹与 README。"""
        return service.register_category(key, label, includes, excludes)

    @mcp.tool()
    def get_memory_context() -> dict:
        """优先读取 01-confirmed/standards/ 下三份核心文件，找不到再按文件名在 01-confirmed/ 递归。"""
        return service.get_memory_context()

    @mcp.tool()
    def list_buffer(limit: int = 20) -> dict:
        """列出 00-clip-buffer 直属 Markdown 剪藏。只读，不递归，不改文件。"""
        return service.list_buffer(limit)

    @mcp.tool()
    def read_buffer(filename: str, max_chars: int = 12000, offset: int = 0) -> dict:
        """按纯文件名读取 00-clip-buffer 中的一篇剪藏。只读，不写盘，入库仍须 commit_distill。"""
        return service.read_buffer(filename, max_chars, offset)

    @mcp.tool()
    def read_note(path: str, max_chars: int = 12000, offset: int = 0) -> dict:
        """按相对路径读取正式目录中的单篇 Markdown 全文。只读，缓冲夹请改用 read_buffer。"""
        return service.read_note(path, max_chars, offset)

    if expose_legacy_mcp_tools():

        @mcp.tool()
        def search_knowledge(query: str, limit: int = 20) -> dict:
            """兼容旧名。请改用 recall。"""
            return service.search_knowledge(query, limit)

        @mcp.tool()
        def read_knowledge(path: str) -> dict:
            """按相对路径读取笔记。"""
            return service.read_knowledge(path)

        @mcp.tool()
        def ingest_document(
            category: str,
            raw_markdown: str = "",
            source_path: str = "",
            file_path: str = "",
        ) -> dict:
            """兼容旧名。请改用 prepare_distill / commit_distill。category 仍是一级性质。"""
            return service.ingest_document(category, raw_markdown, source_path, file_path)

        @mcp.tool()
        def list_quarantine_queue() -> dict:
            """兼容旧名。请改用 secretary_scan。"""
            return service.list_quarantine_queue()

        @mcp.tool()
        def resolve_quarantine_downgrade(queue_id: str) -> dict:
            """隔离降级已停用。"""
            return service.resolve_quarantine_downgrade(queue_id)

        @mcp.tool()
        def resolve_quarantine_revise(queue_id: str, revised_markdown: str) -> dict:
            """隔离重审已停用。"""
            return service.resolve_quarantine_revise(queue_id, revised_markdown)

    return mcp


mcp = build_server()


def main() -> None:
    LOGGER.info("qingsys-kb stdio MCP ready")
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
