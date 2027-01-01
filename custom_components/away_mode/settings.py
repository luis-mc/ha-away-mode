"""Stored options <-> planner settings. Pure Python."""

from __future__ import annotations

from datetime import time
from typing import Any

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


def defaults() -> dict[str, Any]:
    """The options as they are before anyone changes them."""
    base = Settings()
    out: dict[str, Any] = {
        key: getattr(base, field)[index].strftime("%H:%M:%S")
        for key, (field, index) in TIMES.items()
    }
    out |= {key: getattr(base, field)[index] for key, (field, index) in PAIRS.items()}
    out |= {key: getattr(base, key) for key in NUMBERS}
    out["holidays"] = ",".join(sorted(base.holidays))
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
