"""The drawing itself: pure functions from columns and a theme to SVG text."""
from __future__ import annotations

import math
import re
import zlib
from datetime import date

from .layout import (DAY, FOOT, MAX_H, PAD_L, PAD_R, ROWS, SLAB, WEEK, layout, nf,
                     river_width)
from .stats import MONTHS, caption, stats as city_stats
from .theme import THEMES, grad, mix

ROAD = (7.2, 8.2)   # the road's near and far edge, in weekday rows, in front of Saturday
EDGE = 8.5          # the ground plate ends here, just past the road
TOP_M = 20          # sky above the tallest possible tower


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


def balloon(x, y, col, theme):
    glow = (f'<circle cx="0" cy="10" r="5" fill="#ffe680" opacity=".18"/>'
            f'<circle cx="0" cy="8.4" r="1.3" fill="#ffe680"/>' if theme == "dark" else "")
    return (f'<g transform="translate({nf(x)},{nf(y)})">'
            f'<path d="M0,-15 C9.5,-15 11.5,-4 1.2,3 L-1.2,3 C-11.5,-4 -9.5,-15 0,-15Z" fill="{col}"/>'
            f'<path d="M0,-15 C4.2,-14 6,-5 0,3 C-6,-5 -4.2,-14 0,-15Z" fill="{mix(col, "#ffffff", .55)}"/>'
            f'<path d="M-1,3 L-2.1,7 H2.1 L1,3Z" fill="none" stroke="#6b5b4a" stroke-width=".5"/>'
            f'<rect x="-2.2" y="6.6" width="4.4" height="2.8" rx=".6" fill="#8a6a45"/>{glow}</g>')


