"""Eagle-eye top view of the same contribution city, for the interactive preview."""
from __future__ import annotations

import math
import re
import zlib
from datetime import date

from .draw import plan_city, seed_of
from .layout import FOOT, MAX_H, PAD_L, PAD_R, ROWS, nf, river_width
from .stats import MONTHS, caption, stats as city_stats
from .theme import THEMES, grad, mix

CW, CH = 16.0, 14.0
INSET = (1 - FOOT) / 2
TOP = 104
ROAD_H = 10


def top_duck(x, y, t, s=1.0):
    return (f'<g transform="translate({nf(x)},{nf(y)}) scale({s})">'
            f'<ellipse rx="2.7" ry="1.75" fill="{t["duck"]}"/>'
            f'<circle cx="1.8" cy="-1.1" r="1.35" fill="{t["duck"]}"/>'
            f'<path d="M3,-1.2 l1.5,.35 l-1.5,.5z" fill="{t["duck_beak"]}"/>'
            f'<circle cx="2.15" cy="-1.3" r=".28" fill="#1d242b"/></g>')


def top_ring(x, y, color):
    return (f'<g transform="translate({nf(x)},{nf(y)})">'
            f'<ellipse rx="3.2" ry="2" fill="none" stroke="{color}" stroke-width="1.3"/>'
            f'<ellipse rx="1.4" ry=".8" fill="none" stroke="#fff" stroke-opacity=".55" stroke-width=".5"/></g>')


def top_boat(x, y, t, theme, s=1.0):
    lamp = (f'<circle cx="0" cy="0" r="6" fill="{t["lamp"]}" opacity=".16"/>'
            f'<circle class="t" cx="0" cy="-1" r="1.1" fill="{t["lamp"]}"/>' if theme == "dark" else "")
    return (f'<g transform="translate({nf(x)},{nf(y)}) scale({s})">'
            f'<path d="M-5.2,0 L0,-2.1 L5.2,0 L0,2.3Z" fill="{t["boat"]}"/>'
            f'<path d="M0,-1.7 L3,-.2 L0,.5Z" fill="{t["sail"]}"/>{lamp}</g>')


def top_tree(x, y, seed, t, fog=0.0, s=1.0):
    leaf = mix(t["leaf"], t["fog"], fog)
    dark, light = mix(leaf, "#000000", .32), mix(leaf, "#ffffff", .25)
    r = (2.7 + seed % 3 * .55) * s
    dur = 3.0 + seed % 5 * .35
    return (f'<g transform="translate({nf(x)},{nf(y)})"><g class="g" '
            f'style="animation-delay:-{(seed >> 3) % 30 / 10}s;animation-duration:{dur:.1f}s">'
            f'<circle cx=".7" cy=".7" r="{nf(r)}" fill="{dark}" opacity=".9"/>'
            f'<circle cx="0" cy="0" r="{nf(r)}" fill="{leaf}"/>'
            f'<circle cx="{nf(-r * .3)}" cy="{nf(-r * .3)}" r="{nf(r * .45)}" fill="{light}"/></g></g>')


def top_person(x, y, color, t, dist=12, dur=3.2, delay=0.0, dog=False):
    paw = (f'<ellipse cx="3.4" cy=".2" rx="1.5" ry=".85" fill="#c08a55"/>'
           f'<circle cx="4.8" cy="-.4" r=".75" fill="#c08a55"/>' if dog else "")
    body = (f'<ellipse cx="0" cy=".5" rx="1.6" ry="1.05" fill="{color}"/>'
            f'<circle cx="0" cy="-.5" r="1.15" fill="#f2c9a0"/>' + paw)
    return (f'<g transform="translate({nf(x)},{nf(y)})"><g class="p" style="--w:{nf(dist)}px;'
            f'animation-duration:{dur}s;animation-delay:-{delay}s">{body}</g></g>')


def top_car(body, glass, theme):
    beam = ('<polygon points="4,-1.6 13,-1.6 4,1.6" fill="#fff3b0" opacity=".18"/>' if theme == "dark" else "")
    return (f'{beam}<rect x="-4.2" y="-2.1" width="8.4" height="4.2" rx="1.2" fill="{body}"/>'
            f'<rect x="-1.8" y="-1.55" width="3.6" height="3.1" rx=".7" fill="{glass}"/>'
            '<rect x="3.7" y="-1.6" width=".9" height=".8" fill="#fff6c2"/>'
            '<rect x="-4.5" y="-1.6" width=".7" height=".8" fill="#ff3b3b"/>')


