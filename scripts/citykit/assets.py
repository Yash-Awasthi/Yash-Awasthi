"""Write every themed city view atomically, and describe what was rendered."""
from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

from .draw import render
from .stats import caption, stats
from .theme import THEMES
from .top import render_top

RECENT_WEEKS = 13  # roughly the previous three months


def summary(weeks):
    """One line for the job log: how much was rendered, over which days."""
    days = [d for w in weeks for d, _ in w]
    total = sum(n for w in weeks for _, n in w)
    return f"{total} contributions, {min(days)} to {max(days)}, {len(weeks)} weeks"


def _view_provenance(provenance, weeks):
    if not provenance:
        return ""
    days = [d for w in weeks for d, _ in w]
    return re.sub(r"data \d{4}-\d{2}-\d{2}\.\.\d{4}-\d{2}-\d{2}",
                  f"data {min(days)}..{max(days)}", provenance, count=1)


def write_assets(weeks, out_dir="assets", provenance=""):
    """Render every view and theme first, then swap all files in, so none can go stale."""
    recent = weeks[-RECENT_WEEKS:]
    views = (
        ("", weeks, render),
        ("-3m", recent, render),
        ("-top", weeks, render_top),
        ("-top-3m", recent, render_top),
    )
    rendered = []
    for suffix, view_weeks, draw in views:
        prov = _view_provenance(provenance, view_weeks)
        for theme in THEMES:
            rendered.append((f"city{suffix}-{theme}.svg", draw(view_weeks, theme, prov)))
    facts = stats(weeks)
    facts["caption"] = caption(facts)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    staged = []
    try:
        for name, svg in rendered:
            fd, tmp = tempfile.mkstemp(dir=out, prefix=f".{name[:5]}-", suffix=".svg")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(svg)
            staged.append((tmp, out / name))
        fd, tmp = tempfile.mkstemp(dir=out, prefix=".city-stats-", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(facts, indent=2, ensure_ascii=False) + "\n")
        staged.append((tmp, out / "city-stats.json"))
        for tmp, final in staged:
            os.replace(tmp, final)
    finally:
        for tmp, _ in staged:
            if os.path.exists(tmp):
                os.unlink(tmp)
    return [final for _, final in staged]
