"""Generate dark-themed PDF resumes from parsed resume data."""

import os
from pathlib import Path
from threading import Lock
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

def _escape_text(value: object) -> str:
    """Escape XML markup and discard characters forbidden by XML 1.0."""
    text = str(value)
    safe_text = "".join(
        character
        for character in text
        if (
            ord(character) in (0x09, 0x0A, 0x0D)
            or 0x20 <= ord(character) <= 0xD7FF
            or 0xE000 <= ord(character) <= 0xFFFD
            or 0x10000 <= ord(character) <= 0x10FFFF
        )
    )
    return escape(safe_text, {'"': '&quot;', "'": '&apos;'})


FONT_SETS = (
    (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ),
    (
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ),
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    (
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    ),
    ("/Library/Fonts/Arial.ttf", "/Library/Fonts/Arial Bold.ttf"),
)

FONT_DIR_ENV = "HH_RTF2PDF_FONT_DIR"
FONT_REGULAR = "HHRTF2PDF-Regular"
FONT_BOLD = "HHRTF2PDF-Bold"
_FONT_REGISTRATION_LOCK = Lock()

WHITE = HexColor("#E8E6E1")
DIM = HexColor("#9AA0A6")
ACCENT = HexColor("#E0A030")
BG = HexColor("#0D0F12")
LINE = HexColor("#2A2E35")


def _font_candidates() -> list[tuple[str, str]]:
    """Return custom font files first, followed by platform font candidates."""
    candidates: list[tuple[str, str]] = []
    configured_dir = os.getenv(FONT_DIR_ENV)
    if configured_dir:
        font_dir = Path(configured_dir).expanduser()
        candidates.extend(
            [
                (
                    str(font_dir / "DejaVuSans.ttf"),
                    str(font_dir / "DejaVuSans-Bold.ttf"),
                ),
                (
                    str(font_dir / "LiberationSans-Regular.ttf"),
                    str(font_dir / "LiberationSans-Bold.ttf"),
                ),
                (str(font_dir / "Arial.ttf"), str(font_dir / "Arial Bold.ttf")),
            ]
        )
    candidates.extend(FONT_SETS)
    return candidates


def _register_fonts() -> None:
    """Register an available font pair without colliding with other libraries."""
    with _FONT_REGISTRATION_LOCK:
        registered = set(pdfmetrics.getRegisteredFontNames())
        if FONT_REGULAR in registered and FONT_BOLD in registered:
            return

        for regular, bold in _font_candidates():
            if os.path.isfile(regular) and os.path.isfile(bold):
                if FONT_REGULAR not in registered:
                    pdfmetrics.registerFont(TTFont(FONT_REGULAR, regular))
                if FONT_BOLD not in registered:
                    pdfmetrics.registerFont(TTFont(FONT_BOLD, bold))
                return
        raise RuntimeError(
            "Не найдена пара шрифтов с поддержкой кириллицы. "
            f"Установите DejaVu Sans или задайте {FONT_DIR_ENV}."
        )

