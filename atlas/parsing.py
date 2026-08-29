from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from atlas.domain import ParsedPage

SUPPORTED_SUFFIXES = {".pdf", ".txt", ".md"}


class UnsupportedDocumentError(ValueError):
    pass


def parse_document(path: Path) -> list[ParsedPage]:
    """Extract page-aware text while keeping source files local."""

    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise UnsupportedDocumentError(
            f"Unsupported file type '{suffix}'. Upload PDF, TXT, or Markdown."
        )
    if suffix == ".pdf":
        reader = PdfReader(str(path))
        pages = [
            ParsedPage(page_number=index, text=(page.extract_text() or "").strip())
            for index, page in enumerate(reader.pages, start=1)
        ]
    else:
        pages = [ParsedPage(page_number=1, text=path.read_text(encoding="utf-8").strip())]

    return [page for page in pages if page.text]