def sky_scene(theme, width, horizon, mood=0):
    out = []
    palette = ["#e5484d", "#3e8ef7", "#f5b82e", "#8e6cf0", "#2bb673", "#ff8a3d"]
    if theme == "dark":
        buckets = {}
        for i in range(58):
            h = zlib.crc32(b"star%d" % i)
            x, y = h % int(width), 8 + (h >> 12) % int(max(12, horizon - 8))
            r = .45 + (h >> 24) % 3 * .35
            buckets.setdefault(h % 50 // 10, []).append(f'<circle cx="{x}" cy="{y}" r="{r:.2f}"/>')
        out.append('<g fill="#fff" opacity=".75">')
        for tenth, stars in sorted(buckets.items()):
            out.append(f'<g class="t" style="animation-delay:{tenth}s">{"".join(stars)}</g>')
        out.append("</g>")
        mx = width * 0.66
        out.append(f'<circle cx="{nf(mx)}" cy="44" r="30" fill="#fdf3c7" opacity=".06" class="t"/>'
                   f'<circle cx="{nf(mx)}" cy="44" r="14" fill="#fdf3c7" opacity=".95"/>'
                   f'<circle cx="{nf(mx + 6)}" cy="39" r="12.5" fill="#0b1324"/>')
        for i in range(2):
            h = zlib.crc32(b"shoot%d" % (i + (mood & 3)))
            sx = width * (.3 + (h % 60) / 100)
            sy = 12 + (h >> 8) % 45
            out.append(f'<line class="sh" style="animation-delay:-{(h % 70) / 10:.1f}s;'
                       f'animation-duration:{6 + h % 7}s" x1="{nf(sx)}" y1="{nf(sy)}" x2="{nf(sx + 9)}" '
                       f'y2="{nf(sy - 3.2)}" stroke="#fff" stroke-width="1.1" stroke-linecap="round"/>')
        if mood & 1:  # a distant night flight, light blinking
            py = 28 + (mood >> 3) % 32
            out.append(f'<g transform="translate(-14,{py})"><g class="c" style="--d:{nf(width + 34)}px;'
                       f'animation-duration:{44 + mood % 17}s;animation-delay:-{mood % 23}s">'
                       f'<path d="M0,0 L8,-2 L13,0 L8,1.4Z" fill="#9aa8ba"/>'
                       f'<circle class="a" cx="2" cy=".4" r="1" fill="#ff5a5a"/></g></g>')
    else:
        sx = width * 0.72
        out.append(f'<circle cx="{nf(sx)}" cy="46" r="34" fill="#ffd966" opacity=".16" class="t"/>'
                   f'<circle cx="{nf(sx)}" cy="46" r="15" fill="#ffcf4d"/>')
        clouds = [(width * .34, 38, 1, 38), (width * .6, 62, .72, 50), (width * .9, 28, 1.05, 44)]
        if mood & 2:
            clouds.append((width * .47, 24, .6, 56))
        for x, y, s, dur in clouds:
            out.append(f'<g class="s" style="--dx:64px;animation-duration:{dur}s" opacity=".92" fill="#fff">'
                       f'<ellipse cx="{nf(x)}" cy="{y}" rx="{nf(26 * s)}" ry="{nf(8 * s)}"/>'
                       f'<ellipse cx="{nf(x - 9 * s)}" cy="{nf(y - 6 * s)}" rx="{nf(12 * s)}" ry="{nf(9 * s)}"/>'
                       f'<ellipse cx="{nf(x + 8 * s)}" cy="{nf(y - 8 * s)}" rx="{nf(14 * s)}" ry="{nf(10 * s)}"/></g>')
        # birds crossing the day sky
        for i, (y, dur, delay) in enumerate(((34, 24, -4), (58, 31, -17), (46, 27, -9))):
            out.append(f'<g transform="translate(-12,{y})"><g class="c" style="--d:{nf(width + 30)}px;'
                       f'animation-duration:{dur}s;animation-delay:{delay}s">'
                       f'<path class="bd" d="M0,0 q3.4,-3 6.8,0 q3.4,-3 6.8,0" fill="none" stroke="#3c4a54" '
                       f'stroke-width="1.2" stroke-linecap="round"/></g></g>')
    # hot-air balloons drift and bob, seeded by the calendar so each year differs
    for i in range(1 + (mood >> 5) % 2):
        h = zlib.crc32(b"balloon%d" % i) ^ mood
        bx = max(126, width * (.42 + (h % 46) / 100))
        by = 56 + (h >> 8) % 46
        col = palette[(h >> 16) % len(palette)]
        out.append(f'<g transform="translate({nf(bx)},{nf(by)})"><g class="s" style="--dx:{16 + h % 42}px;'
                   f'animation-duration:{24 + h % 14}s;animation-delay:-{h % 19}s">'
                   f'<g class="bo" style="animation-delay:-{(h >> 4) % 13 / 2:.1f}s">'
                   f'{balloon(0, 0, col, theme)}</g></g></g>')
    return "".join(out)


def car(body, theme, glass):
    """Side-view car facing +x, 14 long; origin at rear bumper, road level."""
    beam = ('<polygon points="14,-2.6 30,-5 30,0" fill="#fff3b0" opacity=".2"/>' if theme == "dark" else "")
    return (f'{beam}<path d="M0,-1.8 Q0,-3.7 2,-3.9 L4,-4 L5.8,-6.4 H9.9 L12.2,-4 Q14,-3.9 14,-2 V-1.1 H0 Z" fill="{body}"/>'
            f'<path d="M6.2,-5.9 H8 V-4.2 H5 Z M8.6,-5.9 H9.7 L11.4,-4.2 H8.6 Z" fill="{glass}"/>'
            '<circle cx="3.4" cy="-1" r="1.4" fill="#14171c"/><circle cx="11" cy="-1" r="1.4" fill="#14171c"/>'
            '<rect x="13.2" y="-3.2" width="1" height=".8" fill="#fff6c2"/>'
            '<rect x="-.2" y="-3.2" width=".8" height=".8" fill="#ff3b3b"/>')


def van(body, theme, glass):
    """Side-view delivery van facing +x, 17 long; origin at rear bumper, road level."""
    beam = ('<polygon points="17,-2.8 34,-5.4 34,0" fill="#fff3b0" opacity=".2"/>' if theme == "dark" else "")
    return (f'{beam}<path d="M0,-2.2 Q0,-5.4 2.4,-5.6 L11,-5.8 L13.2,-8.2 H15.6 L16.6,-5.6 Q17,-5 17,-2.4 V-1.2 H0 Z" fill="{body}"/>'
            f'<path d="M13.5,-7.7 H15.2 L16,-5.8 H13.2 Z" fill="{glass}"/>'
            '<circle cx="4" cy="-1.1" r="1.5" fill="#14171c"/><circle cx="13.2" cy="-1.1" r="1.5" fill="#14171c"/>'
            '<rect x="16.2" y="-3.4" width="1" height=".8" fill="#fff6c2"/>'
            '<rect x="-.2" y="-3.4" width=".8" height=".8" fill="#ff3b3b"/>')


def person(x, y, color, t, moving=True, dist=16, dur=3.4, delay=0.0, dog=False):
    """A tiny walker: head, coat and two legs; `moving` applies the stroll animation."""
    paw = ('<ellipse cx="3.5" cy="-1.7" rx="1.6" ry=".85" fill="#c08a55"/>'
           '<circle cx="4.9" cy="-2.5" r=".8" fill="#c08a55"/>'
           '<path d="M2.1,-1.4 l-.9,-1.1" stroke="#c08a55" stroke-width=".6"/>' if dog else "")
    body = (f'<circle cx="0" cy="-8.2" r="1.25" fill="#f2c9a0"/>'
            f'<path d="M-1.2,-6.9 h2.4 l.6,3.5 h-3.6 z" fill="{color}"/>'
            '<path d="M-.7,-3.4 l-.5,3.2 M.7,-3.4 l.5,3.2" stroke="#2a323b" stroke-width=".9" '
            'stroke-linecap="round" fill="none"/>' + paw)
    if not moving:
        return f'<g transform="translate({nf(x)},{nf(y)})">{body}</g>'
    return (f'<g transform="translate({nf(x)},{nf(y)})"><g class="p" style="--w:{nf(dist)}px;'
            f'animation-duration:{dur}s;animation-delay:-{delay}s">{body}</g></g>')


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
    wx, wy = WEEK[0] * .12, WEEK[1] * .12
    dx, dy = DAY[0] * .14, DAY[1] * .14
    k = k0
    h = h1 - 5
    while h > h0 + 3.5:
        for tpos in ((.26, .6) if wu > 1.2 else (.4,)):
            k += 1
            on = (seed + k * 2654435761) % 7
            if on < 3:
                x, y = g.at(u + wu * tpos, j + dj, h)
                dest = twinkle if on == 0 and (seed + k) % 2 == 0 else steady
                dest.append(f"M{nf(x)},{nf(y)}l{nf(wx)},{nf(wy)}v2.6l{nf(-wx)},{nf(-wy)}z")
        for tpos in ((.28, .62) if dj > 1.2 else (.42,)):
            k += 1
            on = (seed + k * 2654435761) % 7
            if on < 3:
                x, y = g.at(u, j + dj * tpos, h)
                dest = twinkle if on == 0 and (seed + k) % 2 == 0 else steady
                dest.append(f"M{nf(x)},{nf(y)}l{nf(dx)},{nf(dy)}v2.6l{nf(-dx)},{nf(-dy)}z")
        h -= 9
    return steady, twinkle


def windows_svg(g, u, j, wu, dj, h0, h1, seed, t, theme, k0=0):
    lit, tw = windows(g, u, j, wu, dj, h0, h1, seed, k0)
    out = ""
    if lit:
        out += f'<path d="{"".join(lit)}" fill="{t["win"]}" opacity="{t["win_on"]}"/>'
    if tw and theme == "dark":
        out += (f'<path class="t" style="animation-delay:{(seed >> 3) % 40 / 10}s" '
                f'd="{"".join(tw)}" fill="{t["win"]}" opacity="{t["win_on"]}"/>')
    return out


def tree(g, u, j, seed, t, fog, delay=0.0, h=0.0):
    leaf = mix(t["leaf"], t["fog"], fog)
    dark, light = mix(leaf, "#000000", .3), mix(leaf, "#ffffff", .22)
    x, y = g.at(u + .5, j + .5, h)
    dur = 3.0 + seed % 5 * .35
    style = f'class="g" style="animation-delay:-{(seed >> 3) % 30 / 10}s;animation-duration:{dur:.1f}s"'
    if seed % 4 == 0:
        inner = (f'<line class="k" x1="{nf(x)}" y1="{nf(y)}" x2="{nf(x)}" y2="{nf(y - 4)}"/>'
                 f'<polygon fill="{dark}" points="{nf(x - 4.2)},{nf(y - 3)} {nf(x + 4.2)},{nf(y - 3)} {nf(x)},{nf(y - 14)}"/>'
                 f'<polygon fill="{leaf}" points="{nf(x - 4.2)},{nf(y - 3)} {nf(x)},{nf(y - 3)} {nf(x)},{nf(y - 14)}"/>')
    else:
        r = 3.3 + seed % 3 * .65
        inner = (f'<line class="k" x1="{nf(x)}" y1="{nf(y)}" x2="{nf(x)}" y2="{nf(y - 5)}"/>'
                 f'<circle cx="{nf(x)}" cy="{nf(y - 5 - r * .7)}" r="{nf(r)}" fill="{dark}"/>'
                 f'<circle cx="{nf(x - .8)}" cy="{nf(y - 6 - r * .7)}" r="{nf(r * .72)}" fill="{leaf}"/>'
                 f'<circle cx="{nf(x - 1.6)}" cy="{nf(y - 7 - r * .7)}" r="{nf(r * .28)}" fill="{light}"/>')
    return f'<g {style}>{inner}</g>'


def tuft(g, u, j, seed, t, fog):
    x, y = g.at(u + .34 + seed % 4 * .1, j + .72)
    leaf = mix(t["leaf"], t["fog"], fog)
    d = (f"M{nf(x - 2.4)},{nf(y)}l1,-3.2 M{nf(x)},{nf(y)}l.2,-4 M{nf(x + 2.2)},{nf(y)}l-1,-3")
    return (f'<g transform="translate({nf(x)},{nf(y)})"><g class="g" style="transform-origin:0 0;'
            f'animation-delay:-{(seed >> 4) % 20 / 10}s"><path d="{d}" transform="translate({nf(-x)},{nf(-y)})" '
            f'stroke="{leaf}" stroke-width=".9" stroke-linecap="round" fill="none"/></g></g>')


def duck(x, y, t, s=1.0):
    return (f'<g transform="translate({nf(x)},{nf(y)}) scale({s})">'
            f'<ellipse cx="0" cy="0" rx="2.7" ry="1.7" fill="{t["duck"]}"/>'
            f'<circle cx="1.9" cy="-1.7" r="1.35" fill="{t["duck"]}"/>'
            f'<path d="M3.1,-2 l1.5,.4 l-1.5,.5 z" fill="{t["duck_beak"]}"/>'
            f'<circle cx="2.2" cy="-1.9" r=".28" fill="#1d242b"/></g>')


def float_ring(x, y, t, color):
    return (f'<g transform="translate({nf(x)},{nf(y)})">'
            f'<ellipse rx="3.4" ry="2" fill="none" stroke="{color}" stroke-width="1.3"/>'
            f'<ellipse rx="1.5" ry=".8" fill="none" stroke="#fff" stroke-opacity=".55" stroke-width=".5"/></g>')


def boat(x, y, t, theme, s=1.0):
    lamp = (f'<circle cx="0" cy="-9" r="2.2" fill="{t["lamp"]}" opacity=".22"/>'
            f'<circle cx="0" cy="-9" r=".9" fill="{t["lamp"]}"/>' if theme == "dark" else "")
    return (f'<g transform="translate({nf(x)},{nf(y)}) scale({s})">'
            f'<path d="M-5.2,0 H5.2 L3.4,2.2 H-3.4 Z" fill="{t["boat"]}"/>'
            f'<line x1="0" y1="0" x2="0" y2="-8" stroke="{t["trunk"]}" stroke-width=".8"/>'
            f'<path d="M.4,-8 L5,-2.4 H.4 Z" fill="{t["sail"]}"/>{lamp}</g>')


def roof_pool(g, u, j, wu, dj, h, seed, t, theme):
    """A rooftop swimming pool with a drifting ring and a duck, on a building's top face."""
    x0, y0 = u + wu * .16, j + dj * .16
    a, b, c, d = g.at(x0, y0, h), g.at(u + wu * .84, y0, h), g.at(u + wu * .84, j + dj * .84, h), g.at(x0, j + dj * .84, h)
    out = (g.poly((a, b, c, d), "url(#pl)", f' stroke="{t["pool_edge"]}" stroke-width=".8"'))
    p, q = g.at(x0 + wu * .12, y0 + dj * .34, h), g.at(u + wu * .84 - wu * .12, y0 + dj * .34, h)
    out += (f'<g class="w" style="animation-delay:-{seed % 17 / 10}s"><line x1="{nf(p[0])}" y1="{nf(p[1])}" '
            f'x2="{nf(q[0])}" y2="{nf(q[1])}" stroke="#fff" stroke-opacity=".65" stroke-width=".8" '
            f'stroke-linecap="round"/></g>')
    rx, ry = g.at(u + wu * .58, j + dj * .55, h)
    dx, dy = g.at(u + wu * .34, j + dj * .62, h)
    out += (f'<g class="bo" style="animation-delay:-{seed % 13 / 10}s">'
            f'{float_ring(rx, ry, t, t["people"][seed % len(t["people"])])}{duck(dx, dy, t, .62)}</g>')
    return out


def roof_details(g, u, j, wu, dj, h, seed, t, theme):
    if seed % 7 == 0:
        a, b, c, d = g.at(u + .22, j + .22, h), g.at(u + .62, j + .22, h), g.at(u + .62, j + .62, h), g.at(u + .22, j + .62, h)
        return g.poly((a, b, c, d), t["park"]) + tree(g, u + .02, j + .02, seed, t, 0, 0, h)
    if seed % 6 == 1:  # a small solar array catching the light
        a, b, c, d = g.at(u + .2, j + .24, h), g.at(u + .64, j + .24, h), g.at(u + .64, j + .62, h), g.at(u + .2, j + .62, h)
        m1, m2 = g.at(u + .42, j + .24, h), g.at(u + .42, j + .62, h)
        return (g.poly((a, b, c, d), t["solar"])
                + f'<path d="M{nf(m1[0])},{nf(m1[1])}L{nf(m2[0])},{nf(m2[1])}" stroke="#fff" stroke-opacity=".35" '
                  f'stroke-width=".5"/>')
    if seed % 4 == 0 and h > 18:
        box_svg = box(g, u + .22, j + .22, .34, .34, h, h + 3.6, mix(t["roof"], "#000000", .18))
        sx_, sy_ = g.at(u + .39, j + .39, h + 3.6)
        puffs = (f'<circle class="sm" style="animation-delay:-{(seed % 11) / 4:.1f}s" cx="{nf(sx_)}" '
                 f'cy="{nf(sy_ - 1)}" r="1.7" fill="#fff"/>'
                 f'<circle class="sm" style="animation-delay:-{(seed % 11) / 4 + 1.4:.1f}s" cx="{nf(sx_)}" '
                 f'cy="{nf(sy_ - 1)}" r="1.4" fill="#fff"/>')
        return box_svg + puffs
    return ""


def building(g, u, j, n, peak, d, t, theme, towers, delay):
    """One day's tower; the tallest become stepped skyscrapers with a beacon and a lit crown."""
    f = (n / peak) ** 0.62
    h = 4 + MAX_H * f
    fog = (ROWS - 1 - j) / ROWS * .22
    lvl = min(5, int(6 * math.sqrt(n / peak)))
    col = mix(t["levels"][lvl], t["fog"], fog)
    seed = seed_of(d)
    inset = (1 - FOOT) / 2
    bu, bj, wu = u + inset, j + inset, FOOT
    top_u, top_j = bu + wu / 2, bj + wu / 2
    out = [f'<g><title>{n} on {d}</title>']
    if h > 56:
        base = h * (.46 + seed % 3 * .05)
        mid = h * (.78 + seed % 2 * .04)
        s1, s2 = wu * .11, wu * .2
        tiers = ((bu, bj, wu, 0, base, col, delay, 0),
                 (bu + s1, bj + s1, wu - 2 * s1, base, mid, mix(col, "#ffffff", .05), delay + .12, 400),
                 (bu + s2, bj + s2, wu - 2 * s2, mid, h, mix(col, "#ffffff", .1), delay + .24, 800))
        for ti, (tu, tj, tw, h0, h1, tc, dly, k0) in enumerate(tiers):
            out.append(f'<g class="b" style="animation-delay:{dly:.2f}s">')
            out.append(box(g, tu, tj, tw, tw, h0, h1, tc))
            out.append(windows_svg(g, tu, tj, tw, tw, h0, h1, seed, t, theme, k0))
            out.append("</g>")
        if seed % 2 == 0:  # a lit lift climbs the top tier
            tu, tj, tw, h0, h1, *_ = tiers[-1]
            ex, ey = g.at(tu + tw * .76, tj + tw, h0 + 2)
            wx, wy = WEEK[0] * .1, WEEK[1] * .1
            out.append(f'<g class="e" style="--h:-{nf(max(6, h1 - h0 - 7))}px;'
                       f'animation-duration:{4 + seed % 5}s;animation-delay:-{seed % 19 / 3:.1f}s">'
                       f'<path d="M{nf(ex)},{nf(ey)}l{nf(wx)},{nf(wy)}v2.8l{nf(-wx)},{nf(-wy)}z" '
                       f'fill="#d8f3ff" opacity=".92"/></g>')
        if n in towers or seed % 3 == 0:
            ax, ay = g.at(top_u, top_j, h)
            spire = 13 if n in towers else 7
            out.append(f'<line x1="{nf(ax)}" y1="{nf(ay)}" x2="{nf(ax)}" y2="{nf(ay - spire)}" '
                       f'stroke="{mix(col, "#000000", .4)}" stroke-width="1.1"/>')
            blink = (f'<circle class="a" style="animation-delay:{towers.index(n) * .5 if n in towers else (seed % 9) / 4:.2f}s" '
                     f'cx="{nf(ax)}" cy="{nf(ay - spire - 1)}" r="{2.1 if n in towers else 1.4}" fill="#ff5a5a"/>')
            out.append(blink)
    else:
        out.append(f'<g class="b" style="animation-delay:{delay:.2f}s">')
        out.append(box(g, bu, bj, wu, wu, 0, h, col))
        out.append(windows_svg(g, bu, bj, wu, wu, 0, h, seed, t, theme))
        out.append("</g>")
        out.append(roof_details(g, bu, bj, wu, wu, h, seed, t, theme))
        if h > 13 and seed % 6 == 0:  # a coloured sign on the near face
            sc = t["people"][(seed >> 4) % len(t["people"])]
            wx, wy = WEEK[0] * .09, WEEK[1] * .09
            sx0, sy0 = g.at(bu + wu * .78, bj + wu, min(h - 5, 11))
            sd = "".join(f"M{nf(sx0)},{nf(sy0 + k * 3.8)}l{nf(wx)},{nf(wy)}v2.4l{nf(-wx)},{nf(-wy)}z"
                         for k in range(3))
            out.append(f'<path class="t" style="animation-delay:-{(seed >> 3) % 31 / 10:.1f}s" '
                       f'd="{sd}" fill="{sc}" opacity=".9"/>')
        if h > 15 and seed % 5 == 0:  # a rooftop flag flapping
            fx, fy = g.at(bu + wu * .24, bj + wu * .24, h)
            fc = t["people"][(seed >> 7) % len(t["people"])]
            out.append(f'<line x1="{nf(fx)}" y1="{nf(fy)}" x2="{nf(fx)}" y2="{nf(fy - 9)}" '
                       f'stroke="{mix(col, "#000000", .35)}" stroke-width=".9"/>'
                       f'<g class="g" style="animation-duration:{2.4 + (seed % 5) * .3:.1f}s">'
                       f'<path d="M{nf(fx)},{nf(fy - 9)} q2.6,-1.4 5.4,0 v3.2 q-2.8,-1.4 -5.4,0 z" '
                       f'fill="{fc}"/></g>')
        if seed % 9 == 0 and h > 12:  # a rooftop turbine spins
            tx, ty = g.at(bu + wu * .62, bj + wu * .42, h)
            out.append(f'<line x1="{nf(tx)}" y1="{nf(ty)}" x2="{nf(tx)}" y2="{nf(ty - 8)}" '
                       f'stroke="{mix(col, "#000000", .35)}" stroke-width=".9"/>'
                       f'<g transform="translate({nf(tx)},{nf(ty - 8)})"><g class="rot" '
                       f'style="animation-duration:{2.6 + (seed % 4) * .5:.1f}s">'
                       f'<path d="M0,0 L0,-5 M0,0 L4.3,2.5 M0,0 L-4.3,2.5" stroke="#f4f7f5" '
                       f'stroke-width="1" stroke-linecap="round" fill="none"/>'
                       f'<circle r=".9" fill="{mix(col, "#ffffff", .45)}"/></g></g>')
        if h > 24 and seed % 5 == 0:
            ax, ay = g.at(top_u, top_j, h)
            out.append(f'<line x1="{nf(ax)}" y1="{nf(ay)}" x2="{nf(ax)}" y2="{nf(ay - 5)}" '
                       f'stroke="{mix(col, "#000000", .4)}" stroke-width="1"/>'
                       f'<circle class="a" style="animation-delay:{(seed % 9) / 4:.2f}s" cx="{nf(ax)}" '
                       f'cy="{nf(ay - 6)}" r="1.2" fill="#ff5a5a"/>')
    out.append("</g>")
    return "".join(out)


def merged_building(g, a, b, horizontal, style, peak, t, theme, towers, delay):
    """Two adjacent days fused into one complex: a slab, twin towers, or a slab with a rooftop pool."""
    (u1, j1, d1, n1), (u2, j2, d2, n2) = a, b
    inset = (1 - FOOT) / 2
    u0, j0 = min(u1, u2), min(j1, j2)
    wu = (2 if horizontal else 1) - 2 * inset
    dj = (1 if horizontal else 2) - 2 * inset
    seed = seed_of(d1 + d2)
    h1 = 4 + MAX_H * (n1 / peak) ** 0.62
    h2 = 4 + MAX_H * (n2 / peak) ** 0.62
    fog = (ROWS - 1 - j0) / ROWS * .22
    lvl = min(5, int(6 * math.sqrt(max(n1, n2) / peak)))
    col = mix(t["levels"][lvl], t["fog"], fog)
    out = [f'<g><title>{n1}+{n2} on {d1} &amp; {d2}</title>']

    if style == "twins":
        hp = max(3.5, min(h1, h2) * (.34 + seed % 3 * .05))
        out.append(f'<g class="b" style="animation-delay:{delay:.2f}s">')
        out.append(box(g, u0, j0, wu, dj, 0, hp, col))
        out.append(windows_svg(g, u0, j0, wu, dj, 0, hp, seed, t, theme))
        out.append("</g>")
        # the two wings keep their own day's height
        for idx, ((uc, jc, dc, nc), hh) in enumerate(((a, h1), (b, h2))):
            if hh <= hp + 2:
                continue
            tu = uc + inset + FOOT * .13
            tj = jc + inset + FOOT * .13
            tw = FOOT * .74
            tc = mix(t["levels"][min(5, int(6 * math.sqrt(nc / peak)))], t["fog"], fog)
            dly = delay + .14 + idx * .1
            out.append(f'<g class="b" style="animation-delay:{dly:.2f}s">')
            out.append(box(g, tu, tj, tw, tw, hp, hh, tc))
            out.append(windows_svg(g, tu, tj, tw, tw, hp, hh, seed_of(dc), t, theme, 300 + idx * 500))
            out.append("</g>")
        # a little skybridge joins the wings when both stand tall enough
        if min(h1, h2) > hp + 10:
            hb = hp + (min(h1, h2) - hp) * .55
            if horizontal:
                bu, bj, bw, bd = u0 + .68, j0 + .3, .64, .2
            else:
                bu, bj, bw, bd = u0 + .3, j0 + .68, .2, .64
            out.append(f'<g class="b" style="animation-delay:{delay + .34:.2f}s">'
                       + box(g, bu, bj, bw, bd, hb, hb + 2.4, mix(t["win"], col, .35))
                       + f'<circle class="a" cx="{nf(g.at(bu + bw / 2, bj + bd / 2, hb + 1.2)[0])}" '
                         f'cy="{nf(g.at(bu + bw / 2, bj + bd / 2, hb + 1.2)[1])}" r="1.1" fill="#ffe9a8"/></g>')
    else:
        h = max(h1, h2)
        if h > 56:
            base = h * (.48 + seed % 3 * .04)
            mid = h * (.8 + seed % 2 * .03)
            s1, s2 = min(wu, dj) * .1, min(wu, dj) * .18
            tiers = ((u0, j0, wu, dj, 0, base, col, delay, 0),
                     (u0 + s1, j0 + s1, wu - 2 * s1, dj - 2 * s1, base, mid, mix(col, "#ffffff", .05), delay + .12, 600),
                     (u0 + s2, j0 + s2, wu - 2 * s2, dj - 2 * s2, mid, h, mix(col, "#ffffff", .1), delay + .24, 1100))
        else:
            tiers = ((u0, j0, wu, dj, 0, h, col, delay, 0),)
        for tu, tj, tw, td, h0, h1_, tc, dly, k0 in tiers:
            out.append(f'<g class="b" style="animation-delay:{dly:.2f}s">')
            out.append(box(g, tu, tj, tw, td, h0, h1_, tc))
            out.append(windows_svg(g, tu, tj, tw, td, h0, h1_, seed, t, theme, k0))
            out.append("</g>")
        tu, tj, tw, td, h0, h1_, tc, dly, k0 = tiers[-1]
        if style == "pool":
            out.append(roof_pool(g, tu, tj, tw, td, h1_, seed, t, theme))
        elif h > 30 and seed % 4 == 0:
            out.append(roof_details(g, tu + .1, tj + .1, max(.2, tw - .2), max(.2, td - .2), h1_, seed, t, theme))
        if h > 50 and (style == "pool" or seed % 2 == 0):
            ax, ay = g.at(tu + tw / 2, tj + td / 2, h1_)
            out.append(f'<line x1="{nf(ax)}" y1="{nf(ay)}" x2="{nf(ax)}" y2="{nf(ay - 9)}" '
                       f'stroke="{mix(col, "#000000", .4)}" stroke-width="1.1"/>'
                       f'<circle class="a" style="animation-delay:{(seed % 9) / 4:.2f}s" cx="{nf(ax)}" '
                       f'cy="{nf(ay - 10)}" r="1.6" fill="#ff5a5a"/>')
    out.append("</g>")
    return "".join(out)


def edge_plate(g, span, t):
    """Ground plate: top, the two visible sides, then a soft shadow under the near edge."""
    out = []
    out.append(g.poly((g.at(0, EDGE), g.at(span, EDGE), (g.at(span, EDGE)[0] + 6, g.at(span, EDGE)[1] + SLAB + 6),
                       (g.at(0, EDGE)[0] + 6, g.at(0, EDGE)[1] + SLAB + 6)), "#000000", ' opacity=".14"'))
    out.append(g.poly((g.at(0, 0), g.at(span, 0), g.at(span, EDGE), g.at(0, EDGE)), t["ground"][0]))
    l0, l1 = g.at(0, 0), g.at(0, EDGE)
    out.append(g.poly((l0, l1, (l1[0], l1[1] + SLAB), (l0[0], l0[1] + SLAB)), mix(t["edge"], "#000000", .25)))
    f0, f1 = g.at(0, EDGE), g.at(span, EDGE)
    out.append(g.poly((f0, f1, (f1[0], f1[1] + SLAB), (f0[0], f0[1] + SLAB)), t["edge"]))
    return "".join(out)


def draw_river(g, u, count, t, theme, delay):
    rw = river_width(count)
    a, b, c, d = g.at(u + .03, 0), g.at(u + rw - .06, 0), g.at(u + rw - .06, ROWS), g.at(u + .03, ROWS)
    out = [f'<g class="f" style="animation-delay:{delay:.2f}s">{g.poly((a, b, c, d), t["bank"])}']
    ai, bi, ci, di = g.at(u + .16, 0), g.at(u + rw - .2, 0), g.at(u + rw - .2, ROWS), g.at(u + .16, ROWS)
    out.append(g.poly((ai, bi, ci, di), "url(#wat)"))
    n_lines = max(1, min(6, int(round(rw / 1.7))))
    waves = []
    for k in range(n_lines):
        x = u + .36 + (rw - .7) * (k + .5) / n_lines
        p, q = g.at(x, .25), g.at(x, ROWS - .25)
        waves.append(f'<line style="animation-delay:-{k * .45:.2f}s" x1="{nf(p[0])}" y1="{nf(p[1])}" '
                     f'x2="{nf(q[0])}" y2="{nf(q[1])}"/>')
    out.append(f'<g class="v" stroke="{t["wave"]}" stroke-opacity=".7" stroke-width="1" stroke-linecap="round">'
               f'{"".join(waves)}</g>')
    seed = seed_of(f"river{u:.2f}-{count}")
    # ripples and a floating thing or two: wider rivers carry a boat, narrow ones a duck
    for i in range(min(3, max(1, int(rw / 3)))):
        rx, ry = g.at(u + .5 + (rw - 1) * ((seed >> (i * 5)) % 100) / 100, 1.2 + i * 2.1)
        out.append(f'<g class="w" style="animation-delay:-{(seed + i * 13) % 23 / 10}s">'
                   f'<ellipse cx="{nf(rx)}" cy="{nf(ry)}" rx="{nf(3 + i * .6)}" ry="1.1" fill="none" '
                   f'stroke="{t["wave"]}" stroke-opacity=".6" stroke-width=".7"/></g>')
    if rw >= 2.2:
        fx, fy = g.at(u + rw * (.34 + (seed % 21) / 100), ROWS * (.42 + (seed >> 6) % 20 / 100))
        out.append(f'<g class="bo" style="animation-delay:-{(seed >> 3) % 17 / 10}s">'
                   f'{boat(fx, fy, t, theme, .8)}</g>')
    if rw >= 1.2:
        dxp, dyp = g.at(u + rw * (.48 + (seed >> 4) % 25 / 100), ROWS * (.7 + (seed >> 8) % 15 / 100))
        out.append(f'<g class="bo" style="animation-delay:-{(seed >> 5) % 13 / 10}s">'
                   f'{duck(dxp, dyp, t, .72)}</g>')
        if rw >= 2.4:
            out.append(f'<g class="bo" style="animation-delay:-{(seed >> 7) % 11 / 10}s">'
                       f'{duck(dxp - 7, dyp + 4, t, .5)}</g>')
    if rw >= 5.2:  # a second sailboat on the broadest rivers
        bx, by = g.at(u + rw * (.7 + (seed % 13) / 100), ROWS * (.62 + (seed >> 10) % 18 / 100))
        bc = t["people"][(seed >> 12) % len(t["people"])]
        out.append(f'<g class="bo" style="animation-delay:-{(seed >> 9) % 15 / 10}s">'
                   f'{boat(bx, by, {**t, "sail": bc}, theme, .58)}</g>')
    if rw >= 2.6:
        for i in range(2):
            sx_, sy_ = g.at(u + rw * (.2 + ((seed >> (i * 5 + 1)) % 60) / 100),
                            1.4 + ((seed >> (i * 4 + 3)) % 40) / 10)
            out.append(f'<circle class="t" style="animation-delay:-{(seed + i * 17) % 29 / 10:.1f}s" '
                       f'cx="{nf(sx_)}" cy="{nf(sy_)}" r=".85" fill="{t["wave"]}" opacity=".8"/>')
    if theme == "dark" and rw >= 2.4:  # paper lanterns glowing on the night water
        for i in range(2):
            lx_, ly_ = g.at(u + rw * (.3 + ((seed >> (i * 6 + 2)) % 44) / 100),
                            2.2 + i * 2.1)
            out.append(f'<g class="w" style="animation-delay:-{(seed + i * 9) % 23 / 10:.1f}s">'
                       f'<circle cx="{nf(lx_)}" cy="{nf(ly_)}" r="2.4" fill="{t["lamp"]}" opacity=".16"/>'
                       f'<circle class="t" cx="{nf(lx_)}" cy="{nf(ly_)}" r=".9" fill="{t["lamp"]}"/></g>')
    lx, ly = g.at(u + rw / 2, EDGE)
    out.append(f'<text x="{nf(lx)}" y="{nf(ly + SLAB + 15)}" font-size="9.5" text-anchor="middle" '
               f'fill="{t["muted"]}">{count}wk</text></g>')
    return "".join(out)


def draw_pond(g, u, j, seed, t, theme, delay):
    a, b, c, d = g.at(u + .04, j + .04), g.at(u + 1.96, j + .04), g.at(u + 1.96, j + 1.96), g.at(u + .04, j + 1.96)
    p0, p1, p2, p3 = g.at(u + .12, j + .12), g.at(u + 1.88, j + .12), g.at(u + 1.88, j + 1.88), g.at(u + .12, j + 1.88)
    out = [f'<g class="f" style="animation-delay:{delay:.2f}s">{g.poly((a, b, c, d), t["bank"])}'
           f'{g.poly((p0, p1, p2, p3), "url(#pnd)")}']
    for i, frac in enumerate((.42, .7)):
        p, q = g.at(u + .42, j + frac * 2), g.at(u + 1.58, j + frac * 2)
        out.append(f'<g class="w" style="animation-delay:-{i * 1.3 + seed % 10 / 10:.2f}s">'
                   f'<line x1="{nf(p[0])}" y1="{nf(p[1])}" x2="{nf(q[0])}" y2="{nf(q[1])}" '
                   f'stroke="{t["wave"]}" stroke-opacity=".55" stroke-width=".8" stroke-linecap="round"/></g>')
    pad = mix(t["leaf"], "#000000", .06)
    for i in range(2):
        lx, ly = g.at(u + .34 + ((seed >> (i * 4 + 2)) % 96) / 100, j + 1.34 + ((seed >> (i * 5 + 6)) % 46) / 100)
        out.append(f'<ellipse cx="{nf(lx)}" cy="{nf(ly)}" rx="2.3" ry="1.15" fill="{pad}"/>')
        if (seed + i) % 3 == 0:
            out.append(f'<circle cx="{nf(lx + .5)}" cy="{nf(ly - .3)}" r=".75" '
                       f'fill="{t["flower"][(seed + i) % len(t["flower"])]}"/>')
    if seed % 3 == 0:  # a koi noses around the pond
        kx, ky = g.at(u + 1.38, j + .88)
        out.append(f'<g class="w" style="animation-delay:-{seed % 14 / 10:.1f}s">'
                   f'<g transform="translate({nf(kx)},{nf(ky)})">'
                   f'<path d="M-2.4,0 q2.4,-1.25 4.8,0 q-2.4,1.25 -4.8,0z" fill="#ff7a3d"/>'
                   f'<path d="M-2.3,0 l-1.5,-.9 v1.8z" fill="#ff9b5c"/></g></g>')
    if seed % 2 == 0:  # a little fountain in the middle
        fx, fy = g.at(u + 1, j + 1.02)
        out.append(f'<ellipse cx="{nf(fx)}" cy="{nf(fy)}" rx="2.6" ry="1.2" fill="{mix(t["bank"], "#ffffff", .3)}"/>'
                   f'<path class="v" d="M{nf(fx)},{nf(fy)} v-5 M{nf(fx)},{nf(fy - 4.4)} q-3,.4 -3.8,3 '
                   f'M{nf(fx)},{nf(fy - 4.4)} q3,.4 3.8,3" stroke="{t["wave"]}" stroke-width=".85" '
                   f'stroke-linecap="round" fill="none"/>'
                   f'<circle class="t" cx="{nf(fx)}" cy="{nf(fy - 5.2)}" r=".8" fill="{t["wave"]}"/>')
    dxp, dyp = g.at(u + .66 + (seed % 5) / 10, j + .88 + (seed >> 4) % 4 / 10)
    out.append(f'<g class="bo" style="animation-delay:-{(seed >> 3) % 19 / 10}s">'
               f'{duck(dxp, dyp, t, .78)}'
               f'{float_ring(dxp + 10, dyp + 4, t, t["people"][seed % len(t["people"])])}</g>')
    r1, r2 = g.at(u + 1.66, j + .46), g.at(u + .42, j + 1.58)
    out.append(f'<g class="g" style="transform-origin:{nf(r1[0])}px {nf(r1[1])}px">'
               f'<path d="M{nf(r1[0])},{nf(r1[1])}l-.6,-4.2 M{nf(r2[0])},{nf(r2[1])}l.5,-3.6" '
               f'stroke="{mix(t["leaf"], "#000000", .15)}" stroke-width=".8" stroke-linecap="round"/></g></g>')
    return "".join(out)


def park_cell(g, u, j, seed, t, theme, delay):
    fog = (ROWS - 1 - j) / ROWS * .22
    grass = g.poly((g.at(u + .08, j + .08), g.at(u + .92, j + .08), g.at(u + .92, j + .92), g.at(u + .08, j + .92)),
                   mix(t["park"], t["fog"], fog))
    out = [f'<g class="f" style="animation-delay:{delay:.2f}s">{grass}']
    if seed % 5 < 2:
        out.append(tree(g, u, j, seed, t, fog))
    else:
        out.append(tuft(g, u, j, seed, t, fog))
    if seed % 7 == 0:
        x, y = g.at(u + .68, j + .62)
        for k in range(3):
            fx, fy = x + (k - 1) * 2.4, y + (k % 2) * 1.5 - 1
            out.append(f'<circle cx="{nf(fx)}" cy="{nf(fy)}" r=".85" fill="{t["flower"][(seed + k) % len(t["flower"])]}"/>')
    if seed % 13 == 0:  # a bench facing the path
        bx, by = g.at(u + .56, j + .52)
        out.append(f'<g transform="translate({nf(bx)},{nf(by)})">'
                   f'<path d="M-4,-2 h8 M-3,-2 v2 M3,-2 v2 M-4,-.4 h8" stroke="#8a5a33" '
                   f'stroke-width=".9" stroke-linecap="round" fill="none"/></g>')
    if theme == "light" and seed % 11 == 0:  # a butterfly
        bx, by = g.at(u + .7, j + .42)
        fc = t["flower"][seed % len(t["flower"])]
        out.append(f'<g transform="translate({nf(bx)},{nf(by)})"><g class="bd" '
                   f'style="animation-delay:-{seed % 17 / 10:.1f}s">'
                   f'<path d="M0,0 q-3,-3 -4,0 q3,1 4,0 M0,0 q3,-3 4,0 q-3,1 -4,0" '
                   f'fill="{fc}" opacity=".9"/></g></g>')
    if theme == "dark" and seed % 4 == 0:
        for k in range(2):
            fx, fy = g.at(u + .28 + k * .34, j + .38 + (seed + k) % 3 * .14)
            out.append(f'<circle class="t" style="animation-delay:-{(seed + k * 9) % 23 / 10}s" '
                       f'cx="{nf(fx)}" cy="{nf(fy)}" r="1" fill="{t["firefly"]}" opacity=".9"/>')
    if seed % 11 == 0:
        px, py = g.at(u + .2, j + .48)
        c = t["people"][seed % len(t["people"])]
        out.append(person(px, py, c, t, True, 13 + seed % 9, 2.8 + seed % 5 * .4, (seed % 17) / 10,
                          dog=seed % 3 == 0))
    out.append("</g>")
    return "".join(out)


def plan(weeks):
    """Layout items, plus the 2x2 empty blocks in active weeks that become ponds."""
    items, span = layout(weeks)
    cols = sorted([(u, w) for kind, u, w in items if kind == "w"], key=lambda c: c[0])
    col_days = []
    for u, w in cols:
        days = {(date.fromisoformat(d).weekday() + 1) % 7: (d, n) for d, n in w}
        col_days.append(days)
    ponds, covered = [], set()
    k = 0
    while k < len(cols) - 1:
        adjacent = abs(cols[k + 1][0] - cols[k][0] - 1) < 1e-6
        if adjacent:
            j = 0
            while j < ROWS - 1:
                keys = ((k, j), (k, j + 1), (k + 1, j), (k + 1, j + 1))
                if all(key in covered or (key[1] in col_days[key[0]] and col_days[key[0]][key[1]][1] == 0)
                       for key in keys) and all(key not in covered for key in keys):
                    d = col_days[k].get(j, col_days[k].get(j + 1, ("", 0)))[0] or f"{k}-{j}"
                    ponds.append((cols[k][0], j, seed_of("pond" + d + str(j))))
                    covered.update(keys)
                    j += 2
                else:
                    j += 1
        k += 1
    return items, span, cols, col_days, ponds, covered


def plan_city(weeks):
    """Everything both views need: layout, ponds, deterministic merges and the top towers."""
    items, span, cols, col_days, ponds, covered = plan(weeks)
    cells = []
    for ci, ((u, w), daysmap) in enumerate(zip(cols, col_days)):
        for j in range(ROWS):
            if j in daysmap and daysmap[j][1]:
                d, n = daysmap[j]
                cells.append((ci, j, u, d, n))
    cell_at = {(ci, j): (u, j, d, n) for ci, j, u, d, n in cells}
    used, merges, singles = set(), [], []
    for ci, j, u, d, n in sorted(cells, key=lambda c: (c[2], c[1])):
        if (ci, j) in used:
            continue
        h = seed_of(d + "m")
        cand = []
        if (ci + 1, j) in cell_at and abs(cols[ci + 1][0] - u - 1) < 1e-6 and (ci + 1, j) not in used:
            cand.append((ci + 1, j))
        if (ci, j + 1) in cell_at and (ci, j + 1) not in used:
            cand.append((ci, j + 1))
        if cand and h % 100 < 38:
            pick = cand[(h >> 8) % len(cand)]
            nci, nj = pick
            used.add((ci, j)); used.add((nci, nj))
            style = "pool" if (h >> 4) % 3 == 0 else "twins" if (h >> 6) % 2 == 0 else "slab"
            merges.append({"a": (u, j, d, n), "b": cell_at[pick],
                           "horiz": nci != ci, "style": style, "ci": max(ci, nci), "j0": min(j, nj)})
        else:
            used.add((ci, j))
            singles.append({"u": u, "j": j, "d": d, "n": n, "ci": ci})
    towers = sorted((n for w in weeks for _, n in w), reverse=True)[:3]
    return {"items": items, "span": span, "cols": cols, "col_days": col_days, "ponds": ponds,
            "covered": covered, "merges": merges, "singles": singles, "towers": towers}


def render(weeks, theme, provenance=""):
    t = THEMES[theme]
    peak = max(1, max(n for w in weeks for _, n in w))
    scene = plan_city(weeks)
    items, span, cols, col_days, ponds, covered = (scene[k] for k in
        ("items", "span", "cols", "col_days", "ponds", "covered"))
    span = max(span, 1)
    ox = PAD_L + 4
    oy = TOP_M + MAX_H + 18
    g = Grid(ox, oy)
    width = ox + span * WEEK[0] + EDGE * DAY[0] + PAD_R
    front_y = g.at(span, EDGE)[1] + SLAB
    labels_y = front_y + 16
    height = labels_y + 46
    s = city_stats(weeks)
    fact = caption(s)
    days = [d for w in weeks for d, _ in w]
    mood = seed_of(f"{s['total']}:{len(weeks)}:{days[0]}:{days[-1]}")
    accent = t["levels"][3]
    slope = math.degrees(math.atan2(WEEK[1], WEEK[0]))

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="ct cd" '
        f'viewBox="0 0 {width:.0f} {height:.0f}" '
        f'font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif">',
        f'<title id="ct">{days[0][:4]}-{days[-1][:4]}: {s["total"]:,} contributions</title>',
        f'<desc id="cd">An isometric city of GitHub contributions: one tower per day, its '
        f'height the contributions of that day, and one river per run of quiet weeks, {days[0]} to '
        f'{days[-1]}, {len(weeks)} weeks. {fact}</desc>',
        "<defs>",
        grad("sky", *t["sky"]), grad("wat", *t["water"]), grad("pnd", *t["pond"]), grad("pl", *t["pool"]),
        f'<radialGradient id="glow" cx=".72" cy=".7" r=".6"><stop offset="0" stop-color="{accent}" stop-opacity=".22"/>'
        f'<stop offset="1" stop-color="{accent}" stop-opacity="0"/></radialGradient>',
        "</defs>",
        "<style>"
        ".b{transform-box:fill-box;transform-origin:50% 100%;transform:scaleY(.02);opacity:0;"
        "animation:rise 1.1s cubic-bezier(.22,1.25,.36,1) forwards}"
        "@keyframes rise{0%{opacity:0;transform:scaleY(.02)}15%{opacity:1}100%{opacity:1;transform:scaleY(1)}}"
        ".f{opacity:0;animation:fade .8s ease forwards}@keyframes fade{to{opacity:1}}"
        ".v{stroke-dasharray:4 9;animation:flow 2.4s linear infinite}@keyframes flow{to{stroke-dashoffset:-26}}"
        ".t{animation:tw 4s ease-in-out infinite}@keyframes tw{50%{opacity:.15}}"
        ".c{animation:drive linear infinite}@keyframes drive{from{transform:translateX(0)}to{transform:translateX(var(--d))}}"
        ".p{animation:stroll linear infinite alternate}@keyframes stroll{from{transform:translateX(0)}to{transform:translateX(var(--w,12px))}}"
        ".s{animation:drift linear infinite alternate}@keyframes drift{to{transform:translateX(var(--dx,60px))}}"
        ".w{animation:slosh 2.8s ease-in-out infinite alternate}@keyframes slosh{from{transform:translateX(-1.8px)}to{transform:translateX(1.8px)}}"
        ".bo{animation:bob 1.9s ease-in-out infinite alternate}@keyframes bob{from{transform:translateY(0)}to{transform:translateY(-1.7px)}}"
        ".g{transform-box:fill-box;transform-origin:50% 100%;animation:sway 3.1s ease-in-out infinite alternate}"
        "@keyframes sway{from{transform:rotate(-4deg)}to{transform:rotate(4deg)}}"
        ".bd{animation:flap 1.1s ease-in-out infinite}@keyframes flap{50%{transform:scaleY(.45)}}"
        ".e{animation:lift ease-in-out infinite alternate}@keyframes lift{from{transform:translateY(0)}to{transform:translateY(var(--h,-20px))}}"
        ".a{animation:blink 1.6s steps(1) infinite}@keyframes blink{50%{opacity:.15}}"
        ".rot{transform-box:fill-box;transform-origin:50% 50%;animation:spin 3.2s linear infinite}"
        "@keyframes spin{to{transform:rotate(360deg)}}"
        ".sm{animation:puff 3.6s ease-out infinite}"
        "@keyframes puff{0%{opacity:0;transform:translate(0,2px) scale(.5)}30%{opacity:.45}100%{opacity:0;transform:translate(2px,-12px) scale(1.8)}}"
        ".sh{opacity:0;animation:shoot 8s linear infinite}"
        "@keyframes shoot{0%,86%{opacity:0;transform:translate(0,0)}88%{opacity:.9}100%{opacity:0;transform:translate(-28px,12px)}}"
        f".k{{stroke:{t['trunk']};stroke-width:1.4}}"
        ".lb{transform-box:fill-box;transform-origin:0 50%;transform:scaleX(0);animation:load 2.7s cubic-bezier(.2,.75,.2,1) forwards}"
        "@keyframes load{0%{transform:scaleX(0);opacity:1}80%{opacity:1}100%{transform:scaleX(1);opacity:0}}"
        "@media (prefers-reduced-motion:reduce){.b,.f{animation:none!important}"
        ".b,.f{opacity:1!important;transform:none!important}.lb{animation:none!important;opacity:0!important}}</style>",
        '<rect width="100%" height="100%" rx="16" fill="url(#sky)"/>',
        '<rect width="100%" height="100%" rx="16" fill="url(#glow)"/>',
        sky_scene(theme, width, max(90, min(height, oy + span * WEEK[1] * .35)), mood),
    ]

    # The stats panel, top left, where the low end of the skyline leaves the sky empty.
    month = f"{MONTHS[int(s['best_month'][5:]) - 1]} {s['best_month'][:4]}"
    streak = f"{s['streak']}-day streak" if s["streak"] else "no streak yet"
    out.append(f'<g class="f"><text x="{PAD_L}" y="46" font-size="28" font-weight="700" fill="{t["text"]}">{s["total"]:,}</text>'
               f'<text x="{PAD_L}" y="66" font-size="12" fill="{t["text"]}" opacity=".85">contributions, {days[0]} to {days[-1]}</text>'
               f'<text x="{PAD_L}" y="84" font-size="11" fill="{t["muted"]}">{s["active_days"]} active days · {streak} · busiest {month}</text></g>')

    out.append(edge_plate(g, span, t))

    # Street grid: faint lines between weekday rows and week columns.
    lines = []
    for j in range(1, ROWS):
        a, b = g.at(0, j), g.at(span, j)
        lines.append(f"M{nf(a[0])},{nf(a[1])}L{nf(b[0])},{nf(b[1])}")
    out.append(f'<path d="{"".join(lines)}" stroke="{t["street"]}" stroke-width=".6" fill="none"/>')

    # Rivers first: they lie flat on the plate and grow with the quiet spell they mark.
    for kind, u, val in items:
        if kind == "r":
            out.append(draw_river(g, u, val, t, theme, .1 + u / max(span, 1) * .8))

    # Ponds: any 2x2 empty block inside active weeks becomes water with a duck and a ring.
    for u, j, seed in ponds:
        out.append(draw_pond(g, u, j, seed, t, theme, .1 + u / max(span, 1) * 1.4))

    # Building cells, then deterministic merges of adjacent days across weeks / weekdays.
    merges, singles, towers = scene["merges"], scene["singles"], scene["towers"]
    drawables = []
    for m in merges:
        drawables.append((m["ci"], m["j0"], 0, "merge", m))
    for b in singles:
        drawables.append((b["ci"], b["j"], 0, "single", b))
    for ci, ((u, w), daysmap) in enumerate(zip(cols, col_days)):
        for j in range(ROWS):
            if j in daysmap and daysmap[j][1] == 0 and (ci, j) not in covered:
                d = daysmap[j][0]
                drawables.append((ci, j, 0, "park", {"u": u, "j": j, "d": d}))
            elif j not in daysmap and (ci, j) not in covered:
                # a week clipped by --year has no day in that row; leave it bare ground
                pass
    drawables.sort(key=lambda x: (x[0], x[1]))
    for ci, j, _, kind, rec in drawables:
        delay = .15 + rec.get("u", cols[ci][0]) / span * 2.4 + j * .05
        if kind == "single":
            out.append(building(g, rec["u"], rec["j"], rec["n"], peak, rec["d"], t, theme, towers, delay))
        elif kind == "merge":
            out.append(merged_building(g, rec["a"], rec["b"], rec["horiz"], rec["style"], peak, t, theme, towers, delay))
        else:
            out.append(park_cell(g, rec["u"], rec["j"], seed_of(rec["d"]), t, theme, delay + .3))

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
                     f'transform="skewY({slope:.1f})" style="transform-origin:{nf(x)}px {nf(y)}px">'
                     f'{MONTHS[first.month - 1][:3]}</text>')
    out.append("".join(marks))

    # The road along the near edge, with traffic and a few people walking.
    r0a, r0b, r1b, r1a = g.at(0, ROAD[0]), g.at(span, ROAD[0]), g.at(span, ROAD[1]), g.at(0, ROAD[1])
    out.append(g.poly((r0a, r0b, r1b, r1a), t["asphalt"]))
    m0, m1 = g.at(0, sum(ROAD) / 2), g.at(span, sum(ROAD) / 2)
    out.append(f'<line x1="{nf(m0[0])}" y1="{nf(m0[1])}" x2="{nf(m1[0])}" y2="{nf(m1[1])}" stroke="#f5e9a8" '
               f'stroke-opacity=".55" stroke-width=".8" stroke-dasharray="5 6"/>')
    run = math.hypot(*WEEK) * span
    glass = "#9fd3ff" if theme == "dark" else "#d9f0ff"
    palette = ["#e5484d", "#3e8ef7", "#f5b82e", "#eceff1", "#8e6cf0", "#2bb673", "#ff8a3d"]
    out.append(f'<clipPath id="rd">{g.poly((g.at(0, ROAD[0] - .9), g.at(span, ROAD[0] - .9), r1b, r1a), "#000")}</clipPath>'
               '<g clip-path="url(#rd)">')
    for i in range(7 + (mood >> 9) % 3):
        h = zlib.crc32(b"car%d" % i)
        fwd = i % 2 == 0
        lane = ROAD[0] + (.42 if fwd else .9)
        sx, sy = g.at(-.8 if fwd else span + .8, lane)
        flip = "" if fwd else " scale(-1,1)"
        body = van(palette[h % len(palette)], theme, glass) if h % 5 == 0 else car(palette[h % len(palette)], theme, glass)
        sc = .78 if h % 5 == 0 else .9
        out.append(f'<g transform="translate({nf(sx)},{nf(sy)}) skewY({slope:.1f})">'
                   f'<g class="c" style="--d:{nf(run + 30) if fwd else nf(-run - 30)}px;animation-duration:{12 + h % 10}s;'
                   f'animation-delay:-{h % 100 / 10}s"><g transform="scale({sc}){flip}">{body}</g></g></g>')
    out.append("</g>")
    if theme == "dark":  # street lamps along the kerb
        for i in range(4):
            h = zlib.crc32(b"lamp%d" % i)
            lx_, ly_ = g.at(span * (.1 + i * .26 + (h % 9) / 100), ROAD[0] - .28)
            out.append(f'<line x1="{nf(lx_)}" y1="{nf(ly_)}" x2="{nf(lx_)}" y2="{nf(ly_ - 10)}" '
                       f'stroke="#3a4656" stroke-width=".9"/>'
                       f'<circle class="t" style="animation-delay:-{h % 17 / 10:.1f}s" cx="{nf(lx_)}" '
                       f'cy="{nf(ly_ - 10)}" r="6.5" fill="{t["lamp"]}" opacity=".14"/>'
                       f'<circle cx="{nf(lx_)}" cy="{nf(ly_ - 10)}" r="1.5" fill="{t["lamp"]}"/>')
    # pedestrians along the kerbs, some with a dog
    for i in range(3 + (mood >> 11) % 2):
        h = zlib.crc32(b"walker%d" % i)
        fwd = i % 2 == 0
        lane = ROAD[0] - .16 if fwd else ROAD[1] + .36
        sx, sy = g.at(-.4 if fwd else span + .4, lane)
        body = person(0, 0, t["people"][h % len(t["people"])], t, False, dog=h % 3 == 0)
        out.append(f'<g transform="translate({nf(sx)},{nf(sy)}) skewY({slope:.1f})">'
                   f'<g class="p" style="--w:{nf((run + 20) * (1 if fwd else -1))}px;animation-duration:{18 + h % 12}s;'
                   f'animation-delay:-{h % 190 / 10}s">{body}</g></g>')

    # Legend: what the geometry means on the left, the colour scale on the right.
    out.append(f'<text x="{PAD_L}" y="{height - 16:.0f}" font-size="11" fill="{t["muted"]}">'
               f'Each tower is one day, its height the contributions that day; each river a run of quiet weeks, '
               f'wider when longer.</text>')
    sx = width - PAD_R - 6 * 13 - 58
    scale = [f'<text x="{nf(sx)}" y="{height - 16:.0f}" font-size="10" fill="{t["muted"]}">Less</text>']
    for i, c in enumerate(t["levels"]):
        scale.append(f'<rect x="{nf(sx + 26 + i * 13)}" y="{height - 25:.0f}" width="10" height="10" rx="2" fill="{c}"/>')
    scale.append(f'<text x="{nf(sx + 26 + 6 * 13 + 4)}" y="{height - 16:.0f}" font-size="10" fill="{t["muted"]}">More</text>')
    out.append("".join(scale))
    out.append(f'<rect class="lb" x="{PAD_L}" y="{height - 8:.0f}" width="{width - 2 * PAD_L:.0f}" '
               f'height="2.5" rx="1.2" fill="{accent}" opacity=".8"/>')
    out.append("</svg>")
    # Every ".0" is redundant in SVG numbers: dropping it keeps the geometry byte-identical.
    svg = re.sub(r"(?<=[0-9])\.0(?![0-9])", "", "\n".join(out))
    if provenance:  # added after the numeric cleanup, which would otherwise eat the version number
        head = svg.index(">") + 1
        svg = svg[:head] + "\n<!-- " + provenance + " -->" + svg[head:]
    return svg