def generate_pdf(data: dict, output_path: str | Path) -> None:
    """Render parsed resume data to a PDF file."""
    _register_fonts()
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)

    def style(name: str, **kwargs: object) -> ParagraphStyle:
        font_name = kwargs.pop("font_name", FONT_REGULAR)
        font_size = kwargs.pop("font_size", 10)
        leading = kwargs.pop("leading", 14)
        text_color = kwargs.pop("text_color", WHITE)
        return ParagraphStyle(
            name,
            fontName=str(font_name),
            fontSize=float(font_size),
            leading=float(leading),
            textColor=text_color,
            **kwargs,
        )

    h2_style = style(
        "section-heading",
        font_name=FONT_BOLD,
        font_size=9,
        text_color=ACCENT,
        spaceAfter=4,
        leading=12,
    )
    h3_style = style(
        "item-heading",
        font_name=FONT_BOLD,
        font_size=11,
        leading=14,
        spaceBefore=6,
    )
    date_style = style("date", text_color=DIM, font_size=9, leading=12, alignment=2)
    company_style = style(
        "company",
        text_color=DIM,
        font_size=9,
        leading=12,
        spaceAfter=4,
    )
    body_style = style("body", font_size=10, leading=14)
    bullet_style = style(
        "bullet",
        font_size=10,
        leading=14,
        leftIndent=10,
        bulletIndent=0,
        spaceBefore=2,
    )
    small_style = style("small", text_color=DIM, font_size=9, leading=12)

    def section_heading(title: str) -> list:
        return [
            Paragraph(_escape_text(title.upper()), h2_style),
            HRFlowable(width="100%", thickness=0.5, color=LINE, spaceAfter=6),
        ]

    story = [
        Paragraph(
            _escape_text(str(data.get("name", ""))),
            style("name", font_name=FONT_BOLD, font_size=22, leading=26),
        ),
        Paragraph(
            _escape_text(str(data.get("position", ""))),
            style("position", text_color=DIM, font_size=11, leading=14, spaceBefore=2),
        ),
    ]

    contacts = [
        str(data.get(key, "")).strip()
        for key in ("contact_email", "contact_telegram", "contact_github")
        if data.get(key)
    ]
    if contacts:
        story.append(
            Paragraph(
                _escape_text(" | ".join(contacts)),
                style("contacts", text_color=DIM, font_size=9, spaceBefore=6),
            )
        )
    story.extend([
        Spacer(1, 5),
        HRFlowable(width="100%", thickness=1.5, color=ACCENT, spaceAfter=0),
        Spacer(1, 10),
    ])

    about = str(data.get("about", "")).strip()
    if about:
        story.extend(section_heading("О себе"))
        story.extend([
            Paragraph(_escape_text(about).replace("\n", "<br/>"), body_style),
            Spacer(1, 10),
        ])

    experience = data.get("experience") or []
    if experience:
        story.extend(section_heading("Опыт работы"))
        for index, job in enumerate(experience):
            if index:
                story.append(Spacer(1, 8))
            row = Table(
                [[
                    Paragraph(_escape_text(str(job.get("role", ""))), h3_style),
                    Paragraph(_escape_text(str(job.get("dates", ""))), date_style),
                ]],
                colWidths=[None, 35 * mm],
            )
            row.setStyle(TableStyle([
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]))
            story.extend([
                row,
                Paragraph(_escape_text(str(job.get("company", ""))), company_style),
            ])
            for bullet in job.get("bullets") or []:
                story.append(
                    Paragraph(_escape_text(str(bullet)), bullet_style, bulletText="–")
                )

    skills = data.get("skills") or []
    if skills:
        story.extend(section_heading("Навыки"))
        unique_skills = list(
            dict.fromkeys(
                str(skill).strip()
                for skill in skills
                if str(skill).strip()
            )
        )
        story.extend([
            Paragraph(_escape_text(", ".join(unique_skills)), body_style),
            Spacer(1, 10),
        ])

    education = data.get("education") or []
    if education:
        story.extend(section_heading("Образование"))
        for item in education:
            story.extend([
                Paragraph(_escape_text(str(item.get("institution", ""))), h3_style),
                Paragraph(_escape_text(str(item.get("degree", ""))), body_style),
                Paragraph(_escape_text(str(item.get("dates", ""))), small_style),
                Spacer(1, 6),
            ])

    courses = data.get("courses") or []
    if courses:
        story.extend(section_heading("Курсы"))
        for course in courses:
            story.extend([
                Paragraph(_escape_text(str(course.get("name", ""))), body_style),
                Paragraph(_escape_text(str(course.get("provider", ""))), small_style),
                Spacer(1, 4),
            ])

    def draw_background(canvas, _document) -> None:
        canvas.saveState()
        canvas.setFillColor(BG)
        canvas.rect(0, 0, A4[0], A4[1], stroke=0, fill=1)
        canvas.restoreState()

    document = SimpleDocTemplate(
        str(destination),
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=str(data.get("name") or "Resume"),
    )
    document.build(story, onFirstPage=draw_background, onLaterPages=draw_background)
