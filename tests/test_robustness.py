"""Synthetic regression tests for parser, PDF, bot, and CLI edge cases."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from src.parser import parse_hh_rtf


def write_rtf(tmp_path: Path, *lines: str) -> Path:
    """Write a minimal synthetic RTF document."""
    path = tmp_path / "synthetic.rtf"
    body = r"{\rtf1\ansi " + r"\line ".join(lines) + "}"
    path.write_text(body, encoding="utf-8")
    return path


def test_role_is_structural_not_keyword_based(tmp_path: Path) -> None:
    path = write_rtf(
        tmp_path,
        "Fictional Candidate",
        "Опыт работы",
        "Январь 2022 — настоящее время",
        "Example Company",
        "Customer Success Coordinator",
        "Handled synthetic customer workflows.",
    )

    result = parse_hh_rtf(path)

    assert result["experience"][0]["role"] == "Customer Success Coordinator"
    assert result["experience"][0]["bullets"] == [
        "Handled synthetic customer workflows."
    ]


def test_month_and_year_inside_bullet_do_not_start_a_job(tmp_path: Path) -> None:
    path = write_rtf(
        tmp_path,
        "Fictional Candidate",
        "Опыт работы",
        "Январь 2022 — настоящее время",
        "Example Company",
        "Customer Success Coordinator",
        "Improved a process in марте 2023 года.",
        "— Documented the result.",
    )

    result = parse_hh_rtf(path)

    assert len(result["experience"]) == 1
    assert (
        "Improved a process in марте 2023 года."
        in result["experience"][0]["bullets"]
    )


def test_unprefixed_description_is_kept_as_bullet(tmp_path: Path) -> None:
    path = write_rtf(
        tmp_path,
        "Fictional Candidate",
        "Опыт работы",
        "2022 — 2025",
        "Example Company",
        "Customer Success Coordinator",
        "Maintained synthetic service documentation.",
    )

    result = parse_hh_rtf(path)

    assert result["experience"][0]["bullets"] == [
        "Maintained synthetic service documentation."
    ]


def test_unknown_education_institution_is_not_discarded(tmp_path: Path) -> None:
    path = write_rtf(
        tmp_path,
        "Fictional Candidate",
        "Образование",
        "2020",
        "School of Applied Design",
        "Diploma in Interaction Design",
        "Курсы",
        "2023 UX Foundations",
        "Example Academy",
    )

    result = parse_hh_rtf(path)

    assert result["education"] == [
        {
            "institution": "School of Applied Design",
            "degree": "Diploma in Interaction Design",
            "dates": "2020",
        }
    ]
    assert len(result["courses"]) == 1


@pytest.mark.parametrize(
    ("contact", "expected"),
    [
        ("@synthetic_user", "synthetic_user"),
        ("Telegram: @synthetic_user", "synthetic_user"),
        ("t.me/synthetic_user", "synthetic_user"),
        ("https://t.me/synthetic_user", "synthetic_user"),
    ],
)
def test_telegram_contact_forms(tmp_path: Path, contact: str, expected: str) -> None:
    path = write_rtf(tmp_path, "Fictional Candidate", contact)
    assert parse_hh_rtf(path)["contact_telegram"] == expected


def test_great_meeting_is_not_a_telegram_contact(tmp_path: Path) -> None:
    path = write_rtf(tmp_path, "Fictional Candidate", "great.meeting")
    assert parse_hh_rtf(path)["contact_telegram"] == ""


def test_email_is_extracted_from_a_larger_line(tmp_path: Path) -> None:
    path = write_rtf(
        tmp_path, "Fictional Candidate", "Email address: synthetic@example.test (work)"
    )
    assert parse_hh_rtf(path)["contact_email"] == "synthetic@example.test"


def test_empty_github_url_does_not_crash(tmp_path: Path) -> None:
    path = write_rtf(tmp_path, "Fictional Candidate", "https://github.com/")
    assert parse_hh_rtf(path)["contact_github"] == ""


def test_single_skill_line_is_preserved(tmp_path: Path) -> None:
    path = write_rtf(tmp_path, "Fictional Candidate", "Навыки", "Kubernetes")
    assert parse_hh_rtf(path)["skills"] == ["Kubernetes"]


def test_section_heading_is_not_matched_inside_a_sentence(tmp_path: Path) -> None:
    path = write_rtf(
        tmp_path,
        "Fictional Candidate",
        "A short note about образование is included here.",
        "Навыки",
        "Python",
    )
    result = parse_hh_rtf(path)
    assert result["education"] == []
    assert result["skills"] == ["Python"]


def test_rtf_without_resume_content_is_rejected(tmp_path: Path) -> None:
    from src.parser import ResumeParseError

    path = write_rtf(tmp_path, "Опыт работы")
    with pytest.raises(ResumeParseError, match="не найдено имя"):
        parse_hh_rtf(path)


def test_empty_rtf_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "empty.rtf"
    from src.parser import ResumeParseError

    path.write_text("", encoding="utf-8")
    with pytest.raises(ResumeParseError, match="пуст"):
        parse_hh_rtf(path)


def test_parse_lines_helper_is_available() -> None:
    from src.parser import parse_resume_lines

    result = parse_resume_lines(
        ["Fictional Candidate", "Навыки", "Kubernetes"]
    )
    assert result["skills"] == ["Kubernetes"]


def test_minimal_pdf_dict_and_escaped_fields(tmp_path: Path) -> None:
    from src.pdf_generator import generate_pdf

    output = tmp_path / "minimal.pdf"
    data = {
        "name": "Fictional Candidate",
        "position": "",
        "contact_email": 'synthetic&test@example.test <"work">',
        "contact_telegram": "",
        "contact_github": "",
        "about": "",
        "skills": ['C++ & "templates" <safe>'],
        "experience": [],
        "education": [],
        "courses": [],
    }

    generate_pdf(data, output)

    assert output.read_bytes().startswith(b"%PDF")
    assert output.stat().st_size > 0


def test_long_resume_with_fifteen_jobs_and_eight_bullets_each(tmp_path: Path) -> None:
    from src.pdf_generator import generate_pdf

    output = tmp_path / "long.pdf"
    jobs = [
        {
            "company": f"Synthetic Company {job_index}",
            "role": "Operations Coordinator",
            "dates": "2020 — 2025",
            "bullets": [
                f"Unique synthetic accomplishment {job_index}-{bullet_index} "
                + "with additional neutral detail. " * 4
                for bullet_index in range(8)
            ],
        }
        for job_index in range(15)
    ]

    generate_pdf(
        {"name": "Fictional Candidate", "experience": jobs},
        output,
    )

    content = output.read_bytes()
    assert content.startswith(b"%PDF")
    assert len(re.findall(rb"/Type\s*/Page\b", content)) > 1


@pytest.mark.parametrize(
    ("filename", "size", "valid"),
    [
        (None, 1, False),
        ("resume.RTF", 1, True),
        ("resume.txt", 1, False),
        ("resume.rtf", 2 * 1024 * 1024, True),
        ("resume.rtf", 2 * 1024 * 1024 + 1, False),
        ("resume.rtf", None, True),
    ],
)
def test_bot_upload_validation(filename, size, valid) -> None:
    from src.bot import validate_document_upload

    assert (validate_document_upload(filename, size) is None) is valid


def test_cli_reports_resume_parse_error_without_traceback(
    monkeypatch, tmp_path: Path, capsys
) -> None:
    import sys

    from src.cli import main
    from src.parser import ResumeParseError

    source = tmp_path / "invalid.rtf"
    source.write_text(r"{\rtf1\ansi synthetic}", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["cli.py", str(source)])

    def fail_parse(_path):
        raise ResumeParseError("Некорректное резюме")

    monkeypatch.setattr("src.cli.parse_hh_rtf", fail_parse)

    with pytest.raises(SystemExit) as exc_info:
        main()

    captured = capsys.readouterr()
    assert exc_info.value.code == 1
    assert "Некорректное резюме" in captured.err
    assert "Traceback" not in captured.err


def test_two_recognized_education_institutions_are_kept(tmp_path: Path) -> None:
    path = write_rtf(
        tmp_path,
        "Fictional Candidate",
        "Образование",
        "2020",
        "Example University",
        "Faculty of Science",
        "2018",
        "Example Institute",
        "Diploma in Systems Design",
    )

    result = parse_hh_rtf(path)

    assert len(result["education"]) == 2
    assert result["education"][0]["institution"] == "Example University"
    assert result["education"][1]["institution"] == "Example Institute"


def test_xml_text_escapes_all_markup_delimiters() -> None:
    from src.pdf_generator import _escape_text

    assert _escape_text('& < > " \'') == (
        "&amp; &lt; &gt; &quot; &apos;"
    )


def test_long_pdf_story_keeps_first_and_last_synthetic_bullets(
    monkeypatch, tmp_path: Path
) -> None:
    from reportlab.platypus import Paragraph

    import src.pdf_generator as pdf_module

    captured_text: list[str] = []
    original_build = pdf_module.SimpleDocTemplate.build

    def capture_story(self, story, *args, **kwargs):
        captured_text.extend(
            item.getPlainText() for item in story if isinstance(item, Paragraph)
        )
        return original_build(self, story, *args, **kwargs)

    monkeypatch.setattr(pdf_module.SimpleDocTemplate, "build", capture_story)
    output = tmp_path / "captured-long.pdf"
    jobs = [
        {
            "company": f"Synthetic Company {job_index}",
            "role": "Operations Coordinator",
            "dates": "2020 — 2025",
            "bullets": [
                f"Unique synthetic accomplishment {job_index}-{bullet_index} "
                + "with additional neutral detail. " * 4
                for bullet_index in range(8)
            ],
        }
        for job_index in range(15)
    ]

    pdf_module.generate_pdf({"name": "Fictional Candidate", "experience": jobs}, output)

    assert any("Unique synthetic accomplishment 0-0" in text for text in captured_text)
    assert any("Unique synthetic accomplishment 14-7" in text for text in captured_text)
    assert output.read_bytes().startswith(b"%PDF")


def test_font_directory_override_is_first_candidate(
    tmp_path: Path, monkeypatch
) -> None:
    import src.pdf_generator as pdf_module

    monkeypatch.setenv(pdf_module.FONT_DIR_ENV, str(tmp_path))
    candidates = pdf_module._font_candidates()

    assert candidates[0] == (
        str(tmp_path / "DejaVuSans.ttf"),
        str(tmp_path / "DejaVuSans-Bold.ttf"),
    )
    assert any(
        regular.startswith("/System/Library/Fonts/")
        for regular, _bold in candidates
    )


def test_missing_fonts_error_names_configuration_variable(monkeypatch) -> None:
    import src.pdf_generator as pdf_module

    monkeypatch.delenv(pdf_module.FONT_DIR_ENV, raising=False)
    monkeypatch.setattr(pdf_module, "FONT_SETS", ())
    monkeypatch.setattr(pdf_module.os.path, "isfile", lambda _path: False)
    monkeypatch.setattr(pdf_module.pdfmetrics, "getRegisteredFontNames", lambda: [])

    with pytest.raises(RuntimeError, match=pdf_module.FONT_DIR_ENV):
        pdf_module._register_fonts()


def test_cli_default_input_uses_sorted_file_and_creates_output(
    monkeypatch, tmp_path: Path
) -> None:
    import sys

    from src import cli

    input_dir = tmp_path / "input"
    input_dir.mkdir()
    (input_dir / "z-last.rtf").write_text("synthetic", encoding="utf-8")
    (input_dir / "a-first.rtf").write_text("synthetic", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["cli.py"])

    parsed_paths: list[Path] = []
    monkeypatch.setattr(
        cli,
        "parse_hh_rtf",
        lambda path: parsed_paths.append(Path(path)) or {"name": "Synthetic"},
    )

    def write_fake_pdf(_data: dict, output_path: str | Path) -> None:
        Path(output_path).write_bytes(b"%PDF-1.4 synthetic")

    monkeypatch.setattr(cli, "generate_pdf", write_fake_pdf)
    cli.main()

    assert parsed_paths == [Path("input/a-first.rtf")]
    assert (tmp_path / "output" / "a-first.json").is_file()
    assert (tmp_path / "output" / "a-first.pdf").is_file()
