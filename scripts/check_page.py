#!/usr/bin/env python3
"""Offline guards on the page a reader sees: README shape, images, city stills, themes.

No network, no dependencies. Exit 1 with one FAIL line per problem.

    python3 scripts/check_page.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
# The stills live on their own branch, force-pushed by contrib-city.yml, so master keeps no image history.
CITY_BASE = "https://raw.githubusercontent.com/Yash-Awasthi/Yash-Awasthi/city/"
CITY_STILLS = [f"city-{r}-{v}-{t}.webp" for r in ("full", "3m") for v in ("iso", "top") for t in ("light", "dark")]


def check_city_stills(text=None) -> list[str]:
    """All four views appear in both themes, from the city branch."""
    text = README.read_text(encoding="utf-8") if text is None else text
    problems = [f"README.md does not show {name}" for name in CITY_STILLS if CITY_BASE + name not in text]
    if not problems:
        print(f"ok   city  {len(CITY_STILLS)} stills, 4 views x 2 themes")
    return problems


# §12 of plan.md: 40–60 lines at W1, 60–90 at W2. The collapsed archive (M4.2.2)
# and the generated Now line are why this moved; raising it again is a reviewed change.
README_MAX_LINES = 80


def check_readme_lines() -> list[str]:
    lines = README.read_text(encoding="utf-8").count("\n") + 1
    if lines > README_MAX_LINES:
        return [f"README.md is {lines} lines, over the {README_MAX_LINES}-line budget"]
    print(f"ok   lines README.md {lines} (budget {README_MAX_LINES})")
    return []


def check_images_and_links() -> list[str]:
    """Every image states what it is, and every link goes somewhere."""
    text = README.read_text(encoding="utf-8")
    problems = []
    for m in re.finditer(r"<img\b[^>]*>", text):
        tag = m.group(0)
        if not re.search(r"\balt=", tag):
            problems.append(f"<img> without alt: {tag[:80]}")
    for m in re.finditer(r"!\[([^\]]*)\]\(([^)]*)\)", text):
        alt, src = m.group(1), m.group(2)
        if not alt.strip():
            problems.append(f"markdown image without alt text: {src[:80]}")
        if not src.strip():
            problems.append("markdown image without a source")
    for m in re.finditer(r"\[([^\]]*)\]\(\s*\)", text):
        problems.append(f"link without a destination: [{m.group(1)}]()")
    for m in re.finditer(r"<a\b[^>]*href\s*=\s*[\"']\s*[\"']", text):
        problems.append(f"anchor without a destination: {m.group(0)[:80]}")
    if not problems:
        imgs = len(re.findall(r"<img\b[^>]*>", text)) + len(re.findall(r"!\[", text))
        print(f"ok   alt   {imgs} images, every link has a destination")
    return problems


PLACEHOLDERS = ("coming soon", "todo", "tbd", "lorem ipsum", "placeholder", "example.com",
                "your-name", "yourname")


def contrast_on_white(hex_colour: str) -> float:
    """WCAG 2.1 relative contrast of white text on `hex_colour`."""
    def channel(c: int) -> float:
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(int(hex_colour[i:i + 2], 16)) for i in (1, 3, 5))
    luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return (1.05) / (luminance + 0.05)


BADGE_MIN_CONTRAST = 4.5  # WCAG AA for normal text


def check_badge_contrast() -> list[str]:
    """White badge text must stay readable on every badge colour (M5.1)."""
    data = json.loads((ROOT / "projects.json").read_text(encoding="utf-8"))
    problems, seen = [], []
    for link in data["profile"]["links"]:
        ratio = contrast_on_white("#" + link["color"])
        seen.append(f"{link['label']} {ratio:.2f}:1")
        if ratio < BADGE_MIN_CONTRAST:
            problems.append(f"badge {link['label']} #{link['color']} is {ratio:.2f}:1 on white text, "
                            f"under {BADGE_MIN_CONTRAST}:1")
    if not problems:
        print(f"ok   a11y  {len(seen)} badge colours, contrast {' / '.join(seen)}")
    return problems


def check_no_placeholders() -> list[str]:
    """Sections exist because the content does, never to fill a gap (M4.1.2)."""
    text = README.read_text(encoding="utf-8").lower()
    problems = [f"README.md contains the placeholder {word!r}" for word in PLACEHOLDERS if word in text]
    problems += [f"README.md links to a bare {m!r}" for m in re.findall(r"\]\((\#[^)]*|)\)", text)]
    if not problems:
        print("ok   text  no placeholders, no empty link targets")
    return problems


REVIEW = ROOT / "docs" / "REVIEW.md"
REVIEW_MAX_DAYS = 100


def check_review_freshness(today=None) -> list[str]:
    """A recorded review date is only worth having if it has to be current (M6.1.1)."""
    from datetime import date

    text = REVIEW.read_text(encoding="utf-8")
    dates = re.findall(r"^\| (\d{4}-\d{2}-\d{2}) \|", text, re.MULTILINE)
    if not dates:
        return ["docs/REVIEW.md records no review date (expected a | YYYY-MM-DD | row in Passes)"]
    last = max(date.fromisoformat(d) for d in dates)
    age = ((today or date.today()) - last).days
    if age > REVIEW_MAX_DAYS:
        return [f"the last review was {age} days ago ({last}); docs/REVIEW.md allows {REVIEW_MAX_DAYS}"]
    print(f"ok   review  last pass {last} ({age} day(s) ago, budget {REVIEW_MAX_DAYS})")
    return []


def check_hosts_documented() -> list[str]:
    """A new external host is a new dependency; docs/DEPENDENCIES.md must name it."""
    from urllib.parse import urlparse

    text = README.read_text(encoding="utf-8")
    urls = re.findall(r'(?:href|src)="(https?://[^"]+)"', text)
    urls += re.findall(r'srcset="(https?://[^"]+)"', text)
    urls += re.findall(r"\]\((https?://[^)]+)\)", text)
    documented = (ROOT / "docs" / "DEPENDENCIES.md").read_text(encoding="utf-8")
    hosts = sorted({urlparse(u).netloc for u in urls})
    problems = [f"{h} is used by README.md but not listed in docs/DEPENDENCIES.md"
                for h in hosts if h not in documented]
    if not problems:
        print(f"ok   hosts {len(hosts)} hosts, {len(urls)} URLs, all documented")
    return problems


def main() -> int:
    problems = (check_readme_lines() + check_images_and_links() + check_city_stills()
                + check_no_placeholders() + check_badge_contrast() + check_review_freshness()
                + check_hosts_documented())
    for p in problems:
        print(f"FAIL {p}")
    print(f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
