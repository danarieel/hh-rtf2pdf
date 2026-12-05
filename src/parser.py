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
    r"(?:январ[ьяе]|феврал[ьяе]|март[ае]?|апрел[ьяе]|ма[йяе]|июн[ьяе]|"
    r"июл[ьяе]|август[ае]?|сентябр[ьяе]|октябр[ьяе]|ноябр[ьяе]|декабр[ьяе])"
)
MAX_RTF_SIZE = 20 * 1024 * 1024
RTF_HEADER_RE = re.compile(r"^\s*\{\\rtf\d+\b")
DATE_RE = re.compile(
    rf"(?:{MONTH_PATTERN}.*?\b\d{{4}}\b"
    r"|\b(?:0?[1-9]|1[0-2])[./]\d{4}\b"
    r"|\b(?:19|20)\d{2}\s*[—–-]\s*"
    r"(?:(?:19|20)\d{2}|настоящее время|н\.?\s*в\.?))",
    re.IGNORECASE,
)
EMAIL_RE = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.[A-Za-zА-Яа-я]{2,}")
GITHUB_RE = re.compile(r"(?:https?://)?(?:www\.)?github\.com/([\w-]+)", re.IGNORECASE)
TELEGRAM_RE = re.compile(
    r"(?:https?://)?(?:www\.)?t\.me/([A-Za-z0-9_]{5,32})|"
    r"(?:telegram|телеграм)\s*:\s*@?([A-Za-z0-9_]{5,32})",
    re.IGNORECASE,
)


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
    """Normalize extracted lines while preserving meaningful skill separators."""
    return [
        cleaned
        for line in text.replace("\r", "\n").split("\n")
        if (cleaned := line.replace("|", " ").strip())
    ]


def _section_positions(lines: list[str]) -> dict[str, int]:
    """Find section headings, including hh.ru headings with summary suffixes."""
    positions: dict[str, int] = {}
    for index, line in enumerate(lines):
        normalized = line.strip().casefold()
        for section, aliases in SECTION_NAMES.items():
            if section in positions:
                continue
            for alias in aliases:
                heading_pattern = (
                    rf"{re.escape(alias)}(?:\s*(?:[:：—–-].*|\d.*))?"
                )
                if re.fullmatch(heading_pattern, normalized):
                    positions[section] = index
                    break
    return positions


def _section_end(
    positions: dict[str, int], section: str, fallback: int
) -> int:
    """Return the nearest following recognized section boundary."""
    start = positions[section]
    following = [position for position in positions.values() if position > start]
    return min(following, default=fallback)


def _parse_experience(lines: list[str]) -> list[dict[str, Any]]:
    """Parse experience records with dates before or after employer details."""
    jobs: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    pre_date_lines: list[str] = []

    for line in lines:
        if DATE_RE.search(line):
            if current:
                jobs.append(current)
            current = {"company": "", "role": "", "dates": line, "bullets": []}
            if pre_date_lines:
                current["company"] = pre_date_lines.pop(0)
                if pre_date_lines:
                    current["role"] = pre_date_lines.pop(0)
                current["bullets"].extend(pre_date_lines)
                pre_date_lines = []
            continue

        if current is None:
            if not re.match(r"^\d+\s*(?:год|лет|месяц)", line, re.I):
                pre_date_lines.append(line)
            continue

        if re.match(r"^\d+\s*(?:год|лет|месяц)", line, re.I):
            continue
        if line.casefold().startswith("стек:"):
            current["bullets"].append(line)
        elif line.startswith(("—", "•", "-")):
            current["bullets"].append(line.lstrip("—•- ").strip())
        elif not current["company"]:
            current["company"] = line
        elif not current["role"]:
            current["role"] = line
        else:
            current["bullets"].append(line)

    if current:
        jobs.append(current)
    return jobs

