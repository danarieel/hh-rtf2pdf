"""Tests for the tracked-file security scanner."""

import subprocess
from pathlib import Path

from scripts.security_scan import scan_repository


def initialize_repository(root: Path) -> None:
    """Create a minimal Git repository for scanner tests."""
    subprocess.run(["git", "init", "-q", str(root)], check=True)


def track_file(root: Path, relative_path: str, content: str) -> None:
    """Create and track a synthetic file."""
    path = root / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "add", relative_path], check=True)


def test_allows_synthetic_source_and_env_example(tmp_path: Path) -> None:
    initialize_repository(tmp_path)
    track_file(tmp_path, "app.py", "print('safe')\n")
    token_key = "TELEGRAM_" + "TOKEN"
    track_file(tmp_path, ".env.example", f"{token_key}=\n")

    assert scan_repository(tmp_path) == []


def test_detects_tracked_resume_dump_and_private_key_filename(
    tmp_path: Path,
) -> None:
    initialize_repository(tmp_path)
    track_file(tmp_path, "sample.rtf", "{\\rtf1 synthetic}")
    track_file(tmp_path, "id_ed25519", "synthetic private key fixture")

    violations = scan_repository(tmp_path)

    assert any("sample.rtf" in violation for violation in violations)
    assert any("id_ed25519" in violation for violation in violations)


def test_detects_openssh_private_key_marker(tmp_path: Path) -> None:
    initialize_repository(tmp_path)
    marker = "-----BEGIN " + "OPENSSH PRIVATE KEY-----"
    track_file(tmp_path, "config.txt", marker)

    violations = scan_repository(tmp_path)

    assert any("config.txt" in violation for violation in violations)


def test_detects_non_synthetic_email_in_tracked_file(tmp_path: Path) -> None:
    initialize_repository(tmp_path)
    email_address = "candidate@" + "company.com"
    track_file(tmp_path, "resume.txt", email_address)

    violations = scan_repository(tmp_path)

    assert any("personal email" in violation for violation in violations)


def test_rejects_tracked_symlinks_without_following_them(tmp_path: Path) -> None:
    initialize_repository(tmp_path)
    outside_file = tmp_path.parent / "synthetic-external-config.txt"
    outside_file.write_text("safe fixture", encoding="utf-8")
    try:
        link = tmp_path / "linked-config.txt"
        link.symlink_to(outside_file)
        subprocess.run(
            ["git", "-C", str(tmp_path), "add", "linked-config.txt"],
            check=True,
        )

        violations = scan_repository(tmp_path)

        assert any("linked-config.txt" in violation for violation in violations)
        assert any("symlink" in violation for violation in violations)
    finally:
        outside_file.unlink(missing_ok=True)


def test_detects_generic_credentials_filename(tmp_path: Path) -> None:
    initialize_repository(tmp_path)
    track_file(tmp_path, "configs/credentials.txt", "synthetic placeholder")

    violations = scan_repository(tmp_path)

    assert any("credentials.txt" in violation for violation in violations)
