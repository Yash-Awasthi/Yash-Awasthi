#!/usr/bin/env python3
"""Fail when the public page gains data that must never be published.

Rules live in docs/PRIVACY.md. This script enforces the mechanical part:
no phone number, no street address, no credential-shaped string, in README.md,
in the committed SVG assets, or in the published resume (web page and PDF).

    python3 scripts/check_privacy.py            # README + assets
    python3 scripts/check_privacy.py --resume   # also fetch and read the published resume

The PDF needs no dependency: text inside it is found by decompressing its
FlateDecode streams and reading the text operators, which is enough to notice a
phone number or a street address.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import re
import sys
import urllib.request
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
ASSETS = ROOT / "assets"
RESUME = (
    "https://yash-portfolio-nine-navy.vercel.app/resume",
    "https://yash-portfolio-nine-navy.vercel.app/Yash-Vaibhav-Awasthi-Resume.pdf",
)

# The owner publishes this number in the resume PDF, and only there. Hashed to keep it out of the repo.
PDF_PHONE_SHA256 = "6a14fb62fe1526c80e66e5f16f56c212308eb47974c7e5c2cd53dc9022175118"

PHONE = [
    re.compile(r"\+91[\s\-()]?\d{5}[\s\-]?\d{5}"),  # +91 XXXXX XXXXX
    re.compile(r"(?<![0-9.])\b[6-9]\d{4}[\s\-]\d{5}\b"),  # Indian mobile, split
    re.compile(r"(?<![0-9.])\b[6-9]\d{9}\b"),  # Indian mobile, unspaced
]
ADDRESS = re.compile(
    # "Warp Lane" is a project name, not a street
    r"\b(?:street|(?<!warp\s)lane|colony|apartment|flat\s+no|pin\s?code|pincode|house\s+no|"
    r"sector\s+\d+|plot\s+no|near\s+\w+\s+(?:temple|school|market))\b",
    re.IGNORECASE,
)
SECRETS = [
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"\bsk-[A-Za-z0-9]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"\bsk-gw-[A-Za-z0-9]{10,}"),
]


def scan(label: str, text: str, allowed_phone: str = "") -> list[str]:
    problems = []
    for rx in PHONE:
        for m in rx.finditer(text):
            digits = re.sub(r"\D", "", m.group(0))[-10:]
            if hashlib.sha256(digits.encode()).hexdigest() == allowed_phone:
                continue
            problems.append(f"{label}: phone-like value {m.group(0)!r}")
    for m in ADDRESS.finditer(text):
        problems.append(f"{label}: address-like text {m.group(0)!r}")
    for rx in SECRETS:
        for m in rx.finditer(text):
            problems.append(f"{label}: credential-shaped string {m.group(0)[:12]}…")
    return problems


def pdf_text(data: bytes) -> str:
    """Best-effort text from a PDF: decompress each stream and keep the text operators.

    Literal `(…)` strings and hex `<…>` strings are both read, so a contact block
    typeset either way shows up. Fonts that ship a custom encoding without a
    ToUnicode map can still hide text; `main` reports how much was readable so a
    thin result is visible instead of passing silently.
    """
    out = []
    for m in re.finditer(rb"stream\r?\n(.*?)endstream", data, re.S):
        raw = m.group(1)
        try:
            raw = zlib.decompress(raw)
        except zlib.error:
            continue
        for t in re.findall(rb"\((.*?)(?<!\\)\)", raw, re.S):
            out.append(t.decode("latin-1", "replace"))
        for h in re.findall(rb"<([0-9A-Fa-f]{4,})>", raw):
            try:
                out.append(bytes.fromhex(h.decode()).decode("utf-16-be", "replace"))
            except ValueError:
                continue
    return "\n".join(out)


def html_text(data: bytes) -> str:
    """Visible text of a page. Comments go first: React splits one string with `<!-- -->`."""
    page = re.sub(r"<!--.*?-->", "", data.decode("utf-8", "replace"), flags=re.S)
    page = re.sub(r"<(script|style)\b.*?</\1\s*>", " ", page, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page)))


def resume_text(data: bytes) -> str:
    return pdf_text(data) if data.startswith(b"%PDF-") else html_text(data)


def scan_resume(name: str, data: bytes) -> list[str]:
    text = resume_text(data)
    if not data.startswith(b"%PDF-"):
        return scan(name, text)
    # Kerning splits words, so the project names "Warp Lane" and "WARP Proxy Lane" need a loose match.
    text = re.sub(r"w\s*arp\s*(?:pro\s*xy\s*)?lane", "WarpLane", text, flags=re.I)
    return scan(name, text, PDF_PHONE_SHA256)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--resume",
        action="store_true",
        help="also fetch and scan the published resume page and PDF",
    )
    args = ap.parse_args()

    problems = scan("README.md", README.read_text(encoding="utf-8"))
    for svg in sorted(ASSETS.glob("*.svg")):
        problems += scan(svg.name, svg.read_text(encoding="utf-8"))

    if args.resume:
        for url in RESUME:
            name = url.rsplit("/", 1)[-1]
            try:
                with urllib.request.urlopen(url, timeout=60) as r:  # noqa: S310 - published URL
                    data = r.read()
            except Exception as e:  # noqa: BLE001 - any fetch failure is a failure to check
                problems.append(f"{name}: could not fetch {url}: {e!r}")
                continue
            text = resume_text(data)
            if len(text) < 200:
                problems.append(
                    f"{name}: extracted only {len(text)} characters of text; read it by hand"
                )
            problems += scan_resume(name, data)
            print(f"ok   {name} {len(data):,} B, {len(text):,} chars of text scanned")

    for p in problems:
        print(f"FAIL {p}")
    print(f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
