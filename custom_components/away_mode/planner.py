"""When lights and blinds move while nobody is home.

Pure Python, no Home Assistant imports, so it can be tested anywhere. Every draw is seeded by
the day, so planning again gives the same times until a setting changes.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta


@dataclass(frozen=True)
class Light:
    """One lamp. Evening minutes count from sunset, morning ones from sunrise."""

    entity_id: str
    on_from: int = -15
    on_to: int = 20
    evening_skip: int = 0  # percent of evenings it stays off
    off_from: int = 10
    off_to: int = 30
    morning_skip: int = 0


@dataclass(frozen=True)
class Blind:
    """One blind and how far it opens."""

    entity_id: str
    max_position: int = 100


@dataclass(frozen=True)
class Settings:
    """Times of the household."""

    bed_week: tuple[time, time] = (time(22, 30), time(23, 15))
    bed_weekend: tuple[time, time] = (time(23, 15), time(0, 0))
    bed_holiday_eve: tuple[time, time] = (time(0, 30), time(1, 15))
    wake_week: tuple[time, time] = (time(6, 45), time(7, 15))
    wake_free: tuple[time, time] = (time(7, 45), time(8, 30))
    holidays: frozenset[str] = frozenset({"12-25", "01-01"})  # month-day, every year
    dark_margin: int = 15  # morning lights only when up before sunrise plus this
    shortest_on: int = 20
    blind_open: tuple[int, int] = (10, 30)  # minutes after getting up
    blind_close: tuple[int, int] = (5, 20)  # minutes before the first evening light


@dataclass(frozen=True, order=True)
class Event:
    """One switching, with what causes it."""

    at: datetime
    entity_id: str
    action: str  # on, off, open, close
    reason: str  # sunset, bedtime, getting_up, daylight, before_lights
    position: int | None = field(default=None, compare=False)


def _draw(rng: random.Random, low: float, high: float) -> timedelta:
    """A time span between low and high seconds."""
    return timedelta(seconds=rng.randint(int(low), int(max(low, high))))


def _at(day: date, clock: time, like: datetime) -> datetime:
    return datetime.combine(day, clock, tzinfo=like.tzinfo)


def is_holiday(day: date, settings: Settings) -> bool:
    return day.strftime("%m-%d") in settings.holidays


def is_free_day(day: date, settings: Settings) -> bool:
    return day.weekday() >= 5 or is_holiday(day, settings)


def _bedtime(rng: random.Random, day: date, settings: Settings, like: datetime) -> datetime:
    if is_holiday(day + timedelta(days=1), settings):
        window = settings.bed_holiday_eve
    elif day.weekday() in (4, 5):
        window = settings.bed_weekend
    else:
        window = settings.bed_week
    # A bedtime before noon is after midnight.
    low, high = (_at(day + timedelta(days=clock.hour < 12), clock, like) for clock in window)
    return low + _draw(rng, 0, (high - low).total_seconds())


def _wake(rng: random.Random, day: date, settings: Settings, like: datetime) -> datetime:
    window = settings.wake_free if is_free_day(day, settings) else settings.wake_week
    low, high = (_at(day, clock, like) for clock in window)
    return low + _draw(rng, 0, (high - low).total_seconds())


def evening(
    day: date, sunset: datetime, lights: list[Light], settings: Settings, seed: int
) -> list[Event]:
    """Lights on around sunset and off at bedtime. At least one comes on every evening."""
    if not lights:
        return []
    rng = random.Random(f"{seed}:evening:{day}")
    used = [light for light in lights if rng.randrange(100) >= light.evening_skip]
    used = used or lights[:1]
    ons = {
        light.entity_id: sunset + _draw(rng, light.on_from * 60, light.on_to * 60)
        for light in used
    }
    off = max(_bedtime(rng, day, settings, sunset), max(ons.values()) + timedelta(minutes=1))
    events = [Event(at, entity_id, "on", "sunset") for entity_id, at in ons.items()]
    # Off one after another, the last one listed first.
    for light in reversed(used):
        events.append(Event(off, light.entity_id, "off", "bedtime"))
        off += _draw(rng, 60, 900)
    return sorted(events)


def morning(
    day: date, sunrise: datetime, lights: list[Light], settings: Settings, seed: int
) -> list[Event]:
    """Lights on when getting up, if it is still dark, and off after sunrise."""
    rng = random.Random(f"{seed}:morning:{day}")
    wake = _wake(rng, day, settings, sunrise)
    if wake >= sunrise + timedelta(minutes=settings.dark_margin):
        return []
    events: list[Event] = []
    for index, light in enumerate(lights):
        on = wake + (_draw(rng, 300, 900) if index else timedelta())
        if rng.randrange(100) < light.morning_skip:
            continue
        off = max(
            sunrise + _draw(rng, light.off_from * 60, light.off_to * 60),
            on + timedelta(minutes=settings.shortest_on),
        )
        events.append(Event(on, light.entity_id, "on", "getting_up"))
        events.append(Event(off, light.entity_id, "off", "daylight"))
    return sorted(events)


def blinds(
    day: date,
    first_light: datetime,
    blind_list: list[Blind],
    settings: Settings,
    seed: int,
) -> list[Event]:
    """Open after getting up, close before the evening's first light."""
    rng = random.Random(f"{seed}:blinds:{day}")
    opens = _wake(rng, day, settings, first_light) + _draw(
        rng, settings.blind_open[0] * 60, settings.blind_open[1] * 60
    )
    closes = first_light - _draw(
        rng, settings.blind_close[0] * 60, settings.blind_close[1] * 60
    )
    events = []
    for blind in blind_list:
        events.append(Event(opens, blind.entity_id, "open", "getting_up", blind.max_position))
        events.append(Event(closes, blind.entity_id, "close", "before_lights"))
    return sorted(events)


def plan_day(
    day: date,
    sunrise: datetime,
    sunset: datetime,
    lights: list[Light],
    blind_list: list[Blind],
    settings: Settings,
    seed: int,
) -> list[Event]:
    """Everything that starts on this day: its morning, its evening and its blinds."""
    tonight = evening(day, sunset, lights, settings, seed)
    first_light = min((e.at for e in tonight if e.action == "on"), default=sunset)
    return sorted(
        morning(day, sunrise, lights, settings, seed)
        + tonight
        + blinds(day, first_light, blind_list, settings, seed)
    )
