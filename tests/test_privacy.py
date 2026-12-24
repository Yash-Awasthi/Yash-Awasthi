"""Tests for the address rule and resume reading in scripts/check_privacy.py."""

from __future__ import annotations

import hashlib
import importlib.util
import unittest
import zlib
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "check_privacy", ROOT / "scripts" / "check_privacy.py"
)
privacy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(privacy)


class AddressTest(unittest.TestCase):
    def test_project_name_passes(self):
        self.assertEqual(
            privacy.scan("t", "[**Warp Lane**](x) a Cloudflare WARP lane for OpenCode"),
            [],
        )

    def test_street_lane_fails(self):
        self.assertEqual(len(privacy.scan("t", "12 Station Lane")), 1)


class ResumeTextTest(unittest.TestCase):
    def test_html_phone_split_by_comment_is_found(self):
        text = privacy.resume_text(b"<p>+91 98765<!-- --> 43210</p>")
        self.assertTrue(privacy.scan("t", text))

    def test_html_drops_scripts_and_decodes_entities(self):
        text = privacy.resume_text(
            b"<style>a{}</style><script>9876543210</script><b>R&amp;D</b>"
        )
        self.assertEqual(text.strip(), "R&D")

    def test_pdf_is_read_as_pdf(self):
        body = zlib.compress(b"(call 98765 43210) Tj")
        text = privacy.resume_text(b"%PDF-1.7\nstream\n" + body + b"endstream")
        self.assertEqual(text, "call 98765 43210")


class ResumeScanTest(unittest.TestCase):
    def setUp(self):
        allowed = hashlib.sha256(b"9876543210").hexdigest()
        patcher = mock.patch.object(privacy, "PDF_PHONE_SHA256", allowed)
        patcher.start()
        self.addCleanup(patcher.stop)

    @staticmethod
    def pdf(text: bytes) -> bytes:
        return (
            b"%PDF-1.7\nstream\n" + zlib.compress(b"(" + text + b") Tj") + b"endstream"
        )

    def test_allowed_number_passes_in_the_pdf(self):
        self.assertEqual(privacy.scan_resume("r", self.pdf(b"+91\n9876543210")), [])

    def test_other_number_fails_in_the_pdf(self):
        self.assertTrue(privacy.scan_resume("r", self.pdf(b"+91 98765 43211")))

    def test_allowed_number_still_fails_on_the_page_and_readme(self):
        self.assertTrue(privacy.scan_resume("r", b"<p>9876543210</p>"))
        self.assertTrue(privacy.scan("README.md", "9876543210"))

    def test_kerned_project_names_pass_but_a_street_fails(self):
        self.assertEqual(
            privacy.scan_resume("r", self.pdf(b"W\narp\nLane W\nARP\nPro\nxy\nLane")),
            [],
        )
        self.assertTrue(privacy.scan_resume("r", self.pdf(b"12 Station Lane")))


if __name__ == "__main__":
    unittest.main()
