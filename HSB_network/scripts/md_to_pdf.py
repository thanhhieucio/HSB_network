"""Render handover markdown -> PDF using reportlab.

Minimal markdown subset: # / ## / ### headings, GitHub tables, fenced
code blocks, bullet lists, bold/italic inline, paragraphs. Tieng Viet
UTF-8 NFC. Font: DejaVu Sans (shipped with reportlab via matplotlib?
fallback to Helvetica nếu không có) — sẽ thử tải DejaVu từ system fonts
Windows; nếu không có, fallback sang built-in Helvetica + ép chuyển
diacritics qua sẵn (Helvetica có WinAnsi đủ dùng cho tiếng Việt vì
RouterOS encoding).
"""
from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


FONT_REGULAR = "Body"
FONT_BOLD = "BodyBold"
FONT_MONO = "Mono"


def register_fonts() -> None:
    """Tim font Unicode trên Windows. Ưu tiên Arial (đầy đủ tiếng Việt)."""
    candidates_regular = [
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\DejaVuSans.ttf",
    ]
    candidates_bold = [
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\DejaVuSans-Bold.ttf",
    ]
    candidates_mono = [
        r"C:\Windows\Fonts\consola.ttf",
        r"C:\Windows\Fonts\cour.ttf",
    ]

    def first_existing(paths: list[str]) -> str | None:
        for p in paths:
            if Path(p).is_file():
                return p
        return None

    reg = first_existing(candidates_regular)
    bold = first_existing(candidates_bold)
    mono = first_existing(candidates_mono)
    if not reg or not bold or not mono:
        raise RuntimeError("Khong tim thay font Unicode he thong")
    pdfmetrics.registerFont(TTFont(FONT_REGULAR, reg))
    pdfmetrics.registerFont(TTFont(FONT_BOLD, bold))
    pdfmetrics.registerFont(TTFont(FONT_MONO, mono))


def make_styles() -> dict:
    base = getSampleStyleSheet()
    styles = {
        "title": ParagraphStyle(
            "Title", parent=base["Title"],
            fontName=FONT_BOLD, fontSize=20, leading=24, spaceAfter=12,
            textColor=colors.HexColor("#0B3D91"),
        ),
        "h1": ParagraphStyle(
            "H1", parent=base["Heading1"],
            fontName=FONT_BOLD, fontSize=16, leading=20,
            spaceBefore=12, spaceAfter=8,
            textColor=colors.HexColor("#0B3D91"),
        ),
        "h2": ParagraphStyle(
            "H2", parent=base["Heading2"],
            fontName=FONT_BOLD, fontSize=13, leading=17,
            spaceBefore=10, spaceAfter=6,
            textColor=colors.HexColor("#1F4E79"),
        ),
        "h3": ParagraphStyle(
            "H3", parent=base["Heading3"],
            fontName=FONT_BOLD, fontSize=11, leading=15,
            spaceBefore=8, spaceAfter=4,
            textColor=colors.HexColor("#2E74B5"),
        ),
        "body": ParagraphStyle(
            "Body", parent=base["BodyText"],
            fontName=FONT_REGULAR, fontSize=9.5, leading=13,
            spaceAfter=4, alignment=TA_LEFT,
        ),
        "bullet": ParagraphStyle(
            "Bullet", parent=base["BodyText"],
            fontName=FONT_REGULAR, fontSize=9.5, leading=13,
            leftIndent=14, bulletIndent=2, spaceAfter=2,
        ),
        "code": ParagraphStyle(
            "Code", parent=base["Code"],
            fontName=FONT_MONO, fontSize=8, leading=10,
            leftIndent=8, rightIndent=8,
            backColor=colors.HexColor("#F4F4F4"),
            borderColor=colors.HexColor("#DDDDDD"),
            borderWidth=0.5, borderPadding=4,
            spaceBefore=4, spaceAfter=4,
        ),
        "table_cell": ParagraphStyle(
            "TableCell", parent=base["BodyText"],
            fontName=FONT_REGULAR, fontSize=8, leading=10,
        ),
        "table_header": ParagraphStyle(
            "TableHeader", parent=base["BodyText"],
            fontName=FONT_BOLD, fontSize=8.5, leading=10,
            textColor=colors.white,
        ),
    }
    return styles


INLINE_BOLD = re.compile(r"\*\*(.+?)\*\*")
INLINE_ITALIC = re.compile(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)")
INLINE_CODE = re.compile(r"`([^`]+)`")


