"""Tests for the command-line conversion entry point."""

import sys
from pathlib import Path

from src import cli


def test_cli_creates_output_directory_and_writes_artifacts(
    monkeypatch, tmp_path: Path
) -> None:
    source = tmp_path / "synthetic-resume.rtf"
    source.write_text(r"{\rtf1\ansi Synthetic resume}", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["cli.py", str(source)])
    monkeypatch.setattr(cli, "parse_hh_rtf", lambda _path: {"name": "Synthetic"})

    def write_fake_pdf(_data: dict, output_path: str | Path) -> None:
        Path(output_path).write_bytes(b"%PDF-1.4 synthetic")

    monkeypatch.setattr(cli, "generate_pdf", write_fake_pdf)

    cli.main()

    assert (tmp_path / "output" / "synthetic-resume.json").is_file()
    assert (tmp_path / "output" / "synthetic-resume.pdf").read_bytes().startswith(
        b"%PDF"
    )
