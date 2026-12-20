"""Colours, gradients and the per-theme palette for the contribution city."""
from __future__ import annotations


THEMES = {
    "light": {
        "sky": ("#bfe4fb", "#eef8ff"), "ground": ("#dce9da", "#c7d9c5"), "edge": "#9fb5a8", "street": "#c2d0c4",
        "park": "#9ad58a", "leaf": "#3f9b4b", "trunk": "#7a5a3a", "asphalt": "#76827c",
        "text": "#1d2a24", "muted": "#52645c", "label": "#f4f7f5", "fog": "#eef5ee", "win": "#ffffff", "win_on": 0.55,
        "water": ("#9bd9f3", "#4ba8d8"), "wave": "#ffffff", "pond": ("#b4e6f7", "#5eb7dc"),
        "bank": "#d8d2b8", "pool": ("#9fe6ff", "#3eb0e4"), "pool_edge": "#f4fbff",
        "roof": "#d3ddd5", "solar": "#3b6ea5",
        "flower": ("#ff7aa8", "#ffd24d", "#ffffff", "#b98cff"), "firefly": "#fff2a8", "bird": "#3c4a54",
        "people": ("#e5484d", "#3e8ef7", "#f5b82e", "#7a5ad6", "#2bb673", "#ff8a3d"),
        "duck": "#ffd84d", "duck_beak": "#f08a24", "boat": "#f7f3e8", "sail": "#e5484d",
        "shade": "#1d3a2a", "lamp": "#fff3b0",
        "levels": ["#9fe3b0", "#5fd47f", "#2bbf62", "#169e4c", "#0e7b3b", "#095c2d"],
    },
    "dark": {
        "sky": ("#0b1324", "#04060b"), "ground": ("#141d2b", "#0b1018"), "edge": "#0a0f17", "street": "#1c2738",
        "park": "#173c27", "leaf": "#2e7d42", "trunk": "#4a3524", "asphalt": "#1f2630",
        "text": "#e6edf3", "muted": "#8b98a8", "label": "#7d8a99", "fog": "#0b1324", "win": "#ffe9a8", "win_on": 0.9,
        "water": ("#1b5279", "#0b2640"), "wave": "#6cc0f0", "pond": ("#1a587c", "#0a2538"),
        "bank": "#2d3a3c", "pool": ("#58c7f2", "#12658e"), "pool_edge": "#bfefff",
        "roof": "#1c2937", "solar": "#204a78",
        "flower": ("#7c4f74", "#7d7548", "#9aa8ba", "#5c4d8a"), "firefly": "#ffe680", "bird": "#aab7c6",
        "people": ("#ff6b70", "#6fa8ff", "#ffd166", "#a992ff", "#57d693", "#ffa35c"),
        "duck": "#ffd84d", "duck_beak": "#f08a24", "boat": "#cdd8e0", "sail": "#ff6b6b",
        "shade": "#07111a", "lamp": "#fff3b0",
        "levels": ["#14532d", "#16733b", "#1f9a4e", "#2bc265", "#57e08a", "#a3f5bf"],
    },
}


def rgb(c):
    return [int(c[i:i + 2], 16) for i in (1, 3, 5)]


def mix(c, other, f):
    return "#%02x%02x%02x" % tuple(round(a + (b - a) * f) for a, b in zip(rgb(c), rgb(other)))


def grad(gid, c0, c1):
    return (f'<linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="{c0}"/><stop offset="1" stop-color="{c1}"/></linearGradient>')
