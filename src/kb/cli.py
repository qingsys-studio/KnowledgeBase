"""兼容旧入口。"""

from kb.adapters.cli.main import main

__all__ = ["main"]

if __name__ == "__main__":
    raise SystemExit(main())
