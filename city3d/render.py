"""Render the 3D city to looping animated WebPs for the README.

Four views (full year and last 3 months, 3D and top) in day and night.

    GITHUB_TOKEN=... uv run --with playwright --with pillow python city3d/render.py <login> [--out DIR] [--no-fetch]

Writes city-<range>-<view>-<theme>.webp. Without a token (or with --no-fetch) only the
base snapshot is drawn.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))

from citykit import FetchError, fetch  # noqa: E402

# (range, view, width, height) of the render; the page crops each frame to the city's bounds.
SHOTS = (
    ("full", "iso", 1800, 530),
    ("full", "top", 1800, 400),
    ("3m", "iso", 1800, 1000),
    ("3m", "top", 1500, 920),
)
THEMES = ("light", "dark")
LOOP_S = 6.0
FPS = 10
QUALITY = 72
# camo, GitHub's image proxy, refuses anything over 5 MB.
MAX_BYTES = 4_500_000


def build(live: Path | None, today: str, html: Path) -> None:
    cmd = [sys.executable, str(HERE / "build.py"), "--today", today, "--out", str(html)]
    if live:
        cmd += ["--live", str(live)]
    subprocess.run(cmd, check=True)


def encode(frames: list, path: Path) -> None:
    frames[0].save(path, format="WEBP", save_all=True, append_images=frames[1:],
                   duration=round(1000 / FPS), loop=0, quality=QUALITY, method=6,
                   minimize_size=True, allow_mixed=True)


def shoot(html: Path, out: Path) -> list[Path]:
    from PIL import Image
    from playwright.sync_api import sync_playwright

    out.mkdir(parents=True, exist_ok=True)
    written = []
    n = round(LOOP_S * FPS)
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                                          "--ignore-gpu-blocklist"])
        for rng, view, w, h in SHOTS:
            for theme in THEMES:
                name = f"{rng}/{view}/{theme}"
                page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
                errors = []
                page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
                page.goto(f"{html.as_uri()}?shot=1&theme={theme}&view={view}&range={rng}")
                page.wait_for_function("typeof window.__capture === 'function'", timeout=60000)
                frames = []
                for i in range(n):
                    url = page.evaluate("([t, T]) => window.__capture('image/png', 1, t, T)",
                                        [i * LOOP_S / n, LOOP_S])
                    frames.append(Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1]))).convert("RGB"))
                if errors:
                    raise RuntimeError(f"{name}: {errors[0]}")
                path = out / f"city-{rng}-{view}-{theme}.webp"
                encode(frames, path)
                if path.stat().st_size > MAX_BYTES:
                    raise RuntimeError(f"{name}: {path.stat().st_size:,} B is over the {MAX_BYTES:,} B camo budget")
                written.append(path)
                page.close()
        browser.close()
    return written


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("user", nargs="?", default=os.environ.get("GITHUB_USER"))
    ap.add_argument("--out", default=str(HERE / "out"))
    ap.add_argument("--today", default=datetime.now(UTC).date().isoformat())
    ap.add_argument("--no-fetch", action="store_true")
    args = ap.parse_args()

    token = os.environ.get("GITHUB_TOKEN")
    with tempfile.TemporaryDirectory() as tmp:
        live = None
        if not args.no_fetch:
            if not (args.user and token):
                ap.error("need a login and GITHUB_TOKEN, or pass --no-fetch")
            try:
                weeks = fetch(args.user, token)
            except FetchError as e:
                print(f"render.py: {e} (images left untouched)", file=sys.stderr)
                return 1
            live = Path(tmp) / "live.json"
            live.write_text(json.dumps(weeks), encoding="utf-8")
        # The page loads three.min.js by relative path, so it is built next to it.
        html = HERE / "interactive.html"
        build(live, args.today, html)
        written = shoot(html, Path(args.out))
    for f in written:
        print(f"render.py: {f.name} {f.stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
