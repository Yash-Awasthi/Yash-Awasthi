"""Grid constants and the week-to-columns layout: pure numbers, no SVG."""
from __future__ import annotations


# One week steps along WEEK (right and slightly up, into the distance); one weekday steps along DAY
# (right and down, toward the viewer). Sunday is the back row, Saturday the front.
WEEK = (15.0, -3.2)
DAY = (8.0, 6.6)
FOOT = 0.8          # share of a cell a building's footprint covers; the rest is street
MAX_H = 150         # height of the busiest day's tower
RIVER = 2.0         # cells one run of quiet weeks occupies, however long the run
SLAB = 9            # thickness of the ground plate
ROWS = 7
PAD_L, PAD_T, PAD_B, PAD_R = 28, 92, 92, 28  # PAD_T holds the stats panel, PAD_B the road and legend


def layout(weeks):
    """Weeks become ("w", u, days) columns; each run of empty weeks becomes one ("r", u, count) river.

    `u` is the column's offset in week units, so a long quiet stretch costs the same width as a short one.
    """
    items, u = [], 0.0
    for w in weeks:
        if any(n for _, n in w):
            items.append(("w", u, w))
            u += 1
        elif items and items[-1][0] == "r":
            items[-1] = ("r", items[-1][1], items[-1][2] + 1)
        else:
            items.append(("r", u, 1))
            u += RIVER
    return items, u


def nf(v):
    """A compact number: one decimal, no trailing ".0" (identical geometry, fewer bytes)."""
    s = f"{v:.1f}"
    s = "0" if s == "-0.0" else s
    return s[:-2] if s.endswith(".0") else s
