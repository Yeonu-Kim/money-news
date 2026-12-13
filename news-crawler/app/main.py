"""news-crawler 진입점"""

import argparse
import asyncio
import logging
import signal

from app.core.config import get_settings
from app.core.database import engine
from app.modules.crawl.worker import run_forever, run_once


def _configure_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    # 요청마다 찍히는 로그는 감춘다.
    for name in ("httpx", "httpcore", "trafilatura", "htmldate", "courlan"):
        logging.getLogger(name).setLevel(logging.WARNING)


async def _main(once: bool) -> None:
    settings = get_settings()
    try:
        if once:
            await run_once(settings)
            return
        stop = asyncio.Event()
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, stop.set)
        await run_forever(settings, stop)
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Money News 뉴스 수집 워커")
    parser.add_argument("--once", action="store_true", help="한 회차만 수집하고 종료")
    args = parser.parse_args(argv)
    _configure_logging()
    asyncio.run(_main(args.once))


if __name__ == "__main__":
    main()
