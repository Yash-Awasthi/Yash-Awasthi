"""The drawing itself: pure functions from columns and a theme to SVG text."""
from __future__ import annotations

import math
import re
import zlib
from datetime import date

from .layout import DAY, FOOT, MAX_H, PAD_L, PAD_R, RIVER, ROWS, SLAB, WEEK, layout, nf
from .stats import MONTHS, caption, stats as city_stats
from .theme import THEMES, grad, mix

ROAD = (7.2, 8.2)   # the road's near and far edge, in weekday rows, in front of Saturday
EDGE = 8.5          # the ground plate ends here, just past the road
TOP_M = 22          # sky above the tallest possible tower


class Grid:
    """Maps (week units, weekday rows, height) to the page."""

    def __init__(self, ox, oy):
        self.ox, self.oy = ox, oy

    def at(self, u, j, h=0.0):
        return (self.ox + u * WEEK[0] + j * DAY[0], self.oy + u * WEEK[1] + j * DAY[1] - h)

    def poly(self, pts, fill, extra=""):
        return f'<polygon{extra} fill="{fill}" points="{" ".join(f"{nf(x)},{nf(y)}" for x, y in pts)}"/>'


def seed_of(text):
    return zlib.crc32(text.encode())


def sky_scene(theme, width, horizon):
    out = []
    moon_x = width * 0.6
    if theme == "dark":
        buckets = {}
        for i in range(90):
            h = zlib.crc32(b"star%d" % i)
            x, y = h % int(width), 8 + (h >> 12) % int(horizon - 8)
            r = .45 + (h >> 24) % 3 * .35
            buckets.setdefault(h % 50 // 10, []).append(f'<circle cx="{x}" cy="{y}" r="{r:.2f}"/>')
        out.append('<g fill="#fff" opacity=".75">')
        for tenth, stars in sorted(buckets.items()):  # five groups, not ninety, share the twinkle delay
            out.append(f'<g class="t" style="animation-delay:{tenth}s">{"".join(stars)}</g>')
        out.append("</g>")
        out.append(f'<circle cx="{nf(moon_x)}" cy="44" r="30" fill="#fdf3c7" opacity=".06"/>'
                   f'<circle cx="{nf(moon_x)}" cy="44" r="14" fill="#fdf3c7" opacity=".95"/>'
                   f'<circle cx="{nf(moon_x + 6)}" cy="39" r="12.5" fill="#0b1324"/>')
    else:
        out.append(f'<circle cx="{nf(moon_x)}" cy="46" r="32" fill="#ffd966" opacity=".16"/>'
                   f'<circle cx="{nf(moon_x)}" cy="46" r="15" fill="#ffcf4d"/>')
        for x, y, s, dur in ((width * .38, 40, 1, 38), (width * .74, 58, .8, 52), (width * .9, 30, 1.1, 45)):
            out.append(f'<g class="s" style="animation-duration:{dur}s" opacity=".9" fill="#fff">'
                       f'<ellipse cx="{nf(x)}" cy="{y}" rx="{nf(26 * s)}" ry="{nf(8 * s)}"/>'
                       f'<ellipse cx="{nf(x - 9 * s)}" cy="{nf(y - 6 * s)}" rx="{nf(12 * s)}" ry="{nf(9 * s)}"/>'
                       f'<ellipse cx="{nf(x + 8 * s)}" cy="{nf(y - 8 * s)}" rx="{nf(14 * s)}" ry="{nf(10 * s)}"/></g>')
    return "".join(out)


def car(body, theme, glass):
    """Side-view car facing +x, 14 long; origin at rear bumper, road level."""
    beam = ('<polygon points="14,-2.6 30,-5 30,0" fill="#fff3b0" opacity=".2"/>' if theme == "dark" else "")
    return (f'{beam}<path d="M0,-1.8 Q0,-3.7 2,-3.9 L4,-4 L5.8,-6.4 H9.9 L12.2,-4 Q14,-3.9 14,-2 V-1.1 H0 Z" fill="{body}"/>'
            f'<path d="M6.2,-5.9 H8 V-4.2 H5 Z M8.6,-5.9 H9.7 L11.4,-4.2 H8.6 Z" fill="{glass}"/>'
            '<circle cx="3.4" cy="-1" r="1.4" fill="#14171c"/><circle cx="11" cy="-1" r="1.4" fill="#14171c"/>'
            '<rect x="13.2" y="-3.2" width="1" height=".8" fill="#fff6c2"/>'
            '<rect x="-.2" y="-3.2" width=".8" height=".8" fill="#ff3b3b"/>')


def box(g, u, j, wu, dj, h0, h1, col):
    """A box standing on cell coordinates: footprint (u, j) to (u + wu, j + dj), from height h0 to h1.

    Only the three faces the viewer can see are drawn: the near end (low u), the near side (high j)
    and the top.
    """
    a0, b0, c0, d0 = g.at(u, j, h0), g.at(u + wu, j, h0), g.at(u + wu, j + dj, h0), g.at(u, j + dj, h0)
    a1, b1, c1, d1 = g.at(u, j, h1), g.at(u + wu, j, h1), g.at(u + wu, j + dj, h1), g.at(u, j + dj, h1)
    return (g.poly((a0, d0, d1, a1), mix(col, "#000000", .38))
            + g.poly((d0, c0, c1, d1), mix(col, "#000000", .08))
            + g.poly((a1, b1, c1, d1), mix(col, "#ffffff", .32)))


def windows(g, u, j, wu, dj, h0, h1, seed, k0=0):
    """Lit windows on both visible faces; returns (steady, twinkling) path data."""
    steady, twinkle = [], []
    wx, wy = WEEK[0] * .13, WEEK[1] * .13
    dx, dy = DAY[0] * .16, DAY[1] * .16
    k = k0
    h = h1 - 6
    while h > h0 + 4:
        for t in (.22, .56):                 # near side, along the week axis
            k += 1
            on = (seed + k * 2654435761) % 7
            if on < 3:
                x, y = g.at(u + wu * t, j + dj, h)
                (twinkle if on == 0 else steady).append(f"M{nf(x)},{nf(y)}l{nf(wx)},{nf(wy)}v2.6l{nf(-wx)},{nf(-wy)}z")
        for t in (.3,):                      # near end, along the day axis
            k += 1
            on = (seed + k * 2654435761) % 7
            if on < 3:
                x, y = g.at(u, j + dj * t, h)
                (twinkle if on == 0 else steady).append(f"M{nf(x)},{nf(y)}l{nf(dx)},{nf(dy)}v2.6l{nf(-dx)},{nf(-dy)}z")
        h -= 7
    return steady, twinkle


def tree(g, u, j, seed, t, fog):
    leaf = mix(t["leaf"], t["fog"], fog)
    dark, light = mix(leaf, "#000000", .3), mix(leaf, "#ffffff", .22)
    x, y = g.at(u + .5, j + .5)
    if seed % 4 == 0:  # a pine
        return (f'<line class="k" x1="{nf(x)}" y1="{nf(y)}" x2="{nf(x)}" y2="{nf(y - 4)}"/>'
                f'<polygon fill="{dark}" points="{nf(x - 4.5)},{nf(y - 3)} {nf(x + 4.5)},{nf(y - 3)} {nf(x)},{nf(y - 15)}"/>'
                f'<polygon fill="{leaf}" points="{nf(x - 4.5)},{nf(y - 3)} {nf(x)},{nf(y - 3)} {nf(x)},{nf(y - 15)}"/>')
    r = 3.6 + seed % 3 * .7
    return (f'<line class="k" x1="{nf(x)}" y1="{nf(y)}" x2="{nf(x)}" y2="{nf(y - 5)}"/>'
            f'<circle cx="{nf(x)}" cy="{nf(y - 5 - r * .7)}" r="{nf(r)}" fill="{dark}"/>'
            f'<circle cx="{nf(x - .8)}" cy="{nf(y - 6 - r * .7)}" r="{nf(r * .72)}" fill="{leaf}"/>'
            f'<circle cx="{nf(x - 1.6)}" cy="{nf(y - 7 - r * .7)}" r="{nf(r * .28)}" fill="{light}"/>')


def building(g, u, j, n, peak, d, t, theme, towers, delay):
    """One day's tower: taller days step back into a second tier; the year's tallest carry a beacon."""
    f = math.sqrt(n / peak)
    h = 5 + MAX_H * f
    fog = (ROWS - 1 - j) / ROWS * .22
    col = mix(t["levels"][min(5, int(6 * f))], t["fog"], fog)
    seed = seed_of(d)
    inset = (1 - FOOT) / 2
    bu, bj, wu = u + inset, j + inset, FOOT
    parts = [f'<g class="b" style="animation-delay:{delay:.2f}s"><title>{n} on {d}</title>']
    if h > 70:
        mid = h * (.55 + seed % 3 * .06)
        step = FOOT * .2
        parts.append(box(g, bu, bj, wu, wu, 0, mid, col))
        parts.append(box(g, bu + step, bj + step, wu - 2 * step, wu - 2 * step, mid, h, mix(col, "#ffffff", .06)))
        lit, tw = windows(g, bu, bj, wu, wu, 0, mid, seed)
        lit2, tw2 = windows(g, bu + step, bj + step, wu - 2 * step, wu - 2 * step, mid, h, seed, 500)
        lit, tw = lit + lit2, tw + tw2
        top_u, top_j = bu + wu / 2, bj + wu / 2
    else:
        parts.append(box(g, bu, bj, wu, wu, 0, h, col))
        lit, tw = windows(g, bu, bj, wu, wu, 0, h, seed)
        top_u, top_j = bu + wu / 2, bj + wu / 2
        if h > 28 and seed % 3 == 0:  # a plant room on the roof
            parts.append(box(g, bu + .22, bj + .22, .3, .3, h, h + 4, mix(col, "#000000", .15)))
    if lit:
        parts.append(f'<path d="{"".join(lit)}" fill="{t["win"]}" opacity="{t["win_on"]}"/>')
    if tw and theme == "dark":
        parts.append(f'<g class="t" style="animation-delay:{(seed >> 3) % 40 / 10}s">'
                     f'<path d="{"".join(tw)}" fill="{t["win"]}" opacity="{t["win_on"]}"/></g>')
    if n in towers:
        ax, ay = g.at(top_u, top_j, h)
        parts.append(f'<line x1="{nf(ax)}" y1="{nf(ay)}" x2="{nf(ax)}" y2="{nf(ay - 14)}" stroke="{mix(col, "#000000", .4)}" stroke-width="1.2"/>'
                     f'<circle class="a" style="animation-delay:{towers.index(n) * .5}s" cx="{nf(ax)}" cy="{nf(ay - 15)}" r="2" fill="#ff4d4d"/>')
    parts.append("</g>")
    return "".join(parts)


def render(weeks, theme, provenance=""):
    t = THEMES[theme]
    peak = max(1, max(n for w in weeks for _, n in w))
    items, span = layout(weeks)
    span = max(span, 1)
    rise = -WEEK[1] * span
    ox = PAD_L + 4
    oy = TOP_M + MAX_H + 18 + rise
    g = Grid(ox, oy)
    width = ox + span * WEEK[0] + EDGE * DAY[0] + PAD_R
    front_y = g.at(0, EDGE)[1] + SLAB
    labels_y = front_y + 16
    height = labels_y + 46
    s = city_stats(weeks)
    fact = caption(s)
    days = [d for w in weeks for d, _ in w]
    accent = t["levels"][3]

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="ct cd" '
        f'viewBox="0 0 {width:.0f} {height:.0f}" '
        f'font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif">',
        f'<title id="ct">{days[0][:4]}-{days[-1][:4]}: {s["total"]:,} contributions</title>',
        f'<desc id="cd">An isometric city of GitHub contributions: one tower per day, its '
        f'height the contributions of that day, and one river per run of quiet weeks, {days[0]} to '
        f'{days[-1]}, {len(weeks)} weeks. {fact}</desc>',
        "<defs>",
        grad("sky", *t["sky"]), grad("wat", *t["water"]),
        f'<radialGradient id="glow" cx=".72" cy=".7" r=".6"><stop offset="0" stop-color="{accent}" stop-opacity=".22"/>'
        f'<stop offset="1" stop-color="{accent}" stop-opacity="0"/></radialGradient>',
        "</defs>",
        "<style>.b{transform-box:fill-box;transform-origin:50% 100%;transform:scaleY(.02);opacity:0;"
        "animation:rise 1.2s cubic-bezier(.22,1.35,.36,1) forwards}"
        "@keyframes rise{0%{opacity:0;transform:scaleY(.02)}15%{opacity:1}100%{opacity:1;transform:scaleY(1)}}"
        ".v{stroke-dasharray:4 9;animation:flow 2.6s linear infinite}@keyframes flow{to{stroke-dashoffset:-26}}"
        ".f{opacity:0;animation:fade 1s ease forwards}@keyframes fade{to{opacity:1}}"
        ".t{animation:tw 4s ease-in-out infinite}@keyframes tw{50%{opacity:.1}}"
        ".c{animation:drive linear infinite}@keyframes drive{from{transform:translateX(0)}to{transform:translateX(var(--d))}}"
        ".a{animation:blink 1.6s steps(1) infinite}@keyframes blink{50%{opacity:.15}}"
        ".s{animation:drift linear infinite alternate}@keyframes drift{to{transform:translateX(60px)}}"
        f".k{{stroke:{t['trunk']};stroke-width:1.4}}"
        "@media (prefers-reduced-motion:reduce){.b,.f,.t,.c,.a,.s,.v{animation:none!important}"
        ".b,.f{opacity:1!important;transform:none!important}}</style>",
        '<rect width="100%" height="100%" rx="16" fill="url(#sky)"/>',
        '<rect width="100%" height="100%" rx="16" fill="url(#glow)"/>',
        sky_scene(theme, width, oy - rise * .3),
    ]

    # The stats panel, top left, where the low end of the skyline leaves the sky empty.
    month = f"{MONTHS[int(s['best_month'][5:]) - 1]} {s['best_month'][:4]}"
    streak = f"{s['streak']}-day streak" if s["streak"] else "no streak yet"
    out.append(f'<g class="f"><text x="{PAD_L}" y="46" font-size="28" font-weight="700" fill="{t["text"]}">{s["total"]:,}</text>'
               f'<text x="{PAD_L}" y="66" font-size="12" fill="{t["text"]}" opacity=".85">contributions, {days[0]} to {days[-1]}</text>'
               f'<text x="{PAD_L}" y="84" font-size="11" fill="{t["muted"]}">{s["active_days"]} active days · {streak} · busiest {month}</text></g>')

    # Ground plate: top, then the two visible sides, then a soft shadow under the near edge.
    out.append(g.poly((g.at(0, EDGE), g.at(span, EDGE), (g.at(span, EDGE)[0] + 6, g.at(span, EDGE)[1] + SLAB + 6),
                       (g.at(0, EDGE)[0] + 6, g.at(0, EDGE)[1] + SLAB + 6)), "#000000", ' opacity=".14"'))
    out.append(g.poly((g.at(0, 0), g.at(span, 0), g.at(span, EDGE), g.at(0, EDGE)), t["ground"][0]))
    l0, l1 = g.at(0, 0), g.at(0, EDGE)
    out.append(g.poly((l0, l1, (l1[0], l1[1] + SLAB), (l0[0], l0[1] + SLAB)), mix(t["edge"], "#000000", .25)))
    f0, f1 = g.at(0, EDGE), g.at(span, EDGE)
    out.append(g.poly((f0, f1, (f1[0], f1[1] + SLAB), (f0[0], f0[1] + SLAB)), t["edge"]))

    # Street grid: faint lines between weekday rows and week columns.
    lines = []
    for j in range(1, ROWS):
        a, b = g.at(0, j), g.at(span, j)
        lines.append(f"M{nf(a[0])},{nf(a[1])}L{nf(b[0])},{nf(b[1])}")
    out.append(f'<path d="{"".join(lines)}" stroke="{t["street"]}" stroke-width=".6" fill="none"/>')

    # Rivers first: they lie flat on the plate.
    for kind, u, val in items:
        if kind != "r":
            continue
        a, b, c, d = g.at(u + .1, 0), g.at(u + RIVER - .1, 0), g.at(u + RIVER - .1, ROWS), g.at(u + .1, ROWS)
        out.append(f'<g class="f">{g.poly((a, b, c, d), "url(#wat)")}')
        waves = []
        for k in (.45, 1, 1.55):
            p, q = g.at(u + k, .3), g.at(u + k, ROWS - .3)
            waves.append(f'<line style="animation-delay:{k:.2f}s" x1="{nf(p[0])}" y1="{nf(p[1])}" x2="{nf(q[0])}" y2="{nf(q[1])}"/>')
        out.append(f'<g class="v" stroke="{t["wave"]}" stroke-opacity=".7" stroke-width="1" stroke-linecap="round">{"".join(waves)}</g>')
        lx, ly = g.at(u + RIVER / 2, EDGE)
        out.append(f'<text x="{nf(lx)}" y="{nf(ly + SLAB + 15)}" font-size="9.5" text-anchor="middle" '
                   f'fill="{t["muted"]}">{val} wk quiet</text></g>')

    # Month names on the near side of the plate, under the first week each month begins in.
    seen, marks = set(), []
    for kind, u, w in items:
        if kind != "w":
            continue
        first = date.fromisoformat(w[0][0])
        key = (first.year, first.month)
        if key in seen:
            continue
        seen.add(key)
        x, y = g.at(u, EDGE)
        marks.append(f'<text x="{nf(x + 2)}" y="{nf(y + SLAB - 2)}" font-size="7.5" fill="{t["label"]}" '
                     f'transform="skewY({math.degrees(math.atan2(WEEK[1], WEEK[0])):.1f})" '
                     f'style="transform-origin:{nf(x)}px {nf(y)}px">{MONTHS[first.month - 1][:3]}</text>')
    out.append("".join(marks))

    # Buildings and parks, back to front: far weeks first, and within a week Sunday first.
    towers = sorted((n for w in weeks for _, n in w), reverse=True)[:3]
    cols = [(u, w) for kind, u, w in items if kind == "w"]
    for u, w in sorted(cols, key=lambda c: -c[0]):
        for j in range(ROWS):
            hit = [dn for dn in w if (date.fromisoformat(dn[0]).weekday() + 1) % 7 == j]
            if not hit:
                continue
            d, n = hit[0]
            delay = .2 + u / span * 2.4 + j * .06
            if not n:
                seed = seed_of(d)
                fog = (ROWS - 1 - j) / ROWS * .22
                grass = g.poly((g.at(u + .1, j + .1), g.at(u + .9, j + .1), g.at(u + .9, j + .9), g.at(u + .1, j + .9)),
                               mix(t["park"], t["fog"], fog))
                out.append(f'<g class="f" style="animation-delay:{delay + .4:.2f}s">{grass}'
                           f'{tree(g, u, j, seed, t, fog) if seed % 5 < 3 else ""}</g>')
                continue
            out.append(building(g, u, j, n, peak, d, t, theme, towers, delay))

    # The road along the near edge, with traffic.
    r0a, r0b, r1b, r1a = g.at(0, ROAD[0]), g.at(span, ROAD[0]), g.at(span, ROAD[1]), g.at(0, ROAD[1])
    out.append(g.poly((r0a, r0b, r1b, r1a), t["asphalt"]))
    m0, m1 = g.at(0, sum(ROAD) / 2), g.at(span, sum(ROAD) / 2)
    out.append(f'<line x1="{nf(m0[0])}" y1="{nf(m0[1])}" x2="{nf(m1[0])}" y2="{nf(m1[1])}" stroke="#f5e9a8" '
               f'stroke-opacity=".55" stroke-width=".8" stroke-dasharray="5 6"/>')
    slope = math.degrees(math.atan2(WEEK[1], WEEK[0]))
    run = math.hypot(*WEEK) * span
    glass = "#9fd3ff" if theme == "dark" else "#d9f0ff"
    palette = ["#e5484d", "#3e8ef7", "#f5b82e", "#eceff1", "#8e6cf0", "#2bb673", "#ff8a3d"]
    out.append(f'<clipPath id="rd">{g.poly((g.at(0, ROAD[0] - .9), g.at(span, ROAD[0] - .9), r1b, r1a), "#000")}</clipPath>'
               '<g clip-path="url(#rd)">')
    for i in range(9):
        h = zlib.crc32(b"car%d" % i)
        fwd = i % 2 == 0
        lane = ROAD[0] + (.42 if fwd else .9)
        sx, sy = g.at(-.8 if fwd else span + .8, lane)
        flip = "" if fwd else " scale(-1,1)"
        out.append(f'<g transform="translate({nf(sx)},{nf(sy)}) skewY({slope:.1f})">'
                   f'<g class="c" style="--d:{nf(run + 30) if fwd else nf(-run - 30)}px;animation-duration:{12 + h % 10}s;'
                   f'animation-delay:-{h % 100 / 10}s"><g transform="scale(.9){flip}">{car(palette[h % len(palette)], theme, glass)}</g></g></g>')
    out.append("</g>")

    # Legend: what the geometry means on the left, the colour scale on the right.
    out.append(f'<text x="{PAD_L}" y="{height - 16:.0f}" font-size="11" fill="{t["muted"]}">'
               f'Each tower is one day, its height the contributions that day; each river a run of quiet weeks.</text>')
    sx = width - PAD_R - 6 * 13 - 58
    scale = [f'<text x="{nf(sx)}" y="{height - 16:.0f}" font-size="10" fill="{t["muted"]}">Less</text>']
    for i, c in enumerate(t["levels"]):
        scale.append(f'<rect x="{nf(sx + 26 + i * 13)}" y="{height - 25:.0f}" width="10" height="10" rx="2" fill="{c}"/>')
    scale.append(f'<text x="{nf(sx + 26 + 6 * 13 + 4)}" y="{height - 16:.0f}" font-size="10" fill="{t["muted"]}">More</text>')
    out.append("".join(scale))
    out.append("</svg>")
    # Every ".0" is redundant in SVG numbers: dropping it keeps the geometry byte-identical.
    svg = re.sub(r"(?<=[0-9])\.0(?![0-9])", "", "\n".join(out))
    if provenance:  # added after the numeric cleanup, which would otherwise eat the version number
        head = svg.index(">") + 1
        svg = svg[:head] + "\n<!-- " + provenance + " -->" + svg[head:]
    return svg
