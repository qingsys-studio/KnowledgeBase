"""兼容旧入口：python -m kb.mcp.server。"""

from kb.adapters.mcp.server import main, mcp

__all__ = ["main", "mcp"]

if __name__ == "__main__":
    main()
