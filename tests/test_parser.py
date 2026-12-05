"""Synthetic tests for the RTF parser."""

from pathlib import Path

import pytest

from src.parser import ResumeParseError, parse_hh_rtf


def write_rtf(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "resume.rtf"
    path.write_text(body, encoding="utf-8")
    return path


def test_parse_extracts_contacts_and_sections(tmp_path: Path) -> None:
    content = r"""{\rtf1\ansi
Fictional Candidate\line
Желаемая должность\line
Support Engineer\line
synthetic@example.test\line
https://github.com/synthetic-github-user\line
https://t.me/synthetic_telegram_user\line
Опыт работы\line
Январь 2022 — настоящее время\line
Example LLC\line
Support Engineer\line
— Обрабатывал обращения\line
Образование\line
2020\line
Технический университет\line
Факультет информатики\line
Повышение квалификации\line
2021 Python Basics\line
Example Academy\line
Навыки\line
Python, Linux, SQL\line
Обо мне\line
Работаю с инфраструктурой.
}"""
    result = parse_hh_rtf(write_rtf(tmp_path, content))

    assert result["name"] == "Fictional Candidate"
    assert result["position"] == "Support Engineer"
    assert result["contact_email"] == "synthetic@example.test"
    assert result["contact_github"] == "synthetic-github-user"
    assert result["contact_telegram"] == "synthetic_telegram_user"
    assert result["experience"][0]["company"] == "Example LLC"
    assert result["education"][0]["institution"] == "Технический университет"
    assert result["courses"][0]["year"] == "2021"
    assert "Python" in result["skills"]
    assert result["about"] == "Работаю с инфраструктурой."


def test_rejects_empty_file(tmp_path: Path) -> None:
    path = write_rtf(tmp_path, "   ")
    with pytest.raises(ResumeParseError, match="пуст|извлечь текст"):
        parse_hh_rtf(path)


def test_rejects_non_rtf_file(tmp_path: Path) -> None:
    path = write_rtf(tmp_path, "This is not an RTF document")
    with pytest.raises(ResumeParseError, match="не является корректным RTF"):
        parse_hh_rtf(path)


def test_missing_sections_return_stable_empty_schema(tmp_path: Path) -> None:
    path = write_rtf(tmp_path, r"{\rtf1\ansi Resume}")
    result = parse_hh_rtf(path)

    assert result["experience"] == []
    assert result["education"] == []
    assert result["courses"] == []
    assert result["skills"] == []


def test_section_suffix_and_double_space_skill_separators(tmp_path: Path) -> None:
    content = r"""{\rtf1\ansi
Jane Doe\line
Опыт работы — 5 лет\line
Январь 2020 — Май 2024\line
Example Corp\line
Engineer\line
Навыки\line
Python  Linux  SQL
}"""
    result = parse_hh_rtf(write_rtf(tmp_path, content))

    assert len(result["experience"]) == 1
    assert result["experience"][0]["company"] == "Example Corp"
    assert result["skills"] == ["Python", "Linux", "SQL"]


def test_parses_multiple_education_entries_and_year_only_courses(
    tmp_path: Path,
) -> None:
    content = r"""{\rtf1\ansi
Jane Doe\line
Образование\line
2020\line
Example University\line
Faculty of Engineering\line
2018\line
Example College\line
Курсы\line
2021\line
Python Basics\line
Example Academy
}"""
    result = parse_hh_rtf(write_rtf(tmp_path, content))

    assert len(result["education"]) == 2
    assert result["education"][0]["institution"] == "Example University"
    assert result["education"][1]["institution"] == "Example College"
    assert result["courses"] == [
        {"name": "Python Basics", "provider": "Example Academy", "year": "2021"}
    ]


def test_parses_numeric_dates_and_company_before_date(tmp_path: Path) -> None:
    content = r"""{\rtf1\ansi
Jane Doe\line
Опыт работы\line
Example Corp\line
Support Engineer\line
03.2021 — 05.2024\line
— Обрабатывала обращения\line
2019 — 2021\line
Legacy Ltd\line
Analyst
}"""
    result = parse_hh_rtf(write_rtf(tmp_path, content))

    assert len(result["experience"]) == 2
    assert result["experience"][0]["company"] == "Example Corp"
    assert result["experience"][0]["role"] == "Support Engineer"
    assert result["experience"][0]["dates"] == "03.2021 — 05.2024"
    assert result["experience"][0]["bullets"] == ["Обрабатывала обращения"]
    assert result["experience"][1]["company"] == "Legacy Ltd"
    assert result["experience"][1]["role"] == "Analyst"


def test_rejects_rtf_larger_than_limit_before_reading(tmp_path: Path) -> None:
    from src.parser import MAX_RTF_SIZE

    path = tmp_path / "oversized.rtf"
    with path.open("wb") as file_handle:
        file_handle.truncate(MAX_RTF_SIZE + 1)

    with pytest.raises(ResumeParseError, match="20 МиБ"):
        parse_hh_rtf(path)


def test_rejects_invalid_rtf_control_header(tmp_path: Path) -> None:
    path = write_rtf(tmp_path, r"{\rtfnot-a-version Invalid}")
    with pytest.raises(ResumeParseError, match="не является корректным RTF"):
        parse_hh_rtf(path)


def test_ignores_experience_duration_before_first_date(tmp_path: Path) -> None:
    content = r"""{\rtf1\ansi
Jane Doe\line
Опыт работы\line
5 лет опыта\line
Example Corp\line
Support Engineer\line
Январь 2020 — Май 2024\line
— Обрабатывала обращения
}"""
    result = parse_hh_rtf(write_rtf(tmp_path, content))

    assert len(result["experience"]) == 1
    assert result["experience"][0]["company"] == "Example Corp"
    assert result["experience"][0]["role"] == "Support Engineer"


def test_parses_inline_desired_position(tmp_path: Path) -> None:
    content = r"""{\rtf1\ansi
Jane Doe\line
Желаемая должность: Senior Support Engineer\line
Навыки\line
Python, Linux
}"""
    result = parse_hh_rtf(write_rtf(tmp_path, content))

    assert result["position"] == "Senior Support Engineer"


def test_rejects_unclosed_rtf_group(tmp_path: Path) -> None:
    path = write_rtf(tmp_path, r"{\rtf1\ansi Broken")
    with pytest.raises(ResumeParseError, match="несбалансированные группы"):
        parse_hh_rtf(path)


def test_rejects_unexpected_rtf_closing_group(tmp_path: Path) -> None:
    path = write_rtf(tmp_path, r"{\rtf1\ansi Broken}}")
    with pytest.raises(ResumeParseError, match="несбалансированные группы"):
        parse_hh_rtf(path)


def test_accepts_nested_groups_and_escaped_braces(tmp_path: Path) -> None:
    path = write_rtf(
        tmp_path,
        r"{\rtf1\ansi Candidate \{literal\} {\b bold}}",
    )
    result = parse_hh_rtf(path)

    assert result["name"] == "Candidate {literal} bold"
