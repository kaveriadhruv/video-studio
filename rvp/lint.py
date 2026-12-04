"""Script checker for the viral format. The writer must run `python studio.py lint scripts/epNNN.json`
and rewrite until it prints OK. Returns a list of problems (empty = pass)."""
from __future__ import annotations

import json
import re
from pathlib import Path

SETS = {"bakery", "kitchen", "classroom", "living_room", "lab", "library", "hospital", "castle", "spaceship",
        "bedroom", "school", "stage", "street", "town", "park", "forest", "trail", "camp", "bus", "fair", "beach",
        "desert", "snow", "rooftop", "sky", "space"}
BANNED = re.compile(r"rob(lox|ux)", re.I)
WPS = 2.6  # narration words per second at the usual +6% rate


def lint(path: str | Path) -> list[str]:
    ep = json.loads(Path(path).read_text(encoding="utf-8"))
    shots = ep.get("shots", [])
    p = []
    if not 12 <= len(shots) <= 16:
        p.append(f"{len(shots)} shots (need 12-16)")
    words = sum(len(s.get("text", "").split()) for s in shots)
    secs = words / WPS + 1.5
    if not 90 <= words <= 125:
        p.append(f"{words} words, ~{secs:.0f}s (need 90-125 words = 35-45s)")
    for i, s in enumerate(shots, 1):
        n = len(s.get("text", "").split())
        if n > 12:
            p.append(f"shot {i}: {n} words (max 12)")
        sc = s.get("scene")
        if not isinstance(sc, dict):
            p.append(f"shot {i}: missing 'scene' spec")
        elif sc.get("set") not in SETS:
            p.append(f"shot {i}: set '{sc.get('set')}' not in LIBRARY.md")
    if shots:
        label = (shots[0].get("scene") or {}).get("label", "")
        if not label:
            p.append("shot 1: missing hook 'label' (2-5 words + emoji)")
        elif not 2 <= len(label.split()) <= 7 or label.isascii():
            p.append(f"shot 1: hook label '{label}' must be 2-6 words + 1 emoji")
        last = shots[-1].get("text", "").strip()
        if last.endswith("?"):
            p.append("last line is a question; end with a line that loops back into shot 1 (put the question in the description)")
    if len(ep.get("title", "")) > 60:
        p.append(f"title {len(ep['title'])} chars (max 60)")
    if BANNED.search(json.dumps(ep)):
        p.append("mentions the banned platform name")
    return p
