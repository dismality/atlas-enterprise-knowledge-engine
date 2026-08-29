from __future__ import annotations

import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "sample_data"
OUTPUT_DIR = SOURCE_DIR / "pdfs"


def build_pdf(source: Path) -> Path:
    output = OUTPUT_DIR / f"{source.stem}.pdf"
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="AtlasTitle",
            parent=styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=24,
            leading=29,
            textColor=colors.HexColor("#10223A"),
            alignment=TA_LEFT,
            spaceAfter=14,
        )
    )
    styles.add(
        ParagraphStyle(
            name="AtlasHeading",
            parent=styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=13,
            textColor=colors.HexColor("#087F89"),
            spaceBefore=10,
            spaceAfter=7,
        )
    )
    styles["BodyText"].leading = 16
    styles["BodyText"].textColor = colors.HexColor("#26374A")

    def footer(canvas, document) -> None:
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#DCE5E9"))
        canvas.line(22 * mm, 17 * mm, A4[0] - 22 * mm, 17 * mm)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#708090"))
        canvas.drawString(22 * mm, 11 * mm, "ATLAS GROUP | FICTIONAL DEMONSTRATION DOCUMENT")
        canvas.drawRightString(A4[0] - 22 * mm, 11 * mm, f"Page {document.page}")
        canvas.restoreState()

    story = []
    paragraphs = re.split(r"\n\s*\n", source.read_text(encoding="utf-8").strip())
    for paragraph in paragraphs:
        clean = paragraph.replace("  \n", "<br/>").replace("\n", " ")
        clean = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", clean)
        if clean.startswith("# "):
            story.append(Paragraph(clean[2:], styles["AtlasTitle"]))
            story.append(Spacer(1, 8))
        elif clean.startswith("## "):
            story.append(Paragraph(clean[3:], styles["AtlasHeading"]))
        else:
            story.append(Paragraph(clean, styles["BodyText"]))
            story.append(Spacer(1, 7))
    document = SimpleDocTemplate(
        str(output),
        pagesize=A4,
        rightMargin=22 * mm,
        leftMargin=22 * mm,
        topMargin=22 * mm,
        bottomMargin=24 * mm,
        title=source.stem.replace("-", " ").title(),
        author="Atlas Group (fictional)",
    )
    document.build(story, onFirstPage=footer, onLaterPages=footer)
    return output


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for source in SOURCE_DIR.glob("*.md"):
        print(build_pdf(source))


if __name__ == "__main__":
    main()
