"""Parse hh.ru RTF resumes into a stable, JSON-serializable structure."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from striprtf.striprtf import rtf_to_text

SECTION_NAMES = {
    "experience": ("опыт работы",),
    "education": ("образование",),
    "courses": ("повышение квалификации", "курсы"),
    "skills": ("навыки",),
    "about": ("обо мне", "дополнительная информация"),
}
MONTH_PATTERN = (
    r"(?:\\bянвар[ьяе]\\b|\\bфеврал[ьяе]\\b|\\bмарт[ае]?\\b|"
    r"\\bапрел[ьяе]\\b|\\bма[йяе]\\b|\\bиюн[ьяе]\\b|"
    r"\\bиюл[ьяе]\\b|\\bавгуст[ае]?\\b|\\bсентябр[ьяе]\\b|"
    r"\\bоктябр[ьяе]\\b|\\bноябр[ьяе]\\b|\\bдекабр[ьяе]\\b)"
)
MONTH_DATE_RE = re.compile(
    rf"^{MONTH_PATTERN}\s+\d{{4}}\s*(?:[—–-]\s*"
    rf"(?:{MONTH_PATTERN}\s+\d{{4}}|настоящее время|н\.?\s*в\.?))?$",
    re.IGNORECASE,
)
NUMERIC_DATE_RE = re.compile(
    r"^(?:0?[1-9]|1[0-2])[./]\d{4}\s*(?:[—–-]\s*"
    r"(?:(?:0?[1-9]|1[0-2])[./]\d{4}|настоящее время|н\.?\s*в\.?))?$",
    re.IGNORECASE,
)
YEAR_RANGE_RE = re.compile(
    r"^(?:19|20)\d{2}\s*[—–-]\s*"
    r"(?:(?:19|20)\d{2}|настоящее время|н\.?\s*в\.?)$",
    re.IGNORECASE,
)
MAX_RTF_SIZE = 20 * 1024 * 1024
RTF_HEADER_RE = re.compile(r"^\s*\{\\rtf\d+\b")
EMAIL_RE = re.compile(
    r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.[A-Za-zА-Яа-я]{2,}"
)
GITHUB_RE = re.compile(
    r"(?<![\w.-])(?:https?://)?(?:www\.)?github\.com/"
    r"([A-Za-z0-9-]+)(?=$|[\s/?#])",
    re.IGNORECASE,
)
TELEGRAM_LINK_RE = re.compile(
    r"(?<![\w.])(?:https?://)?(?:www\.)?t\.me/"
    r"([A-Za-z0-9_]{5,32})(?![A-Za-z0-9_])",
    re.IGNORECASE,
)
TELEGRAM_LABEL_RE = re.compile(
    r"(?:telegram|телеграм)\s*:\s*@?([A-Za-z0-9_]{5,32})",
    re.IGNORECASE,
)
TELEGRAM_HANDLE_RE = re.compile(r"(?<![\w.])@([A-Za-z0-9_]{5,32})\b")


class ResumeParseError(ValueError):
    """Raised when an RTF file cannot produce a meaningful resume."""


def _empty_result() -> dict[str, Any]:
    """Return the public parser schema for an empty resume."""
    return {
        "name": "",
        "position": "",
        "contact_email": "",
        "contact_telegram": "",
        "contact_github": "",
        "about": "",
        "skills": [],
        "experience": [],
        "education": [],
        "courses": [],
    }


def _clean_lines(text: str) -> list[str]:
    """Normalize extracted lines while preserving meaningful separators."""
    return [
        cleaned
        for line in text.replace("\r", "\n").split("\n")
        if (cleaned := line.replace("|", " ").strip())
    ]


def _heading_section(line: str) -> str | None:
    """Return a section key when a line is a heading or starts with one."""
    normalized = line.strip().casefold()
    for section, aliases in SECTION_NAMES.items():
        for alias in aliases:
            if normalized == alias:
                return section
            suffix = normalized[len(alias) :] if normalized.startswith(alias) else ""
            if suffix and re.match(r"^\s*(?:[:：—–-]|\(\d|\d)", suffix):
                return section
    return None


def _section_ranges(lines: list[str]) -> dict[str, tuple[int, int]]:
    """Build section ranges from one ordered list of recognized headings."""
    headings: list[tuple[int, str]] = []
    seen: set[str] = set()
    for index, line in enumerate(lines):
        section = _heading_section(line)
        if section and section not in seen:
            headings.append((index, section))
            seen.add(section)

    headings.sort(key=lambda item: item[0])
    ranges: dict[str, tuple[int, int]] = {}
    for position, (start, section) in enumerate(headings):
        end = headings[position + 1][0] if position + 1 < len(headings) else len(lines)
        ranges[section] = (start + 1, end)
    return ranges


def _is_period_line(line: str) -> bool:
    """Return true only for a complete employment-period line."""
    candidate = line.strip().lstrip("—•- ").strip()
    if not re.search(r"[—–-]", candidate):
        return False
    return any(
        pattern.fullmatch(candidate)
        for pattern in (MONTH_DATE_RE, NUMERIC_DATE_RE, YEAR_RANGE_RE)
    )


def _is_duration_line(line: str) -> bool:
    """Identify standalone experience-duration summaries."""
    return bool(re.match(r"^\d+\s*(?:год|лет|месяц)", line, re.IGNORECASE))


def _is_role_line(line: str) -> bool:
    """Recognize a short structural role label without role-specific keywords."""
    candidate = line.strip()
    return (
        bool(candidate)
        and len(candidate) <= 100
        and not candidate.casefold().startswith("стек:")
        and not candidate.startswith(("—", "•", "-"))
        and not re.search(r"[.!?;]$", candidate)
    )


def _parse_experience(lines: list[str]) -> list[dict[str, Any]]:
    """Parse employment records while treating only period lines as boundaries."""
    jobs: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    before_period: list[str] = []

    for line in lines:
        if _is_period_line(line):
            if current:
                jobs.append(current)
            current = {
                "company": "",
                "role": "",
                "dates": line.strip(),
                "bullets": [],
            }
            if before_period:
                current["company"] = before_period.pop(0)
                if before_period and _is_role_line(before_period[0]):
                    current["role"] = before_period.pop(0)
                current["bullets"].extend(before_period)
                before_period = []
            continue

        if _is_duration_line(line):
            continue

        if current is None:
            before_period.append(line)
            continue

        if line.casefold().startswith("стек:"):
            current["bullets"].append(line)
        elif line.startswith(("—", "•", "-")):
            current["bullets"].append(line.lstrip("—•- ").strip())
        elif not current["company"]:
            current["company"] = line
        elif not current["role"] and _is_role_line(line):
            current["role"] = line
        else:
            current["bullets"].append(line)

    if current:
        jobs.append(current)
    return jobs


def _is_institution_line(line: str) -> bool:
    """Recognize common institution types without requiring them for retention."""
    institution_words = (
        "университет",
        "институт",
        "академия",
        "колледж",
        "техникум",
        "школа",
        "university",
        "institute",
        "academy",
        "college",
        "school",
    )
    return any(word in line.casefold() for word in institution_words)


def _is_degree_line(line: str) -> bool:
    """Recognize common degree and faculty descriptions."""
    degree_words = (
        "факультет",
        "прикладная",
        "бакалавр",
        "магистр",
        "специалист",
        "диплом",
        "faculty",
        "engineering",
        "bachelor",
        "master",
        "diploma",
        "degree",
    )
    return any(word in line.casefold() for word in degree_words)


def _parse_education(lines: list[str]) -> list[dict[str, str]]:
    """Preserve multiple education entries, including unknown institution names."""
    entries: list[dict[str, str]] = []
    current = {"institution": "", "degree": "", "dates": ""}

    def flush() -> None:
        if any(current.values()):
            entries.append(current.copy())
            current.update({"institution": "", "degree": "", "dates": ""})

    for line in lines:
        if re.fullmatch(r"(?:19|20)\d{2}", line):
            flush()
            current["dates"] = line
            continue

        if _is_institution_line(line) and current["institution"]:
            flush()

        if not current["institution"]:
            current["institution"] = line.replace("Неоконченное высшее", "").strip()
        elif _is_degree_line(line) or not current["degree"]:
            current["degree"] = (
                f"{current['degree']}; {line}" if current["degree"] else line
            )
        else:
            current["degree"] = f"{current['degree']}; {line}"

    flush()
    return entries


def _parse_courses(lines: list[str]) -> list[dict[str, str]]:
    """Parse courses where the year and course name may share a line."""
    courses: list[dict[str, str]] = []
    index = 0
    while index < len(lines):
        match = re.match(r"^(\d{4})\s*(.*)$", lines[index])
        if not match:
            index += 1
            continue

        year = match.group(1)
        name = match.group(2).strip()
        if name:
            provider = lines[index + 1] if index + 1 < len(lines) else ""
            index += 2
        elif index + 1 < len(lines):
            name = lines[index + 1]
            provider = lines[index + 2] if index + 2 < len(lines) else ""
            index += 3
        else:
            provider = ""
            index += 1

        courses.append({"name": name, "provider": provider, "year": year})
    return courses


def _extract_contacts(lines: list[str], result: dict[str, Any]) -> None:
    """Extract contact values rather than retaining their surrounding labels."""
    joined = "\n".join(lines)
    email_match = EMAIL_RE.search(joined)
    github_match = GITHUB_RE.search(joined)
    telegram_match = (
        TELEGRAM_LINK_RE.search(joined)
        or TELEGRAM_LABEL_RE.search(joined)
        or TELEGRAM_HANDLE_RE.search(joined)
    )
    result["contact_email"] = email_match.group(0) if email_match else ""
    result["contact_github"] = github_match.group(1) if github_match else ""
    result["contact_telegram"] = telegram_match.group(1) if telegram_match else ""


def _extract_position(lines: list[str]) -> str:
    """Extract an explicitly labeled desired position."""
    for index, line in enumerate(lines):
        normalized = line.casefold()
        if normalized.startswith(("желаемая должность", "желаемая позиция")):
            value = re.sub(
                r"^(?:желаемая должность|желаемая позиция)\s*[:：—–-]?\s*",
                "",
                line,
                flags=re.IGNORECASE,
            ).strip()
            if value:
                return value
            if index + 1 < len(lines):
                return lines[index + 1]
    return ""


def parse_resume_lines(lines: list[str]) -> dict[str, Any]:
    """Parse normalized plain-text lines into the stable resume data contract."""
    normalized_lines = [line.strip() for line in lines if line.strip()]
    result = _empty_result()
    if not normalized_lines:
        raise ResumeParseError("Не удалось извлечь текст резюме из RTF-файла.")

    ranges = _section_ranges(normalized_lines)
    first_line = normalized_lines[0]
    if _heading_section(first_line) is None and not first_line.casefold().startswith(
        ("желаемая должность", "желаемая позиция", "телефон", "email", "e-mail")
    ):
        result["name"] = first_line

    _extract_contacts(normalized_lines, result)
    result["position"] = _extract_position(normalized_lines)

    if "about" in ranges:
        start, end = ranges["about"]
        result["about"] = "\n".join(normalized_lines[start:end]).strip()

    for section, key, parser in (
        ("experience", "experience", _parse_experience),
        ("education", "education", _parse_education),
        ("courses", "courses", _parse_courses),
    ):
        if section in ranges:
            start, end = ranges[section]
            result[key] = parser(normalized_lines[start:end])

    if "skills" in ranges:
        start, end = ranges["skills"]
        for line in normalized_lines[start:end]:
            if line.casefold().startswith(
                ("знание языков", "английский", "русский")
            ):
                continue
            parts = re.split(r"\s{2,}|[,;]", line)
            result["skills"].extend(part.strip() for part in parts if part.strip())

    if not result["name"] and not (
        result["experience"] or result["skills"] or result["about"]
    ):
        raise ResumeParseError(
            "В резюме не найдено имя, опыт работы, навыки или раздел «Обо мне»."
        )
    return result


def _validate_group_structure(content: str) -> None:
    """Reject unbalanced RTF groups while honoring escaped delimiters.

    This lightweight structural check is not a complete RTF tokenizer. Binary
    payloads and arbitrary RTF destinations are outside the supported subset.
    """
    depth = 0
    index = 0
    while index < len(content):
        character = content[index]
        if character == "\\":
            index += 2
            continue
        if character == "{":
            depth += 1
        elif character == "}":
            depth -= 1
            if depth < 0:
                raise ResumeParseError(
                    "RTF-файл содержит несбалансированные группы."
                )
        index += 1

    if depth != 0:
        raise ResumeParseError("RTF-файл содержит несбалансированные группы.")


def parse_hh_rtf(file_path: str | Path) -> dict[str, Any]:
    """Parse an RTF resume from disk.

    Raises:
        FileNotFoundError: If the input file does not exist.
        ResumeParseError: If the input is empty, invalid, or has no resume data.
    """
    path = Path(file_path)
    if path.stat().st_size > MAX_RTF_SIZE:
        raise ResumeParseError("Размер RTF-файла превышает 20 МиБ.")

    content = path.read_text(encoding="utf-8", errors="replace")
    if not content.strip():
        raise ResumeParseError("RTF-файл пуст.")
    if not RTF_HEADER_RE.match(content):
        raise ResumeParseError("Файл не является корректным RTF-документом.")

    _validate_group_structure(content)
    try:
        plain_text = rtf_to_text(content)
    except (IndexError, KeyError, TypeError, UnicodeError) as error:
        raise ResumeParseError(
            "RTF-файл содержит неподдерживаемые или повреждённые данные."
        ) from error

    return parse_resume_lines(_clean_lines(plain_text))
