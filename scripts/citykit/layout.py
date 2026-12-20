"""Grid constants and the week-to-columns layout: pure numbers, no SVG."""
from __future__ import annotations


# One week steps straight along WEEK (level, left to right, so the latest week is nearest on the right);
# one weekday steps along DAY (right and down, toward the viewer). Sunday is the back row,
# Saturday the front.
WEEK = (15.0, 0.0)
DAY = (7.6, 4.9)
FOOT = 0.8          # share of a cell a building's footprint covers; the rest is street
MAX_H = 84          # height of the busiest day's tower (kept modest so the city stays readable)
SLAB = 9            # thickness of the ground plate
ROWS = 7
PAD_L, PAD_T, PAD_B, PAD_R = 28, 20, 92, 28

# A river's width follows how long the quiet spell was: 1 week is a creek, 17 weeks a broad river.
RIVER_BASE = 0.45
RIVER_PER_WEEK = 0.6


def river_width(count):
    """Width in week units of a run of `count` quiet weeks."""
    return RIVER_BASE + RIVER_PER_WEEK * count


def layout(weeks):
    """Weeks become ("w", u, days) columns; each run of empty weeks becomes one ("r", u, count) river.

    `u` is the column's offset in week units; a river grows wider the longer the quiet run was.
    """
    items, u = [], 0.0
    for w in weeks:
        if any(n for _, n in w):
            items.append(("w", u, w))
            u += 1
        elif items and items[-1][0] == "r":
            count = items[-1][2] + 1
            items[-1] = ("r", items[-1][1], count)
            u = items[-1][1] + river_width(count)
        else:
            items.append(("r", u, 1))
            u += river_width(1)
    return items, u


def nf(v):
    """A compact number: one decimal, no trailing ".0" (identical geometry, fewer bytes)."""
    s = f"{v:.1f}"
    s = "0" if s == "-0.0" else s
    return s[:-2] if s.endswith(".0") else s
