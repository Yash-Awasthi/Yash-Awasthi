"""Tests for city3d/build.py: days after the curated snapshot are appended plainly."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "city3d" / "build.py"
BASE = json.loads((ROOT / "city3d" / "base_weeks.json").read_text(encoding="utf-8"))


def build(base, live, today):
    with tempfile.TemporaryDirectory() as d:
        b, lv, out = Path(d) / "base.json", Path(d) / "live.json", Path(d) / "city.html"
        b.write_text(json.dumps(base), encoding="utf-8")
        lv.write_text(json.dumps(live), encoding="utf-8")
        subprocess.run([sys.executable, str(BUILD), "--base", str(b), "--live", str(lv),
                        "--today", today, "--out", str(out)], check=True, capture_output=True)
        html = out.read_text(encoding="utf-8")
    raw = re.search(r'<script id="city-data" type="application/json">(.*?)</script>', html, re.DOTALL).group(1)
    return json.loads(raw)


class AppendTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plain = build(BASE, [], "2026-12-19")
        live = [[["2026-12-19", 99], ["2026-12-20", 3], ["2026-12-21", 0], ["2026-12-22", 5]]]
        cls.data = build(BASE, live, "2026-12-21")

    def by_date(self, key):
        return {x.get("d"): x for x in self.data[key]}

    def test_a_commit_day_becomes_a_building_in_a_new_column(self):
        b = self.by_date("singles")["2026-12-20"]
        self.assertEqual((b["u"], b["j"], b["n"]), (self.plain["span"], 0, 3))

    def test_an_empty_day_becomes_a_flower_bed(self):
        beds = [p for p in self.data["parks"] if p.get("feature") == "flower_bed" and p["u"] == self.plain["span"]]
        self.assertEqual([p["j"] for p in beds], [1])

    def test_days_in_the_snapshot_and_after_today_are_ignored(self):
        self.assertNotIn("2026-12-22", self.by_date("singles"))
        self.assertEqual(len(self.data["singles"]), len(self.plain["singles"]) + 1)
        self.assertEqual(self.data["span"], self.plain["span"] + 1)

    def test_a_snapshot_ending_mid_week_continues_that_column(self):
        cut = [w[:] for w in BASE]
        dropped = cut[-1][-2:]
        cut[-1] = cut[-1][:-2]
        data = build(cut, [dropped], dropped[-1][0])
        last_u = self.plain["span"] - 1
        placed = [x for x in data["singles"] + data["parks"]
                  if x["u"] == last_u and x["j"] in (5, 6) and x.get("feature", "flower_bed") == "flower_bed"]
        self.assertEqual(sorted(x["j"] for x in placed), [5, 6])
        self.assertEqual(data["span"], self.plain["span"])

    def test_the_three_month_edge_is_inside_the_city(self):
        self.assertGreater(self.data["recentU0"], 0)
        self.assertLess(self.data["recentU0"], self.data["span"])


if __name__ == "__main__":
    unittest.main()