def _parse_education(lines: list[str]) -> list[dict[str, str]]:
    """Parse multiple education entries separated by years or institutions."""
    education_entries: list[dict[str, str]] = []
    current = {"institution": "", "degree": "", "dates": ""}

    def flush_current() -> None:
        if any(current.values()):
            education_entries.append(current.copy())
            current.update({"institution": "", "degree": "", "dates": ""})

    for line in lines:
        if re.fullmatch(r"\d{4}", line):
            flush_current()
            current["dates"] = line
        elif any(
            word in line.casefold()
            for word in (
                "университет",
                "институт",
                "колледж",
                "техникум",
                "university",
                "institute",
                "college",
            )
        ):
            if current["institution"]:
                flush_current()
            current["institution"] = line.replace("Неоконченное высшее", "").strip()
        elif any(
            word in line.casefold()
            for word in (
                "факультет",
                "прикладная",
                "бакалавр",
                "магистр",
                "faculty",
                "engineering",
                "bachelor",
                "master",
            )
        ):
            if current["degree"]:
                current["degree"] = f"{current['degree']}; {line}"
            else:
                current["degree"] = line

    flush_current()
    return education_entries


def _parse_courses(lines: list[str]) -> list[dict[str, str]]:
    """Parse courses where the year and course name may share a line or not."""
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
            # Escaped symbols (including \{ and \}) are not group delimiters.
            index += 2
            continue
        if character == "{":
            depth += 1
        elif character == "}":
            depth -= 1
            if depth < 0:
                raise ValueError("The RTF document has unbalanced group delimiters")
        index += 1

    if depth != 0:
        raise ValueError("The RTF document has unbalanced group delimiters")


def parse_hh_rtf(file_path: str | Path) -> dict[str, Any]:
    """Parse an RTF resume from disk.

    Raises:
        FileNotFoundError: If the input file does not exist.
        ValueError: If the input is empty or is not an RTF document.
    """
    path = Path(file_path)
    if path.stat().st_size > MAX_RTF_SIZE:
        raise ValueError("The RTF document exceeds the 20 MiB size limit")

    content = path.read_text(encoding="utf-8", errors="replace")
    if not content.strip():
        raise ValueError("The RTF document is empty")
    if not RTF_HEADER_RE.match(content):
        raise ValueError("The input file is not a valid RTF document")

    _validate_group_structure(content)

    try:
        plain_text = rtf_to_text(content)
    except (IndexError, KeyError, TypeError, UnicodeError) as error:
        message = "The RTF document contains unsupported or malformed data"
        raise ValueError(message) from error
    lines = _clean_lines(plain_text)
    result = _empty_result()
    if not lines:
        return result

    result["name"] = lines[0]
    joined = "\n".join(lines)

    email_match = EMAIL_RE.search(joined)
    github_match = GITHUB_RE.search(joined)
    telegram_match = TELEGRAM_RE.search(joined)
    result["contact_email"] = email_match.group(0) if email_match else ""
    result["contact_github"] = github_match.group(1) if github_match else ""
    if telegram_match:
        result["contact_telegram"] = next(
            group for group in telegram_match.groups() if group
        )

    for index, line in enumerate(lines):
        normalized = line.casefold()
        if normalized.startswith(("желаемая должность", "желаемая позиция")):
            inline_position = re.sub(
                r"^(?:желаемая должность|желаемая позиция)\s*[:：—–-]?\s*",
                "",
                line,
                flags=re.IGNORECASE,
            ).strip()
            if inline_position:
                result["position"] = inline_position
            elif index + 1 < len(lines):
                result["position"] = lines[index + 1]
            break

    positions = _section_positions(lines)
    if "about" in positions:
        start = positions["about"]
        end = _section_end(positions, "about", len(lines))
        result["about"] = "\n".join(lines[start + 1 : end]).strip()

    if "experience" in positions:
        start = positions["experience"] + 1
        end = _section_end(positions, "experience", len(lines))
        result["experience"] = _parse_experience(lines[start:end])

    if "education" in positions:
        start = positions["education"] + 1
        end = _section_end(positions, "education", len(lines))
        result["education"] = _parse_education(lines[start:end])

    if "courses" in positions:
        start = positions["courses"] + 1
        end = _section_end(positions, "courses", len(lines))
        result["courses"] = _parse_courses(lines[start:end])

    if "skills" in positions:
        start = positions["skills"] + 1
        end = _section_end(positions, "skills", len(lines))
        for line in lines[start:end]:
            if line.casefold().startswith(("знание языков", "английский", "русский")):
                continue
            parts = re.split(r"\s{2,}|[,;]", line)
            result["skills"].extend(part.strip() for part in parts if part.strip())

    return result
