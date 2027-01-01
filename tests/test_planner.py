"""Planner rules. Run: python -m unittest discover tests"""

import importlib.util
import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

# Loaded by path: the package's __init__ needs Home Assistant, the planner does not.
PATH = Path(__file__).parents[1] / "custom_components" / "away_mode" / "planner.py"
SPEC = importlib.util.spec_from_file_location("planner", PATH)
planner = importlib.util.module_from_spec(SPEC)
sys.modules["planner"] = planner
SPEC.loader.exec_module(planner)

LIGHTS = [planner.Light("switch.a"), planner.Light("light.b"), planner.Light("light.c")]
BLINDS = [planner.Blind("cover.a", 40)]
SETTINGS = planner.Settings()


def sun(day, hour, minute=0):
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=timezone.utc)


def plan(day, seed=1, lights=LIGHTS):
    return planner.plan_day(day, sun(day, 8), sun(day, 17, 13), lights, BLINDS, SETTINGS, seed)


class PlannerTest(unittest.TestCase):
    days = [date(2027, 1, 1) + timedelta(days=n) for n in range(60)]

    def test_same_day_gives_the_same_plan(self):
        self.assertEqual(plan(self.days[3]), plan(self.days[3]))
        self.assertNotEqual(plan(self.days[3]), plan(self.days[3], seed=2))

    def test_every_light_that_comes_on_goes_off_later(self):
        for day in self.days:
            events = plan(day)
            for light in LIGHTS:
                mine = [e for e in events if e.entity_id == light.entity_id]
                self.assertEqual([e.action for e in mine], ["on", "off"] * (len(mine) // 2))

    def test_a_light_comes_on_every_evening(self):
        lights = [planner.Light("light.a", evening_skip=100), planner.Light("light.b", evening_skip=100)]
        for day in self.days:
            self.assertTrue(any(e.reason == "sunset" for e in plan(day, lights=lights)))

    def test_evening_stays_in_its_window(self):
        for day in self.days:
            for e in plan(day):
                if e.reason == "sunset":
                    self.assertGreaterEqual(e.at, sun(day, 16, 58))
                    self.assertLessEqual(e.at, sun(day, 17, 33))

    def test_morning_lights_only_when_up_before_it_is_light(self):
        day = date(2027, 1, 4)  # Monday
        late = planner.morning(day, sun(day, 5), LIGHTS, SETTINGS, 1)
        self.assertEqual(late, [])
        self.assertTrue(planner.morning(day, sun(day, 8), LIGHTS, SETTINGS, 1))

    def test_blinds_follow_the_sun(self):
        for day in self.days:
            events = plan(day)
            opens = next(e for e in events if e.action == "open")
            closes = next(e for e in events if e.action == "close")
            self.assertEqual(opens.position, 40)
            self.assertTrue(sun(day, 8) <= opens.at <= sun(day, 8, 30))
            self.assertTrue(sun(day, 17, 13) <= closes.at <= sun(day, 17, 43))

    def test_blinds_can_move_before_the_sun_does(self):
        settings = planner.Settings(blind_open=(-30, -10), blind_close=(-60, -40))
        day = self.days[0]
        events = planner.blinds(day, sun(day, 8), sun(day, 17, 13), BLINDS, settings, 1)
        self.assertTrue(sun(day, 7, 30) <= events[0].at <= sun(day, 7, 50))
        self.assertTrue(sun(day, 16, 13) <= events[1].at <= sun(day, 16, 33))

    def test_blinds_never_move_together(self):
        blinds = [planner.Blind(f"cover.{n}") for n in range(5)]
        for window in ((5, 20), (10, 10)):
            settings = planner.Settings(blind_open=window, blind_close=window)
            for day in self.days:
                events = planner.blinds(day, sun(day, 8), sun(day, 17, 13), blinds, settings, 1)
                self.assertEqual(len({e.at for e in events}), len(events))

    def test_holiday_eve_is_a_late_night(self):
        day = date(2027, 12, 24)
        offs = [e.at for e in plan(day) if e.reason == "bedtime"]
        self.assertGreaterEqual(min(offs), sun(day, 0) + timedelta(days=1, minutes=30))

    def test_no_lights_no_light_events(self):
        events = plan(self.days[0], lights=[])
        self.assertEqual({e.entity_id for e in events}, {"cover.a"})


if __name__ == "__main__":
    unittest.main()
