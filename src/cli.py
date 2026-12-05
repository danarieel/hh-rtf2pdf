"""Command-line entry point for local resume conversion."""

import argparse
import json
import sys
from pathlib import Path

from .parser import ResumeParseError, parse_hh_rtf
from .pdf_generator import generate_pdf


def main() -> None:
    """Parse an RTF resume and generate JSON and PDF outputs."""
    argument_parser = argparse.ArgumentParser(
        description="Convert an hh.ru RTF resume to PDF."
    )
    argument_parser.add_argument(
        "input",
        nargs="?",
        type=Path,
        help="Path to the source RTF file (defaults to the first input/*.rtf file)",
    )
    args = argument_parser.parse_args()

    if args.input is None:
        candidates = sorted(Path("input").glob("*.rtf"))
        if not candidates:
            argument_parser.error(
                "No RTF file supplied and input/ contains no RTF files"
            )
        input_path = candidates[0]
    else:
        input_path = args.input

    if not input_path.is_file():
        argument_parser.error(f"Input file does not exist: {input_path}")
    if input_path.suffix.lower() != ".rtf":
        argument_parser.error("Input file must have the .rtf extension")

    output_dir = Path("output")
    output_dir.mkdir(parents=True, exist_ok=True)
    try:
        data = parse_hh_rtf(input_path)
    except ResumeParseError as error:
        print(f"Ошибка разбора резюме: {error}", file=sys.stderr)
        raise SystemExit(1) from None

    json_path = output_dir / f"{input_path.stem}.json"
    pdf_path = output_dir / f"{input_path.stem}.pdf"
    json_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    generate_pdf(data, pdf_path)
    print(f"JSON: {json_path}")
    print(f"PDF:  {pdf_path}")
