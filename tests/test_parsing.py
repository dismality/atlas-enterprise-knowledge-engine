from pathlib import Path

from atlas.parsing import parse_document

ROOT = Path(__file__).resolve().parents[1]


def test_sample_pdf_preserves_page_text() -> None:
    pages = parse_document(ROOT / "sample_data" / "pdfs" / "purchasing-policy.pdf")

    assert pages
    assert pages[0].page_number == 1
    normalized = " ".join(pages[0].text.split())
    assert "Finance Director" in normalized
