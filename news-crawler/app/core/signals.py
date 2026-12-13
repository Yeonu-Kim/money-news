"""signal · consumer · trigger 골격."""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable, Sequence

logger = logging.getLogger(__name__)

Clock = Callable[[], float]
Sleep = Callable[[float], Awaitable[None]]


class Signal:
    def __init__(self) -> None:
        self._event = asyncio.Event()

    def set(self) -> None:
        self._event.set()

    def clear(self) -> None:
        self._event.clear()

    def is_set(self) -> bool:
        return self._event.is_set()

    async def wait(self) -> None:
        await self._event.wait()


class SignalConsumer:
    def __init__(
        self,
        signal: Signal,
        run_once: Callable[[], Awaitable[object]],
        *,
        name: str,
        min_interval: float,
        timeout: float,
        clock: Clock = time.monotonic,
        sleep: Sleep = asyncio.sleep,
    ) -> None:
        self._signal = signal
        self._run_once = run_once
        self._name = name
        self._min_interval = min_interval
        self._timeout = timeout
        self._clock = clock
        self._sleep = sleep

    async def run_forever(self) -> None:
        last_started: float | None = None
        while True:
            await self._signal.wait()
            if last_started is not None:
                remaining = self._min_interval - (self._clock() - last_started)
                if remaining > 0:
                    await self._sleep(remaining)
            last_started = self._clock()
            try:
                async with asyncio.timeout(self._timeout):
                    await self._run_once()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("consumer failed: %s", self._name)
            self._signal.clear()


class SignalTicker:
    def __init__(
        self,
        signals: Sequence[Signal],
        *,
        interval: float,
        sleep: Sleep = asyncio.sleep,
    ) -> None:
        self._signals = list(signals)
        self._interval = interval
        self._sleep = sleep

    async def run_forever(self) -> None:
        while True:
            await self._sleep(self._interval)
            for signal in self._signals:
                signal.set()
