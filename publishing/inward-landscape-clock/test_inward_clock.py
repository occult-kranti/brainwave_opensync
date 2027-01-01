import math
import unittest
from fractions import Fraction

from inward_clock import Journey, START


class ClockChecks(unittest.TestCase):
    def setUp(self):
        self.c = Journey(7, 1.5, (6, 4, 2, 0, 5, 3, 1), Fraction(149))

    def test_motion(self):
        seen = [self.c.sample(i) for i in range(self.c.period + 1)]
        for a, b in zip(seen, seen[1:]):
            self.assertGreater(b["depth"], a["depth"])
            self.assertEqual(b["sample_pair"] - a["sample_pair"], 2000)
        self.assertAlmostEqual(seen[1]["depth"], seen[-1]["depth"] - seen[-2]["depth"])
        self.assertEqual(seen[-1]["local"], 0)

    def test_return_and_remainder(self):
        self.assertEqual(START, (0, 2, 5, 7, 10, 12, 15, 17, 20, 22, 25, 27, 30, 32, 35))
        self.assertEqual([self.c.sample(i * 168)["dwell"] for i in (0, 17, 35)], [2, 3, 2])
        self.assertEqual([self.c.sample(i * 168)["current"] for i in (0, 17, 35)], [6] * 3)
        self.assertEqual([self.c.sample(i)["weight"] for i in (0, 24, 48)], [0, .5, 1])
        self.assertEqual(self.c.timeline(670), dict(frames=16080, sample_pairs=32160000,
                                                  cycles=2, tail=4320, last_gop_frames=24))
        self.assertEqual(Journey(8, 1.5, self.c.order, Fraction(149)).timeline(1341, 48)["last_gop_frames"], 24)

    def test_refusals(self):
        for order, hz in [((0,) * 7, Fraction(149)), (self.c.order, Fraction(3, 4))]:
            with self.assertRaises(ValueError):
                Journey(7, 1.5, order, hz)
        for length, gop in ((489, 24), (670, 13), (0, 24)):
            with self.assertRaises(ValueError):
                self.c.timeline(length, gop)
        row = [0., .2, .5, .87, .8, 25., 14., 12.]
        for col, value in ((0, .92), (1, .87), (2, math.nan), (6, 0.)):
            change = row.copy()
            change[col] = value
            error = "Reverse" if col in (0, 1) else ("Bad correlation" if col == 2 else "Weak center")
            with self.assertRaisesRegex(ValueError, error):
                self.c.audit([[0, *change]])
        with self.assertRaises(ValueError):
            self.c.audit([[i, *row] for i in range(self.c.period - 1)])
        self.assertEqual(self.c.audit([[i, *row] for i in range(self.c.period)])["steps"], 5880)


if __name__ == "__main__":
    unittest.main()
