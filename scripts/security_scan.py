"""Fail CI when tracked resume dumps or common credentials are present."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

FORBIDDEN_SUFFIXES = {
    ".rtf",
    ".pdf",
    ".dump",
    ".sql",
    ".sqlite",
    ".sqlite3",
    ".pem",
    ".key",
    ".p12",
    ".pfx",
}
FORBIDDEN_NAMES = {
    ".env",
    ".netrc",
    ".npmrc",
    ".pypirc",
    "id_rsa",
    "id_ed25519",
    "credentials",
    "credentials.json",
    "credentials.txt",
    "token",
    "token.txt",
    "service-account.json",
    "secrets.yml",
    "secrets.yaml",
}
EMAIL_PATTERN = re.compile(
    r"(?<![\w.+-])[\w.+-]+@([\w.-]+\.[A-Za-z]{2,})"
)
SYNTHETIC_EMAIL_DOMAINS = {
    "example.com",
    "example.org",
    "example.net",
    "example.test",
    "example.invalid",
}
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"),
    re.compile(r"\b\d{6,}:[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(
        r"(?i)\b(?:TELEGRAM[_-]?TOKEN|BOT[_-]?TOKEN|API[_-]?KEY|"
        r"SECRET[_-]?KEY|PASSWORD)[ \t]*[:=][ \t]*['\"]?[^\s]+"
    ),
)


def scan_repository(root: Path) -> list[str]:
    """Return policy violations among files tracked by Git."""
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"],
        check=True,
        capture_output=True,
    )
    tracked_paths = [
        root / Path(path.decode("utf-8"))
        for path in result.stdout.split(b"\0")
        if path
    ]
    violations: list[str] = []

    for path in tracked_paths:
        relative_path = path.relative_to(root).as_posix()
        filename = path.name.lower()
        if path.is_symlink():
            violations.append(f"{relative_path}: tracked symlink is not allowed")
            continue
        if path.suffix.lower() in FORBIDDEN_SUFFIXES:
            violations.append(f"{relative_path}: forbidden data/artifact file")
            continue
        if (
            filename in FORBIDDEN_NAMES
            or (filename.startswith(".env.") and filename != ".env.example")
        ):
            violations.append(f"{relative_path}: environment secret file")
            continue
        if not path.is_file() or path.stat().st_size > 2 * 1024 * 1024:
            continue

        content = path.read_text(encoding="utf-8", errors="ignore")
        email_domains = EMAIL_PATTERN.findall(content)
        if any(
            domain.lower() not in SYNTHETIC_EMAIL_DOMAINS
            for domain in email_domains
        ):
            violations.append(f"{relative_path}: possible personal email detected")
            continue
        if any(pattern.search(content) for pattern in SECRET_PATTERNS):
            violations.append(f"{relative_path}: possible credential detected")

    return violations


def main() -> int:
    """Run the tracked-file security scan."""
    root = Path(__file__).resolve().parents[1]
    violations = scan_repository(root)
    if violations:
        print("\n".join(violations), file=sys.stderr)
        return 1
    print("Tracked-file security scan passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
