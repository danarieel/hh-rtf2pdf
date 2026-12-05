# hh-rtf2pdf

## Description

A Telegram bot and command-line utility that converts hh.ru RTF resumes into dark-themed PDF documents. Resume parsing and PDF generation run locally.

## Stack

- Python 3.11
- aiogram 3
- striprtf
- ReportLab
- pytest (development)
- Ruff (development)

## Features

- Extracts contact details, work experience, education, courses, skills, and summary text.
- Generates a dark-themed A4 PDF.
- Supports Telegram uploads and local CLI conversion.
- Stores Telegram uploads in unique temporary directories and removes them after processing.
- Enforces the 20 MiB Telegram upload limit while streaming, before oversized chunks reach disk.
- Keeps generated files and user-provided resumes out of Git.
- Scans the current tracked tree and reachable Git history for resume dumps and common credentials.

## Quick Start

1. Create and activate a virtual environment.
2. Install runtime dependencies: `python -m pip install -r requirements.txt`.
3. Copy `.env.example` to `.env` and set `TELEGRAM_TOKEN`.
4. Start the Telegram bot: `python bot.py`.
5. Convert a local resume: `python cli.py path/to/resume.rtf`.

The CLI writes JSON and PDF artifacts to `output/`. The directory is ignored by Git.

## Development

Install development dependencies:

```bash
python -m pip install -r requirements-dev.txt
```

Run the checks:

```bash
python -m ruff check src tests scripts bot.py cli.py
python -m compileall -q src tests scripts bot.py cli.py
python scripts/security_scan.py
python scripts/history_security_scan.py
python -m pytest -q
```

Tests use synthetic data only. Do not commit real resumes, generated PDFs, credentials, or personal data.

## Environment

| Variable | Required | Description |
|---|---|---|
| `TELEGRAM_TOKEN` | Yes, for the bot | Telegram Bot API token |
| `PROXY_URL` | No | Optional HTTP/SOCKS proxy URL |
| `LOG_LEVEL` | No | Python logging level; defaults to `INFO` |

## Security Notes

Telegram uploads are written to a unique temporary directory and removed after processing. A bounded writer enforces the 20 MiB limit on every downloaded chunk, preventing an oversized stream from consuming additional disk space. Error responses do not include raw exception details. Bot failure logs record only the exception class, not the exception message, because parser and filesystem errors can contain resume data. The standalone diagnostic redactor masks common email, phone, and credential patterns. Local CLI output may contain personal data and must remain outside version control.

The tracked-file scan blocks common resume dump formats, credential files, private-key markers, common token patterns, and tracked symlinks. The history scan checks blobs and filenames reachable from local Git refs, including deleted files. CI fetches full history with `fetch-depth: 0`. The history scan skips binary blobs and blobs larger than 2 MiB. Pattern-based scanning can produce false positives and cannot prove that a repository has never contained a secret. Rotate any credential that may have been exposed.

The Telegram handler limits concurrent conversions and runs parsing/PDF generation outside the event loop. CI runs `pip-audit` against the pinned runtime and development dependency set.

## License

MIT
