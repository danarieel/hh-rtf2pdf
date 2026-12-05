# hh-rtf2pdf

## Description

A Telegram bot and command-line utility that converts hh.ru resumes exported as RTF into dark-themed A4 PDF files. Parsing and PDF generation run locally.

## Stack

- Python 3.11
- aiogram 3
- striprtf
- ReportLab
- pytest and Ruff for development

## Features

- Extracts the candidate name, desired position, contact links, summary, work experience, education, courses, and skills.
- Generates a dark-themed, multi-page A4 PDF.
- Accepts RTF files through Telegram or the local CLI.
- Limits RTF input to 20 MiB and validates the RTF header before parsing.
- Stores Telegram uploads in unique temporary directories and removes them after processing.
- Enforces the Telegram download limit while streaming, before oversized chunks reach disk.
- Limits concurrent Telegram conversions and moves parsing/PDF generation to worker threads.
- Scans tracked files and Git history for common resume artifacts and credential patterns.

## Requirements

- Python 3.11
- A Telegram bot token only when running the Telegram bot

## Quick Start

Create and activate a virtual environment, then install runtime dependencies:

Linux / macOS:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Copy `.env.example` to `.env` and set `TELEGRAM_TOKEN` to run the bot.

Start the Telegram bot:

```bash
python bot.py
```

The bot accepts documents with the `.rtf` extension. Files larger than 20 MiB are rejected. The extension check is only an initial filter; the parser also validates the RTF header.

## Command-Line Usage

Convert a specific file:

```bash
python cli.py path/to/resume.rtf
```

If the input argument is omitted, the CLI selects the first `*.rtf` file in `input/` in lexicographical order:

```bash
python cli.py
```

The CLI creates `output/` if needed and writes `<input-name>.json` and `<input-name>.pdf` there. Existing files with the same names are overwritten. The output directory is ignored by Git because the JSON and PDF may contain personal data.

## Configuration

| Variable | Required | Default | Description |
|---|---|---|---|
| `TELEGRAM_TOKEN` | For the bot | None | Telegram Bot API token |
| `PROXY_URL` | No | None | Optional HTTP or SOCKS proxy URL |
| `LOG_LEVEL` | No | `INFO` | Python logging level used by the bot launcher |

The CLI does not require a `.env` file or Telegram configuration.

## Development

Install development dependencies:

```bash
python -m pip install -r requirements-dev.txt
```

Run the local checks:

```bash
python -m ruff check src tests scripts bot.py cli.py
python -m compileall -q src tests scripts bot.py cli.py
python scripts/security_scan.py
python scripts/history_security_scan.py
python -m pytest -q
```

The history scanner needs a Git checkout with the refs and history you want to inspect. CI uses a full checkout (`fetch-depth: 0`). Tests use synthetic data only. Do not commit real resumes, generated PDFs, credentials, or personal data.

## Parsing and Output Notes

The parser targets the text layouts commonly found in hh.ru RTF exports; it is not a general-purpose resume parser. Unusual layouts, non-standard section headings, or reordered fields may require parser changes. Validate new layouts with anonymized fixtures before relying on them.

The PDF uses a sequential, page-breakable layout. Font selection checks common DejaVu Sans and Liberation Sans paths on Linux and Arial paths on Windows. If none are available, PDF generation fails with an explicit font error. Visual output should be checked on the target operating system, especially for Cyrillic text and long resumes.

## Security Notes

Telegram uploads are written to a unique temporary directory and removed after processing. A bounded writer enforces the 20 MiB limit on every downloaded chunk, preventing an oversized stream from consuming additional disk space. Parsing and PDF generation run outside the event loop, with at most three conversions processed concurrently.

Bot failure logs record only the exception class, not the exception message, because parser and filesystem errors can contain resume data. The standalone diagnostic redactor masks common email, phone, and credential patterns. Local CLI output may contain personal data and must remain outside version control.

The tracked-file scan checks files in the current working tree that are tracked by Git. It checks for common resume dump formats, credential files, private-key markers, token patterns, non-synthetic email addresses, and tracked symlinks. The history scan checks filenames and blobs reachable from local Git refs, including deleted files. It skips binary blobs containing NUL bytes and blobs larger than 2 MiB. These checks are heuristic: they can produce false positives and cannot prove that a repository has never contained a secret. They do not replace credential rotation or a dedicated secret-scanning service. Rotate any credential that may have been exposed.

CI runs dependency consistency checks, `pip-audit`, Ruff, bytecode compilation, both security scans, and pytest. Dependabot checks Python and GitHub Actions dependencies weekly.

## License

MIT. See [LICENSE](LICENSE).
