# hh-rtf2pdf

[English](#english) | [Русский](#русский)

---

## Русский

### Описание

`hh-rtf2pdf` — Telegram-бот и CLI-утилита для преобразования резюме с hh.ru, экспортированных в RTF, в PDF формата A4 с тёмным оформлением. Разбор документа и генерация PDF выполняются локально.

### Стек

- Python 3.10+ (CI: 3.10 and 3.12)
- aiogram 3
- striprtf
- ReportLab
- pytest и Ruff для разработки

### Возможности

- Извлекает имя кандидата, желаемую должность, контактные ссылки, краткое описание, опыт работы, образование, курсы и навыки.
- Создаёт многостраничный PDF формата A4 с тёмным оформлением.
- Принимает RTF-файлы через Telegram или локальный CLI.
- Ограничивает размер Telegram-загрузки 2 МиБ; CLI-парсер принимает RTF до 20 МиБ и проверяет заголовок до начала разбора.
- Сохраняет загрузки Telegram в уникальных временных каталогах и удаляет их после обработки.
- Проверяет лимит размера во время потоковой загрузки, до записи лишних данных на диск.
- Ограничивает число одновременных конвертаций в Telegram и выполняет разбор/PDF-генерацию в рабочих потоках.
- Проверяет отслеживаемые файлы и историю Git на распространённые артефакты резюме и шаблоны учётных данных.

### Требования

- Python 3.10+ (CI: 3.10 and 3.12)
- Токен Telegram-бота нужен только для запуска бота

**Ограничение безопасности Python 3.10:** в этом окружении ReportLab использует Pillow 12.3.0, для которого `pip-audit` сообщает 42 известных уязвимости. Pillow 13.0.0 устраняет эти проблемы, но больше не поддерживает Python 3.10. Поэтому аудит на Python 3.10 остаётся видимо неуспешным; уязвимости не подавляются. Python 3.10 включён в тестовую матрицу по требованию совместимости, но для развёртывания рекомендуется Python 3.12.

### Быстрый старт

Создайте и активируйте виртуальное окружение, затем установите runtime-зависимости.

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

Скопируйте `.env.example` в `.env` и укажите `TELEGRAM_TOKEN`, чтобы запустить бота.

Запуск Telegram-бота:

```bash
python bot.py
```

Бот принимает документы с расширением `.rtf`. Файлы размером более 2 МиБ отклоняются до скачивания; дополнительно лимит проверяется по фактическому размеру. Проверка расширения — только первичный фильтр: парсер также проверяет заголовок RTF.

### Использование CLI

Конвертация конкретного файла:

```bash
python cli.py path/to/resume.rtf
```

Если аргумент с путём не указан, CLI выбирает первый файл `*.rtf` из каталога `input/` в лексикографическом порядке:

```bash
python cli.py
```

CLI создаёт каталог `output/`, если его ещё нет, и сохраняет туда файлы `<имя-входного-файла>.json` и `<имя-входного-файла>.pdf`. Существующие файлы с такими именами перезаписываются. Каталог `output/` исключён из Git, поскольку JSON и PDF могут содержать персональные данные.

### Конфигурация

| Переменная | Обязательность | По умолчанию | Описание |
|---|---|---|---|
| `TELEGRAM_TOKEN` | Для бота | Не задана | Токен Telegram Bot API |
| `PROXY_URL` | Нет | Не задана | Необязательный URL HTTP- или SOCKS-прокси |
| `LOG_LEVEL` | Нет | `INFO` | Уровень логирования бота |
| `HH_RTF2PDF_FONT_DIR` | Нет | Системные пути | Каталог с DejaVu Sans, Liberation Sans или Arial (обычный и жирный файлы) |

Для CLI не нужны файл `.env` и настройки Telegram.

### Разработка

Установите зависимости для разработки:

```bash
python -m pip install -r requirements-dev.txt
```

Запустите локальные проверки:

```bash
python -m ruff check src tests scripts bot.py cli.py
python -m compileall -q src tests scripts bot.py cli.py
python scripts/security_scan.py
python scripts/history_security_scan.py
python -m pytest -q
```

Для history-сканера нужен Git checkout с refs и историей, которые требуется проверить. В CI используется полный checkout (`fetch-depth: 0`). Тесты работают только с синтетическими данными. Не коммитьте реальные резюме, сгенерированные PDF, учётные данные или персональные данные.

### Особенности разбора и вывода

Парсер рассчитан на распространённые текстовые структуры RTF-экспорта hh.ru и не является универсальным парсером резюме. Нестандартная структура, необычные заголовки разделов или другой порядок полей могут потребовать изменений парсера. Перед использованием новых вариантов проверяйте их на обезличенных тестовых примерах.

Поддерживаемый поднабор RTF ограничен документами с корректным заголовком RTF, сбалансированными группами, обычным текстом, вложенными группами, экранированными символами и Unicode-последовательностями, которые обрабатывает `striprtf`. Проверка групп выявляет лишние или незакрытые фигурные скобки до разбора. Это не полноценная реализация спецификации RTF: бинарные блоки `\\binN`, встроенные объекты, изображения, сложные таблицы и произвольные нестандартные destinations не гарантируются. Документы с legacy-кодировками, требующими преобразования байтов по `\\ansicpgN`, также не гарантируют корректную кириллицу.

PDF формируется последовательным макетом с автоматическим переносом содержимого между страницами. Сначала проверяется каталог из `HH_RTF2PDF_FONT_DIR` (файлы `DejaVuSans.ttf` и `DejaVuSans-Bold.ttf`, `LiberationSans-Regular.ttf` и `LiberationSans-Bold.ttf` либо `Arial.ttf` и `Arial Bold.ttf`), затем системные пути DejaVu Sans и Liberation Sans в Linux, Arial в Windows и macOS. Если подходящий шрифт не найден, генерация PDF завершается с явной ошибкой. Визуальный результат следует проверять в целевой ОС, особенно для кириллицы и длинных резюме.

### Безопасность и приватность

Загруженный через Telegram RTF и временный PDF находятся в уникальном временном каталоге и удаляются после обработки. Бот не сохраняет загруженные файлы после завершения запроса. CLI, напротив, намеренно сохраняет JSON и PDF в локальный `output/`. Ограничитель потоковой записи применяет лимит 2 МиБ к каждому скачиваемому фрагменту, не позволяя лишним данным занимать диск. Разбор и генерация PDF выполняются вне event loop; одновременно обрабатывается не более трёх конвертаций.

В логах ошибок бота фиксируется только класс исключения, а не его сообщение: ошибки парсера и файловой системы могут содержать данные резюме. Отдельный диагностический редактировщик маскирует распространённые форматы email, телефонов и учётных данных. Локальный вывод CLI может содержать персональные данные и должен оставаться вне системы контроля версий.

Проверка отслеживаемых файлов анализирует файлы текущего рабочего дерева, которые отслеживаются Git. Она ищет распространённые форматы дампов резюме, файлы с учётными данными, маркеры приватных ключей, шаблоны токенов, не синтетические email-адреса и отслеживаемые символические ссылки. Проверка истории анализирует имена файлов и blobs, достижимые из локальных Git refs, включая удалённые файлы. Она пропускает бинарные blobs с NUL-байтами и blobs размером более 2 МиБ. Эти проверки эвристические: возможны ложные срабатывания, и они не доказывают, что в репозитории никогда не было секрета. Проверки не заменяют ротацию учётных данных или специализированный сервис поиска секретов. Если учётные данные могли быть раскрыты, замените их.

CI выполняет проверку согласованности зависимостей, `pip-audit`, Ruff, компиляцию байткода, Gitleaks, проектные проверки безопасности, baseline-проверку новых регрессий и pytest. Dependabot еженедельно проверяет зависимости Python и GitHub Actions.

### Лицензия

MIT. См. [LICENSE](LICENSE).

---

## English

### Description

A Telegram bot and command-line utility that converts hh.ru resumes exported as RTF into dark-themed A4 PDF files. Parsing and PDF generation run locally.

### Stack

- Python 3.10+ (CI: 3.10 and 3.12)
- aiogram 3
- striprtf
- ReportLab
- pytest and Ruff for development

### Features

- Extracts the candidate name, desired position, contact links, summary, work experience, education, courses, and skills.
- Generates a dark-themed, multi-page A4 PDF.
- Accepts RTF files through Telegram or the local CLI.
- Limits Telegram uploads to 2 MiB and CLI RTF input to 20 MiB; validates the RTF header before parsing.
- Stores Telegram uploads in unique temporary directories and removes them after processing.
- Enforces the Telegram download limit while streaming, before oversized chunks reach disk.
- Limits concurrent Telegram conversions and moves parsing/PDF generation to worker threads.
- Scans tracked files and Git history for common resume artifacts and credential patterns.

### Requirements

- Python 3.10+ (CI: 3.10 and 3.12)
- A Telegram bot token only when running the Telegram bot

**Python 3.10 security limitation:** ReportLab resolves Pillow 12.3.0 on Python 3.10, and `pip-audit` reports 42 known vulnerabilities in that version. Pillow 13.0.0 addresses the advisories but no longer supports Python 3.10. The Python 3.10 audit therefore remains visibly failing; the findings are not suppressed. Python 3.10 remains in the test matrix for compatibility, but Python 3.12 is recommended for deployment.

### Quick Start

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

The bot accepts documents with the `.rtf` extension. Telegram files larger than 2 MiB are rejected before download and checked again by actual downloaded size. The extension check is only an initial filter; the parser also validates the RTF header. The CLI parser accepts RTF files up to 20 MiB.

### Command-Line Usage

Convert a specific file:

```bash
python cli.py path/to/resume.rtf
```

If the input argument is omitted, the CLI selects the first `*.rtf` file in `input/` in lexicographical order:

```bash
python cli.py
```

The CLI creates `output/` if needed and writes `<input-name>.json` and `<input-name>.pdf` there. Existing files with the same names are overwritten. The output directory is ignored by Git because the JSON and PDF may contain personal data.

### Configuration

| Variable | Required | Default | Description |
|---|---|---|---|
| `TELEGRAM_TOKEN` | For the bot | None | Telegram Bot API token |
| `PROXY_URL` | No | None | Optional HTTP or SOCKS proxy URL |
| `LOG_LEVEL` | No | `INFO` | Bot logging level |
| `HH_RTF2PDF_FONT_DIR` | No | System paths | Directory containing a regular and bold DejaVu Sans, Liberation Sans, or Arial font pair |

The CLI does not require a `.env` file or Telegram configuration.

### Development

Install development dependencies:

```bash
python -m pip install -r requirements-dev.txt
```

Run the tests and local checks:

```bash
python -m ruff check src tests scripts bot.py cli.py
python -m compileall -q src tests scripts bot.py cli.py
python scripts/security_scan.py
python scripts/history_security_scan.py
python -m pytest -q
```

The history scanner needs a Git checkout with the refs and history you want to inspect. CI uses a full checkout (`fetch-depth: 0`). Tests use synthetic data only. Do not commit real resumes, generated PDFs, credentials, or personal data.

### Parsing and Output Notes

The parser targets the text layouts commonly found in hh.ru RTF exports; it is not a general-purpose resume parser. Unusual layouts, non-standard section headings, or reordered fields may require parser changes. Validate new layouts with anonymized fixtures before relying on them.

The supported RTF subset is limited to documents with a valid RTF header, balanced groups, plain text, nested groups, escaped symbols, and Unicode sequences handled by `striprtf`. A structural check rejects unmatched opening or closing braces before parsing. This is not a complete RTF implementation: binary payloads such as `\\binN`, embedded objects, images, complex tables, and arbitrary non-standard destinations are not guaranteed. Legacy code pages that require byte-level conversion through `\\ansicpgN` are also not guaranteed to preserve Cyrillic text.

The PDF uses a sequential, page-breakable layout. Font selection first checks `HH_RTF2PDF_FONT_DIR` for DejaVu Sans, Liberation Sans, or Arial font pairs, then checks common DejaVu Sans and Liberation Sans paths on Linux and Arial paths on Windows and macOS. If none are available, PDF generation fails with an explicit font error. Visual output should be checked on the target operating system, especially for Cyrillic text and long resumes.

### Security Notes

Telegram uploads and the temporary PDF are kept in a unique temporary directory and removed after processing. The bot does not retain uploaded files after the request completes. The CLI intentionally writes JSON and PDF files to the local `output/` directory. A bounded writer enforces the 2 MiB limit on every downloaded chunk, preventing an oversized stream from consuming additional disk space. Parsing and PDF generation run outside the event loop, with at most three conversions processed concurrently.

Bot failure logs record only the exception class, not the exception message, because parser and filesystem errors can contain resume data. The standalone diagnostic redactor masks common email, phone, and credential patterns. Local CLI output may contain personal data and must remain outside version control.

The tracked-file scan checks files in the current working tree that are tracked by Git. It checks for common resume dump formats, credential files, private-key markers, token patterns, non-synthetic email addresses, and tracked symlinks. The history scan checks filenames and blobs reachable from local Git refs, including deleted files. It skips binary blobs containing NUL bytes and blobs larger than 2 MiB. These checks are heuristic: they can produce false positives and cannot prove that a repository has never contained a secret. They do not replace credential rotation or a dedicated secret-scanning service. Rotate any credential that may have been exposed.

CI runs dependency consistency checks, `pip-audit`, Ruff, bytecode compilation, Gitleaks, project security scans, baseline regression checks, and pytest. Dependabot checks Python and GitHub Actions dependencies weekly.

### License

MIT. See [LICENSE](LICENSE).
