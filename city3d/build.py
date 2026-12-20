"""Build the 3D contribution city page.

The decorated layout comes from `base_weeks.json`, a frozen snapshot that is
re-curated by hand at the end of each month. Days after the snapshot come from
`--live` and are appended plainly: a building on a day with contributions, a
flower bed on a day without.

    python3 city3d/build.py [--live weeks.json] [--today YYYY-MM-DD] [--out city3d/interactive.html]
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "scripts"))

from citykit import stats as city_stats, THEMES  # noqa: E402
from citykit.draw import plan_city, seed_of  # noqa: E402
from citykit.layout import FOOT, MAX_H, ROWS, river_width  # noqa: E402
from citykit.stats import MONTHS  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("--base", default=str(HERE / "base_weeks.json"))
ap.add_argument("--live", help="weeks JSON fetched from GitHub; days after the base snapshot are appended")
ap.add_argument("--today", help="last day to draw (default: today)")
ap.add_argument("--out", default=str(HERE / "interactive.html"))
args = ap.parse_args()

weeks = json.loads(Path(args.base).read_text(encoding="utf-8"))
live = json.loads(Path(args.live).read_text(encoding="utf-8")) if args.live else []
today = args.today or date.today().isoformat()
scene = plan_city(weeks)
peak = max(1, max(n for w in weeks for _, n in w))
s = city_stats(weeks)
days = [d for w in weeks for d, _ in w]
mood = seed_of(f"{s['total']}:{len(weeks)}:{days[0]}:{days[-1]}")

rivers = [{"u": u, "count": v, "width": river_width(v),
            "beach": (u < 0.5 and v >= 10)}
           for kind, u, v in scene["items"] if kind == "r"]
river_spans = [(r["u"], r["u"] + r["width"], r["count"]) for r in rivers]

def river_adjacent(u, j, orient):
    x0 = u
    x1 = u + (1 if orient == "v" else 3)
    for a, b, cnt in river_spans:
        if abs(b - x0) < 0.02:
            return ("w", cnt)
        if abs(a - x1) < 0.02:
            return ("e", cnt)
    return None

parks = []
for ci, ((u, w), daysmap) in enumerate(zip(scene["cols"], scene["col_days"])):
    for j in range(ROWS):
        if j in daysmap and daysmap[j][1] == 0 and (ci, j) not in scene["covered"]:
            d = daysmap[j][0]
            parks.append({"u": u, "j": j, "d": d, "seed": seed_of(d)})

# Straight runs of 3 quiet blocks: next to a river they become docks (one fishing spot, ports at the 5wk river).
from collections import defaultdict  # noqa: E402
empty = {(round(p["u"], 4), p["j"]): p for p in parks}
courts, dock_candidates = [], []
used_all, court_cells = set(), set()
by_u = defaultdict(dict)
for (u, j), p in empty.items():
    by_u[u][j] = p
for u, cells in sorted(by_u.items()):
    j = 0
    while j < ROWS - 2:
        if all((j + k) in cells for k in range(3)) and all((u, j + k) not in used_all for k in range(3)):
            sd = cells[j]["seed"] ^ 0x9E3779B9
            d0 = cells[j]["d"]
            adj = river_adjacent(u, j, "v")
            if adj:
                side, rcnt = adj
                dock_candidates.append({"u": u, "j": j, "d": d0, "orient": "v", "side": side,
                                        "seed": sd, "kind": "port" if rcnt == 5 else "fisher"})
                used_all.update((u, j + k) for k in range(3))
                j += 3
                continue
            if sd % 2 == 0:
                courts.append({"u": u, "j": j, "d": d0, "orient": "v", "seed": sd})
                court_cells.update((u, j + k) for k in range(3))
                used_all.update((u, j + k) for k in range(3))
                j += 3
                continue
        j += 1
us = sorted(by_u)
for j in range(ROWS):
    k = 0
    while k < len(us) - 2:
        u0 = us[k]
        if (abs(us[k + 2] - u0 - 2) < 1e-6 and all((us[k + m], j) in empty for m in range(3))
                and all((us[k + m], j) not in used_all for m in range(3))):
            sd = empty[(u0, j)]["seed"] ^ 0x85EBCA6B
            d0 = empty[(u0, j)]["d"]
            adj = river_adjacent(u0, j, "h")
            if adj:
                side, rcnt = adj
                dock_candidates.append({"u": u0, "j": j, "d": d0, "orient": "h", "side": side,
                                        "seed": sd, "kind": "port" if rcnt == 5 else "fisher"})
                used_all.update((us[k + m], j) for m in range(3))
                k += 3
                continue
            if sd % 2 == 0:
                courts.append({"u": u0, "j": j, "d": d0, "orient": "h", "seed": sd})
                court_cells.update((us[k + m], j) for m in range(3))
                used_all.update((us[k + m], j) for m in range(3))
                k += 3
                continue
        k += 1

ports = [d for d in dock_candidates if d["kind"] == "port"]
fishers = [d for d in dock_candidates if d["kind"] == "fisher"]
docks = ports + fishers[:1]
used = set(court_cells)
for d in docks:
    if d["orient"] == "v":
        used.update((d["u"], d["j"] + k) for k in range(3))
    else:
        used.update((round(d["u"] + k, 4), d["j"]) for k in range(3))
parks = [p for p in parks if (round(p["u"], 4), p["j"]) not in used]

# 2x2 quiet groups become proper square parks; leftover cells stay square gardens.
remaining = {(round(p["u"], 4), p["j"]): p for p in parks}
park_used, big_parks = set(), []
for (u, j) in sorted(remaining):
    if (u, j) in park_used:
        continue
    keys = [(u, j), (round(u + 1, 4), j), (u, j + 1), (round(u + 1, 4), j + 1)]
    if all(k in remaining for k in keys) and all(k not in park_used for k in keys):
        cells = [remaining[k] for k in keys]
        sd = seed_of("square:" + "".join(x["d"] for x in cells))
        big_parks.append({"u": u, "j": j, "w": 2, "d": 2, "seed": sd})
        park_used.update(keys)
parks = [remaining[k] for k in sorted(remaining) if k not in park_used]
for p in parks:
    p["w"] = 1
    p["d"] = 1
parks = parks + big_parks

# Pond blocks that touch along a side merge into one enclosed water body.
date_by_cell = {}
for (u, wk), dm in zip(scene["cols"], scene["col_days"]):
    for j, (d, n) in dm.items():
        date_by_cell[(round(u, 4), j)] = d

ponds = []
used_ponds = set()
lawns = []
extra_parks = []

def _add_park_cell(u, j):
    d = date_by_cell.get((round(u, 4), j))
    if d:
        extra_parks.append({"u": round(u, 4), "j": j, "d": d, "seed": seed_of(d), "w": 1, "d": 1})

for idx, (u, j, sd) in enumerate(scene["ponds"]):
    if idx in used_ponds:
        continue
    comp = [(u, j, sd)]
    used_ponds.add(idx)
    us_c = [pu for pu, _, _ in comp]
    js_c = [pj for _, pj, _ in comp]
    # May pool becomes a big picnic lawn (both May blocks join into one 2x4 lawn).
    if any(abs(pu - 13.3) < 0.02 for pu in us_c):
        if j == 2:
            lawns.append({"u": 13.3, "j": 2, "w": 2, "d": 4, "seed": comp[0][2],
                          "feature": "picnic_lawn"})
        continue
    # June pool at the top of the blank week becomes greenery.
    if len(comp) == 1 and abs(comp[0][0] - 17.55) < 0.02 and comp[0][1] == 0:
        for du in (0, 1):
            for dj in (0, 1):
                _add_park_cell(comp[0][0] + du, comp[0][1] + dj)
        continue
    # 10 June pool block becomes the big basketball court; 30 June block stays the square pool.
    if len(comp) == 1 and abs(comp[0][0] - 17.55) < 0.02 and comp[0][1] == 3:
        lawns.append({"u": 17.55, "j": 3, "w": 2, "d": 2, "seed": comp[0][2],
                      "feature": "basketball_big"})
        continue
    # August pool becomes two vertical strips: skateboards next to the river + veggie cultivation.
    if len(comp) == 1 and abs(comp[0][0] - 26.0) < 0.02 and comp[0][1] == 2:
        lawns.append({"u": 26.0, "j": 2, "w": 1, "d": 2, "seed": comp[0][2],
                      "feature": "skate_strip"})
        lawns.append({"u": 27.0, "j": 2, "w": 1, "d": 2, "seed": comp[0][2] + 17,
                      "feature": "veggie_strip"})
        continue
    ponds.append({
        "parts": [{"u": pu, "j": pj} for pu, pj, _ in comp],
        "seed": comp[0][2],
        "cx": sum(pu + 1 for pu, _, _ in comp) / len(comp),
        "cz": sum(pj + 1 for _, pj, _ in comp) / len(comp),
        "count": len(comp),
        "minU": min(us_c), "maxU": max(pu + 2 for pu in us_c),
        "minJ": min(js_c), "maxJ": max(pj + 2 for pj in js_c),
    })

parks = parks + extra_parks
# 5 Dec + 12 Dec merge into one 2-cell bike parking with two bikes.
parks = [p_ for p_ in parks if not ((abs(p_["u"] - 41.05) < 0.02 and p_["j"] == 6) or (abs(p_["u"] - 42.05) < 0.02 and p_["j"] == 6))]
lawns.append({"u": 41.05, "j": 6, "w": 2, "d": 1, "seed": seed_of("bikes"), "feature": "bike_parking"})

def _cell(u, j):
    for p_ in parks:
        if abs(p_["u"] - u) < 0.02 and p_["j"] == j:
            return p_
    return None

# Clear features in the June pool block so greenery surrounds the two pools.
blocked = set()
for p_ in parks:
    if p_.get("feature"):
        if 17.5 <= p_["u"] <= 21.6:
            p_.pop("feature", None)
            blocked.add((round(p_["u"], 4), p_["j"]))
# Specific requested blocks.
for u_, j_ in ((20.55, 4), (18.55, 5), (19.55, 4)):
    p_ = _cell(u_, j_)
    if p_:
        p_.pop("feature", None)
        blocked.add((round(p_["u"], 4), p_["j"]))
for u_, j_ in ((27.0, 4), (29.0, 4), (28.0, 3), (28.0, 5)):
    p_ = _cell(u_, j_)
    if p_:
        p_.pop("feature", None)
        p_["benches"] = 2
        blocked.add((round(p_["u"], 4), p_["j"]))
for u_, j_ in ((35.05, 2),):
    p_ = _cell(u_, j_)
    if p_:
        p_["feature"] = "garden"
        blocked.add((round(p_["u"], 4), p_["j"]))
p_ = _cell(37.05, 4)
if p_:
    p_["feature"] = "bench_garden"
    blocked.add((round(p_["u"], 4), p_["j"]))
# 11 Dec: a tree garden (the pergola moves elsewhere); 14 May stays a plain park.
for u_, j_ in ((42.05, 5), (14.3, 6)):
    p_ = _cell(u_, j_)
    if p_:
        p_.pop("feature", None)
        p_["tree"] = True
        blocked.add((round(p_["u"], 4), p_["j"]))

fixed = [((10.65, 6), "playground"), ((27.0, 0), "plaza"),
         ((31.05, 1), "parking"), ((32.05, 0), "mural"), ((41.05, 4), "flower_bed")]
for (u_, j_), feat in fixed:
    p_ = _cell(u_, j_)
    if p_:
        p_["feature"] = feat
        blocked.add((round(p_["u"], 4), p_["j"]))

# Remaining approved ideas, each once more, spread over free garden plots.
remaining_feats = ["market", "busstop", "dogpark", "cinema", "meadow", "orchard",
                   "boardwalk", "pergola", "nightmarket"]
candidates = []
for p_ in sorted(parks, key=lambda p_: (p_["u"], p_["j"])):
    if p_["w"] != 1 or p_.get("feature") or p_.get("benches"):
        continue
    key = (round(p_["u"], 4), p_["j"])
    if key in blocked:
        continue
    if 17.4 <= p_["u"] <= 21.6:
        continue
    candidates.append(p_)
if remaining_feats:
    n = len(remaining_feats)
    used_idx = set()
    for i, feat in enumerate(remaining_feats):
        if not candidates:
            break
        ideal = int(round(i * (len(candidates) - 1) / max(1, n - 1)))
        idx = ideal
        while idx in used_idx or idx >= len(candidates):
            idx -= 1
        if idx < 0:
            break
        used_idx.add(idx)
        candidates[idx]["feature"] = feat

parks = parks + lawns

merges = []
for m in scene["merges"]:
    u1, j1, d1, n1 = m["a"]
    u2, j2, d2, n2 = m["b"]
    merges.append({
        "u0": min(u1, u2), "j0": min(j1, j2), "horiz": m["horiz"], "style": "twins" if m["style"] == "twins" else "slab",
        "seed": seed_of(d1 + d2),
        "a": {"u": u1, "j": j1, "d": d1, "n": n1},
        "b": {"u": u2, "j": j2, "d": d2, "n": n2},
    })
singles = [{"u": b["u"], "j": b["j"], "d": b["d"], "n": b["n"], "seed": seed_of(b["d"])}
           for b in scene["singles"]]


def sunday(d: date) -> date:
    return d - timedelta(days=(d.weekday() + 1) % 7)


# Days after the snapshot: one column per week after the last base column, no decor.
span = scene["span"]
base_last = date.fromisoformat(days[-1])
last_item = scene["items"][-1]
extra = sorted((d, n) for w in live for d, n in w if days[-1] < d <= today)
col_of_week = {}
for d, n in extra:
    k = (sunday(date.fromisoformat(d)) - sunday(base_last)).days // 7
    if k == 0 and last_item[0] == "w":
        u = last_item[1]
    else:
        u = scene["span"] + k - (1 if last_item[0] == "w" else 0)
    u = round(u, 4)
    col_of_week.setdefault(k, u)
    j = (date.fromisoformat(d).weekday() + 1) % 7
    if n > 0:
        singles.append({"u": u, "j": j, "d": d, "n": n, "seed": seed_of(d)})
    else:
        parks.append({"u": u, "j": j, "w": 1, "d": 1, "seed": seed_of(d), "feature": "flower_bed"})
    span = max(span, u + 1)
peak = max([peak] + [n for _, n in extra])

all_weeks = [list(w) for w in weeks]
for d, n in extra:
    if all_weeks and sunday(date.fromisoformat(d)) == sunday(date.fromisoformat(all_weeks[-1][0][0])):
        all_weeks[-1].append([d, n])
    else:
        all_weeks.append([[d, n]])
s = city_stats(all_weeks)

# Left edge of the last three months, for the cropped views.
cutoff = (date.fromisoformat(today) - timedelta(days=91)).isoformat()
recent_u0 = next((u for (u, w) in scene["cols"] if w[-1][0] >= cutoff), None)
if recent_u0 is None:
    recent_u0 = min(col_of_week.values(), default=0.0)

data = {
    "span": span, "recentU0": recent_u0, "rows": ROWS, "foot": FOOT, "maxH": MAX_H, "peak": peak,
    "mood": mood, "towers": scene["towers"],
    "rivers": rivers,
    "ponds": ponds,
    "parks": parks, "courts": courts, "docks": docks, "singles": singles, "merges": merges,
    "themes": THEMES,
    "stats": {
        "total": s["total"], "first": s["first"], "last": s["last"], "weeks": s["weeks"],
        "active_days": s["active_days"], "streak": s["streak"], "streak_end": s["streak_end"],
        "best_month": s["best_month"], "best_month_count": s["best_month_count"],
        "best_month_label": f"{MONTHS[int(s['best_month'][5:]) - 1]} {s['best_month'][:4]}",
        "caption": s.get("caption", ""),
    },
}

HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
<title>Contribution City - 3D interactive preview</title>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: -apple-system, Segoe UI, Helvetica, Arial, sans-serif; background: #0c111a; color: #e8eef5; }
  header { max-width: 1400px; margin: 0 auto; padding: 18px 20px 8px; display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }
  h1 { font-size: 17px; margin: 0 auto 0 0; font-weight: 650; letter-spacing: .2px; }
  .group { display: inline-flex; gap: 6px; align-items: center; background: #151d2b; border: 1px solid #263449; padding: 4px; border-radius: 10px; }
  button { font: inherit; font-size: 13px; color: #dbe6f3; background: #1c283a; border: 1px solid transparent; border-radius: 7px; padding: 7px 11px; cursor: pointer; transition: background .15s; }
  button:hover { background: #26374f; }
  button:focus-visible, input:focus-visible { outline: 2px solid #5aa7ff; outline-offset: 2px; }
  button.active { background: #2f6fed; color: white; }
  label { font-size: 12px; color: #9db0c6; display: inline-flex; align-items: center; gap: 7px; padding: 0 5px; }
  input[type=range] { accent-color: #5aa7ff; width: 110px; }
  main { max-width: 1400px; margin: 0 auto; padding: 8px 20px 24px; }
  .viewport { position: relative; overflow: hidden; border-radius: 18px; background: #070b11; box-shadow: 0 18px 50px rgba(0,0,0,.45); border: 1px solid #1c2637; touch-action: none; cursor: grab; height: min(50vh, 420px); min-height: 320px; }
  .viewport.dragging { cursor: grabbing; }
  #canvas-wrap { position: absolute; inset: 0; }
  #canvas-wrap canvas { display: block; width: 100%; height: 100%; }
  .overlay { position: absolute; pointer-events: none; z-index: 2; }
  .stats { left: 22px; top: 18px; }
  .stats .total { font-size: 28px; font-weight: 700; line-height: 1.05; }
  .stats .line { font-size: 12px; margin-top: 4px; opacity: .86; }
  .stats .muted { font-size: 11px; opacity: .68; margin-top: 2px; }
  .legend { right: 18px; bottom: 16px; display: flex; align-items: center; gap: 6px; font-size: 10px; opacity: .82; }
  .legend i { display: inline-block; width: 11px; height: 11px; border-radius: 2px; }
  .cue { position: absolute; right: 14px; top: 14px; z-index: 2; font-size: 12px; color: #eef5ff; background: #0e1724cc; border: 1px solid #334a68; padding: 5px 9px; border-radius: 99px; pointer-events: none; transition: opacity .35s; }
  .cue.hide { opacity: 0; }
  .pan-bar { position: absolute; left: 50%; bottom: 12px; transform: translateX(-50%); z-index: 3; display: none; gap: 10px; align-items: center; background: #0e1724d9; border: 1px solid #334a68; border-radius: 999px; padding: 6px 16px; font-size: 11px; color: #dbe8f7; box-shadow: 0 6px 18px rgba(0,0,0,.35); }
  .pan-bar.show { display: flex; }
  .pan-bar input[type=range] { width: 220px; accent-color: #5aa7ff; }
  .pan-bar span { color: #9db0c6; font-size: 12px; }
  .zoom-side { position: absolute; right: 12px; top: 50%; transform: translateY(-50%); z-index: 3; display: flex; flex-direction: column; align-items: center; gap: 4px; background: #0e1724d9; border: 1px solid #334a68; border-radius: 999px; padding: 8px 5px; color: #c9d9ec; font-size: 15px; line-height: 1; user-select: none; }
  .zoom-side .vwrap { position: relative; width: 22px; height: 132px; }
  .zoom-side input[type=range] { position: absolute; left: 50%; top: 50%; width: 132px; margin: 0; transform: translate(-50%, -50%) rotate(-90deg); accent-color: #5aa7ff; }
  .zoom-side .zlab { font-size: 9px; letter-spacing: .04em; color: #8fa5bd; writing-mode: vertical-rl; transform: rotate(180deg); }
  .tip { position: fixed; z-index: 20; pointer-events: none; background: #0e1724ee; border: 1px solid #334a68; color: #eef5ff; padding: 7px 10px; border-radius: 8px; font-size: 12px; line-height: 1.4; opacity: 0; transform: translateY(4px); transition: opacity .12s, transform .12s; max-width: 280px; box-shadow: 0 8px 24px rgba(0,0,0,.4); }
  .tip.show { opacity: 1; transform: translateY(0); }
  .hint { display: flex; flex-wrap: wrap; gap: 16px; font-size: 12px; color: #8397ad; padding: 10px 4px 0; }
  .hint kbd { background: #172233; border: 1px solid #2b3c55; border-radius: 5px; padding: 1px 5px; font: inherit; font-size: 11px; color: #c7d7e8; }
  .badge { font-size: 11px; color: #8aa1ba; background: #131c2a; border: 1px solid #243247; padding: 4px 8px; border-radius: 99px; }
  body.shot header, body.shot .hint, body.shot .overlay, body.shot .cue, body.shot .pan-bar, body.shot .zoom-side { display: none !important; }
  body.shot main { max-width: none; padding: 0; }
  body.shot .viewport { position: fixed; inset: 0; height: 100vh; min-height: 0; border: 0; border-radius: 0; box-shadow: none; }
  .fail { position: absolute; inset: 0; display: none; align-items: center; justify-content: center; color: #ffb4b4; font-size: 14px; padding: 24px; text-align: center; }
</style>
</head>
<body>
<header>
  <h1>Contribution City</h1>
  <span class="badge" id="status">loading</span>
  <div class="group" role="group" aria-label="Theme">
    <button id="lightBtn" class="active" aria-pressed="true">Light - day</button>
    <button id="darkBtn" aria-pressed="false">Dark - night</button>
  </div>
  <div class="group">
    <button id="resetView">Reset view</button>
  </div>
  <div class="group">
    <button id="pauseBtn" aria-pressed="false">Pause</button>
    <button id="replayBtn">Replay</button>
  </div>
  <div class="group">
    <label for="speed">Speed <input id="speed" type="range" min="0.2" max="3" step="0.1" value="1"> <span id="speedVal">1.0x</span></label>
  </div>
  <div class="group">
    <button id="zoomOut" aria-label="Zoom out">-</button>
    <button id="zoomIn" aria-label="Zoom in">+</button>
  </div>
</header>
<main>
  <div class="viewport" id="viewport">
    <div id="canvas-wrap"></div>
    <div class="overlay stats" id="statsOverlay"></div>
    <div class="overlay legend" id="legendOverlay"></div>
    <div class="cue" id="cue">Drag to orbit the 3D city - up/down tilts to top view, left/right turns the plane</div>
    <div class="pan-bar" id="panBar">
      <span>&lt;</span>
      <input id="panRange" type="range" min="-1" max="1" step="0.01" value="0" aria-label="Slide city left or right">
      <span>&gt;</span>
    </div>
    <div class="zoom-side" id="zoomSide" aria-label="Zoom">
      <span>+</span>
      <div class="vwrap"><input id="zoomSideRange" type="range" min="0.6" max="3" step="0.05" value="1" aria-label="Zoom level"></div>
      <span>-</span>
      <span class="zlab">Zoom</span>
    </div>
    <div class="fail" id="fail">WebGL is not available in this browser.</div>
  </div>
  <div class="hint">
    <span><kbd>drag up/down</kbd> orbit X-axis, full top view near 90 deg</span>
    <span><kbd>drag left/right</kbd> orbit around the city, far/near swap</span>
    <span><kbd>pinch</kbd> or right slider zoom</span>
    <span><kbd>hover</kbd> a building for its day</span>
    <span><kbd>click</kbd> to pin</span>
    <span><kbd>double-click</kbd> reset</span>
  </div>
</main>
<div class="tip" id="tip" role="tooltip"></div>
<script id="city-data" type="application/json">__DATA__</script>
<script src="three.min.js"></script>
<script>
const DATA = JSON.parse(document.getElementById('city-data').textContent);
const S = DATA.stats;
const viewport = document.getElementById('viewport');
const wrap = document.getElementById('canvas-wrap');
const tip = document.getElementById('tip');
const statusEl = document.getElementById('status');
const cueEl = document.getElementById('cue');
const statsOverlay = document.getElementById('statsOverlay');
const legendOverlay = document.getElementById('legendOverlay');
const panBar = document.getElementById('panBar');
const panEl = document.getElementById('panRange');
const zoomSide = document.getElementById('zoomSide');
const zoomSideRange = document.getElementById('zoomSideRange');

const Q = new URLSearchParams(location.search);
// Fixed-camera still for the README: ?shot=1&theme=light|dark&view=iso|top&range=full|3m
const SHOT = Q.has('shot') ? { view: Q.get('view') || 'iso', range: Q.get('range') || 'full' } : null;
let theme = Q.get('theme') === 'dark' ? 'dark' : 'light';
let focusX = null;
const style = 'classic';
let paused = false, speed = 1, simTime = 0;
let az = 0, el = 0.62, radius = 34, baseRadius = 34;
let pan = 0, panTarget = 0;
let tween = null;
let pinned = null, hovered = null, dragging = false, moved = false, start = null;
let pointers = new Map(), pinch = null;
let renderer, scene, camera, raycaster, pointer = { x: 0, y: 0 };
let hits = [], anim = { bob: [], flow: [], cars: [], drift: [], spin: [], walkers: [], blink: [] };
let buildingGroups = [];
let cropPoints = [];
let colors;

const HS = 0.06;
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
const hex = (c) => parseInt(c.replace('#', ''), 16);

function hpx(n) { return 4 + DATA.maxH * Math.pow(n / DATA.peak, 0.62); }
function levelColor(n) {
  const lvl = Math.min(5, Math.floor(6 * Math.sqrt(n / DATA.peak)));
  return DATA.themes[theme].levels[lvl];
}

function initRenderer() {
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true });
  } catch (e) {
    document.getElementById('fail').style.display = 'flex';
    return false;
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  wrap.appendChild(renderer.domElement);
  camera = new THREE.PerspectiveCamera(38, 1.8, 0.1, 500);
  raycaster = new THREE.Raycaster();
  resize();
  window.addEventListener('resize', resize);
  return true;
}

function resize() {
  const w = viewport.clientWidth || 1;
  const h = viewport.clientHeight || 1;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}

function mat(color, opts) {
  const base = Object.assign({ color: hex(color) }, opts || {});
  if (style === 'lego') return new THREE.MeshPhongMaterial(Object.assign({ shininess: 85, specular: 0x555555 }, base));
  return new THREE.MeshLambertMaterial(base);
}
function addStuds(group, w, d, x, y, z, material) {
  if (style !== 'lego') return;
  const nx = Math.max(1, Math.round(w / 0.26));
  const nz = Math.max(1, Math.round(d / 0.26));
  for (let i = 0; i < nx; i++) for (let k = 0; k < nz; k++) {
    const m = new THREE.Mesh(new THREE.CylinderGeometry(0.052, 0.052, 0.055, 10), material);
    m.position.set(x - w / 2 + (i + 0.5) * w / nx, y + 0.028, z - d / 2 + (k + 0.5) * d / nz);
    m.castShadow = false;
    group.add(m);
  }
}
function makePerson(color) {
  const g = new THREE.Group();
  const pants = mat(style === 'lego' ? '#2b3f66' : '#303844');
  box(g, 0.07, 0.16, 0.085, -0.045, 0.02, 0, pants);
  box(g, 0.07, 0.16, 0.085, 0.045, 0.02, 0, pants);
  box(g, 0.18, 0.19, 0.115, 0, 0.18, 0, mat(color));
  box(g, 0.06, 0.18, 0.075, -0.12, 0.185, 0, mat(mixHex(color, '#000000', 0.16)));
  box(g, 0.06, 0.18, 0.075, 0.12, 0.185, 0, mat(mixHex(color, '#000000', 0.16)));
  box(g, 0.145, 0.145, 0.145, 0, 0.375, 0, mat(style === 'lego' ? '#ffd400' : '#f2c9a0'));
  box(g, 0.03, 0.035, 0.01, 0.08, 0.45, 0.04, mat('#202630'));
  box(g, 0.03, 0.035, 0.01, 0.08, 0.45, -0.04, mat('#202630'));
  box(g, 0.15, 0.045, 0.15, -0.005, 0.515, 0, mat(style === 'lego' ? '#4b3524' : '#3b2e25'));
  if (style === 'lego') {
    const stud = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, 0.045, 10), mat(mixHex(color, '#ffffff', 0.25)));
    stud.position.set(0, 0.585, 0);
    g.add(stud);
  }
  return g;
}
let texCache = {};
function studTexture(base, dot, rx, ry) {
  const cv = document.createElement('canvas');
  cv.width = 64; cv.height = 64;
  const ctx = cv.getContext('2d');
  ctx.fillStyle = base;
  ctx.fillRect(0, 0, 64, 64);
  ctx.fillStyle = dot;
  for (const [cx, cy] of [[16, 16], [48, 16], [16, 48], [48, 48]]) {
    ctx.beginPath(); ctx.arc(cx, cy, 7, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.arc(cx, cy, 4.2, 0, Math.PI * 2); ctx.fillStyle = base; ctx.fill();
    ctx.fillStyle = dot;
  }
  const tex = new THREE.CanvasTexture(cv);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(Math.max(1, Math.round(rx)), Math.max(1, Math.round(ry)));
  return tex;
}
function surfaceMat(color, rx, ry) {
  if (style !== 'lego') return mat(color);
  const key = color + '|' + Math.round(rx) + '|' + Math.round(ry);
  if (!texCache[key]) {
    texCache[key] = new THREE.MeshPhongMaterial({
      map: studTexture(color, mixHex(color, '#000000', 0.16), rx, ry), shininess: 60, specular: 0x444444 });
  }
  return texCache[key];
}
function box(group, w, h, d, x, y, z, material) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), material);
  m.position.set(x, y + h / 2, z);
  m.castShadow = true;
  m.receiveShadow = true;
  group.add(m);
  return m;
}
function flat(group, w, d, x, y, z, material) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, 0.04, d), material);
  m.position.set(x, y, z);
  m.receiveShadow = true;
  group.add(m);
  return m;
}
function sphere(group, r, x, y, z, material, sx, sy, sz) {
  const m = new THREE.Mesh(new THREE.SphereGeometry(r, 16, 12), material);
  m.position.set(x, y, z);
  if (sx) m.scale.set(sx, sy, sz);
  m.castShadow = true;
  group.add(m);
  return m;
}
function cylinder(group, r1, r2, h, x, y, z, material, seg) {
  const m = new THREE.Mesh(new THREE.CylinderGeometry(r1, r2, h, seg || 10), material);
  m.position.set(x, y + h / 2, z);
  m.castShadow = true;
  group.add(m);
  return m;
}

function makeDuck(scale) {
  const g = new THREE.Group();
  const yellow = mat('#ffd84d');
  if (style === 'lego') {
    box(g, 0.32, 0.16, 0.2, 0, 0.03, 0, yellow);
    box(g, 0.16, 0.16, 0.16, 0.16, 0.17, 0, yellow);
    box(g, 0.11, 0.05, 0.075, 0.29, 0.21, 0, mat('#f08a24'));
    box(g, 0.025, 0.045, 0.025, 0.28, 0.27, 0.07, mat('#1d242b'));
    box(g, 0.025, 0.045, 0.025, 0.28, 0.27, -0.07, mat('#1d242b'));
    const stud = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, 0.045, 10), yellow);
    stud.position.set(0.16, 0.375, 0);
    g.add(stud);
    g.scale.setScalar(scale || 1);
    return g;
  }
  const body = sphere(g, 0.2, 0, 0.08, 0, yellow, 1.5, 0.85, 1.05);
  const head = sphere(g, 0.11, 0.22, 0.23, 0, yellow);
  const beak = box(g, 0.12, 0.05, 0.07, 0.34, 0.2, 0, mat('#f08a24'));
  const eye = sphere(g, 0.025, 0.27, 0.26, 0.08, new THREE.MeshBasicMaterial({ color: 0x111111 }));
  g.scale.setScalar(scale || 1);
  return g;
}
function makeRing(color) {
  const g = new THREE.Group();
  const m = style === 'lego'
    ? new THREE.Mesh(new THREE.TorusGeometry(0.17, 0.065, 4, 8), mat(color))
    : new THREE.Mesh(new THREE.TorusGeometry(0.17, 0.065, 8, 18), mat(color));
  m.rotation.x = Math.PI / 2;
  m.position.y = 0.08;
  g.add(m);
  return g;
}
function makeBoat(themeColors, sailColor) {
  const g = new THREE.Group();
  if (style === 'lego') {
    box(g, 0.72, 0.13, 0.28, 0, 0, 0, mat(themeColors.boat));
    box(g, 0.07, 0.56, 0.07, 0, 0.13, 0, mat(themeColors.trunk));
    box(g, 0.36, 0.36, 0.04, 0.18, 0.34, 0, mat(sailColor));
    const stud = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.04, 10), mat(mixHex(sailColor, '#ffffff', 0.25)));
    stud.position.set(0, 0.71, 0);
    g.add(stud);
    if (theme === 'dark') box(g, 0.1, 0.1, 0.1, 0, 0.16, 0.17, new THREE.MeshBasicMaterial({ color: hex(themeColors.lamp) }));
    return g;
  }
  const hull = box(g, 0.7, 0.11, 0.26, 0, 0, 0, mat(themeColors.boat));
  const mast = cylinder(g, 0.025, 0.025, 0.62, 0, 0.1, 0, mat(themeColors.trunk), 6);
  const sail = new THREE.Mesh(new THREE.ConeGeometry(0.28, 0.5, 3), mat(sailColor));
  sail.position.set(0.03, 0.46, 0);
  sail.rotation.y = Math.PI / 6;
  g.add(sail);
  if (theme === 'dark') sphere(g, 0.07, 0, 0.12, 0.16, new THREE.MeshBasicMaterial({ color: hex(themeColors.lamp) }));
  return g;
}

function makeTree(seed, parkColor) {
  const g = new THREE.Group();
  const c = DATA.themes[theme];
  if (style === 'lego') {
    box(g, 0.11, 0.3 + seed % 3 * 0.04, 0.11, 0, 0, 0, mat(c.trunk));
    const leafMat = mat(c.leaf);
    const levels = 2 + seed % 2;
    for (let k = 0; k < levels; k++) {
      const rad = 0.32 - k * 0.075;
      const m = new THREE.Mesh(new THREE.CylinderGeometry(rad, rad, 0.16, 10), leafMat);
      m.position.y = 0.42 + k * 0.15;
      m.castShadow = true;
      g.add(m);
      const stud = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, 0.045, 10), leafMat);
      stud.position.y = 0.42 + k * 0.15 + 0.105;
      g.add(stud);
    }
    return g;
  }
  cylinder(g, 0.045, 0.06, 0.34 + seed % 3 * 0.05, 0, 0, 0, mat(c.trunk), 6);
  if (seed % 4 === 0) {
    const m = new THREE.Mesh(new THREE.ConeGeometry(0.26 + seed % 3 * 0.03, 0.7 + seed % 3 * 0.08, 8), mat(c.leaf));
    m.position.y = 0.72;
    m.castShadow = true;
    g.add(m);
  } else {
    const m = sphere(g, 0.23 + seed % 3 * 0.035, 0, 0.58 + seed % 3 * 0.04, 0, mat(c.leaf), 1, 0.9, 1);
  }
  return g;
}

function addBuildingInfo(group, info) {
  group.userData.info = info;
  group.traverse(o => { if (o.isMesh) { o.userData.root = group; hits.push(o); } });
  buildingGroups.push(group);
}
function addHover(group, info) {
  group.userData.info = info;
  group.traverse(o => { if (o.isMesh) { o.userData.root = group; hits.push(o); } });
}

function makeTextTexture(num, light) {
  const cv = document.createElement('canvas');
  cv.width = 256; cv.height = 220;
  const ctx = cv.getContext('2d');
  ctx.clearRect(0, 0, 256, 220);
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.lineJoin = 'round';
  ctx.lineWidth = 10;
  ctx.strokeStyle = light ? 'rgba(244, 250, 255, 0.78)' : 'rgba(215, 236, 255, 0.42)';
  ctx.fillStyle = '#175185';
  ctx.font = '800 150px -apple-system, Segoe UI, Helvetica, Arial, sans-serif';
  ctx.strokeText(String(num), 128, 82);
  ctx.fillText(String(num), 128, 82);
  ctx.font = '800 72px -apple-system, Segoe UI, Helvetica, Arial, sans-serif';
  ctx.strokeText('wk', 128, 176);
  ctx.fillText('wk', 128, 176);
  const tex = new THREE.CanvasTexture(cv);
  tex.anisotropy = 4;
  return tex;
}

function makeGroundPool(group, cx, cz, w, d, seed) {
  const c = DATA.themes[theme];
  flat(group, w, d, cx, 0.03, cz, mat(c.boat));
  flat(group, w * 0.86, d * 0.84, cx, 0.06, cz, surfaceMat(c.pool[0], 3, 2));
  flat(group, w * 0.72, 0.035, cx, 0.085, cz, new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.5 }));
  const duck = makeDuck(0.62);
  duck.position.set(cx - w * 0.12, 0.09, cz + d * 0.04);
  group.add(duck);
  anim.bob.push({ obj: duck, base: duck.position.y, phase: seed % 7 });
  const ring = makeRing(c.people[Math.abs(Math.floor(seed)) % c.people.length]);
  ring.position.set(cx + w * 0.16, 0.08, cz - d * 0.02);
  group.add(ring);
  anim.bob.push({ obj: ring, base: ring.position.y, phase: (seed % 9) / 2 });
}

function buildSingle(b) {
  const c = DATA.themes[theme];
  const g = new THREE.Group();
  const col = levelColor(b.n);
  const material = mat(col);
  const hp = hpx(b.n);
  const h = hp * HS;
  const cx = b.u + 0.5, cz = b.j + 0.5;
  const fw = DATA.foot * 0.92, fd = DATA.foot * 0.92;
  if (hp > 56) {
    const baseH = h * 0.48;
    box(g, fw, baseH, fd, cx, 0.02, cz, material);
    const m2 = mat(mixHex(col, '#ffffff', 0.08));
    const w2 = fw * 0.78, d2 = fd * 0.78, midH = h * 0.3;
    box(g, w2, midH, d2, cx, 0.02 + baseH, cz, m2);
    const m3 = mat(mixHex(col, '#ffffff', 0.16));
    const w3 = fw * 0.58, d3 = fd * 0.58, topH = h - baseH - midH;
    box(g, w3, topH, d3, cx, 0.02 + baseH + midH, cz, m3);
    addStuds(g, w3, d3, cx, 0.02 + h, cz, m3);
  } else {
    box(g, fw, h, fd, cx, 0.02, cz, material);
    addStuds(g, fw, fd, cx, 0.02 + h, cz, material);
    const top = 0.02 + h;
    if (b.seed % 7 === 0) {
      flat(g, fw * 0.56, fd * 0.48, cx, top + 0.02, cz, mat(mixHex(c.roof, '#ffffff', 0.32)));
    } else if (b.seed % 6 === 1) {
      flat(g, fw * 0.58, fd * 0.5, cx, top + 0.02, cz, mat(mixHex(c.roof, '#000000', 0.12)));
    } else if (b.seed % 4 === 0 && hp > 18) {
      box(g, fw * 0.34, 0.22, fd * 0.34, cx + fw * 0.1, top, cz - fd * 0.08, mat(mixHex(c.roof, '#ffffff', 0.18)));
    }
  }
  addBuildingInfo(g, b.n + ' on ' + b.d);
  return g;
}

function buildMerged(m) {
  const c = DATA.themes[theme];
  const g = new THREE.Group();
  const a = m.a, b = m.b;
  const colA = levelColor(a.n), colB = levelColor(b.n);
  const ha = hpx(a.n) * HS, hb = hpx(b.n) * HS;
  const horiz = m.horiz;
  const cx = m.u0 + (horiz ? 1 : 0.5);
  const cz = m.j0 + (horiz ? 0.5 : 1);
  const fw = horiz ? 2 * DATA.foot * 0.98 : DATA.foot * 0.92;
  const fd = horiz ? DATA.foot * 0.92 : 2 * DATA.foot * 0.98;
  if (m.style === 'twins') {
    const hp = Math.max(0.32, Math.min(ha, hb) * (0.36 + (m.seed % 3) * 0.05));
    const matP = mat(mixHex(colA, colB, 0.35));
    box(g, fw, hp, fd, cx, 0.02, cz, matP);
    const cells = [[a, ha, colA], [b, hb, colB]];
    for (const [cell, hh, cc] of cells) {
      if (hh <= hp + 0.08) continue;
      const tx = cell.u + 0.5, tz = cell.j + 0.5;
      box(g, 0.64, hh - hp, 0.64, tx, 0.02 + hp, tz, mat(cc));
    }
    if (Math.min(ha, hb) > hp + 0.35) {
      const bh = hp + (Math.min(ha, hb) - hp) * 0.6;
      if (horiz) box(g, 0.35, 0.1, 0.16, cx, bh, cz, mat(c.win));
      else box(g, 0.16, 0.1, 0.35, cx, bh, cz, mat(c.win));
    }
  } else {
    const h = Math.max(ha, hb);
    const material = mat(mixHex(colA, colB, 0.15));
    let bw = fw, bd = fd, bcx = cx, bcz = cz;
    if (m.style === 'pool') {
      if (horiz) {
        bd = fd * 0.48; bcz = cz - fd * 0.24;
        makeGroundPool(g, cx, cz + fd * 0.29, fw * 0.88, fd * 0.34, m.seed);
      } else {
        bw = fw * 0.48; bcx = cx - fw * 0.24;
        makeGroundPool(g, cx + fw * 0.29, cz, fw * 0.34, fd * 0.88, m.seed);
      }
    }
    if (Math.max(hpx(a.n), hpx(b.n)) > 56) {
      const bh = h * 0.5;
      box(g, bw, bh, bd, bcx, 0.02, bcz, material);
      const w2 = bw * 0.8, d2 = bd * 0.8;
      box(g, w2, h * 0.3, d2, bcx, 0.02 + bh, bcz, mat(mixHex(mixHex(colA, colB, 0.15), '#ffffff', 0.1)));
      const topY = 0.02 + bh + h * 0.3;
      const w3 = bw * 0.62, d3 = bd * 0.62;
      const m3 = mat(mixHex(mixHex(colA, colB, 0.15), '#ffffff', 0.2));
      box(g, w3, h * 0.2, d3, bcx, topY, bcz, m3);
      addStuds(g, w3, d3, bcx, topY + h * 0.2, bcz, m3);
    } else {
      box(g, bw, h, bd, bcx, 0.02, bcz, material);
      addStuds(g, bw, bd, bcx, 0.02 + h, bcz, material);
      if (m.style !== 'pool' && m.seed % 4 === 0) {
        box(g, Math.min(0.45, bw * 0.3), 0.2, Math.min(0.45, bd * 0.3), bcx, 0.02 + h, bcz,
            mat(mixHex(c.roof, '#ffffff', 0.2)));
      }
    }
  }
  addBuildingInfo(g, a.n + '+' + b.n + ' on ' + a.d + ' & ' + b.d);
  return g;
}

function mixHex(a, b, f) {
  const ca = new THREE.Color(hex(a)), cb = new THREE.Color(hex(b));
  return '#' + ca.lerp(cb, f).getHexString();
}

function buildFeature(kind, pg, cx, cz, seed, p, spanW, spanD) {
  const c = DATA.themes[theme];
  const y = 0.06;
  const col = (i) => c.people[(seed + i) % c.people.length];
  const B = (w, h, d, dx, dy, dz, cc) => box(pg, w, h, d, cx + dx, y + dy, cz + dz, mat(cc));
  const F = (w, d, dx, dy, dz, cc) => flat(pg, w, d, cx + dx, y + dy, cz + dz, mat(cc));
  const S = (r, dx, dy, dz, cc) => sphere(pg, r, cx + dx, y + dy, cz + dz, mat(cc));
  const C = (r1, r2, h, dx, dy, dz, cc) => cylinder(pg, r1, r2, h, cx + dx, y + dy, cz + dz, mat(cc), 8);
  const tinyTree = (dx, dz, sc, sd) => {
    const tr = makeTree(seed + sd, c.park);
    tr.scale.setScalar(sc);
    tr.position.set(cx + dx, y, cz + dz);
    pg.add(tr);
  };
  if (kind === 'picnic_lawn') {
    const rows = 3, cols = 2;
    for (let r = 0; r < rows; r++) for (let k = 0; k < cols; k++) {
      const dx = (k ? 0.32 : -0.32);
      const dz = -spanD * 0.29 + r * (spanD * 0.58 / (rows - 1));
      B(0.3, 0.055, 0.16, dx, 0.18, dz, '#f2e6cf');
      B(0.05, 0.18, 0.05, dx, 0.0, dz, '#8a6a45');
      B(0.28, 0.04, 0.065, dx, 0.1, dz - 0.14, '#8a5a33');
      B(0.28, 0.04, 0.065, dx, 0.1, dz + 0.14, '#8a5a33');
      C(0.016, 0.018, 0.8, dx, 0.06, dz, '#d9d2c2');
      const umb = new THREE.Mesh(new THREE.ConeGeometry(0.17, 0.11, 8), mat(col(r + k)));
      umb.position.set(cx + dx, y + 0.9, cz + dz);
      umb.castShadow = true;
      pg.add(umb);
    }
    const cloth = [col(2), col(4), col(5)];
    for (let k = 0; k < 3; k++) F(0.2, 0.18, k % 2 ? 0.0 : 0.04, 0.035, -0.95 + k * 0.95, cloth[k]);
    for (let k = 0; k < 3; k++) {
      const pp = makePerson(col(k + 1));
      pp.scale.setScalar(0.62);
      pp.position.set(cx + (k % 2 ? 0.4 : -0.36), y, cz - 1.0 + k * 1.0);
      pg.add(pp);
    }
    return;
  }
  if (kind === 'flower_bed') {
    const bw = spanW * 0.82, bd = spanD * 0.7;
    F(bw, bd, 0, 0.012, 0, '#7a5a38');
    const edge = '#d9d2c2';
    F(bw, 0.035, 0, 0.03, -bd / 2, edge);
    F(bw, 0.035, 0, 0.03, bd / 2, edge);
    F(0.035, bd, -bw / 2, 0.03, 0, edge);
    F(0.035, bd, bw / 2, 0.03, 0, edge);
    for (let r = 0; r < 3; r++) for (let k = 0; k < 4; k++) {
      const dx = -bw * 0.32 + k * bw * 0.64 / 3;
      const dz = -bd * 0.28 + r * bd * 0.56 / 2;
      const cc = c.flower[(seed + r * 2 + k) % c.flower.length];
      if ((r + k) % 2 === 0) {
        S(0.045, dx, 0.055, dz, cc);
        S(0.035, dx + 0.045, 0.065, dz - 0.04, cc);
      } else {
        C(0.022, 0.028, 0.085, dx, 0.04, dz, cc);
        C(0.022, 0.028, 0.06, dx - 0.045, 0.04, dz + 0.04, cc);
      }
    }
    return;
  }
  if (kind === 'basketball_big') {
    F(spanW * 0.94, spanD * 0.84, 0, 0.01, 0, '#c88148');
    const lineMat = '#ffffff';
    F(spanW * 0.88, 0.035, 0, 0.045, -spanD * 0.36, lineMat);
    F(spanW * 0.88, 0.035, 0, 0.045, spanD * 0.36, lineMat);
    F(0.035, spanD * 0.72, -spanW * 0.42, 0.045, 0, lineMat);
    F(0.035, spanD * 0.72, spanW * 0.42, 0.045, 0, lineMat);
    F(0.035, spanD * 0.62, 0, 0.045, 0, lineMat);
    const ringGeo = new THREE.TorusGeometry(0.14, 0.018, 6, 20);
    const circle = new THREE.Mesh(ringGeo, mat('#ffffff'));
    circle.rotation.x = Math.PI / 2;
    circle.position.set(cx, y + 0.05, cz);
    pg.add(circle);
    for (const s of [-1, 1]) {
      C(0.025, 0.03, 0.55, s * spanW * 0.44, 0.02, 0, '#59636f');
      B(0.055, 0.28, 0.4, s * spanW * 0.44, 0.56, 0, '#f2f5f7');
      const rim = new THREE.Mesh(ringGeo, mat('#e5484d'));
      rim.rotation.x = Math.PI / 2;
      rim.position.set(cx + s * (spanW * 0.44 - 0.09), y + 0.49, cz);
      pg.add(rim);
    }
    for (let i = 0; i < 4; i++) {
      const pp = makePerson(col(i + 1));
      pp.scale.setScalar(0.5);
      pp.position.set(cx + (i % 2 ? 0.28 : -0.26), y, cz + (i < 2 ? -0.28 : 0.28));
      pp.rotation.y = i * 0.8;
      pg.add(pp);
    }
    return;
  }
  if (kind === 'skate_strip') {
    F(spanW * 0.94, spanD * 0.92, 0, 0.012, 0, '#a8aeb3');
    const rampMat = mat('#8b949c');
    for (const s of [-1, 1]) {
      const ramp = new THREE.Mesh(new THREE.BoxGeometry(spanW * 0.62, 0.05, spanD * 0.19), rampMat);
      ramp.position.set(cx, y + 0.12, cz + s * spanD * 0.31);
      ramp.rotation.x = s * 0.55;
      ramp.castShadow = true;
      pg.add(ramp);
      C(0.015, 0.015, 0.34, -spanW * 0.22, 0.02, s * spanD * 0.2, '#4f5961');
      C(0.015, 0.015, 0.34, spanW * 0.22, 0.02, s * spanD * 0.2, '#4f5961');
    }
    B(0.06, 0.05, spanD * 0.46, 0, 0.24, 0, '#59636f');
    for (const s of [-1, 1]) {
      C(0.022, 0.022, 0.25, 0, 0.02, s * spanD * 0.23, '#59636f');
    }
    for (let i = 0; i < 2; i++) {
      const dx = i ? 0.16 : -0.16, dz = i ? 0.12 : -0.2;
      B(0.12, 0.035, 0.26, dx, 0.05, dz, col(i + 2));
      for (const sz of [-0.08, 0.08]) B(0.16, 0.025, 0.035, dx, 0.03, dz + sz, '#242a30');
    }
    return;
  }
  if (kind === 'veggie_strip') {
    F(spanW * 0.94, spanD * 0.92, 0, 0.012, 0, '#7a5a38');
    for (let r = 0; r < 4; r++) {
      const dz = -spanD * 0.32 + r * spanD * 0.64 / 3;
      B(spanW * 0.76, 0.06, spanD * 0.1, 0, 0.04, dz, '#6b4a2f');
      for (let k = 0; k < 3; k++) {
        const dx = -spanW * 0.24 + k * spanW * 0.24;
        const vegCols = r % 2 ? '#7ccf6a' : '#ec9a3a';
        if (r % 2) C(0.025, 0.03, 0.14, dx, 0.1, dz, vegCols);
        else S(0.045, dx, 0.15, dz, vegCols);
      }
    }
    C(0.014, 0.014, 0.55, -spanW * 0.34, 0.02, -spanD * 0.38, '#8a6a45');
    C(0.014, 0.014, 0.55, -spanW * 0.34, 0.02, spanD * 0.36, '#8a6a45');
    B(0.04, 0.04, spanD * 0.76, -spanW * 0.34, 0.52, 0, '#8a6a45');
    return;
  }
  if (kind === 'bike_parking') {
    F(spanW * 0.94, spanD * 0.88, 0, 0.012, 0, '#a7aaa6');
    const wheelGeo = new THREE.TorusGeometry(0.105, 0.018, 6, 14);
    const wheelMat = mat('#22282f');
    for (let b = 0; b < 2; b++) {
      const bx = b ? 0.42 : -0.42, bz = b ? 0.1 : -0.08;
      for (const sz of [-0.15, 0.15]) {
        const w = new THREE.Mesh(wheelGeo, wheelMat);
        w.position.set(cx + bx + sz, y + 0.13, cz + bz);
        pg.add(w);
      }
      B(0.3, 0.025, 0.025, bx, 0.16, bz, col(b + 1));
      B(0.025, 0.17, 0.025, bx - 0.02, 0.16, bz, col(b + 1));
      B(0.16, 0.025, 0.025, bx + 0.08, 0.2, bz, col(b + 1));
      B(0.09, 0.025, 0.035, bx - 0.14, 0.3, bz, '#22282f');
      B(0.025, 0.1, 0.025, bx - 0.16, 0.29, bz, '#22282f');
    }
    for (const dx of [-0.55, 0, 0.55]) {
      C(0.02, 0.02, 0.26, dx, 0.02, 0.0, '#59636f');
      C(0.02, 0.02, 0.26, dx, 0.02, 0.32, '#59636f');
      B(0.04, 0.035, 0.34, dx, 0.26, 0.16, '#59636f');
    }
    return;
  }
  if (kind === 'bench_garden') {
    F(0.54, 0.54, 0, 0.01, 0, '#8fbf72');
    F(0.34, 0.34, 0, 0.03, 0, '#6b4a2f');
    for (let i = 0; i < 2; i++) for (let k = 0; k < 2; k++) S(0.04, -0.09 + k * 0.18, 0.1, -0.09 + i * 0.18, (i + k) % 2 ? col(3) : c.flower[(seed + i + k) % c.flower.length]);
    const seat = '#8a5a33', leg = '#5f4228';
    for (const s of [-1, 1]) {
      B(0.36, 0.055, 0.075, 0, 0.11, s * 0.33, seat);
      B(0.36, 0.1, 0.03, 0, 0.17, s * 0.375, seat);
      for (const sx of [-0.13, 0.13]) B(0.035, 0.1, 0.07, sx, 0.02, s * 0.33, leg);
      B(0.075, 0.055, 0.36, s * 0.33, 0.11, 0, seat);
      B(0.03, 0.1, 0.36, s * 0.375, 0.17, 0, seat);
      for (const sz of [-0.13, 0.13]) B(0.07, 0.1, 0.035, s * 0.33, 0.02, sz, leg);
    }
    return;
  }
  if (kind === 'garden') {
    F(0.6, 0.6, 0, 0.01, 0, '#6b4a2f');
    for (let i = 0; i < 3; i++) {
      B(0.46, 0.06, 0.12, 0, 0.04, -0.18 + i * 0.18, '#7f5a3a');
      for (let k = 0; k < 3; k++) S(0.035, -0.15 + k * 0.15, 0.12, -0.18 + i * 0.18, k % 2 ? '#7ccf6a' : col(3));
    }
  } else if (kind === 'playground') {
    F(0.62, 0.62, 0, 0.01, 0, '#e6cf9a');
    B(0.14, 0.36, 0.14, -0.18, 0.02, -0.16, '#e5484d');
    B(0.22, 0.05, 0.22, -0.18, 0.38, -0.16, '#3e8ef7');
    const slide = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.05, 0.42), mat('#f5b82e'));
    slide.position.set(cx + 0.02, y + 0.12, cz - 0.06);
    slide.rotation.x = 0.7;
    slide.castShadow = true;
    pg.add(slide);
    for (const dz of [-0.22, 0.22]) C(0.018, 0.018, 0.34, 0.16, 0.02, dz, '#55606a');
    B(0.04, 0.04, 0.5, 0.16, 0.34, 0, '#55606a');
    for (const dz of [-0.12, 0.12]) {
      B(0.015, 0.2, 0.015, 0.16, 0.15, dz, '#8b95a1');
      B(0.14, 0.03, 0.08, 0.16, 0.13, dz, col(1));
    }
  } else if (kind === 'basketball') {
    F(0.62, 0.6, 0, 0.01, 0, '#cf874a');
    F(0.56, 0.035, 0, 0.04, -0.25, '#ffffff');
    F(0.56, 0.035, 0, 0.04, 0.25, '#ffffff');
    F(0.035, 0.5, -0.28, 0.04, 0, '#ffffff');
    F(0.035, 0.5, 0.28, 0.04, 0, '#ffffff');
    F(0.035, 0.5, 0, 0.04, 0, '#ffffff');
    C(0.025, 0.03, 0.48, 0.22, 0.02, -0.23, '#59636f');
    B(0.28, 0.18, 0.04, 0.22, 0.44, -0.23, '#f2f5f7');
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.07, 0.018, 6, 12), mat('#e5484d'));
    ring.rotation.x = Math.PI / 2;
    ring.position.set(cx + 0.12, y + 0.42, cz - 0.19);
    pg.add(ring);
  } else if (kind === 'dogpark') {
    F(0.62, 0.62, 0, 0.01, 0, '#cfe0a6');
    for (const s of [-1, 1]) {
      B(0.62, 0.1, 0.04, 0, 0.02, s * 0.29, '#8a6a45');
      B(0.04, 0.1, 0.62, s * 0.29, 0.02, 0, '#8a6a45');
    }
    for (let i = 0; i < 2; i++) {
      const dx = i ? 0.14 : -0.12, dz = i ? 0.05 : -0.04;
      B(0.2, 0.1, 0.11, dx, 0.06, dz, i ? '#f2e6d0' : '#b98552');
      B(0.1, 0.1, 0.1, dx + (i ? -0.12 : 0.12), 0.12, dz, i ? '#f2e6d0' : '#b98552');
      B(0.02, 0.1, 0.02, dx + (i ? 0.12 : -0.12), 0.08, dz, '#8f6a42');
      for (const lx of [-0.07, 0.07]) B(0.03, 0.08, 0.03, dx + lx, 0.0, dz + 0.04, '#6b4d2e');
      B(0.14, 0.06, 0.26, dx + 0.12, 0.01, dz + 0.1, '#e5484d');
    }
  } else if (kind === 'picnic') {
    F(0.62, 0.62, 0, 0.01, 0, '#a9d38f');
    for (let i = 0; i < 2; i++) for (let k = 0; k < 2; k++) F(0.2, 0.2, -0.12 + k * 0.21, 0.03, -0.1 + i * 0.21, (i + k) % 2 ? '#fff3f0' : '#e5484d');
    B(0.32, 0.1, 0.12, 0.12, 0.09, 0.16, '#8a5a33');
    B(0.36, 0.03, 0.16, 0.12, 0.19, 0.16, '#a97142');
    C(0.018, 0.02, 0.55, -0.2, 0.02, -0.22, '#d9d2c2');
    const umb = new THREE.Mesh(new THREE.ConeGeometry(0.24, 0.16, 8), mat('#e5484d'));
    umb.position.set(cx - 0.2, y + 0.6, cz - 0.22);
    pg.add(umb);
  } else if (kind === 'market') {
    F(0.64, 0.62, 0, 0.01, 0, '#d9cfbf');
    for (let i = 0; i < 2; i++) {
      const dx = i ? 0.15 : -0.15;
      B(0.26, 0.16, 0.14, dx, 0.04, -0.08, '#f2e6cf');
      for (const sx of [-0.11, 0.11]) for (const sz of [-0.06, 0.06]) C(0.012, 0.012, 0.32, dx + sx, 0.04, sz, '#7a5a3a');
      for (let s = 0; s < 3; s++) B(0.085, 0.05, 0.2, dx - 0.085 + s * 0.085, 0.36, 0, s % 2 ? col(i + 1) : '#fff7e6');
      for (let k = 0; k < 2; k++) B(0.08, 0.06, 0.08, dx - 0.06 + k * 0.12, 0.2, 0.1, k ? '#7ccf6a' : '#e5a13c');
    }
  } else if (kind === 'busstop') {
    F(0.58, 0.4, 0, 0.01, 0, '#b9b3a6');
    for (const dx of [-0.22, 0.22]) C(0.018, 0.018, 0.42, dx, 0.02, -0.14, '#55606a');
    B(0.56, 0.05, 0.24, 0, 0.43, -0.06, '#3e8ef7');
    B(0.48, 0.06, 0.12, 0, 0.13, -0.04, '#8a5a33');
    B(0.05, 0.12, 0.05, 0.27, 0.14, -0.04, '#8a5a33');
    C(0.018, 0.018, 0.34, -0.26, 0.02, 0.1, '#55606a');
    B(0.14, 0.14, 0.03, -0.26, 0.36, 0.1, '#f5b82e');
  } else if (kind === 'cinema') {
    F(0.64, 0.62, 0, 0.01, 0, '#476b4f');
    for (const dx of [-0.18, 0.18]) C(0.018, 0.018, 0.3, dx, 0.02, -0.22, '#55606a');
    B(0.5, 0.26, 0.035, 0, 0.28, -0.22, '#f4f7f5');
    for (let r = 0; r < 2; r++) for (let k = 0; k < 3; k++) B(0.11, 0.07, 0.1, -0.16 + k * 0.16, 0.03, -0.02 + r * 0.18, '#5b2d33');
    B(0.12, 0.08, 0.12, 0.2, 0.02, 0.24, '#2b3540');
  } else if (kind === 'plaza') {
    F(0.62, 0.62, 0, 0.01, 0, '#c9c4b8');
    F(0.5, 0.06, 0, 0.04, 0, '#ddd8cc');
    F(0.06, 0.5, 0, 0.04, 0, '#ddd8cc');
    B(0.16, 0.12, 0.16, 0, 0.04, 0, '#8f949c');
    const st = makePerson(col(1));
    st.scale.setScalar(0.5);
    st.position.set(cx, y + 0.16, cz);
    st.rotation.y = 0.4;
    pg.add(st);
    B(0.38, 0.05, 0.1, -0.08, 0.12, 0.24, '#8a5a33');
    B(0.06, 0.12, 0.08, 0, 0.16, -0.22, '#59636f');
    S(0.07, 0, 0.31, -0.22, '#f5b82e');
  } else if (kind === 'meadow') {
    F(0.64, 0.64, 0, 0.005, 0, '#9fce7a');
    for (let i = 0; i < 12; i++) {
      const ang = i * 2.4, rr = 0.1 + (i % 3) * 0.09;
      const dx = Math.cos(ang) * rr, dz = Math.sin(ang) * rr;
      C(0.012, 0.014, 0.16 + (i % 2) * 0.05, dx, 0.02, dz, '#4f8f45');
      S(0.05, dx, 0.22 + (i % 2) * 0.05, dz, c.flower[i % c.flower.length]);
    }
  } else if (kind === 'orchard') {
    F(0.64, 0.64, 0, 0.005, 0, '#a7d48d');
    for (const dx of [-0.16, 0.16]) for (const dz of [-0.16, 0.16]) {
      F(0.16, 0.16, dx, 0.015, dz, '#8b6a43');
      tinyTree(dx, dz, 0.42, Math.round((dx + 1) * 10 + dz * 7));
    }
  } else if (kind === 'boardwalk') {
    F(0.66, 0.66, 0, 0.01, 0, '#b6c98f');
    for (let k = 0; k < 5; k++) B(0.5, 0.03, 0.1, 0, 0.04, -0.24 + k * 0.12, k % 2 ? '#b8824f' : '#a97142');
    for (const dx of [-0.27, 0.27]) for (const dz of [-0.24, 0.24]) C(0.018, 0.02, 0.22, dx, 0.04, dz, '#7a5a3a');
    for (const dx of [-0.27, 0.27]) B(0.03, 0.03, 0.52, dx, 0.25, 0, '#8a6a45');
    B(0.32, 0.05, 0.1, -0.04, 0.14, 0.24, '#8a5a33');
  } else if (kind === 'parking') {
    F(0.64, 0.62, 0, 0.01, 0, '#6f7478');
    for (let k = -1; k <= 1; k++) F(0.03, 0.24, k * 0.17, 0.04, -0.08, '#f2f2f2');
    for (let i = 0; i < 2; i++) {
      const dx = i ? 0.16 : -0.16;
      B(0.12, 0.08, 0.22, dx, 0.05, -0.06, col(i + 2));
      B(0.1, 0.05, 0.1, dx, 0.13, -0.03, '#bfe3ff');
      for (const dz of [-0.14, 0.04]) for (const sx of [-0.055, 0.055]) B(0.02, 0.05, 0.05, dx + sx, 0.02, dz, '#161a20');
    }
    C(0.015, 0.018, 0.3, 0.27, 0.02, -0.24, '#59636f');
    B(0.07, 0.12, 0.05, 0.27, 0.3, -0.24, '#2bb673');
  } else if (kind === 'mural') {
    F(0.64, 0.6, 0, 0.01, 0, '#c9d3b0');
    B(0.62, 0.42, 0.05, 0, 0.02, -0.27, '#e8e4da');
    for (let k = 0; k < 4; k++) B(0.14, 0.28, 0.02, -0.22 + k * 0.145, 0.09, -0.24, col(k));
    S(0.08, 0.16, 0.26, -0.22, '#f5b82e');
    B(0.36, 0.05, 0.11, 0, 0.12, 0.13, '#8a5a33');
    B(0.06, 0.12, 0.07, -0.13, 0.04, 0.18, '#6b4d2e');
    B(0.06, 0.12, 0.07, 0.13, 0.04, 0.18, '#6b4d2e');
  } else if (kind === 'pergola') {
    F(0.62, 0.62, 0, 0.01, 0, '#d9cfbf');
    for (const dx of [-0.24, 0.24]) for (const dz of [-0.24, 0.24]) C(0.025, 0.025, 0.52, dx, 0.02, dz, '#e8e0d0');
    for (let k = 0; k < 5; k++) B(0.56, 0.04, 0.05, 0, 0.54, -0.22 + k * 0.11, '#9b6b43');
    for (const dx of [-0.24, 0.24]) for (const dz of [-0.24, 0.24]) S(0.09, dx, 0.24, dz, c.leaf);
    F(0.36, 0.2, 0, 0.2, 0.04, col(0));
  } else if (kind === 'nightmarket') {
    F(0.64, 0.62, 0, 0.01, 0, '#5f5a52');
    for (let i = 0; i < 2; i++) {
      const dx = i ? 0.14 : -0.14;
      B(0.24, 0.2, 0.2, dx, 0.03, -0.04, '#f2e6cf');
      for (const sx of [-0.1, 0.1]) for (const sz of [-0.09, 0.09]) C(0.012, 0.012, 0.34, dx + sx, 0.03, sz, '#7a5a3a');
      B(0.27, 0.08, 0.24, dx, 0.37, 0, i ? '#f5b82e' : '#e5484d');
    }
    for (let k = -2; k <= 2; k++) {
      const bulb = sphere(pg, 0.035, cx + k * 0.1, y + 0.34 + Math.abs(k) * 0.02, cz + 0.22, new THREE.MeshBasicMaterial({ color: 0xffe680 }));
    }
    B(0.44, 0.02, 0.02, 0, 0.33, 0.22, '#6b5b4a');
  }
}

function buildScene() {
  colors = DATA.themes[theme];
  scene = new THREE.Scene();
  const c = colors;
  texCache = {};
  hits = []; buildingGroups = [];
  buildCropPoints();
  anim = { bob: [], flow: [], cars: [], drift: [], spin: [], walkers: [], blink: [] };
  const bg = document.createElement('canvas');
  bg.width = 4; bg.height = 256;
  const ctx = bg.getContext('2d');
  const grad = ctx.createLinearGradient(0, 0, 0, 256);
  grad.addColorStop(0, c.sky[0]);
  grad.addColorStop(1, c.sky[1]);
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 4, 256);
  scene.background = new THREE.CanvasTexture(bg);

  const hemi = new THREE.HemisphereLight(theme === 'dark' ? 0x9db6e8 : 0xffffff, theme === 'dark' ? 0x101820 : 0x6b7c6c,
                                          theme === 'dark' ? 0.42 : 0.48);
  scene.add(hemi);
  const sun = new THREE.DirectionalLight(theme === 'dark' ? 0xa9c8ff : 0xfff4d8, theme === 'dark' ? 0.62 : 0.72);
  sun.position.set(DATA.span * 0.3, 28, 20);
  sun.castShadow = true;
  sun.shadow.mapSize.set(SHOT ? 2048 : 1024, SHOT ? 2048 : 1024);
  const d = Math.max(DATA.span, 16) * 0.65;
  sun.shadow.camera.left = -d; sun.shadow.camera.right = d;
  sun.shadow.camera.top = d; sun.shadow.camera.bottom = -d;
  sun.shadow.camera.near = 1; sun.shadow.camera.far = 90;
  scene.add(sun);
  sun.target.position.set(DATA.span / 2, 0, 3.5);
  scene.add(sun.target);

  const groundMat = surfaceMat(c.ground[0], Math.max(4, DATA.span * 1.3), 14);
  const plate = box(scene, DATA.span + 0.6, 0.35, 8.55, DATA.span / 2, -0.37, 3.725, groundMat);
  plate.castShadow = false;
  box(scene, DATA.span + 0.6, 0.12, 8.55, DATA.span / 2, -0.49, 3.725, mat(mixHex(c.edge, '#000000', 0.2)));
  const gridPts = [];
  for (let j = 1; j < DATA.rows; j++) {
    gridPts.push(new THREE.Vector3(-0.1, 0.005, j), new THREE.Vector3(DATA.span + 0.1, 0.005, j));
  }
  const gridGeo = new THREE.BufferGeometry().setFromPoints(gridPts);
  const grid = new THREE.LineSegments(gridGeo, new THREE.LineBasicMaterial({ color: hex(c.street), transparent: true, opacity: 0.6 }));
  scene.add(grid);

  for (const r of DATA.rivers) {
    const rg = new THREE.Group();
    const w = Math.max(0.45, r.width - 0.06);
    const cx = r.u + r.width / 2;
    flat(rg, r.width, 7.0, cx, 0.01, 3.5, mat(c.bank));
    flat(rg, Math.max(0.25, r.width - 0.3), 6.75, cx, 0.035, 3.5,
         surfaceMat(c.water[0], Math.max(1, r.width * 2.2), 16));
    const innerW = Math.max(0.25, r.width - 0.3);
    const floorMat = new THREE.MeshBasicMaterial({
      color: hex(mixHex(c.water[1], '#000000', 0.18)), transparent: true, opacity: 0.38, depthWrite: false });
    for (let k = 0; k < r.count; k++) {
      const segW = innerW / r.count;
      const seg = flat(rg, Math.max(0.05, segW * 0.86), 6.5, cx - innerW / 2 + segW * (k + 0.5), 0.045, 3.5, floorMat);
      seg.receiveShadow = false;
    }
    const labelW = Math.min(4.6, Math.max(0.95, r.width * 0.82));
    const labelH = labelW * 220 / 256;
    const labelM = new THREE.Mesh(new THREE.PlaneGeometry(labelW, labelH),
                                  new THREE.MeshBasicMaterial({
                                    map: makeTextTexture(r.count, theme === 'light'),
                                    transparent: true, depthWrite: false, side: THREE.DoubleSide }));
    labelM.rotation.x = -Math.PI / 2;
    labelM.position.set(cx, 0.085, Math.max(1.4, labelH / 2 + 0.18));
    rg.add(labelM);
    const n = Math.max(1, Math.min(6, Math.round(r.width * 1.1)));
    for (let k = 0; k < n; k++) {
      const fx = cx + (r.width - 0.8) * ((k + 0.5) / n - 0.5);
      const m = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.015, 0.9), new THREE.MeshBasicMaterial({ color: hex(c.wave), transparent: true, opacity: 0.6 }));
      m.position.set(fx, 0.06, 0.5 + (k * 2.3) % 6);
      rg.add(m);
      anim.flow.push({ obj: m, z0: m.position.z, speed: 0.75 + (k % 3) * 0.25 });
    }
    if (r.beach) {
      const sand = mat('#ecd9a8');
      flat(rg, innerW, 2.75, cx, 0.072, 5.58, sand);
      const cols = c.people;
      for (let k = 0; k < 3; k++) {
        const ux = cx - innerW * 0.3 + k * innerW * 0.3;
        const uz = 5.35 + (k % 2) * 0.55;
        const pole = box(rg, 0.03, 0.52, 0.03, ux, 0.08, uz, mat('#d9d2c2'));
        const shade = new THREE.Mesh(new THREE.ConeGeometry(0.28 + (k % 2) * 0.04, 0.2, 8), mat(cols[k % cols.length]));
        shade.position.set(ux, 0.68, uz);
        shade.castShadow = true;
        rg.add(shade);
        flat(rg, 0.3, 0.18, ux + 0.22, 0.083, uz + 0.2 + (k % 2) * 0.12, mat(cols[(k + 2) % cols.length]));
      }
      const spots = [[-0.34, 5.9], [-0.05, 6.35], [0.28, 5.8], [0.44, 6.4]];
      spots.forEach((sp, k) => {
        const p = makePerson(cols[k % cols.length]);
        p.scale.setScalar(0.68);
        p.position.set(cx + sp[0] * Math.min(1, innerW / 5), 0.085, sp[1]);
        p.rotation.y = k * 0.9;
        rg.add(p);
      });
      sphere(rg, 0.1, cx + 0.16, 0.16, 6.1, mat('#ffffff'), 0.8, 0.8, 0.8);
      sphere(rg, 0.035, cx + 0.2, 0.21, 6.1, mat('#e5484d'));
      const chair = new THREE.Group();
      box(chair, 0.22, 0.32, 0.22, 0, 0.08, 0, mat('#f2e6c9'));
      box(chair, 0.28, 0.06, 0.28, 0, 0.4, 0, mat('#e5484d'));
      box(chair, 0.04, 0.38, 0.04, -0.11, 0.08, -0.1, mat('#8a6a45'));
      box(chair, 0.04, 0.38, 0.04, 0.11, 0.08, -0.1, mat('#8a6a45'));
      chair.position.set(cx - innerW * 0.34, 0.08, 6.35);
      rg.add(chair);
      const lifeguard = makePerson('#e5484d');
      lifeguard.scale.setScalar(0.55);
      lifeguard.position.set(cx - innerW * 0.34, 0.42, 6.35);
      rg.add(lifeguard);
      for (let k = 0; k < 3; k++) {
        const sw = new THREE.Group();
        sphere(sw, 0.075, 0, 0.06, 0, mat('#f2c9a0'));
        const armMat = mat(cols[(k + 1) % cols.length]);
        box(sw, 0.22, 0.025, 0.045, 0, 0.08, 0, armMat);
        sw.position.set(cx - innerW * 0.22 + k * innerW * 0.22, 0.075, 3.65 + (k % 2) * 0.25);
        rg.add(sw);
        anim.bob.push({ obj: sw, base: sw.position.y, phase: k * 1.4, amp: 0.025 });
      }
    }
    if (r.width >= 1.2) {
      const duck = makeDuck(0.8);
      duck.position.set(cx + 0.15, 0.07, r.beach ? 2.6 : 2.2 + (r.count % 3));
      duck.rotation.y = -0.8;
      rg.add(duck);
      anim.bob.push({ obj: duck, base: duck.position.y, phase: r.count });
      if (r.width >= 2.4) {
        const d2 = makeDuck(0.55);
        d2.position.set(cx - 0.22, 0.07, r.beach ? 3.35 : 4.1 + (r.count % 2));
        rg.add(d2);
        anim.bob.push({ obj: d2, base: d2.position.y, phase: (r.count + 1) / 2 });
      }
    }
    if (r.width >= 2.2) {
      const b = makeBoat(c, c.people[Math.abs(Math.floor(r.count + r.u)) % c.people.length]);
      b.position.set(cx + 0.12, 0.07, r.beach ? 3.15 : 4.4);
      b.rotation.y = 0.15;
      rg.add(b);
      anim.bob.push({ obj: b, base: b.position.y, phase: (r.count % 5) / 2 });
    }
    if (r.width >= 5) {
      const b2 = makeBoat(c, c.people[(r.count + 2) % c.people.length]);
      b2.scale.setScalar(0.68);
      b2.position.set(cx - r.width * 0.16, 0.07, r.beach ? 1.8 : 2.2);
      b2.rotation.y = -0.3;
      rg.add(b2);
      anim.bob.push({ obj: b2, base: b2.position.y, phase: (r.count % 7) / 2 });
    }
    scene.add(rg);
  }

  for (const p of DATA.ponds) {
    const pg = new THREE.Group();
    const mergedPond = p.parts.length > 1;
    for (const part of p.parts) {
      const ux = part.u + 1, uz = part.j + 1;
      flat(pg, mergedPond ? 2.06 : 1.85, mergedPond ? 2.06 : 1.85, ux, 0.01, uz, mat(c.bank));
      flat(pg, mergedPond ? 2.02 : 1.62, mergedPond ? 2.02 : 1.62, ux, 0.04, uz,
           surfaceMat(c.pond[0], mergedPond ? 4 : 3, mergedPond ? 4 : 3));
    }
    const cx = p.cx, cz = p.cz;
    for (let k = 0; k < 2; k++) {
      const pad = new THREE.Mesh(new THREE.CylinderGeometry(0.19, 0.19, 0.025, 14), mat(mixHex(c.leaf, '#000000', 0.05)));
      pad.position.set(cx - 0.45 + k * 0.75, 0.06, cz + (k ? 0.38 : -0.35));
      pg.add(pad);
      if ((p.seed + k) % 3 === 0) {
        if (style === 'lego') {
          const fl = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.05, 10), mat(c.flower[(p.seed + k) % 4]));
          fl.position.set(pad.position.x + 0.04, 0.11, pad.position.z);
          pg.add(fl);
        } else {
          sphere(pg, 0.055, pad.position.x + 0.04, 0.11, pad.position.z, mat(c.flower[(p.seed + k) % 4]));
        }
      }
    }
    if (p.seed % 2 === 0) {
      const basin = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.18, 0.16, 12), mat(mixHex(c.bank, '#ffffff', 0.35)));
      basin.position.set(cx, 0.08, cz);
      pg.add(basin);
      const water = style === 'lego'
        ? new THREE.Mesh(new THREE.CylinderGeometry(0.075, 0.1, 0.4, 8), new THREE.MeshBasicMaterial({ color: hex(c.wave), transparent: true, opacity: 0.65 }))
        : new THREE.Mesh(new THREE.ConeGeometry(0.09, 0.42, 10, 1, true), new THREE.MeshBasicMaterial({ color: hex(c.wave), transparent: true, opacity: 0.65 }));
      water.position.set(cx, 0.33, cz);
      pg.add(water);
      anim.bob.push({ obj: water, base: water.position.y, phase: p.seed % 5, amp: 0.03 });
    }
    const duck = makeDuck(0.75);
    duck.position.set(cx - 0.25, 0.07, cz + 0.3);
    duck.rotation.y = 0.5;
    pg.add(duck);
    anim.bob.push({ obj: duck, base: duck.position.y, phase: (p.seed % 11) / 2 });
    const ring = makeRing(c.people[Math.abs(Math.floor(p.seed)) % c.people.length]);
    ring.position.set(cx + 0.32, 0.06, cz + 0.12);
    pg.add(ring);
    anim.bob.push({ obj: ring, base: ring.position.y, phase: (p.seed % 7) / 3 });
    if (mergedPond) {
      const hMat = mat(mixHex(c.leaf, '#000000', 0.16));
      const w = p.maxU - p.minU, d = p.maxJ - p.minJ;
      const hedgeEnd = (bw, bd, x, z) => { const m = box(pg, bw, 0.16, bd, x, 0.05, z, hMat); m.castShadow = false; };
      if (d >= w) {
        hedgeEnd(w * 0.92, 0.1, (p.minU + p.maxU) / 2, p.minJ + 0.04);
        hedgeEnd(w * 0.92, 0.1, (p.minU + p.maxU) / 2, p.maxJ - 0.04);
        for (const tx of [p.minU + 0.18, p.maxU - 0.18]) for (const tz of [p.minJ - 0.1, p.maxJ + 0.1]) {
          const tr = makeTree(Math.floor(p.seed + tx * 13 + tz * 7), c.park);
          tr.scale.setScalar(0.55);
          tr.position.set(tx, 0.05, tz);
          pg.add(tr);
        }
      } else {
        hedgeEnd(0.1, d * 0.92, p.minU + 0.04, (p.minJ + p.maxJ) / 2);
        hedgeEnd(0.1, d * 0.92, p.maxU - 0.04, (p.minJ + p.maxJ) / 2);
        for (const tz of [p.minJ + 0.18, p.maxJ - 0.18]) for (const tx of [p.minU - 0.1, p.maxU + 0.1]) {
          const tr = makeTree(Math.floor(p.seed + tx * 13 + tz * 7), c.park);
          tr.scale.setScalar(0.55);
          tr.position.set(tx, 0.05, tz);
          pg.add(tr);
        }
      }
    }
    scene.add(pg);
  }

  for (const p of DATA.parks) {
    const pg = new THREE.Group();
    const pw = p.w || 1, pd = p.d || 1;
    const big = pw > 1 || pd > 1;
    const cx = p.u + pw / 2, cz = p.j + pd / 2;
    const sizeW = pw - 0.14, sizeD = pd - 0.14;
    const hw = sizeW / 2, hd = sizeD / 2;
    flat(pg, sizeW, sizeD, cx, 0.03, cz,
         surfaceMat(c.park, Math.max(2, Math.round(sizeW * 2)), Math.max(2, Math.round(sizeD * 2))));
    const hedgeMat = mat(mixHex(c.leaf, '#000000', 0.14));
    const hedge = (w, d, x, z) => { const m = box(pg, w, 0.11, d, x, 0.05, z, hedgeMat); m.castShadow = false; return m; };
    if (big) {
      hedge(sizeW, 0.07, cx, cz - hd + 0.035);
      const seg = sizeW * 0.34;
      hedge(seg, 0.07, cx - sizeW * 0.32, cz + hd - 0.035);
      hedge(seg, 0.07, cx + sizeW * 0.32, cz + hd - 0.035);
      hedge(0.07, sizeD, cx - hw + 0.035, cz);
      hedge(0.07, sizeD, cx + hw - 0.035, cz);
    } else {
      hedge(0.84, 0.06, cx, cz - 0.39);
      hedge(0.84, 0.06, cx, cz + 0.39);
      hedge(0.06, 0.72, cx - 0.39, cz);
      hedge(0.06, 0.72, cx + 0.39, cz);
    }
    if (p.feature) {
      buildFeature(p.feature, pg, cx, cz, p.seed, p, sizeW, sizeD);
      scene.add(pg);
      continue;
    }
    if (p.benches) {
      for (let b = 0; b < p.benches; b++) {
        const bx = cx + (b ? 0.17 : -0.17), bz = cz + (b ? 0.13 : -0.13);
        box(pg, 0.25, 0.06, 0.085, bx, 0.1, bz, mat('#8a5a33'));
        box(pg, 0.25, 0.1, 0.035, bx, 0.17, bz - 0.045, mat('#8a5a33'));
        box(pg, 0.035, 0.09, 0.075, bx - 0.1, 0.03, bz, mat('#5f4228'));
        box(pg, 0.035, 0.09, 0.075, bx + 0.1, 0.03, bz, mat('#5f4228'));
      }
    }
    const nTrees = p.tree ? 1 : (big ? 3 + (p.seed % 2) : (p.benches ? 1 : (p.seed % 4 === 0 ? 2 : 1)));
    for (let t = 0; t < nTrees; t++) {
      const tr = makeTree(p.seed + t * 17, c.park);
      tr.scale.setScalar((p.tree ? 0.95 : (big ? 0.78 : (p.benches ? 0.62 : (t === 0 ? 0.82 : 0.62)))) + ((p.seed + t) % 3) * 0.04);
      let tx, tz;
      if (big) {
        const spots = [[-0.58, -1.45], [0.62, -1.3], [0.55, 1.35], [-0.52, 1.5]];
        tx = cx + spots[t % 4][0];
        tz = cz + spots[t % 4][1];
      } else if (p.tree) {
        tx = cx; tz = cz - 0.04;
      } else if (p.benches) {
        tx = cx + 0.2; tz = cz + 0.19;
      } else {
        tx = nTrees === 1 ? cx + ((p.seed >>> 4) % 3 - 1) * 0.1 : cx + (t === 0 ? -0.17 : 0.17);
        tz = cz + ((p.seed >>> 6) % 3 - 1) * 0.09;
      }
      tr.position.set(tx, 0.06, tz);
      pg.add(tr);
      if (t === 0) anim.drift.push({ obj: tr, kind: 'sway', phase: p.seed % 10 });
    }
    if (p.seed % 7 === 0) {
      for (let k = 0; k < 3; k++) {
        const fx = cx + 0.12 + k * 0.08;
        const fz = cz - 0.14 + (k % 2) * 0.12;
        if (style === 'lego') {
          const fl = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, 0.05, 10), mat(c.flower[(p.seed + k) % 4]));
          fl.position.set(fx, 0.1, fz);
          pg.add(fl);
        } else {
          sphere(pg, 0.045, fx, 0.1, fz, mat(c.flower[(p.seed + k) % 4]));
        }
      }
    }
    if (p.seed % 13 === 0 || p.benches) {
      const personP = makePerson(c.people[p.seed % c.people.length]);
      personP.scale.setScalar(0.55);
      personP.position.set(cx - 0.2, 0.06, cz + 0.22);
      pg.add(personP);
    }
    scene.add(pg);
  }

  for (const crt of DATA.courts) {
    const cg = new THREE.Group();
    const horiz = crt.orient === 'h';
    const cx = horiz ? crt.u + 1.5 : crt.u + 0.5;
    const cz = horiz ? crt.j + 0.5 : crt.j + 1.5;
    const w = horiz ? 2.72 : 0.84, d = horiz ? 0.84 : 2.72;
    flat(cg, w, d, cx, 0.035, cz, surfaceMat('#3f8fae', 5, 2));
    const lineMat = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.9 });
    if (horiz) {
      flat(cg, w * 0.94, 0.035, cx, 0.062, cz - d * 0.36, lineMat);
      flat(cg, w * 0.94, 0.035, cx, 0.062, cz + d * 0.36, lineMat);
      flat(cg, 0.035, d * 0.74, cx - w * 0.45, 0.062, cz, lineMat);
      flat(cg, 0.035, d * 0.74, cx + w * 0.45, 0.062, cz, lineMat);
      flat(cg, 0.035, d * 0.74, cx, 0.062, cz, lineMat);
      box(cg, 0.035, 0.24, d * 0.88, cx, 0.06, cz, mat('#e9f0f7'));
      box(cg, 0.045, 0.32, 0.055, cx, 0.06, cz - d * 0.46, mat('#4d5966'));
      box(cg, 0.045, 0.32, 0.055, cx, 0.06, cz + d * 0.46, mat('#4d5966'));
    } else {
      flat(cg, 0.035, d * 0.94, cx - w * 0.36, 0.062, cz, lineMat);
      flat(cg, 0.035, d * 0.94, cx + w * 0.36, 0.062, cz, lineMat);
      flat(cg, w * 0.74, 0.035, cx, 0.062, cz - d * 0.45, lineMat);
      flat(cg, w * 0.74, 0.035, cx, 0.062, cz + d * 0.45, lineMat);
      flat(cg, w * 0.74, 0.035, cx, 0.062, cz, lineMat);
      box(cg, w * 0.88, 0.24, 0.035, cx, 0.06, cz, mat('#e9f0f7'));
      box(cg, 0.055, 0.32, 0.045, cx - w * 0.46, 0.06, cz, mat('#4d5966'));
      box(cg, 0.055, 0.32, 0.045, cx + w * 0.46, 0.06, cz, mat('#4d5966'));
    }
    scene.add(cg);
  }

  for (const dk of DATA.docks) {
    const dg = new THREE.Group();
    const horiz = dk.orient === 'h';
    const cx = horiz ? dk.u + 1.5 : dk.u + 0.5;
    const cz = horiz ? dk.j + 0.5 : dk.j + 1.5;
    const dir = dk.side === 'w' ? -1 : 1;
    const w = horiz ? 2.7 : 0.62, d = horiz ? 0.62 : 2.7;
    flat(dg, w, d, cx, 0.034, cz, mat('#f3e6c9'));
    const plankCols = ['#c9a46f', '#c3a06a', '#cfa976', '#bb9661'];
    const nPlanks = Math.max(3, Math.round((horiz ? w : d) / 0.22));
    for (let pi = 0; pi < nPlanks; pi++) {
      const pc = plankCols[pi % plankCols.length];
      if (horiz) {
        const pw = w / nPlanks;
        flat(dg, pw * 0.82, d * 0.88, cx - w / 2 + pw * (pi + 0.5), 0.04 + (pi % 2) * 0.0015, cz, mat(pc));
      } else {
        const pd = d / nPlanks;
        flat(dg, w * 0.88, pd * 0.82, cx, 0.04 + (pi % 2) * 0.0015, cz - d / 2 + pd * (pi + 0.5), mat(pc));
      }
    }
    const edgeMat = mat('#f3e6c9');
    if (horiz) {
      flat(dg, w, 0.035, cx, 0.05, cz - d * 0.475, edgeMat);
      flat(dg, w, 0.035, cx, 0.05, cz + d * 0.475, edgeMat);
    } else {
      flat(dg, 0.035, d, cx - w * 0.475, 0.05, cz, edgeMat);
      flat(dg, 0.035, d, cx + w * 0.475, 0.05, cz, edgeMat);
    }
    const postMat = mat('#5f4228');
    for (let k = -1; k <= 1; k += 2) {
      box(dg, 0.075, 0.26, 0.075, cx + (horiz ? k * 1.25 : dir * 0.24), 0.04, cz + (horiz ? dir * 0.24 : k * 1.25), postMat);
    }
    if (dk.kind === 'port') {
      for (let k = -1; k <= 1; k += 2) {
        box(dg, 0.07, 0.18, 0.07, cx + (horiz ? k * 0.6 : dir * 0.27), 0.06, cz + (horiz ? dir * 0.27 : k * 0.6), postMat);
        const b = makeBoat(c, c.people[Math.abs(Math.floor(dk.seed + k)) % c.people.length]);
        b.scale.setScalar(0.74);
        if (horiz) {
          b.position.set(cx + dir * (w / 2 + 0.12), 0.07, cz + k * 0.32);
          b.rotation.y = dir > 0 ? Math.PI / 2 : -Math.PI / 2;
        } else {
          b.position.set(cx + dir * 0.7, 0.07, cz + k * 0.85);
          b.rotation.y = 0.03;
        }
        dg.add(b);
        anim.bob.push({ obj: b, base: b.position.y, phase: (dk.seed + k) % 7 });
      }
      box(dg, 0.45, 0.07, 0.45, cx, 0.05, cz - 0.9, mat('#8a6a45'));
      box(dg, 0.18, 0.32, 0.18, cx, 0.05, cz - 0.98, mat('#d9d2c2'));
      box(dg, 0.22, 0.06, 0.22, cx, 0.37, cz - 0.98, mat(c.people[1]));
    } else {
      const person = makePerson(c.people[Math.abs(Math.floor(dk.seed)) % c.people.length]);
      person.scale.setScalar(0.72);
      person.position.set(cx + (horiz ? -0.55 : dir * 0.08), 0.07, cz + (horiz ? dir * 0.08 : -0.55));
      if (!horiz) person.rotation.y = dir > 0 ? 0 : Math.PI;
      dg.add(person);
      const rod = box(dg, 0.62, 0.022, 0.022, cx + (horiz ? -0.33 : dir * 0.32) + dir * 0.22, 0.33,
                      cz + (horiz ? dir * 0.32 : -0.33), mat('#6b4d2e'));
      rod.rotation.z = dir > 0 ? 0.35 : -0.35;
      const fx = cx + dir * (horiz ? w / 2 + 0.3 : 0.78);
      const fz = cz + (horiz ? 0.2 : 0.55);
      const fishMat = new THREE.MeshPhongMaterial({ color: 0x8f5cf0, shininess: 70 });
      const fish = new THREE.Mesh(new THREE.SphereGeometry(0.09, 10, 8), fishMat);
      fish.scale.set(1.5, 0.9, 0.9);
      fish.position.set(fx, 0.075, fz);
      dg.add(fish);
      anim.bob.push({ obj: fish, base: fish.position.y, phase: 0.7, amp: 0.02 });
    }
    scene.add(dg);
  }

  for (const b of DATA.singles) scene.add(buildSingle(b));
  for (const m of DATA.merges) scene.add(buildMerged(m));

  const roadZ = 7.55;
  flat(scene, DATA.span + 1.0, 0.78, DATA.span / 2, 0.03, roadZ, surfaceMat(c.asphalt, DATA.span * 1.6, 2));
  for (let x = 0; x < DATA.span; x += 0.75) {
    flat(scene, 0.36, 0.05, x + 0.2, 0.055, roadZ, new THREE.MeshBasicMaterial({ color: 0xf5e9a8, transparent: true, opacity: 0.65 }));
  }
  const palette = ['#e5484d', '#3e8ef7', '#f5b82e', '#eceff1', '#8e6cf0', '#2bb673', '#ff8a3d'];
  const nCars = 7 + (DATA.mood >> 9) % 3;
  for (let i = 0; i < nCars; i++) {
    const h = (i * 2654435761) >>> 0;
    const car = new THREE.Group();
    const bodyMat = mat(palette[h % palette.length]);
    if (style === 'lego') {
      box(car, 0.62, 0.2, 0.32, 0, 0.1, 0, bodyMat);
      addStuds(car, 0.16, 0.3, 0.12, 0.3, 0, mat(mixHex(palette[h % palette.length], '#ffffff', 0.18)));
      box(car, 0.28, 0.1, 0.32, -0.06, 0.3, 0, mat(mixHex(palette[h % palette.length], '#ffffff', 0.25)));
      box(car, 0.25, 0.13, 0.29, -0.06, 0.31, 0, mat(c.win || '#bfe3ff'));
      for (const wx of [-0.2, 0.2]) for (const wz of [-0.18, 0.18]) {
        const wheel = new THREE.Mesh(new THREE.CylinderGeometry(0.075, 0.075, 0.06, 10), mat('#161a20'));
        wheel.rotation.x = Math.PI / 2;
        wheel.position.set(wx, 0.075, wz);
        car.add(wheel);
      }
    } else {
      box(car, 0.55, 0.15, 0.26, 0, 0.08, 0, bodyMat);
      box(car, 0.28, 0.1, 0.23, -0.05, 0.23, 0, mat(c.glass || '#bfe3ff'));
    }
    if (theme === 'dark') {
      sphere(car, 0.045, 0.28, 0.16, 0.07, new THREE.MeshBasicMaterial({ color: 0xfff3b0 }));
      sphere(car, 0.045, 0.28, 0.16, -0.07, new THREE.MeshBasicMaterial({ color: 0xfff3b0 }));
    }
    const dir = i % 2 === 0 ? 1 : -1;
    if (dir < 0) car.rotation.y = Math.PI;
    const lane = dir > 0 ? 7.38 : 7.72;
    const startX = -(DATA.span + 1) / 2 + ((h >>> 3) % 100) / 100 * (DATA.span + 1);
    car.position.set(startX, 0.05, lane);
    scene.add(car);
    anim.cars.push({ obj: car, dir, x: startX, speed: 1.1 + (h % 7) * 0.18 });
  }
  const nWalkers = 3 + (DATA.mood >> 11) % 2;
  for (let i = 0; i < nWalkers; i++) {
    const h = (i * 40503 + 17) >>> 0;
    const col = c.people[h % c.people.length];
    const w = makePerson(col);
    w.scale.setScalar(0.82);
    const dir = i % 2 === 0 ? 1 : -1;
    if (dir < 0) w.rotation.y = Math.PI;
    const z = dir > 0 ? 7.08 : 8.1;
    const sx = ((h >>> 4) % 100) / 100 * DATA.span;
    w.position.set(sx, 0.05, z);
    scene.add(w);
    anim.walkers.push({ obj: w, dir, x: sx, speed: 0.5 + (h % 4) * 0.1 });
  }
  if (theme === 'dark') {
    for (let i = 0; i < 5; i++) {
      const lx = DATA.span * (0.1 + i * 0.2);
      cylinder(scene, 0.025, 0.03, 1.0, lx, 0.05, 7.05, mat('#3a4656'), 5);
      sphere(scene, 0.09, lx, 1.08, 7.05, new THREE.MeshBasicMaterial({ color: 0xfff3b0 }));
      const glow = sphere(scene, 0.23, lx, 1.08, 7.05, new THREE.MeshBasicMaterial({ color: 0xfff3b0, transparent: true, opacity: 0.18 }));
    }
    const starGeo = new THREE.BufferGeometry();
    const pts = [];
    for (let i = 0; i < 160; i++) {
      const h = (i * 7919 + 13) % 10007;
      const a = (h % 1000) / 1000 * Math.PI * 2;
      const yy = 0.15 + ((h >> 3) % 1000) / 1000 * 0.85;
      const rr = Math.sqrt(Math.max(0, 1 - yy * yy));
      pts.push(Math.cos(a) * rr * 120, yy * 100 + 5, Math.sin(a) * rr * 120 - 20);
    }
    starGeo.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3));
    scene.add(new THREE.Points(starGeo, new THREE.PointsMaterial({ color: 0xffffff, size: 0.55, sizeAttenuation: true, transparent: true, opacity: 0.8 })));
  } else {
    for (let i = 0; i < 5; i++) {
      const cl = new THREE.Group();
      const cm = style === 'lego'
        ? new THREE.MeshPhongMaterial({ color: 0xffffff, transparent: true, opacity: 0.96, shininess: 55 })
        : new THREE.MeshLambertMaterial({ color: 0xffffff, transparent: true, opacity: 0.94 });
      const puffs = [
        [0, 0, 0, 1.05, 0.56, 0.72], [0.8, 0.03, 0.04, 0.82, 0.48, 0.62],
        [-0.78, 0.02, 0, 0.78, 0.44, 0.58], [0.28, 0.34, 0.02, 0.68, 0.5, 0.55],
        [-0.34, 0.3, -0.04, 0.62, 0.44, 0.52], [1.45, 0.01, 0, 0.55, 0.34, 0.45],
        [-1.42, 0.01, 0, 0.5, 0.32, 0.42], [0.52, 0.16, 0.03, 0.58, 0.38, 0.48],
      ];
      for (const pf of puffs) {
        let puff;
        if (style === 'lego') {
          puff = new THREE.Mesh(new THREE.BoxGeometry(pf[3] * 1.55, pf[4] * 1.15, pf[5] * 1.35), cm);
          puff.position.set(pf[0] * 0.78, pf[1] * 0.78, pf[2] * 0.78);
          const st = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.09, 0.05, 10), cm);
          st.position.set(puff.position.x, puff.position.y + pf[4] * 0.6, puff.position.z);
          cl.add(st);
        } else {
          puff = new THREE.Mesh(new THREE.SphereGeometry(1, 14, 10), cm);
          puff.position.set(pf[0] * 0.78, pf[1] * 0.78, pf[2] * 0.78);
          puff.scale.set(pf[3] * 0.82, pf[4] * 0.82, pf[5] * 0.82);
        }
        cl.add(puff);
      }
      const sx = DATA.span * (0.06 + i * 0.21);
      cl.position.set(sx, 4.6 + (i % 3) * 0.65, -5.5 + (i % 2) * 3.2);
      scene.add(cl);
      anim.drift.push({ obj: cl, kind: 'x', baseX: sx, amp: 2.6 + i * 0.6, speed: 0.11 + i * 0.025 });
    }
  }
  for (let i = 0; i < 2; i++) {
    const h = (i * 911 + DATA.mood) >>> 0;
    const bg = new THREE.Group();
    const col = palette[(h >> 4) % palette.length];
    if (style === 'lego') {
      box(bg, 0.75, 0.65, 0.75, 0, -0.35, 0, mat(col));
      addStuds(bg, 0.75, 0.75, 0, 0.3, 0, mat(mixHex(col, '#ffffff', 0.25)));
      box(bg, 0.34, 0.22, 0.34, 0, -0.58, 0, mat('#8a6a45'));
    } else {
      sphere(bg, 0.55, 0, 0, 0, mat(col), 1, 1.15, 1);
      sphere(bg, 0.42, 0, 0, 0.16, mat(mixHex(col, '#ffffff', 0.55)), 0.75, 1.1, 0.9);
      box(bg, 0.22, 0.18, 0.22, 0, -0.98, 0, mat('#8a6a45'));
    }
    bg.scale.setScalar(0.62);
    bg.position.set(DATA.span * (0.16 + i * 0.68), 8.2 + (h % 4) * 0.5, -7 - i * 3);
    scene.add(bg);
    anim.drift.push({ obj: bg, kind: 'y', baseY: bg.position.y, amp: 2, speed: 0.2 + i * 0.05, baseX: bg.position.x, ampX: 1.5 });
  }
  updateOverlay();
  updateStatus();
}

function updateOverlay() {
  const c = DATA.themes[theme];
  statsOverlay.style.color = c.text;
  const streakTxt = S.streak ? S.streak + '-day streak' : 'no streak yet';
  statsOverlay.innerHTML =
    '<div class="total">' + S.total.toLocaleString() + '</div>' +
    '<div class="line">contributions, ' + S.first + ' to ' + S.last + '</div>' +
    '<div class="muted">' + S.active_days + ' active days &middot; ' + streakTxt + ' &middot; busiest ' + S.best_month_label + '</div>';
  legendOverlay.style.color = c.muted;
  let lg = '<span>Less</span>';
  for (const lv of c.levels) lg += '<i style="background:' + lv + '"></i>';
  lg += '<span>More</span>';
  legendOverlay.innerHTML = lg;
}

function updateStatus() {
  const n = DATA.singles.length + DATA.merges.length;
  statusEl.textContent = n + ' buildings - ' + speed.toFixed(1) + 'x' + (paused ? ' - paused' : '');
}

function syncCameraUI() {
  panEl.value = panTarget.toFixed(2);
  zoomSideRange.value = clamp(baseRadius / radius, 0.6, 3).toFixed(2);
}

function updateCamera() {
  const target = new THREE.Vector3(focusX === null ? DATA.span / 2 : focusX, SHOT ? 0.3 : 0.58, SHOT ? 3.8 : 3.45);
  const right = new THREE.Vector3(Math.cos(az), 0, -Math.sin(az));
  target.addScaledVector(right, pan * DATA.span * 0.5);
  const ce = Math.cos(el);
  camera.position.set(
    target.x + radius * ce * Math.sin(az),
    target.y + radius * Math.sin(el),
    target.z + radius * ce * Math.cos(az),
  );
  camera.lookAt(target);
  syncCameraUI();
}

function buildCropPoints() {
  const pts = [];
  const addPt = (x, y, z) => pts.push(new THREE.Vector3(x, y, z));
  for (const x of [-0.25, DATA.span + 0.25]) for (const z of [-0.45, 8.02]) addPt(x, 0, z);
  const addBox = (cx, cz, hw, hd, h) => {
    for (const sx of [-hw, hw]) for (const sz of [-hd, hd]) {
      addPt(cx + sx, 0.02 + h, cz + sz);
      addPt(cx + sx, 0, cz + sz);
    }
  };
  for (const b of DATA.singles) addBox(b.u + 0.5, b.j + 0.5, 0.38, 0.38, hpx(b.n) * HS);
  for (const m of DATA.merges) {
    const horiz = m.horiz;
    const cx = m.u0 + (horiz ? 1 : 0.5), cz = m.j0 + (horiz ? 0.5 : 1);
    const h = Math.max(hpx(m.a.n), hpx(m.b.n)) * HS;
    addBox(cx, cz, horiz ? 0.88 : 0.4, horiz ? 0.4 : 0.88, h);
  }
  cropPoints = pts;
}

function cityCropped() {
  if (!cropPoints.length) return false;
  const v = new THREE.Vector3();
  for (const p0 of cropPoints) {
    v.copy(p0).project(camera);
    if (Math.abs(v.x) > 0.985 || Math.abs(v.y) > 0.985) return true;
  }
  return false;
}

function resetCamera(animate) {
  if (animate && tween !== null) {
    tween = { az0: az, el0: el, r0: radius, az1: 0, el1: 0.62, r1: baseRadius, t: 0, dur: 0.85 };
  } else {
    az = 0; el = 0.62; radius = baseRadius; tween = null;
  }
  panTarget = 0;
}

function animate(now) {
  requestAnimationFrame(animate);
  const nowS = now / 1000;
  const dt = Math.min(0.05, animate.last ? (now - animate.last) / 1000 : 0.016);
  animate.last = now;
  if (!paused) simTime += dt * speed;
  if (tween) {
    tween.t += dt;
    const k = Math.min(1, tween.t / tween.dur);
    const e = k * k * (3 - 2 * k);
    az = tween.az0 + (tween.az1 - tween.az0) * e;
    el = tween.el0 + (tween.el1 - tween.el0) * e;
    radius = tween.r0 + (tween.r1 - tween.r0) * e;
    if (k >= 1) tween = null;
  }
  const kp = 1 - Math.exp(-dt / 0.12);
  pan += (panTarget - pan) * kp;
  if (Math.abs(panTarget - pan) < 0.002) pan = panTarget;
  updateCamera();
  const cropped = cityCropped();
  if (!cropped && panTarget !== 0) { panTarget = 0; }
  panBar.classList.toggle('show', cropped);
  for (const f of anim.flow) {
    f.obj.position.z = 0.4 + ((f.z0 + simTime * f.speed) % 6.4);
  }
  for (const b of anim.bob) {
    b.obj.position.y = b.base + Math.sin(simTime * 1.7 + b.phase) * (b.amp || 0.035);
  }
  for (const car of anim.cars) {
    car.x += car.dir * car.speed * dt * (paused ? 0 : speed);
    const lim = DATA.span / 2 + 0.8;
    if (car.x > lim) car.x = -lim;
    if (car.x < -lim) car.x = lim;
    car.obj.position.x = DATA.span / 2 + car.x;
  }
  for (const w of anim.walkers) {
    w.x += w.dir * w.speed * dt * (paused ? 0 : speed);
    if (w.x > DATA.span + 0.5) w.x = -0.5;
    if (w.x < -0.5) w.x = DATA.span + 0.5;
    w.obj.position.x = w.x;
  }
  for (const d of anim.drift) {
    if (d.kind === 'x') d.obj.position.x = d.baseX + Math.sin(simTime * d.speed + d.baseX) * d.amp;
    else if (d.kind === 'sway') d.obj.rotation.z = Math.sin(simTime * 1.3 + d.phase) * 0.035;
    else if (d.kind === 'y') {
      d.obj.position.y = d.baseY + Math.sin(simTime * d.speed) * 0.35;
      d.obj.position.x = d.baseX + Math.sin(simTime * d.speed * 1.4) * d.ampX;
    }
  }
  for (const s of anim.spin) s.obj.rotation.y += s.rate * dt * (paused ? 0 : speed);
  for (const b of anim.blink) b.obj.visible = ((simTime * 1.4 + b.phase) % 1) > 0.25;
  renderer.render(scene, camera);
}

function raycastAt(clientX, clientY) {
  const r = renderer.domElement.getBoundingClientRect();
  pointer.x = ((clientX - r.left) / r.width) * 2 - 1;
  pointer.y = -((clientY - r.top) / r.height) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);
  const hitsList = raycaster.intersectObjects(hits, false);
  return hitsList.length ? hitsList[0].object.userData.root : null;
}
function describe(info) {
  let m = info.match(/^(\\d+) on (\\d{4}-\\d{2}-\\d{2})$/);
  if (m) return '<b>' + m[1] + ' contributions</b><br>' + m[2];
  m = info.match(/^(\\d+)\\+(\\d+) on (\\d{4}-\\d{2}-\\d{2}) & (\\d{4}-\\d{2}-\\d{2})$/);
  if (m) return '<b>' + m[1] + ' contributions</b> - ' + m[3] + '<br><b>' + m[2] + ' contributions</b> - ' + m[4];
  return info;
}
function showTip(group, x, y) {
  tip.innerHTML = describe(group.userData.info);
  tip.style.left = Math.min(window.innerWidth - 290, x + 14) + 'px';
  tip.style.top = Math.min(window.innerHeight - 90, y + 14) + 'px';
  tip.classList.add('show');
}
function hideTip() { if (!pinned) tip.classList.remove('show'); }
function highlight(group) {
  if (hovered === group) return;
  if (hovered) hovered.traverse(o => { if (o.isMesh && o.material && o.material.emissive) o.material.emissive.setHex(0x000000); });
  hovered = group;
  if (hovered) hovered.traverse(o => { if (o.isMesh && o.material && o.material.emissive) o.material.emissive.setHex(0x333333); });
}

viewport.addEventListener('pointerdown', e => {
  if (e.button !== 0 && e.pointerType === 'mouse') return;
  pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
  cueEl.classList.add('hide');
  try { viewport.setPointerCapture(e.pointerId); } catch (_) {}
  if (pointers.size === 2) {
    const pts = [...pointers.values()];
    pinch = { dist: Math.max(1, Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y)), radius };
    dragging = false; moved = true;
    viewport.classList.remove('dragging');
    tween = null; hideTip();
    return;
  }
  if (pointers.size > 2) return;
  dragging = true; moved = false;
  viewport.classList.add('dragging');
  start = { x: e.clientX, y: e.clientY, az, el };
  tween = null;
});
viewport.addEventListener('pointermove', e => {
  if (pointers.has(e.pointerId)) pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
  if (pointers.size === 2 && pinch) {
    const pts = [...pointers.values()];
    const dist = Math.max(1, Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y));
    radius = clamp(pinch.radius * pinch.dist / dist, 9, 75);
    return;
  }
  if (dragging) {
    const dx = e.clientX - start.x, dy = e.clientY - start.y;
    if (Math.hypot(dx, dy) > 3) moved = true;
    az = start.az - dx * 0.008;
    el = clamp(start.el + dy * 0.006, 0.08, 1.56);
    hideTip();
    return;
  }
  if (e.pointerType === 'touch') return;
  if (start && moved) return;
  const g = raycastAt(e.clientX, e.clientY);
  if (g) {
    if (!pinned) { highlight(g); showTip(g, e.clientX, e.clientY); }
  } else if (!pinned) {
    highlight(null); hideTip();
  }
});
function endDrag(e) {
  if (e && e.pointerId !== undefined) pointers.delete(e.pointerId);
  if (pointers.size < 2) pinch = null;
  if (dragging && (!e || pointers.size === 0)) {
    dragging = false;
    viewport.classList.remove('dragging');
    setTimeout(() => { moved = false; }, 0);
  }
}
viewport.addEventListener('pointerup', endDrag);
viewport.addEventListener('pointercancel', endDrag);
viewport.addEventListener('pointerleave', () => { if (!dragging && !pinned) { highlight(null); hideTip(); } });
viewport.addEventListener('click', e => {
  if (moved) return;
  const g = raycastAt(e.clientX, e.clientY);
  if (!g) { pinned = null; highlight(null); hideTip(); return; }
  if (pinned === g) { pinned = null; highlight(null); hideTip(); return; }
  pinned = g; highlight(g); showTip(g, e.clientX, e.clientY);
});
viewport.addEventListener('dblclick', () => { resetCamera(true); });
window.addEventListener('wheel', e => {
  if (!e.ctrlKey) return;
  e.preventDefault();
  radius = clamp(radius * (e.deltaY < 0 ? 0.92 : 1.08), 9, 75);
  tween = null;
}, { passive: false });
document.addEventListener('gesturestart', e => e.preventDefault());
document.addEventListener('gesturechange', e => e.preventDefault());
document.addEventListener('touchmove', e => { if (e.touches.length > 1) e.preventDefault(); }, { passive: false });

for (const el of [panBar, zoomSide]) {
  el.addEventListener('pointerdown', e => e.stopPropagation());
  el.addEventListener('click', e => e.stopPropagation());
  el.addEventListener('wheel', e => e.stopPropagation(), { passive: true });
}
panEl.addEventListener('input', () => {
  panTarget = clamp(parseFloat(panEl.value), -1, 1);
});
zoomSideRange.addEventListener('input', () => {
  radius = clamp(baseRadius / parseFloat(zoomSideRange.value), 9, 75);
  tween = null;
});

document.getElementById('lightBtn').addEventListener('click', () => setTheme('light'));
document.getElementById('darkBtn').addEventListener('click', () => setTheme('dark'));
function disposeScene() {
  if (!scene) return;
  scene.traverse(o => {
    if (o.geometry) o.geometry.dispose();
    if (o.material) {
      if (Array.isArray(o.material)) o.material.forEach(m => m.dispose());
      else o.material.dispose();
    }
  });
}
function rebuildScene() {
  disposeScene();
  pinned = null; hovered = null; hideTip();
  buildScene();
}
function setTheme(which) {
  theme = which;
  document.getElementById('lightBtn').classList.toggle('active', theme === 'light');
  document.getElementById('darkBtn').classList.toggle('active', theme === 'dark');
  document.getElementById('lightBtn').setAttribute('aria-pressed', String(theme === 'light'));
  document.getElementById('darkBtn').setAttribute('aria-pressed', String(theme === 'dark'));
  rebuildScene();
}

document.getElementById('resetView').addEventListener('click', () => resetCamera(true));
document.getElementById('pauseBtn').addEventListener('click', e => {
  paused = !paused; e.currentTarget.textContent = paused ? 'Play' : 'Pause';
  e.currentTarget.setAttribute('aria-pressed', String(paused)); updateStatus();
});
document.getElementById('replayBtn').addEventListener('click', () => { simTime = 0; resetCamera(true); });
const speedEl = document.getElementById('speed');
speedEl.addEventListener('input', () => {
  speed = parseFloat(speedEl.value);
  document.getElementById('speedVal').textContent = speed.toFixed(1) + 'x';
  updateStatus();
});
document.getElementById('zoomIn').addEventListener('click', () => { radius = clamp(radius * 0.88, 9, 75); tween = null; });
document.getElementById('zoomOut').addEventListener('click', () => { radius = clamp(radius * 1.14, 9, 75); tween = null; });
window.addEventListener('keydown', e => {
  if (e.key === 'Escape') { pinned = null; highlight(null); tip.classList.remove('show'); }
  if (e.key === ' ') { e.preventDefault(); document.getElementById('pauseBtn').click(); }
});

// Pose every moving thing at time t of a loop of length T. Each motion is snapped to a
// whole number of cycles per loop, and cars run evenly spaced, so frame T equals frame 0.
let carLoop = null;
function poseAt(t, T) {
  const TAU = Math.PI * 2;
  const q = (w, min) => Math.max(min, Math.round(w * T / TAU)) * TAU / T;
  for (const f of anim.flow) {
    const sp = Math.max(1, Math.round(f.speed * T / 6.4)) * 6.4 / T;
    f.obj.position.z = 0.4 + ((f.z0 + t * sp) % 6.4);
  }
  for (const b of anim.bob) b.obj.position.y = b.base + Math.sin(t * q(1.7, 1) + b.phase) * (b.amp || 0.035);
  for (const d of anim.drift) {
    if (d.kind === 'x') d.obj.position.x = d.baseX + Math.sin(t * q(d.speed, 0) + d.baseX) * d.amp;
    else if (d.kind === 'sway') d.obj.rotation.z = Math.sin(t * q(1.3, 1) + d.phase) * 0.035;
    else if (d.kind === 'y') {
      d.obj.position.y = d.baseY + Math.sin(t * q(d.speed, 0)) * 0.35;
      d.obj.position.x = d.baseX + Math.sin(t * q(d.speed * 1.4, 0)) * d.ampX;
    }
  }
  for (const s of anim.spin) s.obj.rotation.y = t * q(s.rate, 1);
  for (const b of anim.blink) b.obj.visible = ((t * Math.max(1, Math.round(1.4 * T)) / T + b.phase) % 1) > 0.25;
  const L = DATA.span + 1.6;
  if (!carLoop) {
    carLoop = new Map();
    for (const dir of [1, -1]) {
      const cars = anim.cars.filter(c => c.dir === dir);
      cars.forEach((c, i) => carLoop.set(c, { x0: -L / 2 + (i + 0.5) * L / cars.length, step: L / cars.length }));
    }
  }
  for (const car of anim.cars) {
    const p = carLoop.get(car);
    const x = p.x0 + car.dir * p.step * t / T;
    car.obj.position.x = DATA.span / 2 + ((((x + L / 2) % L) + L) % L) - L / 2;
  }
}

function fitShot() {
  const x0 = SHOT.range === '3m' ? DATA.recentU0 - 0.05 : -0.3;
  const x1 = DATA.span + 0.3;
  if (SHOT.range === '3m') renderer.clippingPlanes = [new THREE.Plane(new THREE.Vector3(1, 0, 0), -x0)];
  const pts = cropPoints.filter(p => p.x >= x0 - 0.01);
  for (const z of [-0.45, 8.02]) pts.push(new THREE.Vector3(x0, 0, z), new THREE.Vector3(x1, 0, z));
  focusX = (x0 + x1) / 2;
  const v = new THREE.Vector3();
  if (SHOT.view === 'top') {
    // Orthographic straight down, so towers do not lean away from the centre.
    for (const d of anim.drift) if (d.kind !== 'sway') d.obj.visible = false;
    const aspect = renderer.domElement.width / renderer.domElement.height;
    const hw = Math.max((x1 - x0) / 2, 4.5 * aspect) * 1.02, hh = hw / aspect;
    camera = new THREE.OrthographicCamera(-hw, hw, hh, -hh, 0.1, 400);
    camera.up.set(0, 0, -1);
    camera.position.set(focusX, 150, 3.8);
    camera.lookAt(focusX, 0, 3.8);
  } else {
    az = 0; el = Math.PI / 4; pan = panTarget = 0;
    const fits = () => {
      updateCamera(); camera.updateMatrixWorld();
      return pts.every(p => { v.copy(p).project(camera); return Math.abs(v.x) < 0.97 && Math.abs(v.y) < 0.97; });
    };
    let lo = 4, hi = 400;
    for (let i = 0; i < 40; i++) { radius = (lo + hi) / 2; if (fits()) hi = radius; else lo = radius; }
    radius = hi; updateCamera();
  }
  camera.updateMatrixWorld();
  // Crop the still to the city's projected bounds plus a small margin.
  const W = renderer.domElement.width, H = renderer.domElement.height;
  let a = Infinity, b = Infinity, c = -Infinity, d = -Infinity;
  for (const p of pts) {
    v.copy(p).project(camera);
    const px = (v.x + 1) / 2 * W, py = (1 - v.y) / 2 * H;
    a = Math.min(a, px); b = Math.min(b, py); c = Math.max(c, px); d = Math.max(d, py);
  }
  const pad = 0.03 * Math.max(c - a, d - b);
  const sx = Math.max(0, Math.floor(a - pad)), sy = Math.max(0, Math.floor(b - pad));
  return { sx, sy, sw: Math.min(W, Math.ceil(c + pad)) - sx, sh: Math.min(H, Math.ceil(d + pad)) - sy };
}

if (initRenderer()) {
  baseRadius = Math.max(26, DATA.span * 0.82);
  radius = baseRadius;
  if (SHOT) {
    document.body.classList.add('shot');
    resize();
    paused = true; simTime = 3.2;
    buildScene();
    const crop = fitShot();
    window.__crop = crop;
    window.__capture = (type, quality, t, loop) => {
      if (loop) poseAt(t, loop);
      renderer.render(scene, camera);
      const out = document.createElement('canvas');
      out.width = crop.sw; out.height = crop.sh;
      out.getContext('2d').drawImage(renderer.domElement, crop.sx, crop.sy, crop.sw, crop.sh, 0, 0, crop.sw, crop.sh);
      return out.toDataURL(type, quality);
    };
  } else {
    buildScene();
    updateCamera();
    requestAnimationFrame(animate);
  }
} else if (SHOT) {
  window.__capture = () => { throw new Error('WebGL unavailable'); };
}
</script>
</body>
</html>
"""

html = HTML.replace("__DATA__", json.dumps(data, ensure_ascii=False))
Path(args.out).write_text(html, encoding="utf-8", newline="\n")
print(f"city3d: {len(singles)} buildings, {len(merges)} merged, {len(extra)} days after the snapshot, last {today}")
