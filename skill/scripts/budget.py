"""Host-side budget calculations. No scheduling, state storage or implied authority."""

import math
import time
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo


def resolve(local: datetime, zone: str, fold: int | None = None) -> datetime:
    """Resolve an explicit local date and time. Ask about gaps and repeated hours."""
    if local.tzinfo is not None or fold not in (None, 0, 1):
        raise ValueError("use a naive local date and an explicit IANA zone")
    tz = ZoneInfo(zone)
    choices = []
    for index in (0, 1):
        instant = local.replace(tzinfo=tz, fold=index)
        actual = datetime.fromtimestamp(instant.timestamp(), tz)
        if actual.replace(tzinfo=None) == local and actual.fold == index:
            choices.append(instant)
    if not choices:
        raise ValueError("nonexistent local time")
    if len(choices) > 1 and fold is None:
        raise ValueError("ambiguous local time, clarify the offset")
    if fold and len(choices) == 1:
        raise ValueError("no second occurrence")
    return choices[fold or 0]


@dataclass(frozen=True)
class Budget:
    deadline: float | None

    @classmethod
    def start(cls, cutoff: datetime | None):
        if cutoff is None:
            return cls(None)
        if cutoff.utcoffset() is None:
            raise ValueError("resolve cutoff first")
        return cls(time.monotonic() + (cutoff.timestamp() - time.time()))

    def limit(self, *, reserve: int, minimum: int, cap: int | None = None) -> int | None:
        """Compute --limit immediately before launch, preserving a stricter batch cap."""
        if reserve < 0 or minimum < 1:
            raise ValueError("invalid reserve or minimum")
        available = cap
        if self.deadline is not None:
            seconds = math.floor(self.deadline - time.monotonic()) - reserve
            available = seconds if cap is None else min(seconds, cap)
        if available is not None and available < minimum:
            raise TimeoutError("insufficient time for another launch")
        return available

    def resume(self, *, authorized: bool, cutoff: datetime | None):
        if authorized is not True:
            raise PermissionError("explicit new authorization required")
        return Budget.start(cutoff)
