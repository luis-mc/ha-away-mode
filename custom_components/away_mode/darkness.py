"""Lights on dark days, while a sensor (a solar panel, a light level) reads low. Pure Python."""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime, time, timedelta


@dataclass(frozen=True)
class Darkness:
    level: float = 100  # dark under this
    minutes: int = 30  # on average for this long
    start: time = time(9, 0)
    end: time = time(17, 0)
    shortest: int = 30  # a stretch lasts between these
    longest: int = 90
    gap: int = 45  # no new stretch for this long after one


@dataclass(frozen=True)
class Stretch:
    entity_id: str
    on: datetime
    off: datetime
    held: bool = False  # the evening takes the light over: no switching off at `off`


def average(
    samples: list[tuple[datetime, float]], now: datetime, minutes: int
) -> float | None:
    """The mean over the last minutes, or None until the samples reach that far back."""
    since = now - timedelta(minutes=minutes)
    recent = [value for at, value in samples if since <= at <= now]
    # One sample a minute: a few may be missing, most may not.
    return sum(recent) / len(recent) if len(recent) >= max(1, minutes * 0.8) else None


def stretches(
    now: datetime,
    samples: list[tuple[datetime, float]],
    config: Darkness,
    lights: list[tuple[str, datetime | None]],
    previous: list[Stretch],
    rng: random.Random,
) -> list[Stretch]:
    """Stretches to start now. `lights` are the unlit dark-day lights with their next evening time."""
    if not config.start <= now.time() < config.end:
        return []
    mean = average(samples, now, config.minutes)
    # Zero is a panel that is off, not a dark sky.
    if mean is None or not 0 < mean < config.level:
        return []
    if any(s.off > now - timedelta(minutes=config.gap) for s in previous):
        return []
    end = now + timedelta(
        minutes=rng.randint(config.shortest, max(config.shortest, config.longest))
    )
    out = []
    for entity_id, evening in lights:
        # Too close to the evening for another spell in between: going dark at dusk would look
        # odd, so the light stays on and bedtime puts it out.
        if evening and evening - end < timedelta(minutes=config.gap):
            out.append(Stretch(entity_id, now, evening, held=True))
        else:
            out.append(Stretch(entity_id, now, end))
    return out
