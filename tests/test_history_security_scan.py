"""Tests for scanning reachable Git history."""

import subprocess
from pathlib import Path

from scripts.history_security_scan import scan_history


def git(root: Path, *args: str) -> None:
    """Run a Git command in a temporary repository."""
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def initialize_repository(root: Path) -> None:
    """Initialize a repository with a local test identity."""
    git(root, "init", "-q")
    git(root, "config", "user.name", "Security Scanner Test")
    git(root, "config", "user.email", "scanner@example.test")


def commit_file(root: Path, name: str, content: str) -> None:
    """Add and commit a synthetic file."""
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    git(root, "add", name)
    git(root, "commit", "-qm", "test fixture")


def test_detects_sensitive_file_even_after_deletion(tmp_path: Path) -> None:
    initialize_repository(tmp_path)
    commit_file(tmp_path, "old-resume.rtf", "{\\rtf1 synthetic resume}")
    (tmp_path / "old-resume.rtf").unlink()
    git(tmp_path, "add", "-u")
    git(tmp_path, "commit", "-qm", "remove old fixture")

    violations = scan_history(tmp_path)

    assert any("old-resume.rtf" in violation for violation in violations)


def test_detects_credential_pattern_in_old_blob(tmp_path: Path) -> None:
    initialize_repository(tmp_path)
    token_name = "TELEGRAM_" + "TOKEN"
    commit_file(tmp_path, "old-config.txt", f"{token_name}=synthetic-secret-value")
    (tmp_path / "old-config.txt").unlink()
    git(tmp_path, "add", "-u")
    git(tmp_path, "commit", "-qm", "remove old config")

    violations = scan_history(tmp_path)

    assert any("credential" in violation for violation in violations)


def test_allows_synthetic_history(tmp_path: Path) -> None:
    initialize_repository(tmp_path)
    commit_file(tmp_path, "README.md", "Contact: test@example.com\\n")

    assert scan_history(tmp_path) == []


def test_detects_non_synthetic_email_in_old_blob(tmp_path: Path) -> None:
    initialize_repository(tmp_path)
    email = "candidate@" + "company.com"
    commit_file(tmp_path, "old-notes.txt", email)
    (tmp_path / "old-notes.txt").unlink()
    git(tmp_path, "add", "-u")
    git(tmp_path, "commit", "-qm", "remove old notes")

    violations = scan_history(tmp_path)

    assert any("personal email" in violation for violation in violations)


def test_skips_binary_blobs_containing_credential_like_bytes(tmp_path: Path) -> None:
    initialize_repository(tmp_path)
    binary_path = tmp_path / "fixture.bin"
    token_prefix = b"123456:"
    token_suffix = b"A" * 24
    binary_path.write_bytes(bytes([0]) + token_prefix + token_suffix)
    git(tmp_path, "add", "fixture.bin")
    git(tmp_path, "commit", "-qm", "add binary fixture")

    assert scan_history(tmp_path) == []

