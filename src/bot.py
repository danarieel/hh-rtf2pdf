"""Telegram bot application for hh.ru resume conversion."""

import asyncio
import logging
import os
import tempfile
from pathlib import Path
from typing import BinaryIO, cast

from aiogram import Bot, Dispatcher, F, types
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.filters import Command
from aiogram.types import FSInputFile
from dotenv import load_dotenv

from .parser import MAX_RTF_SIZE, parse_hh_rtf
from .pdf_generator import generate_pdf

LOGGER = logging.getLogger(__name__)
MAX_DOCUMENT_SIZE = MAX_RTF_SIZE
PROCESSING_SEMAPHORE = asyncio.Semaphore(3)

load_dotenv()
dp = Dispatcher()
bot: Bot | None = None


class LimitedWriter:
    """Write a binary stream without exceeding a configured byte limit."""

    def __init__(self, stream: BinaryIO, max_bytes: int) -> None:
        self._stream = stream
        self._max_bytes = max_bytes
        self.bytes_written = 0

    def write(self, chunk: bytes) -> int:
        """Write one chunk or reject it before the size limit is exceeded."""
        if self.bytes_written + len(chunk) > self._max_bytes:
            raise ValueError("Downloaded document exceeds the size limit")
        written = self._stream.write(chunk)
        self.bytes_written += written
        return written

    def flush(self) -> None:
        """Flush buffered bytes to the underlying file."""
        self._stream.flush()

    def seek(self, offset: int, whence: int = 0) -> int:
        """Expose the seek operation required by aiogram's binary download API."""
        return self._stream.seek(offset, whence)


def create_bot() -> Bot:
    """Create the Telegram bot from environment settings."""
    token = os.getenv("TELEGRAM_TOKEN")
    proxy_url = os.getenv("PROXY_URL")
    if not token:
        raise RuntimeError("TELEGRAM_TOKEN is not configured")

    session = AiohttpSession(proxy=proxy_url) if proxy_url else None
    return Bot(token=token, session=session)


@dp.message(Command("start"))
async def cmd_start(message: types.Message) -> None:
    """Explain how to submit a resume."""
    await message.answer(
        "Привет! Я конвертер резюме.\n"
        "Отправь резюме hh.ru в формате RTF, и я подготовлю PDF."
    )


@dp.message(F.document)
async def handle_document(message: types.Message) -> None:
    """Convert an uploaded RTF document without retaining it after processing."""
    document = message.document
    if document is None:
        return

    filename = document.file_name or ""
    if Path(filename).suffix.lower() != ".rtf":
        await message.answer("Поддерживаются только файлы формата .rtf.")
        return

    if document.file_size is not None and document.file_size > MAX_DOCUMENT_SIZE:
        await message.answer("Файл слишком большой. Максимальный размер: 20 МБ.")
        return

    if bot is None:
        LOGGER.error("Bot client is not initialized")
        await message.answer("Сервис временно недоступен.")
        return

    status_message = await message.answer("⏳ Обрабатываю файл...")
    try:
        async with PROCESSING_SEMAPHORE:
            with tempfile.TemporaryDirectory(prefix="hh-rtf2pdf-") as temp_dir:
                input_path = Path(temp_dir) / "resume.rtf"
                output_path = Path(temp_dir) / "resume.pdf"

                with input_path.open("wb") as file_handle:
                    limited_writer = LimitedWriter(file_handle, MAX_DOCUMENT_SIZE)
                    await bot.download(
                        document,
                        destination=cast(BinaryIO, limited_writer),
                    )
                if input_path.stat().st_size > MAX_DOCUMENT_SIZE:
                    raise ValueError("Downloaded document exceeds the size limit")
                data = await asyncio.to_thread(parse_hh_rtf, input_path)
                await asyncio.to_thread(generate_pdf, data, output_path)

                await message.answer_document(
                    FSInputFile(str(output_path)),
                    caption="✅ Готово! PDF подготовлен.",
                )
    except Exception as error:
        LOGGER.error(
            "Resume processing failed (%s)",
            type(error).__name__,
        )
        await message.answer(
            "Не удалось обработать файл. Проверь, что это корректный RTF-документ."
        )
    finally:
        try:
            await status_message.delete()
        except Exception:
            LOGGER.debug("Could not remove processing status message")


async def main() -> None:
    """Start long polling."""
    global bot
    bot = create_bot()
    LOGGER.info("Telegram bot started")
    await dp.start_polling(bot)
