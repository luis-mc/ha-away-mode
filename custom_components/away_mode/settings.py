"""Stored options <-> planner and dark-day settings. Pure Python."""

from __future__ import annotations

from datetime import time
from typing import Any

from .darkness import Darkness
from .planner import Settings

# Option name -> (planner field, index in its pair).
TIMES = {
    f"{field}_{end}": (field, index)
    for field in ("bed_week", "bed_weekend", "bed_holiday_eve", "wake_week", "wake_free")
    for index, end in enumerate(("from", "to"))
}
PAIRS = {
    f"{field}_{end}": (field, index)
    for field in ("blind_open", "blind_close")
    for index, end in enumerate(("from", "to"))
}
NUMBERS = ("dark_margin", "shortest_on")

# Option name -> (Darkness field, lowest, highest).
DARK_NUMBERS = {
    "dark_level": ("level", 1, 100_000),
    "dark_minutes": ("minutes", 5, 120),
    "dark_shortest": ("shortest", 10, 240),
    "dark_longest": ("longest", 10, 240),
    "dark_gap": ("gap", 0, 240),
}
DARK_TIMES = {"dark_start": "start", "dark_end": "end"}


def defaults() -> dict[str, Any]:
    """The options as they are before anyone changes them."""
    base, dark = Settings(), Darkness()
    out: dict[str, Any] = {
        key: getattr(base, field)[index].strftime("%H:%M:%S")
        for key, (field, index) in TIMES.items()
    }
    out |= {key: getattr(base, field)[index] for key, (field, index) in PAIRS.items()}
    out |= {key: getattr(base, key) for key in NUMBERS}
    out["holidays"] = ",".join(sorted(base.holidays))
    out |= {key: int(getattr(dark, field)) for key, (field, _, _) in DARK_NUMBERS.items()}
    out |= {key: getattr(dark, field).strftime("%H:%M:%S") for key, field in DARK_TIMES.items()}
    return out


def to_settings(options: dict[str, Any]) -> Settings:
    values = defaults() | dict(options)
    fields: dict[str, Any] = {key: int(values[key]) for key in NUMBERS}
    for key, (field, index) in TIMES.items():
        fields.setdefault(field, [None, None])[index] = time.fromisoformat(values[key])
    for key, (field, index) in PAIRS.items():
        fields.setdefault(field, [None, None])[index] = int(values[key])
    fields = {k: tuple(v) if isinstance(v, list) else v for k, v in fields.items()}
    fields["holidays"] = frozenset(
        part.strip() for part in values["holidays"].split(",") if part.strip()
    )
    return Settings(**fields)


def to_darkness(options: dict[str, Any]) -> Darkness:
    values = defaults() | dict(options)
    return Darkness(
        **{field: int(values[key]) for key, (field, _, _) in DARK_NUMBERS.items()},
        **{field: time.fromisoformat(values[key]) for key, field in DARK_TIMES.items()},
    )
