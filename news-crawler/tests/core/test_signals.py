import asyncio

import pytest

from app.core.signals import Signal, SignalConsumer, SignalTicker

MIN_INTERVAL = 10.0
TIMEOUT = 5.0


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


async def _yield(times: int = 10) -> None:
    for _ in range(times):
        await asyncio.sleep(0)


async def test_consumer_runs_only_after_signal_is_set():
    signal, calls = Signal(), []

    async def run_once() -> None:
        calls.append(1)

    consumer = SignalConsumer(signal, run_once, name="t", min_interval=0, timeout=TIMEOUT)
    task = asyncio.create_task(consumer.run_forever())
    await _yield()
    assert calls == []

    signal.set()
    await _yield()
    assert calls == [1]
    assert not signal.is_set()

    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


async def test_consumer_merges_multiple_sets_into_one_run():
    signal, calls = Signal(), []

    async def run_once() -> None:
        calls.append(1)

    consumer = SignalConsumer(signal, run_once, name="t", min_interval=0, timeout=TIMEOUT)
    task = asyncio.create_task(consumer.run_forever())
    signal.set()
    signal.set()
    signal.set()
    await _yield()
    assert calls == [1]
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


async def test_consumer_sleeps_remaining_min_interval_between_runs():
    signal, clock, sleeps = Signal(), FakeClock(), []
    elapsed = 4.0

    async def run_once() -> None:
        return None

    async def fake_sleep(sec: float) -> None:
        sleeps.append(sec)
        await asyncio.sleep(0)

    consumer = SignalConsumer(
        signal, run_once, name="t", min_interval=MIN_INTERVAL, timeout=TIMEOUT,
        clock=clock, sleep=fake_sleep,
    )  # fmt: skip
    task = asyncio.create_task(consumer.run_forever())
    signal.set()
    await _yield()
    assert sleeps == []

    clock.now = elapsed
    signal.set()
    await _yield()
    assert sleeps == [MIN_INTERVAL - elapsed]

    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


async def test_consumer_survives_run_once_exception():
    signal, calls = Signal(), []

    async def run_once() -> None:
        calls.append(1)
        raise RuntimeError("boom")

    consumer = SignalConsumer(signal, run_once, name="t", min_interval=0, timeout=TIMEOUT)
    task = asyncio.create_task(consumer.run_forever())
    signal.set()
    await _yield()
    signal.set()
    await _yield()
    assert calls == [1, 1]
    assert not task.done()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


async def test_ticker_sets_all_signals_each_interval():
    signals = [Signal(), Signal()]
    sleeps: list[float] = []
    interval = 3.0

    async def fake_sleep(sec: float) -> None:
        sleeps.append(sec)
        await asyncio.sleep(0)

    task = asyncio.create_task(
        SignalTicker(signals, interval=interval, sleep=fake_sleep).run_forever()
    )
    await _yield()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert sleeps and set(sleeps) == {interval}
    assert all(s.is_set() for s in signals)
