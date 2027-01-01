"""Dark-sky spells. Run: python -m unittest discover tests"""

import importlib.util
import random
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

# Loaded by path: the package's __init__ needs Home Assistant, this does not.
PATH = Path(__file__).parents[1] / "custom_components" / "away_mode" / "darkness.py"
SPEC = importlib.util.spec_from_file_location("darkness", PATH)
darkness = importlib.util.module_from_spec(SPEC)
sys.modules["darkness"] = darkness
SPEC.loader.exec_module(darkness)

NOW = datetime(2027, 1, 1, 15, 30)
SAMPLES = [(NOW - timedelta(minutes=n), 20.0) for n in range(31)]


def spell(evening):
    return darkness.stretches(NOW, SAMPLES, darkness.Darkness(), [("light.a", evening)], [], random.Random(1))[0]


class DarknessTest(unittest.TestCase):
    def test_a_spell_far_from_the_evening_goes_off_again(self):
        got = spell(NOW + timedelta(hours=4))
        self.assertFalse(got.held)
        self.assertLessEqual(got.off, NOW + timedelta(minutes=90))

    def test_a_spell_near_the_evening_stays_on_into_it(self):
        for minutes in (5, 60, 100):
            evening = NOW + timedelta(minutes=minutes)
            got = spell(evening)
            if minutes < 75:
                self.assertTrue(got.held)
                self.assertEqual(got.off, evening)


if __name__ == "__main__":
    unittest.main()
