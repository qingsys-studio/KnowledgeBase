"""Word、Excel、PDF 抽取与损坏文件提示。"""

import json
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import pytest

from kb.mcp.convert import ConvertError, extract_markdown


def _docx(path: Path, paragraphs: list[str]) -> None:
    body = "".join(
        f"<w:p><w:r><w:t>{escape(paragraph)}</w:t></w:r></w:p>" for paragraph in paragraphs
    )
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}</w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("word/document.xml", document)


def _xlsx(path: Path, value: str) -> None:
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    workbook = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>'
    )
    workbook_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
        'Target="worksheets/sheet1.xml"/>'
        "</Relationships>"
    )
    sheet = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        "<sheetData><row r=\"1\"><c r=\"A1\" t=\"inlineStr\"><is><t>"
        f"{escape(value)}</t></is></c></row></sheetData></worksheet>"
    )
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", root_rels)
        archive.writestr("xl/workbook.xml", workbook)
        archive.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        archive.writestr("xl/worksheets/sheet1.xml", sheet)


def _pdf(path: Path, text: str) -> None:
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 18 Tf 72 700 Td ({escaped}) Tj ET\n".encode("ascii")
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        b"4 0 obj\n<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"endstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    blob = b"%PDF-1.4\n"
    offsets = []
    for item in objects:
        offsets.append(len(blob))
        blob += item
    xref_at = len(blob)
    blob += f"xref\n0 {len(objects) + 1}\n".encode("ascii")
    blob += b"0000000000 65535 f \n"
    for offset in offsets:
        blob += f"{offset:010d} 00000 n \n".encode("ascii")
    blob += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_at}\n%%EOF\n".encode("ascii")
    )
    path.write_bytes(blob)


def test_extracts_docx_xlsx_and_pdf(tmp_path: Path) -> None:
    docx = tmp_path / "note.docx"
    xlsx = tmp_path / "sheet.xlsx"
    pdf = tmp_path / "page.pdf"
    _docx(docx, ["PHASE2-DOCX-ANCHOR"])
    _xlsx(xlsx, "PHASE2-XLSX-ANCHOR")
    _pdf(pdf, "PHASE2-PDF-ANCHOR")

    assert "PHASE2-DOCX-ANCHOR" in extract_markdown(docx)
    assert "PHASE2-XLSX-ANCHOR" in extract_markdown(xlsx)
    assert "PHASE2-PDF-ANCHOR" in extract_markdown(pdf)


def test_empty_corrupt_and_encrypted_files_fail_clearly(tmp_path: Path) -> None:
    empty = tmp_path / "empty.docx"
    empty.write_bytes(b"")
    broken = tmp_path / "broken.docx"
    broken.write_bytes(b"this is not a zip")
    locked = tmp_path / "locked.pdf"
    locked.write_bytes(b"%PDF-1.4\nnot-a-real-encrypted-body")

    with pytest.raises(ConvertError, match="文件为空"):
        extract_markdown(empty)
    with pytest.raises(ConvertError, match="校验失败"):
        extract_markdown(broken)
    with pytest.raises(ConvertError, match="无法解析 pdf"):
        extract_markdown(locked)


def test_overlong_docx_goes_to_quarantine_with_source_path(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("KB_ROOT", str(tmp_path))
    monkeypatch.setenv("KB_ALLOW_INDEX_WRITE", "1")
    source = tmp_path / "long.docx"
    _docx(source, ["这是一段用于验收超长阈值的正文。" * 300])

    from kb.mcp import service

    result = service.ingest_document("01-Architecture-SOP", file_path=str(source))

    assert result["status"] == "PENDING_REVIEW"
    assert any("超过 4000" in item for item in result["defects"])
    meta_path = tmp_path / result["meta_path"]
    payload = json.loads(meta_path.read_text(encoding="utf-8"))
    assert payload["source_path"] == str(source.resolve())
    assert (tmp_path / result["path"]).read_text(encoding="utf-8").startswith("---")


def test_password_exception_is_reported_as_encrypted_pdf() -> None:
    from kb.mcp.convert import _explain

    message = _explain(RuntimeError("PDF password required"), ".pdf")
    assert message == "校验失败：PDF 已加密，无法解析"
