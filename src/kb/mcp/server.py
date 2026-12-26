"""qingsys-kb：本地 stdio MCP。知识库根目录与写开关只来自环境变量。"""

from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from kb.mcp.service import (
    ingest_document as ingest_document_service,
    list_quarantine_queue as list_quarantine_queue_service,
    read_knowledge as read_knowledge_service,
    resolve_quarantine_downgrade as resolve_quarantine_downgrade_service,
    resolve_quarantine_revise as resolve_quarantine_revise_service,
    search_knowledge as search_knowledge_service,
)

mcp = MCPServer("qingsys-kb")


@mcp.tool()
def search_knowledge(query: str, limit: int = 20) -> dict:
    """检索知识库正文，返回路径和片段。默认排除 99-archive。需要原文时再调用 read_knowledge。"""
    return search_knowledge_service(query, limit)


@mcp.tool()
def read_knowledge(path: str) -> dict:
    """按知识库内相对路径读取完整笔记。全局索引用 INDEX.md。"""
    return read_knowledge_service(path)


@mcp.tool()
def ingest_document(
    category: str,
    raw_markdown: str = "",
    source_path: str = "",
    file_path: str = "",
) -> dict:
    """入库 Markdown，或从 file_path 读取 .md、.docx、.xlsx、.pdf。只接受 01-confirmed、02-ideas、03-clips。相似稿返回合并候选，不进隔离区。"""
    return ingest_document_service(category, raw_markdown, source_path, file_path)


@mcp.tool()
def list_quarantine_queue() -> dict:
    """列出到期 review 与长期未动的 open 条目。隔离队列已停用，本工具保留旧名以便兼容挂载。"""
    return list_quarantine_queue_service()


@mcp.tool()
def resolve_quarantine_downgrade(queue_id: str) -> dict:
    """隔离降级已停用。调用后返回清晰提示，不会写回旧目录。"""
    return resolve_quarantine_downgrade_service(queue_id)


@mcp.tool()
def resolve_quarantine_revise(queue_id: str, revised_markdown: str) -> dict:
    """隔离重审已停用。调用后返回清晰提示，不会写回旧目录。"""
    return resolve_quarantine_revise_service(queue_id, revised_markdown)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
