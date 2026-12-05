"""Synthetic tests for PDF generation."""

from pathlib import Path

from src.pdf_generator import generate_pdf


def test_generate_pdf_escapes_untrusted_contact_text(tmp_path: Path) -> None:
    output = tmp_path / "nested" / "resume.pdf"
    data = {
        "name": "Test" + chr(0) + " <Resume>",
        "position": "Engineer",
        "contact_email": "attacker@example.com' onload='alert(1)",
        "contact_telegram": "",
        "contact_github": "",
        "about": "Line one" + chr(1) + "\nLine two",
        "skills": ["Python", "Linux"],
        "experience": [],
        "education": [],
        "courses": [],
    }

    generate_pdf(data, output)

    assert output.is_file()
    assert output.stat().st_size > 0
    assert output.read_bytes().startswith(b"%PDF")


def test_generate_pdf_with_long_experience_content(tmp_path: Path) -> None:
    output = tmp_path / "long-resume.pdf"
    data = {
        "name": "Synthetic Candidate",
        "position": "Support Engineer",
        "experience": [
            {
                "company": "Example Corp",
                "role": "Support Engineer",
                "dates": "2020 — 2026",
                "bullets": [
                    f"Handled synthetic support scenario number {index} "
                    + "with detailed operational notes. " * 5
                    for index in range(120)
                ],
            }
        ],
    }

    generate_pdf(data, output)

    assert output.is_file()
    assert output.stat().st_size > 10_000


def test_font_registration_is_thread_safe(monkeypatch) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from types import SimpleNamespace

    import src.pdf_generator as pdf_module

    registered: set[str] = set()
    registration_calls: list[str] = []

    monkeypatch.setattr(pdf_module, "FONT_SETS", (("regular.ttf", "bold.ttf"),))
    monkeypatch.setattr(pdf_module.os.path, "isfile", lambda _path: True)
    monkeypatch.setattr(
        pdf_module.pdfmetrics,
        "getRegisteredFontNames",
        lambda: list(registered),
    )

    def register_font(font) -> None:
        registered.add(font.fontName)
        registration_calls.append(font.fontName)

    monkeypatch.setattr(pdf_module.pdfmetrics, "registerFont", register_font)
    monkeypatch.setattr(
        pdf_module,
        "TTFont",
        lambda font_name, _path: SimpleNamespace(fontName=font_name),
    )

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(lambda _index: pdf_module._register_fonts(), range(16)))

    assert registration_calls.count(pdf_module.FONT_REGULAR) == 1
    assert registration_calls.count(pdf_module.FONT_BOLD) == 1
