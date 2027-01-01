"""Rational 24 fps chart clock and offline delivery checks. No media or network I/O."""
from bisect import bisect_right
from dataclasses import dataclass
from itertools import accumulate
from math import isfinite, sin, tau
from fractions import Fraction

FPS = 24
PAIR_RATE = 48_000
DWELL = (2, 3) * 7
START = tuple(accumulate(DWELL, initial=0))


def require(ok, message):
    if not ok:
        raise ValueError(message)


@dataclass(frozen=True)
class Journey:
    seconds_per_chart: int
    stops: float
    order: tuple
    opening_hz: Fraction

    def __post_init__(self):
        require(type(self.seconds_per_chart) is int and self.seconds_per_chart > 2,
                "Each chart must exceed the two-second transition")
        require(isfinite(self.stops) and self.stops > 0, "Positive chart depth required")
        require(type(self.order) is tuple and all(type(i) is int for i in self.order)
                and sorted(self.order) == list(range(7)), "Seven distinct palettes required")
        require(isinstance(self.opening_hz, Fraction) and self.opening_hz > 0
                and (self.opening_hz * self.seconds_per_chart).denominator == 1,
                "Opening carrier period is incompatible with the chart clock")

    @property
    def period(self):
        return FPS * self.seconds_per_chart * START[-1]

    def sample(self, frame):
        """Coordinates are local to the returning chart. Log depth stays unwrapped."""
        require(type(frame) is int and frame >= 0, "Invalid frame")
        turn, phase = divmod(frame, self.seconds_per_chart * FPS)
        x = phase / (self.seconds_per_chart * FPS)
        local = x + .07 * sin(tau * x) / tau
        within = turn % START[-1]
        leg = bisect_right(START, within) - 1
        elapsed = (within - START[leg]) * self.seconds_per_chart * FPS + phase
        t = min(1., elapsed / (2 * FPS))
        weight = t**3 * (10 - 15 * t + 6 * t * t)
        return dict(chart=turn, local=local * self.stops,
                    depth=(turn + local) * self.stops, sample_pair=frame * 2000,
                    previous=self.order[(leg - 1) % 7], current=self.order[leg % 7],
                    weight=weight, dwell=DWELL[leg])

    def timeline(self, encoded_seconds, gop=24):
        """Return full cycles and exact prefix. Never round the last GOP upward."""
        require(type(encoded_seconds) is int and encoded_seconds > 0, "Invalid duration")
        require(type(gop) is int and gop > 0 and self.period % gop == 0,
                "Closed GOP must divide the whole period")
        frames = encoded_seconds * FPS
        count, tail = divmod(frames, self.period)
        require(count >= 2, "At least two full cycles are required")
        return dict(frames=frames, sample_pairs=PAIR_RATE * encoded_seconds,
                    cycles=count, tail=tail, last_gop_frames=(tail % gop or gop))

    def audit(self, rows):
        """Check decoded signed-scale correlations and native center texture.

        Rows must cover every adjacent pair, including last-to-first, in order.
        Supply index, reverse, stationary, half, normal, faster, center luma
        standard deviations at 128 and 64 pixels, and 64-pixel mean x-gradient.
        These detail thresholds apply to the high-contrast material shader.
        """
        count, smallest = 0, float("inf")
        for i, back, hold, half, normal, fast, wide, inner, grad in rows:
            cc = back, hold, half, normal, fast
            require(i == count and count < self.period, "Missing or extra comparison")
            require(all(isfinite(x) and -1 <= x <= 1 for x in cc), "Bad correlation")
            require(all(isfinite(x) for x in (wide, inner, grad))
                    and wide > 10 and inner > 5 and grad > .5, "Weak center detail")
            margin = max(half, normal, fast) - max(back, hold)
            require(margin > 0, "Reverse, still or ambiguous registration")
            smallest = min(smallest, margin)
            count += 1
        require(count == self.period, "Incomplete cycle")
        return dict(steps=count, minimum_margin=smallest)
