"""Image generator via Gemini API (keeps characters consistent by passing a reference image)."""
from __future__ import annotations

import base64
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from .core import ROOT

MODEL = "gemini-2.5-flash-image"


def _key() -> str:
    k = os.environ.get("GEMINI_API_KEY") or (ROOT / "credentials" / "gemini_key.txt").read_text(encoding="utf-8")
    m = re.search(r"(AIza[0-9A-Za-z_\-]{30,}|AQ\.[0-9A-Za-z_.\-]{20,})", k)
    if not m:
        raise SystemExit("No Gemini key found")
    return m.group(0)


def _call(parts: list) -> bytes:
    body = {"contents": [{"parts": parts}],
            "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "9:16"}}}
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": _key()})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            res = json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Gemini HTTP {e.code}: {e.read().decode()[:300]}")
    for p in res["candidates"][0]["content"]["parts"]:
        if "inlineData" in p:
            return base64.b64decode(p["inlineData"]["data"])
    raise RuntimeError("Gemini returned no image")


def generate(shots: dict, out_dir: Path, ref: Path | None = None) -> Path:
    """Shot 0 is generated from text; later shots get shot 0 (or `ref`) as a character reference."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for i, s in enumerate(shots["shots"]):
        dst = out_dir / f"{s['id']}.png"
        if dst.exists():
            continue
        parts = [{"text": s["prompt"] + ". Vertical 9:16 frame, no text or letters in the image."}]
        r = ref if ref and ref.exists() else None
        if r:
            parts.insert(0, {"inlineData": {"mimeType": "image/png", "data": base64.b64encode(r.read_bytes()).decode()}})
            parts[1]["text"] = ("Keep the characters' faces, hair and outfits exactly like in the reference image. "
                                + parts[1]["text"])
        dst.write_bytes(_call(parts))
        if ref is None:
            ref = dst
        print(s["id"], "ok", flush=True)
        time.sleep(2)
    return out_dir


if __name__ == "__main__":
    generate(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), Path(sys.argv[2]))
