#!/bin/sh
# 提交前运行单元测试。由 .git/hooks/pre-commit 调用。
cd "$(dirname "$0")/../.." || exit 1
if [ -x ".venv/Scripts/python.exe" ]; then
  exec ".venv/Scripts/python.exe" -m pytest -q --tb=line
fi
exec python -m pytest -q --tb=line
