from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

import zipfile

import docx
import pymupdf

MAX_DOCX_ENTRIES = 500
MAX_DOCX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024  # 50 MB
MAX_DOCX_COMPRESSION_RATIO = 100.0
MAX_PDF_PAGES = 500


async def read_upload_limited(upload_file, max_bytes: int, chunk_size: int = 1024 * 256) -> bytes:
    """Stream an UploadFile in chunks, aborting immediately if total bytes exceed max_bytes."""
    buf = bytearray()
    while True:
        chunk = await upload_file.read(chunk_size)
        if not chunk:
            break
        buf.extend(chunk)
        if len(buf) > max_bytes:
            raise ValueError(f"FILE_TOO_LARGE:{max_bytes}")
    return bytes(buf)


def _check_docx_zip_safety(path: Path) -> None:
    """Reject ZIP bombs / excessive archive expansion before invoking python-docx."""
    if not zipfile.is_zipfile(path):
        raise ValueError("DOCX file is not a valid ZIP container.")
    with zipfile.ZipFile(path, "r") as zf:
        infos = zf.infolist()
        if len(infos) > MAX_DOCX_ENTRIES:
            raise ValueError(f"DOCX archive exceeds maximum entry limit ({MAX_DOCX_ENTRIES}).")
        total_uncompressed = 0
        total_compressed = 0
        for info in infos:
            if info.file_size > MAX_DOCX_UNCOMPRESSED_BYTES:
                raise ValueError("DOCX entry exceeds maximum safe uncompressed size limit.")
            total_uncompressed += info.file_size
            total_compressed += max(info.compress_size, 1)
        if total_uncompressed > MAX_DOCX_UNCOMPRESSED_BYTES:
            raise ValueError("DOCX uncompressed content exceeds maximum safe size limit.")
        if total_compressed > 0 and (total_uncompressed / total_compressed) > MAX_DOCX_COMPRESSION_RATIO:
            raise ValueError("DOCX compression ratio exceeds safe decompression bomb limit.")


@dataclass
class ParsedPage:
    page: int
    text: str


@dataclass
class ParsedDocument:
    source_type: str
    title: str
    raw_text: str
    pages: List[ParsedPage] = field(default_factory=list)
    metadata: Dict[str, Optional[str]] = field(default_factory=dict)

    def to_pages_json(self) -> List[Dict[str, object]]:
        return [{"page": p.page, "text": p.text} for p in self.pages]


def _normalize_text(text: str) -> str:
    # Keep newlines intact so verbatim line snippets remain readable and matchable.
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text.strip()


def parse_pdf(path: Path) -> ParsedDocument:
    pages: List[ParsedPage] = []
    meta: Dict[str, Optional[str]] = {}
    with pymupdf.open(str(path)) as pdf:
        if len(pdf) > MAX_PDF_PAGES:
            raise ValueError(f"PDF exceeds maximum safe page limit ({MAX_PDF_PAGES} pages).")
        if pdf.metadata:
            meta["title"] = (pdf.metadata.get("title") or "").strip() or None
            meta["author"] = (pdf.metadata.get("author") or "").strip() or None
            meta["creation_date"] = (pdf.metadata.get("creationDate") or "").strip() or None
        for idx, page in enumerate(pdf, start=1):
            page_text = _normalize_text(page.get_text("text") or "")
            pages.append(ParsedPage(page=idx, text=page_text))

    combined = "\n\n".join(p.text for p in pages if p.text)
    if not combined:
        raise ValueError("PDF contains no extractable text.")
    return ParsedDocument(
        source_type="pdf",
        title=meta.get("title") or path.name,
        raw_text=combined,
        pages=pages,
        metadata=meta,
    )


def parse_docx(path: Path) -> ParsedDocument:
    _check_docx_zip_safety(path)
    document = docx.Document(str(path))
    chunks: List[str] = []

    for para in document.paragraphs:
        t = para.text.strip()
        if t:
            chunks.append(t)

    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
            if any(cells):
                # Preserve table structure as "Key: Value" when 2 columns, else pipe-separated.
                if len(cells) == 2 and cells[0] and cells[1]:
                    chunks.append(f"{cells[0]}: {cells[1]}")
                else:
                    chunks.append(" | ".join(c for c in cells if c))

    combined = _normalize_text("\n".join(chunks))
    if not combined:
        raise ValueError("DOCX contains no extractable text.")

    title = (document.core_properties.title or "").strip() or path.name
    meta: Dict[str, Optional[str]] = {
        "title": title,
        "author": (document.core_properties.author or "").strip() or None,
    }
    if document.core_properties.created:
        meta["created"] = document.core_properties.created.strftime("%Y-%m-%d")
    if document.core_properties.modified:
        meta["modified"] = document.core_properties.modified.strftime("%Y-%m-%d")

    return ParsedDocument(
        source_type="docx",
        title=title,
        raw_text=combined,
        pages=[ParsedPage(page=1, text=combined)],
        metadata=meta,
    )


def parse_txt(path: Path) -> ParsedDocument:
    raw = path.read_bytes()
    try:
        decoded = raw.decode("utf-8")
    except UnicodeDecodeError:
        decoded = raw.decode("latin-1", errors="replace")
    combined = _normalize_text(decoded)
    if not combined:
        raise ValueError("TXT file is empty.")
    return ParsedDocument(
        source_type="txt",
        title=path.name,
        raw_text=combined,
        pages=[ParsedPage(page=1, text=combined)],
        metadata={"title": path.name},
    )


def parse_file(path: Path) -> ParsedDocument:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return parse_pdf(path)
    if suffix == ".docx":
        return parse_docx(path)
    if suffix == ".txt":
        return parse_txt(path)
    raise ValueError(f"Unsupported file type: {suffix}")


def validate_upload_magic(extension: str, content: bytes) -> bool:
    """Basic magic-byte verification to ensure file contents match extension."""
    ext = extension.lower()
    if ext == ".pdf":
        return content.startswith(b"%PDF-")
    if ext == ".docx":
        # DOCX is a ZIP archive starting with PK\x03\x04
        return content.startswith(b"PK\x03\x04") or content.startswith(b"PK\x05\x06")
    if ext in (".txt", ".csv", ".json"):
        # Reject binary files containing NUL bytes
        return b"\x00" not in content[:2048]
    if ext == ".png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    if ext in (".jpg", ".jpeg"):
        return content.startswith(b"\xff\xd8\xff")
    if ext == ".webp":
        return len(content) >= 12 and content.startswith(b"RIFF") and content[8:12] == b"WEBP"
    return False


def find_page_for_snippet(pages_json: Optional[List[Dict[str, object]]], snippet: str) -> Optional[int]:
    if not pages_json or not snippet:
        return None
    snippet_norm = " ".join(snippet.split()).lower()
    for p in pages_json:
        page_text = str(p.get("text") or "")
        if snippet in page_text:
            return int(p.get("page", 1))
        if snippet_norm and snippet_norm in " ".join(page_text.split()).lower():
            return int(p.get("page", 1))
    return 1
