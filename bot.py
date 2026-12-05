"""Backward-compatible launcher for the Telegram bot."""

import asyncio
import logging
import os

from src.bot import main


if __name__ == "__main__":
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    asyncio.run(main())
