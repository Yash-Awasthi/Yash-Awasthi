"""Tests for the address rule in scripts/check_privacy.py."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_privacy", ROOT / "scripts" / "check_privacy.py")
privacy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(privacy)


class AddressTest(unittest.TestCase):
    def test_project_name_passes(self):
        self.assertEqual(privacy.scan("t", "[**Warp Lane**](x) a Cloudflare WARP lane for OpenCode"), [])

    def test_street_lane_fails(self):
        self.assertEqual(len(privacy.scan("t", "12 Station Lane")), 1)


if __name__ == "__main__":
    unittest.main()