def render_top(weeks, theme, provenance=""):
    t = THEMES[theme]
    peak = max(1, max(n for w in weeks for _, n in w))
    scene = plan_city(weeks)
    items, span, cols, col_days = (scene[k] for k in ("items", "span", "cols", "col_days"))
    ponds, covered, merges, singles, towers = (scene[k] for k in ("ponds", "covered", "merges", "singles", "towers"))
    span = max(span, 1)
    ox, oy = PAD_L + 4, TOP
    map_w, map_h = span * CW, ROWS * CH
    width = ox + map_w + PAD_R
    road_y = oy + map_h
    labels_y = road_y + ROAD_H + 16
    height = labels_y + 46
    s = city_stats(weeks)
    fact = caption(s)
    days = [d for w in weeks for d, _ in w]
    mood = seed_of(f"{s['total']}:{len(weeks)}:{days[0]}:{days[-1]}")
    scatter = []

    def box(u, j, wu=1.0, dj=1.0):
        return (ox + (u + INSET) * CW, oy + (j + INSET) * CH,
                (wu - 2 * INSET) * CW, (dj - 2 * INSET) * CH)

    def rect(x, y, w, h, fill, extra=""):
        return f'<rect x="{nf(x)}" y="{nf(y)}" width="{nf(w)}" height="{nf(h)}" fill="{fill}"{extra}/>'

    # --- rivers: flat vertical bands, animated flow and top-down water life ---------------------
    for kind, u, val in items:
        if kind != "r":
            continue
        rw = river_width(val)
        rx, rw_px = ox + (u + .04) * CW, (rw - .08) * CW
        out_r = [f'<g class="f" style="animation-delay:{.1 + u / span * .7:.2f}s">',
                 f'<rect x="{nf(rx)}" y="{nf(oy + 1)}" width="{nf(rw_px)}" height="{nf(map_h - 2)}" rx="3" fill="{t["bank"]}"/>']
        ix, iw = rx + 2.2, max(1.5, rw_px - 4.4)
        out_r.append(f'<rect x="{nf(ix)}" y="{nf(oy + 3)}" width="{nf(iw)}" height="{nf(map_h - 6)}" rx="2.2" fill="url(#wat)"/>')
        n_lines = max(1, min(6, int(round(rw * 1.1))))
        lines = []
        for k in range(n_lines):
            lx = ix + iw * (k + .5) / n_lines
            lines.append(f'<line style="animation-delay:-{k * .45:.2f}s" x1="{nf(lx)}" y1="{nf(oy + 5)}" '
                         f'x2="{nf(lx)}" y2="{nf(oy + map_h - 5)}"/>')
        out_r.append(f'<g class="v" stroke="{t["wave"]}" stroke-opacity=".65" stroke-width="1" stroke-linecap="round">'
                     f'{"".join(lines)}</g>')
        seed = seed_of(f"river{u:.2f}-{val}")
        for i in range(2):
            ry = oy + 12 + ((seed >> (i * 4)) % 46) / 100 * (map_h - 24)
            out_r.append(f'<ellipse class="w" style="animation-delay:-{(seed + i * 13) % 23 / 10}s" '
                         f'cx="{nf(ix + iw * (.3 + i * .4))}" cy="{nf(ry)}" rx="{nf(3.2 + i)}" ry="1.25" '
                         f'fill="none" stroke="{t["wave"]}" stroke-opacity=".55" stroke-width=".7"/>')
        if rw >= 1.2:
            dxp, dyp = ix + iw * .56, oy + map_h * (.3 + (seed >> 6) % 35 / 100)
            out_r.append(f'<g class="bo" style="animation-delay:-{(seed >> 5) % 13 / 10}s">{top_duck(dxp, dyp, t, .72)}</g>')
            if rw >= 2.4:
                out_r.append(f'<g class="bo" style="animation-delay:-{(seed >> 7) % 11 / 10}s">{top_duck(dxp - 7, dyp + 6, t, .52)}</g>')
        if rw >= 2.2:
            bx, by = ix + iw * .4, oy + map_h * (.62 + (seed >> 9) % 20 / 100)
            out_r.append(f'<g class="bo" style="animation-delay:-{(seed >> 3) % 17 / 10}s">{top_boat(bx, by, t, theme, .82)}</g>')
        if rw >= 2.4:
            out_r.append(f'<g class="bo" style="animation-delay:-{(seed >> 4) % 9 / 10}s">'
                         f'{top_ring(dxp + 10, dyp + 3, t["people"][seed % len(t["people"])])}</g>')
        pad = mix(t["leaf"], "#000000", .06)
        for i in range(2):
            px_, py_ = ix + iw * (.2 + ((seed >> (i * 5 + 2)) % 50) / 100), oy + map_h * (.12 + ((seed >> (i * 6 + 4)) % 70) / 100)
            out_r.append(f'<ellipse cx="{nf(px_)}" cy="{nf(py_)}" rx="2.2" ry="1.3" fill="{pad}"/>'
                         f'<circle cx="{nf(px_ + .4)}" cy="{nf(py_) }" r=".65" fill="{t["flower"][seed % 4]}"/>')
        if theme == "dark" and rw >= 2.4:
            for i in range(2):
                lx_, ly_ = ix + iw * (.28 + i * .34), oy + map_h * (.78 - i * .22)
                out_r.append(f'<circle class="t" cx="{nf(lx_)}" cy="{nf(ly_)}" r="2.2" fill="{t["lamp"]}" opacity=".16"/>'
                             f'<circle class="t" cx="{nf(lx_)}" cy="{nf(ly_)}" r=".9" fill="{t["lamp"]}"/>')
        out_r.append(f'<text x="{nf(ox + (u + rw / 2) * CW)}" y="{nf(labels_y - 1)}" font-size="9.5" '
                     f'text-anchor="middle" fill="{t["muted"]}">{val}wk</text></g>')
        scatter.append("".join(out_r))

    # --- ponds ---------------------------------------------------------------------------------
    for u, j, seed in ponds:
        px, py = ox + (u + .07) * CW, oy + (j + .07) * CH
        pw, ph = 1.86 * CW, 1.86 * CH
        o = [f'<rect x="{nf(px)}" y="{nf(py)}" width="{nf(pw)}" height="{nf(ph)}" rx="4" fill="{t["bank"]}"/>',
             f'<rect x="{nf(px + 2)}" y="{nf(py + 2)}" width="{nf(pw - 4)}" height="{nf(ph - 4)}" rx="3" fill="url(#pnd)"/>']
        for i in range(2):
            o.append(f'<g class="w" style="animation-delay:-{i * 1.3 + seed % 10 / 10:.2f}s">'
                     f'<line x1="{nf(px + 5)}" y1="{nf(py + ph * (.38 + i * .3))}" x2="{nf(px + pw - 5)}" '
                     f'y2="{nf(py + ph * (.38 + i * .3))}" stroke="{t["wave"]}" stroke-opacity=".5" stroke-width=".8" '
                     f'stroke-linecap="round"/></g>')
        pad = mix(t["leaf"], "#000000", .06)
        for i in range(2):
            lx, ly = px + pw * (.2 + i * .5 + (seed % 9) / 100), py + ph * (.2 + i * .42)
            o.append(f'<ellipse cx="{nf(lx)}" cy="{nf(ly)}" rx="2.1" ry="1.25" fill="{pad}"/>')
        if seed % 3 == 0:
            kx, ky = px + pw * .78, py + ph * .72
            o.append(f'<g class="w" style="animation-delay:-{seed % 14 / 10:.1f}s">'
                     f'<g transform="translate({nf(kx)},{nf(ky)})"><path d="M-2.4,0 q2.4,-1.3 4.8,0 q-2.4,1.3 -4.8,0z" fill="#ff7a3d"/>'
                     f'<path d="M-2.3,0 l-1.5,-.9 v1.8z" fill="#ff9b5c"/></g></g>')
        if seed % 2 == 0:
            fx, fy = px + pw / 2, py + ph / 2
            o.append(f'<circle cx="{nf(fx)}" cy="{nf(fy)}" r="3" fill="{mix(t["bank"], "#ffffff", .35)}"/>'
                     f'<circle cx="{nf(fx)}" cy="{nf(fy)}" r="1.9" fill="{t["wave"]}" opacity=".8"/>'
                     f'<g class="v" stroke="{t["wave"]}" stroke-width=".8" fill="none" stroke-linecap="round">'
                     f'<path d="M{nf(fx - 4)},{nf(fy)} q4,-3 8,0 M{nf(fx)},{nf(fy - 4)} q3,4 0,8"/></g>')
        dx, dy = px + pw * .34, py + ph * .62
        o.append(f'<g class="bo" style="animation-delay:-{(seed >> 3) % 19 / 10}s">'
                 f'{top_duck(dx, dy, t, .8)}{top_ring(dx + 11, dy + 5, t["people"][seed % len(t["people"])])}</g>')
        o.append('</g>')
        scatter.append(f'<g class="f" style="animation-delay:{.1 + u / span * 1.2:.2f}s">{"".join(o)}')

    # --- parks ---------------------------------------------------------------------------------
    parks = []
    for ci, ((u, w), daysmap) in enumerate(zip(cols, col_days)):
        for j in range(ROWS):
            if j in daysmap and daysmap[j][1] == 0 and (ci, j) not in covered:
                parks.append((u, j, daysmap[j][0], ci))
    for u, j, d, ci in parks:
        seed = seed_of(d)
        fog = (ROWS - 1 - j) / ROWS * .1
        x, y = ox + (u + .07) * CW, oy + (j + .07) * CH
        w_, h_ = .86 * CW, .86 * CH
        o = [f'<g class="f" style="animation-delay:{.1 + u / span * 1.2 + j * .02:.2f}s">',
             rect(x, y, w_, h_, mix(t["park"], t["fog"], fog), ' rx="1.4"')]
        if seed % 5 < 3:
            o.append(top_tree(x + w_ * (.35 + seed % 3 * .14), y + h_ * (.48 + (seed >> 4) % 3 * .1),
                              seed, t, fog, .85))
        else:
            o.append(f'<path d="M{nf(x + w_ * .3)},{nf(y + h_ * .7)}l1.2,-3.2 M{nf(x + w_ * .42)},{nf(y + h_ * .72)}l.2,-3.4 '
                     f'M{nf(x + w_ * .54)},{nf(y + h_ * .7)}l-.8,-2.8" stroke="{mix(t["leaf"], t["fog"], fog)}" '
                     f'stroke-width=".85" stroke-linecap="round" fill="none" class="g"/>')
        if seed % 7 == 0:
            for k in range(3):
                o.append(f'<circle cx="{nf(x + w_ * (.55 + k * .12))}" cy="{nf(y + h_ * (.35 + k % 2 * .18))}" r=".8" '
                         f'fill="{t["flower"][(seed + k) % 4]}"/>')
        if seed % 13 == 0:
            o.append(rect(x + w_ * .25, y + h_ * .55, w_ * .34, h_ * .18, "#8a5a33", ' rx=".5"'))
        if theme == "light" and seed % 11 == 0:
            bx, by = x + w_ * .7, y + h_ * .32
            o.append(f'<g transform="translate({nf(bx)},{nf(by)})"><g class="bd" '
                     f'style="animation-delay:-{seed % 17 / 10:.1f}s">'
                     f'<path d="M0,0 q-3,-2.4 -4,0 q3,1 4,0 M0,0 q3,-2.4 4,0 q-3,1 -4,0" '
                     f'fill="{t["flower"][seed % 4]}" opacity=".9"/></g></g>')
        if theme == "dark" and seed % 4 == 0:
            for k in range(2):
                o.append(f'<circle class="t" style="animation-delay:-{(seed + k * 9) % 23 / 10}s" '
                         f'cx="{nf(x + w_ * (.25 + k * .35))}" cy="{nf(y + h_ * (.3 + k * .25))}" r="1" '
                         f'fill="{t["firefly"]}" opacity=".9"/>')
        if seed % 11 == 0:
            o.append(top_person(x + w_ * .2, y + h_ * .6, t["people"][seed % len(t["people"])], t,
                                10 + seed % 8, 2.8 + seed % 5 * .4, (seed % 17) / 10, dog=seed % 3 == 0))
        o.append('</g>')
        scatter.append("".join(o))

    # --- building roofs -------------------------------------------------------------------------
    def roof_body(n, seed, col, h, x, y, w_, h_):
        """A roof-like footprint: stepped inner terraces for skyscrapers, plus details."""
        o = [rect(x + min(3, h * .035), y + min(3, h * .04), w_, h_, "#00000026", ' rx="1.2"')]
        if h > 56:
            s1, s2 = min(w_, h_) * .09, min(w_, h_) * .17
            o.append(rect(x, y, w_, h_, mix(col, "#000000", .14), ' rx="1.1"'))
            o.append(rect(x + s1, y + s1, w_ - 2 * s1, h_ - 2 * s1, mix(col, "#ffffff", .12), ' rx=".9"'))
            o.append(rect(x + s2, y + s2, w_ - 2 * s2, h_ - 2 * s2, mix(col, "#ffffff", .26), ' rx=".7"'))
        else:
            o.append(rect(x, y, w_, h_, mix(col, "#ffffff", .14), f' rx="1.1" stroke="{mix(col, "#000000", .22)}" stroke-width=".6"'))
            o.append(rect(x + w_ * .14, y + h_ * .16, w_ * .72, h_ * .68, mix(col, "#ffffff", .3), ' rx=".7" opacity=".6"'))
        return "".join(o)

    def roof_extras(n, seed, h, col, x, y, w_, h_):
        out = []
        if seed % 7 == 0:  # roof garden
            out.append(rect(x + w_ * .2, y + h_ * .2, w_ * .6, h_ * .6, t["park"], ' rx=".8"'))
            out.append(top_tree(x + w_ * .5, y + h_ * .5, seed, t, 0, .45))
        elif seed % 6 == 1:  # solar
            out.append(rect(x + w_ * .18, y + h_ * .2, w_ * .64, h_ * .6, t["solar"], ' rx=".6"'))
            out.append(f'<path d="M{nf(x + w_ * .5)},{nf(y + h_ * .2)}v{nf(h_ * .6)} M{nf(x + w_ * .18)},{nf(y + h_ * .5)}h{nf(w_ * .64)}" '
                       f'stroke="#fff" stroke-opacity=".35" stroke-width=".45"/>')
        elif seed % 4 == 0 and h > 18:
            out.append(rect(x + w_ * .3, y + h_ * .3, w_ * .4, h_ * .4, mix(t["roof"], "#000000", .18), ' rx=".6"'))
            out.append(f'<circle class="sm" cx="{nf(x + w_ * .5)}" cy="{nf(y + h_ * .5)}" r="1.4" fill="#fff"/>')
        if seed % 9 == 0 and h > 12:
            cx0, cy0 = x + w_ * .74, y + h_ * .28
            out.append(f'<g transform="translate({nf(cx0)},{nf(cy0)})"><g class="rot" '
                       f'style="animation-duration:{2.6 + seed % 4 * .5:.1f}s">'
                       f'<path d="M0,0 L0,-4 M0,0 L3.5,2 M0,0 L-3.5,2" stroke="#f4f7f5" stroke-width=".9" '
                       f'stroke-linecap="round" fill="none"/><circle r=".8" fill="{mix(col, "#ffffff", .5)}"/></g></g>')
        if h > 13 and seed % 6 == 0:
            sc = t["people"][(seed >> 4) % len(t["people"])]
            out.append(f'<rect class="t" style="animation-delay:-{(seed >> 3) % 31 / 10:.1f}s" '
                       f'x="{nf(x + w_ * .08)}" y="{nf(y + h_ * .1)}" width="1.8" height="{nf(h_ * .5)}" '
                       f'fill="{sc}" opacity=".9" rx=".4"/>')
        if h > 15 and seed % 5 == 0:
            fx, fy = x + w_ * .16, y + h_ * .18
            out.append(f'<line x1="{nf(fx)}" y1="{nf(fy)}" x2="{nf(fx)}" y2="{nf(fy - 6)}" stroke="{mix(col, "#000000", .35)}" stroke-width=".8"/>'
                       f'<path class="g" d="M{nf(fx)},{nf(fy - 6)} q2,-1.2 4,0 v2.2 q-2,-1 -4,0 z" '
                       f'fill="{t["people"][(seed >> 7) % len(t["people"])]}"/>')
        return "".join(out)

    def roof_pool_top(x, y, w_, h_, seed):
        px, py, pw, ph = x + w_ * .2, y + h_ * .2, w_ * .6, h_ * .6
        o = [rect(px, py, pw, ph, "url(#pl)", f' rx="1.2" stroke="{t["pool_edge"]}" stroke-width=".7"'),
             f'<g class="w" style="animation-delay:-{seed % 17 / 10:.1f}s">'
             f'<line x1="{nf(px + pw * .18)}" y1="{nf(py + ph * .36)}" x2="{nf(px + pw * .82)}" '
             f'y2="{nf(py + ph * .36)}" stroke="#fff" stroke-opacity=".65" stroke-width=".7" stroke-linecap="round"/></g>',
             f'<g class="bo" style="animation-delay:-{seed % 13 / 10:.1f}s">'
             f'{top_ring(px + pw * .64, py + ph * .58, t["people"][seed % len(t["people"])])}'
             f'{top_duck(px + pw * .36, py + ph * .58, t, .68)}</g>']
        return "".join(o)

    delay_base = .15
    for m in merges:
        (u1, j1, d1, n1), (u2, j2, d2, n2) = m["a"], m["b"]
        horiz = m["horiz"]
        seed = seed_of(d1 + d2)
        u0, j0 = min(u1, u2), min(j1, j2)
        wcells, dcells = (2, 1) if horiz else (1, 2)
        x, y, w_, h_ = box(u0, j0, wcells, dcells)
        h1 = 4 + MAX_H * (n1 / peak) ** .62
        h2 = 4 + MAX_H * (n2 / peak) ** .62
        fog = (ROWS - 1 - j0) / ROWS * .12
        col = mix(t["levels"][min(5, int(6 * math.sqrt(max(n1, n2) / peak)))], t["fog"], fog)
        delay = delay_base + u0 / span * 2.2 + j0 * .04
        o = [f'<g class="f" style="animation-delay:{delay:.2f}s"><title>{n1}+{n2} on {d1} &amp; {d2}</title>']
        if m["style"] == "twins":
            o.append(rect(x + 1.5, y + 1.5, w_, h_, "#00000022", ' rx="1.2"'))
            o.append(rect(x, y, w_, h_, mix(col, "#000000", .16), ' rx="1.2"'))
            for (uc, jc, dc, nc), hh in (((u1, j1, d1, n1), h1), ((u2, j2, d2, n2), h2)):
                cx0, cy0, cw_, ch_ = box(uc, jc)
                cx0 += cw_ * .12; cy0 += ch_ * .12; cw_ *= .76; ch_ *= .76
                tc = mix(t["levels"][min(5, int(6 * math.sqrt(nc / peak)))], t["fog"], fog)
                o.append(roof_body(nc, seed_of(dc), tc, hh, cx0, cy0, cw_, ch_))
                o.append(roof_extras(nc, seed_of(dc), hh, tc, cx0, cy0, cw_, ch_))
            if min(h1, h2) > 10:
                if horiz:
                    o.append(rect(x + w_ * .42, y + h_ * .42, w_ * .16, h_ * .16, mix(t["win"], col, .35), ' rx=".5"'))
                else:
                    o.append(rect(x + w_ * .42, y + h_ * .42, w_ * .16, h_ * .16, mix(t["win"], col, .35), ' rx=".5"'))
        else:
            hmax = max(h1, h2)
            o.append(roof_body(max(n1, n2), seed, col, hmax, x, y, w_, h_))
            if m["style"] == "pool":
                o.append(roof_pool_top(x, y, w_, h_, seed))
            else:
                o.append(roof_extras(max(n1, n2), seed, hmax, col, x, y, w_, h_))
            if hmax > 50:
                o.append(f'<circle class="a" style="animation-delay:{(seed % 9) / 4:.2f}s" cx="{nf(x + w_ * .5)}" '
                         f'cy="{nf(y + h_ * .5)}" r="1.7" fill="#ff5a5a"/>')
        o.append('</g>')
        scatter.append("".join(o))

    for b in singles:
        u, j, d, n = b["u"], b["j"], b["d"], b["n"]
        seed = seed_of(d)
        f = (n / peak) ** .62
        hval = 4 + MAX_H * f
        fog = (ROWS - 1 - j) / ROWS * .12
        col = mix(t["levels"][min(5, int(6 * math.sqrt(n / peak)))], t["fog"], fog)
        x, y, w_, h_ = box(u, j)
        delay = delay_base + u / span * 2.2 + j * .04
        o = [f'<g class="f" style="animation-delay:{delay:.2f}s"><title>{n} on {d}</title>']
        o.append(roof_body(n, seed, col, hval, x, y, w_, h_))
        o.append(roof_extras(n, seed, hval, col, x, y, w_, h_))
        if n in towers or (hval > 56 and seed % 3 == 0):
            o.append(f'<circle class="a" style="animation-delay:{(towers.index(n) * .5 if n in towers else (seed % 9) / 4):.2f}s" '
                     f'cx="{nf(x + w_ * .5)}" cy="{nf(y + h_ * .5)}" r="{2 if n in towers else 1.4}" fill="#ff5a5a"/>')
        o.append('</g>')
        scatter.append("".join(o))

    # --- map plate, street grid, road and labels -------------------------------------------------
    plate = [f'<rect x="{nf(ox + 4)}" y="{nf(oy + 5)}" width="{nf(map_w)}" height="{nf(map_h)}" rx="5" fill="#000000" opacity=".16"/>',
             f'<rect x="{nf(ox - 3)}" y="{nf(oy - 3)}" width="{nf(map_w + 6)}" height="{nf(map_h + 6)}" rx="6" fill="{mix(t["edge"], "#000000", .2)}"/>',
             f'<rect x="{nf(ox)}" y="{nf(oy)}" width="{nf(map_w)}" height="{nf(map_h)}" rx="4" fill="{t["ground"][0]}"/>']
    grid = []
    for j in range(1, ROWS):
        gy = oy + j * CH
        grid.append(f"M{nf(ox)},{nf(gy)}H{nf(ox + map_w)}")
    for ci, (u, w) in enumerate(cols):
        gx = ox + (u + 1) * CW
        if gx < ox + map_w - .5:
            grid.append(f"M{nf(gx)},{nf(oy)}V{nf(oy + map_h)}")
    plate.append(f'<path d="{"".join(grid)}" stroke="{t["street"]}" stroke-width=".55" fill="none"/>')

    # month labels just above the map
    seen, months = set(), []
    for kind, u, w in items:
        if kind != "w":
            continue
        first = date.fromisoformat(w[0][0])
        key = (first.year, first.month)
        if key in seen:
            continue
        seen.add(key)
        months.append(f'<text x="{nf(ox + (u + .45) * CW)}" y="{nf(oy - 5)}" font-size="7.5" '
                      f'text-anchor="middle" fill="{t["muted"]}">{MONTHS[first.month - 1][:3]}</text>')

    # road below the map with top-down traffic
    road = [rect(ox - 3, road_y, map_w + 6, ROAD_H, t["asphalt"], ' rx="2"'),
            f'<line x1="{nf(ox)}" y1="{nf(road_y + ROAD_H / 2)}" x2="{nf(ox + map_w)}" y2="{nf(road_y + ROAD_H / 2)}" '
            f'stroke="#f5e9a8" stroke-opacity=".55" stroke-width=".8" stroke-dasharray="5 6"/>']
    palette = ["#e5484d", "#3e8ef7", "#f5b82e", "#eceff1", "#8e6cf0", "#2bb673", "#ff8a3d"]
    glass = "#9fd3ff" if theme == "dark" else "#d9f0ff"
    traffic = []
    for i in range(7 + (mood >> 9) % 3):
        h = zlib.crc32(b"car%d" % i)
        fwd = i % 2 == 0
        lane = road_y + (ROAD_H * .3 if fwd else ROAD_H * .72)
        sx = ox - 8 if fwd else ox + map_w + 8
        d = map_w + 24 if fwd else -(map_w + 24)
        flip = "" if fwd else " scale(-1,1)"
        traffic.append(f'<g transform="translate({nf(sx)},{nf(lane)})"><g class="c" '
                       f'style="--d:{nf(d)}px;animation-duration:{12 + h % 10}s;animation-delay:-{h % 100 / 10}s">'
                       f'<g transform="scale(.88){flip}">{top_car(palette[h % len(palette)], glass, theme)}</g></g></g>')
    road.append(f'<clipPath id="rd"><rect x="{nf(ox - 6)}" y="{nf(road_y - 2)}" width="{nf(map_w + 12)}" '
                f'height="{nf(ROAD_H + 4)}" rx="2"/></clipPath>'
                f'<g clip-path="url(#rd)">{"".join(traffic)}</g>')
    if theme == "dark":
        for i in range(4):
            h = zlib.crc32(b"lamp%d" % i)
            lx = ox + map_w * (.12 + i * .25)
            road.append(f'<circle class="t" style="animation-delay:-{h % 17 / 10:.1f}s" cx="{nf(lx)}" '
                        f'cy="{nf(road_y - 2)}" r="6" fill="{t["lamp"]}" opacity=".12"/>'
                        f'<circle cx="{nf(lx)}" cy="{nf(road_y - 2)}" r="1.4" fill="{t["lamp"]}"/>')
    for i in range(3 + (mood >> 11) % 2):
        h = zlib.crc32(b"walker%d" % i)
        fwd = i % 2 == 0
        wy = road_y - 2.5 if fwd else road_y + ROAD_H + 2.5
        ox_ = ox - 4 if fwd else ox + map_w + 4
        d = (map_w + 18) * (1 if fwd else -1)
        body = (f'<ellipse cx="0" cy=".5" rx="1.6" ry="1.05" fill="{t["people"][h % len(t["people"])]}"/>'
                f'<circle cx="0" cy="-.5" r="1.15" fill="#f2c9a0"/>'
                + ('<ellipse cx="3.4" cy=".2" rx="1.5" ry=".85" fill="#c08a55"/>' if h % 3 == 0 else ""))
        road.append(f'<g transform="translate({nf(ox_)},{nf(wy)})"><g class="c" '
                    f'style="--d:{nf(d)}px;animation-duration:{18 + h % 12}s;animation-delay:-{h % 190 / 10}s">'
                    f'{body}</g></g>')

    # --- assemble --------------------------------------------------------------------------------
    accent = t["levels"][3]
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="ct cd" '
        f'viewBox="0 0 {width:.0f} {height:.0f}" '
        f'font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif">',
        f'<title id="ct">{days[0][:4]}-{days[-1][:4]}: {s["total"]:,} contributions</title>',
        f'<desc id="cd">An eagle-eye top view of the contribution city: one roof per day, its colour '
        f'the contributions of that day, and one river per run of quiet weeks, {days[0]} to '
        f'{days[-1]}, {len(weeks)} weeks. {fact}</desc>',
        "<defs>", grad("sky", *t["sky"]), grad("wat", *t["water"]), grad("pnd", *t["pond"]),
        grad("pl", *t["pool"]),
        f'<radialGradient id="glow" cx=".72" cy=".7" r=".6"><stop offset="0" stop-color="{accent}" stop-opacity=".22"/>'
        f'<stop offset="1" stop-color="{accent}" stop-opacity="0"/></radialGradient>',
        "</defs>",
        "<style>"
        ".f{opacity:0;animation:fade .8s ease forwards}@keyframes fade{to{opacity:1}}"
        ".v{stroke-dasharray:4 9;animation:flow 2.4s linear infinite}@keyframes flow{to{stroke-dashoffset:-26}}"
        ".t{animation:tw 4s ease-in-out infinite}@keyframes tw{50%{opacity:.15}}"
        ".c{animation:drive linear infinite}@keyframes drive{from{transform:translateX(0)}to{transform:translateX(var(--d))}}"
        ".p{animation:stroll linear infinite alternate}@keyframes stroll{from{transform:translateX(0)}to{transform:translateX(var(--w,12px))}}"
        ".w{animation:slosh 2.8s ease-in-out infinite alternate}@keyframes slosh{from{transform:translateX(-1.8px)}to{transform:translateX(1.8px)}}"
        ".bo{animation:bob 1.9s ease-in-out infinite alternate}@keyframes bob{from{transform:translateY(0)}to{transform:translateY(-1.7px)}}"
        ".g{transform-box:fill-box;transform-origin:50% 50%;animation:sway 3.1s ease-in-out infinite alternate}"
        "@keyframes sway{from{transform:rotate(-4deg)}to{transform:rotate(4deg)}}"
        ".bd{animation:flap 1.1s ease-in-out infinite}@keyframes flap{50%{transform:scaleY(.45)}}"
        ".rot{transform-box:fill-box;transform-origin:50% 50%;animation:spin 3.2s linear infinite}"
        "@keyframes spin{to{transform:rotate(360deg)}}"
        ".sm{animation:puff 3.6s ease-out infinite}"
        "@keyframes puff{0%{opacity:0;transform:translate(0,2px) scale(.5)}30%{opacity:.45}100%{opacity:0;transform:translate(2px,-12px) scale(1.8)}}"
        ".a{animation:blink 1.6s steps(1) infinite}@keyframes blink{50%{opacity:.15}}"
        ".lb{transform-box:fill-box;transform-origin:0 50%;transform:scaleX(0);animation:load 2.7s cubic-bezier(.2,.75,.2,1) forwards}"
        "@keyframes load{0%{transform:scaleX(0);opacity:1}80%{opacity:1}100%{transform:scaleX(1);opacity:0}}"
        "@media (prefers-reduced-motion:reduce){.b,.f{animation:none!important}"
        ".b,.f{opacity:1!important;transform:none!important}.lb{animation:none!important;opacity:0!important}}</style>",
        '<rect width="100%" height="100%" rx="16" fill="url(#sky)"/>',
        '<rect width="100%" height="100%" rx="16" fill="url(#glow)"/>',
    ]
    month_name = f"{MONTHS[int(s['best_month'][5:]) - 1]} {s['best_month'][:4]}"
    streak = f"{s['streak']}-day streak" if s["streak"] else "no streak yet"
    out.append(f'<g><text x="{PAD_L}" y="46" font-size="28" font-weight="700" fill="{t["text"]}">{s["total"]:,}</text>'
               f'<text x="{PAD_L}" y="66" font-size="12" fill="{t["text"]}" opacity=".85">contributions, {days[0]} to {days[-1]}</text>'
               f'<text x="{PAD_L}" y="84" font-size="11" fill="{t["muted"]}">{s["active_days"]} active days · {streak} · busiest {month_name}</text></g>')
    out.append("".join(plate))
    out.extend(scatter)
    out.append("".join(months))
    out.append("".join(road))
    out.append(f'<text x="{PAD_L}" y="{height - 16:.0f}" font-size="11" fill="{t["muted"]}">'
               f'Each roof is one day, its colour the contributions that day; each river a run of quiet weeks, '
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
    svg = re.sub(r"(?<=[0-9])\.0(?![0-9])", "", "\n".join(out))
    if provenance:
        head = svg.index(">") + 1
        svg = svg[:head] + "\n<!-- " + provenance + " -->" + svg[head:]
    return svg
