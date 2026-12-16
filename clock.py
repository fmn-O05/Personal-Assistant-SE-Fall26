from __future__ import annotations

from datetime import date, datetime, timedelta

from interfaces import Clock


class SystemClock(Clock):
    """Uses the device local clock and calendar (A02)."""

    def now(self) -> datetime:
        return datetime.now().replace(microsecond=0)

    def today(self) -> date:
        return datetime.now().date()


class FakeClock(Clock):
    def __init__(self, current_time: datetime) -> None:
        self._current_time = current_time

    def now(self) -> datetime:
        return self._current_time

    def today(self) -> date:
        return self._current_time.date()

    def set_now(self, new_time: datetime) -> None:
        self._current_time = new_time

    def advance(self, **kwargs) -> datetime:
        self._current_time = self._current_time + timedelta(**kwargs)
        return self._current_time
