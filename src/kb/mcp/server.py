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
    """检索知识库正文，返回路径和片段。隔离区与归档区不进入结果。需要原文时再调用 read_knowledge。"""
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
    """入库 Markdown，或从 file_path 读取 .md、.docx、.xlsx、.pdf。达标写入业务分区并刷新 INDEX.md；未达标进入 _Quarantine。"""
    return ingest_document_service(category, raw_markdown, source_path, file_path)


@mcp.tool()
def list_quarantine_queue() -> dict:
    """列出 _Quarantine 中待人工裁决的文档 ID、标题、得分和缺陷摘要。"""
    return list_quarantine_queue_service()


@mcp.tool()
def resolve_quarantine_downgrade(queue_id: str) -> dict:
    """确认降级：把隔离稿移入 00-Inbox，写入 status: downgraded，并删除诊断文件。"""
    return resolve_quarantine_downgrade_service(queue_id)


@mcp.tool()
def resolve_quarantine_revise(queue_id: str, revised_markdown: str) -> dict:
    """用人工改写稿覆盖隔离草稿并重新质检。达标则转入业务分区并刷新 INDEX.md。"""
    return resolve_quarantine_revise_service(queue_id, revised_markdown)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
