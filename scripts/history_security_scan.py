"""Scan reachable Git history for sensitive files and credential-like content."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

if __package__:
    from .security_scan import (
        EMAIL_PATTERN,
        FORBIDDEN_NAMES,
        FORBIDDEN_SUFFIXES,
        SECRET_PATTERNS,
        SYNTHETIC_EMAIL_DOMAINS,
    )
else:
    from security_scan import (
        EMAIL_PATTERN,
        FORBIDDEN_NAMES,
        FORBIDDEN_SUFFIXES,
        SECRET_PATTERNS,
        SYNTHETIC_EMAIL_DOMAINS,
    )

MAX_BLOB_SIZE = 2 * 1024 * 1024


def _git(root: Path, *args: str, input_text: str | None = None) -> str:
    """Run a Git command and return UTF-8 output."""
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        input=input_text,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.stdout


def scan_history(root: Path) -> list[str]:
    """Return policy violations found in blobs reachable from local refs."""
    objects = _git(root, "rev-list", "--objects", "--all")
    blob_paths: dict[str, str] = {}

    for line in objects.splitlines():
        object_id, separator, path = line.partition(" ")
        if separator:
            blob_paths.setdefault(object_id, path)

    violations: list[str] = []
    for object_id, path in blob_paths.items():
        filename = Path(path).name.lower()
        if (
            Path(path).suffix.lower() in FORBIDDEN_SUFFIXES
            or filename in FORBIDDEN_NAMES
            or (filename.startswith(".env.") and filename != ".env.example")
        ):
            violations.append(f"{path}: sensitive filename exists in Git history")
            continue

        object_type = _git(root, "cat-file", "-t", object_id).strip()
        if object_type != "blob":
            continue
        size_text = _git(root, "cat-file", "-s", object_id).strip()
        try:
            size = int(size_text)
        except ValueError:
            continue
        if size > MAX_BLOB_SIZE:
            continue

        content_bytes = subprocess.run(
            ["git", "-C", str(root), "cat-file", "blob", object_id],
            check=True,
            capture_output=True,
        ).stdout
        if b"\\0" in content_bytes:
            continue
        content = content_bytes.decode("utf-8", errors="ignore")
        if any(
            domain.lower() not in SYNTHETIC_EMAIL_DOMAINS
            for domain in EMAIL_PATTERN.findall(content)
        ):
            violations.append(
                f"{path or object_id}: possible personal email in history"
            )
            continue
        if any(pattern.search(content) for pattern in SECRET_PATTERNS):
            violations.append(f"{path or object_id}: possible credential in history")

    return violations


def main() -> int:
    """Run the historical Git-object security scan."""
    root = Path(__file__).resolve().parents[1]
    try:
        violations = scan_history(root)
    except subprocess.CalledProcessError as error:
        print(f"Git history scan failed: {error.cmd[2:]}", file=sys.stderr)
        return 2
    if violations:
        print("\\n".join(violations), file=sys.stderr)
        return 1
    print("Git history security scan passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
