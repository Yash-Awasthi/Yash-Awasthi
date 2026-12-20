# Changelog

For the contribution-city generator (`scripts/citykit/` + `.github/city.py`) and the
profile tooling around it. The version in a tag matches the version the SVGs carry in
their provenance comment (`<!-- citykit 1.0.0 · data … · commit … -->`), so a file on
disk names the release that drew it.

## 2.0.0 — 2026-12-20

A richer, livelier city and a cleaner profile header.

### Added

- Merged buildings: adjacent days across weeks or weekdays can stay separate or fuse
  into a slab, twin towers with a skybridge, or a slab with a rooftop swimming pool
  (duck and floating ring included), chosen deterministically per pair.
- Ponds for every 2x2 empty block inside active weeks, with ripples, a duck and a ring;
  remaining quiet cells become grass parks with trees, swaying tufts and flowers.
- Rivers widen with the quiet spell they mark (so a 17-week gap is a broad river),
  flow continuously, carry boats/ducks, and are labelled compactly (`3wk`).
- More animation: stepped skyscrapers with beacons and lit lifts, twinkling windows,
  drifting clouds, flapping birds, cars, walkers, swaying trees/grass, bobbing boats,
  ducks and rings, fireflies at night.
- Theme-specific scenes: sun, clouds and birds by day; moon, stars, shooting stars,
  fireflies, lanterns and a blinking night flight by night.
- Seeded city mood (derived from the calendar's totals and dates): hot-air balloons,
  cloud count, cars, vans, walkers and their dogs vary per year while staying
  byte-identical for the same calendar.
- More animated life: fountains, koi and lily pads in ponds, spinning rooftop turbines,
  flapping flags, neon signs, chimney puffs, solar roofs, benches, butterflies, kerb
  lamps, extra ducks/boats and glowing water sparkles.
- Eagle-eye top view renderer (`citykit.top.render_top`) plus an interactive preview
  camera: drag up/down or press `V`/Eagle top to fly between the isometric city and
  the real top view, with slow animated transitions, hover tooltips, pause, speed,
  pan and zoom.
- Daily generated views: full-year and recent 3-month windows, each in 45° isometric
  and top view, light and dark (8 SVGs) with four linked view buttons in the README.
- Building spawn plays like a loading bar: staggered rise plus a thin progress bar that
  sweeps across once, started when the README image first loads/enters view.
- Fixed rooftop-garden trees being anchored at ground level (they now sit on the roof);
  merged blocks no longer carry a "Merged block" tooltip heading.
- Layout: flat week axis (no slant), flatter day axis, latest weeks on the right and in
  painter front, and normalised tower heights (max 84).

### Changed

- Reduced motion now stops only the entrance rise/fade and makes buildings visible;
  ambient motion stays on, so the city still animates when the OS asks for less motion.
- The SVG budget is 128 KiB per theme; the richer drawing sits around 113–122 KiB.
- `README.md` drops the hand-written banner and the generated `Now` line; `gen_now.py`,
  `now.json`, `tests/test_now.py` and `assets/header.svg` are removed.

## 1.0.0 — 2026-11-24

The first tagged release. Everything before it was a single script edited in place,
so nothing older is reconstructable from a tag.

### Added

- `stats.py`: total, longest streak and busiest month for the same calendar the
  drawing uses, written to `assets/city-stats.json` and rendered as one line under
  the image (`<!-- city:start/end -->`).
- A legend line inside both SVGs stating that a tower is one day and its height the
  contributions of that day, and that a river is a run of quiet weeks.
- `<desc>` carries the same sentence as the visible caption, so alt text and captions
  cannot disagree.
- Provenance comment in every SVG: generator version, data range, commit.
- `@media (prefers-reduced-motion: reduce)` — every animation stops, and buildings
  that start hidden are made visible.
- Guards: `scripts/pin_claims.py` (claims pinned to a file **and** a line),
  `scripts/audit_claims.py` (quarterly number, live link, licence and last-commit audit).
- `docs/AUDIT.md`, `docs/CI.md`, `docs/DEPENDENCIES.md`, `docs/PRIVACY.md`.

### Changed

- `PAD_B` 56 → 76 to give the legend its own band; viewBox height 349 → 369.
- Badge colours moved into the city's water/leaf ramp and made to pass 4.5:1 against
  white text (LinkedIn was 3.89:1).
- README's banner is 120 px tall instead of 200.

### Known limits

- Each tower's colour is a colour channel; the ramp is distinguishable under
  simulated deuteranopia (adjacent ΔE ≥ 14.7), but height is the primary encoding.
- The 360 × 640 first screen cannot hold the name, the sentence and the badges at
  once on GitHub; the measurements are in `plan.md` (M5.1.2).

## Releasing

1. Change the drawing or the tooling.
2. Bump `__version__` in `scripts/citykit/__init__.py` and add a section here.
3. Re-render (`GITHUB_TOKEN=… python3 .github/city.py`) so the assets carry the new
   version, then `python3 scripts/gen_readme.py --write`.
4. Commit, then tag: `git tag city-v2.0.0 && git push origin city-v2.0.0`.
