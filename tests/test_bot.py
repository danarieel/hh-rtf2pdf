"""Import-safety tests for the Telegram application."""


def test_bot_module_imports_without_telegram_token(monkeypatch) -> None:
    monkeypatch.delenv("TELEGRAM_TOKEN", raising=False)

    import src.bot as bot_module

    assert bot_module.bot is None


def test_rejects_download_larger_than_limit_when_size_is_unknown(
    monkeypatch, tmp_path
) -> None:
    import asyncio
    from pathlib import Path
    from types import SimpleNamespace

    import src.bot as bot_module

    downloaded_paths: list[Path] = []

    class FakeStatusMessage:
        async def delete(self) -> None:
            return None

    class FakeMessage:
        document = SimpleNamespace(file_name="resume.rtf", file_size=None)

        def __init__(self) -> None:
            self.answers: list[str] = []

        async def answer(self, text: str) -> FakeStatusMessage:
            self.answers.append(text)
            return FakeStatusMessage()

        async def answer_document(self, *_args, **_kwargs) -> None:
            raise AssertionError("Oversized document must not be sent")

    class FakeBot:
        async def download(self, _document, destination: Path) -> None:
            downloaded_paths.append(destination)
            with destination.open("wb") as file_handle:
                file_handle.truncate(bot_module.MAX_DOCUMENT_SIZE + 1)

    message = FakeMessage()
    monkeypatch.setattr(bot_module, "bot", FakeBot())

    asyncio.run(bot_module.handle_document(message))

    assert any("Не удалось обработать файл" in answer for answer in message.answers)
    assert downloaded_paths
    assert not downloaded_paths[0].exists()


def test_processes_resume_in_worker_threads(monkeypatch, tmp_path) -> None:
    import asyncio
    import threading
    from pathlib import Path
    from types import SimpleNamespace

    import src.bot as bot_module

    event_loop_thread = threading.get_ident()
    worker_threads: list[int] = []

    class FakeStatusMessage:
        async def delete(self) -> None:
            return None

    class FakeMessage:
        document = SimpleNamespace(file_name="resume.rtf", file_size=12)

        def __init__(self) -> None:
            self.document_sent = False

        async def answer(self, _text: str) -> FakeStatusMessage:
            return FakeStatusMessage()

        async def answer_document(self, *_args, **_kwargs) -> None:
            self.document_sent = True

    class FakeBot:
        async def download(self, _document, destination: Path) -> None:
            destination.write_text(r"{\rtf1\ansi Synthetic}", encoding="utf-8")

    def fake_parse(_path: Path) -> dict:
        worker_threads.append(threading.get_ident())
        return {"name": "Synthetic"}

    def fake_generate(_data: dict, output_path: Path) -> None:
        worker_threads.append(threading.get_ident())
        output_path.write_bytes(b"%PDF-1.4 synthetic")

    message = FakeMessage()
    monkeypatch.setattr(bot_module, "bot", FakeBot())
    monkeypatch.setattr(bot_module, "parse_hh_rtf", fake_parse)
    monkeypatch.setattr(bot_module, "generate_pdf", fake_generate)

    asyncio.run(bot_module.handle_document(message))

    assert message.document_sent
    assert len(worker_threads) == 2
    assert all(thread_id != event_loop_thread for thread_id in worker_threads)
