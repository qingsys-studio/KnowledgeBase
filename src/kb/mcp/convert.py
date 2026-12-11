"""把 Markdown、Word、Excel 和 PDF 抽成 Markdown 文本。"""

from __future__ import annotations

import zipfile
from pathlib import Path

SUPPORTED_SUFFIXES = frozenset({".md", ".docx", ".xlsx", ".pdf"})


class ConvertError(ValueError):
    """解析失败。消息可直接返回给调用方。"""


def _explain(exc: Exception, suffix: str) -> str:
    text = f"{exc.__class__.__name__}: {exc}".lower()
    if any(token in text for token in ("password", "encrypt", "encrypted", "decrypt")):
        return "校验失败：PDF 已加密，无法解析"
    if isinstance(exc, zipfile.BadZipFile) or any(
        token in text for token in ("bad zip", "not a zip", "bad magic", "decompress", "bad crc")
    ):
        return "校验失败：文件损坏或不是有效的 Office 压缩包"
    kind = suffix.lstrip(".") or "未知"
    return f"校验失败：无法解析 {kind} 文件（{exc.__class__.__name__}）"


def extract_markdown(path: Path) -> str:
    if not path.is_file():
        raise ConvertError(f"校验失败：找不到文件 {path}")
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise ConvertError(f"校验失败：无法读取文件（{exc.__class__.__name__}）") from exc
    if size == 0:
        raise ConvertError("校验失败：文件为空")
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise ConvertError("校验失败：只接受 .md、.docx、.xlsx、.pdf")
    if suffix in {".docx", ".xlsx"} and not zipfile.is_zipfile(path):
        raise ConvertError("校验失败：文件损坏或不是有效的 Office 压缩包")
    if suffix == ".md":
        try:
            return path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ConvertError("校验失败：Markdown 无法按 UTF-8 解码") from exc
        except OSError as exc:
            raise ConvertError(f"校验失败：无法读取文件（{exc.__class__.__name__}）") from exc
    try:
        from markitdown import MarkItDown

        result = MarkItDown().convert(str(path))
    except ConvertError:
        raise
    except Exception as exc:
        raise ConvertError(_explain(exc, suffix)) from exc
    text = getattr(result, "text_content", None)
    if not isinstance(text, str) or not text.strip():
        raise ConvertError("校验失败：解析结果为空")
    if suffix == ".pdf" and text.lstrip().startswith("%PDF"):
        raise ConvertError("校验失败：无法解析 pdf 文件")
    return text