def inline(text: str) -> str:
    # Escape XML first
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = INLINE_BOLD.sub(r"<b>\1</b>", text)
    text = INLINE_ITALIC.sub(r"<i>\1</i>", text)
    text = INLINE_CODE.sub(
        r'<font name="Mono" size="8.5">\1</font>', text,
    )
    return text


def parse_table(lines: list[str], start: int) -> tuple[list[list[str]], int]:
    """Parse a GFM table starting at lines[start]. Returns (rows, next_idx)."""
    rows: list[list[str]] = []
    i = start
    while i < len(lines):
        ln = lines[i].rstrip()
        if not ln.startswith("|"):
            break
        # Skip separator row of dashes
        cells = [c.strip() for c in ln.strip("|").split("|")]
        if all(re.fullmatch(r":?-+:?", c) for c in cells):
            i += 1
            continue
        rows.append(cells)
        i += 1
    return rows, i


def build_flowables(md_text: str, styles: dict) -> list:
    flow: list = []
    lines = md_text.splitlines()
    i = 0
    in_code = False
    code_buf: list[str] = []
    while i < len(lines):
        ln = lines[i]
        stripped = ln.rstrip()

        if stripped.startswith("```"):
            if in_code:
                code_text = "\n".join(code_buf)
                code_text_escaped = (
                    code_text.replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;")
                    .replace("\n", "<br/>")
                )
                flow.append(Paragraph(code_text_escaped, styles["code"]))
                code_buf = []
                in_code = False
            else:
                in_code = True
            i += 1
            continue

        if in_code:
            code_buf.append(ln)
            i += 1
            continue

        if stripped.startswith("# "):
            flow.append(Paragraph(inline(stripped[2:].strip()), styles["title"]))
        elif stripped.startswith("## "):
            flow.append(Paragraph(inline(stripped[3:].strip()), styles["h1"]))
        elif stripped.startswith("### "):
            flow.append(Paragraph(inline(stripped[4:].strip()), styles["h2"]))
        elif stripped.startswith("#### "):
            flow.append(Paragraph(inline(stripped[5:].strip()), styles["h3"]))
        elif stripped.startswith("|") and i + 1 < len(lines) and "---" in lines[i + 1]:
            rows, next_i = parse_table(lines, i)
            if rows:
                header = rows[0]
                data_rows = rows[1:]
                ncols = len(header)
                table_data: list[list] = []
                table_data.append([
                    Paragraph(inline(c), styles["table_header"]) for c in header
                ])
                for r in data_rows:
                    while len(r) < ncols:
                        r.append("")
                    table_data.append([
                        Paragraph(inline(c), styles["table_cell"]) for c in r[:ncols]
                    ])
                # Auto col widths: equal share of usable 17cm
                col_w = (17 * cm) / ncols
                tbl = Table(table_data, colWidths=[col_w] * ncols, repeatRows=1)
                tbl.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E79")),
                    ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#999999")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 3),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                     [colors.white, colors.HexColor("#F2F2F2")]),
                ]))
                flow.append(tbl)
                flow.append(Spacer(1, 6))
            i = next_i
            continue
        elif stripped.startswith("- "):
            flow.append(Paragraph(
                inline(stripped[2:].strip()), styles["bullet"], bulletText="•",
            ))
        elif re.match(r"^\d+\.\s", stripped):
            text = re.sub(r"^\d+\.\s", "", stripped)
            num = re.match(r"^(\d+)\.", stripped).group(1)
            flow.append(Paragraph(
                inline(text), styles["bullet"], bulletText=f"{num}.",
            ))
        elif stripped == "---":
            flow.append(Spacer(1, 6))
        elif stripped == "":
            flow.append(Spacer(1, 4))
        else:
            flow.append(Paragraph(inline(stripped), styles["body"]))
        i += 1
    return flow


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: md_to_pdf.py <input.md> <output.pdf>")
        return 2
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2])
    text = src.read_text(encoding="utf-8")
    text = unicodedata.normalize("NFC", text)
    register_fonts()
    styles = make_styles()
    flow = build_flowables(text, styles)
    doc = SimpleDocTemplate(
        str(dst), pagesize=A4,
        leftMargin=2 * cm, rightMargin=2 * cm,
        topMargin=2 * cm, bottomMargin=2 * cm,
        title="Bàn giao hạ tầng mạng HSB - 2026-06-09",
        author="HSB IT",
    )
    doc.build(flow)
    print(f"OK -> {dst} ({dst.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
