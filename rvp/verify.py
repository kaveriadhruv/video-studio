"""Quality checks for a rendered video, YouTube upload verification, and a frame contact sheet."""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

from PIL import Image, ImageStat


def probe(video: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
                          "-of", "json", str(video)], capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    return {"width": v["width"], "height": v["height"], "duration": float(d["format"]["duration"]),
            "has_audio": any(s["codec_type"] == "audio" for s in d["streams"])}


def contact_sheet(video: Path, out: Path, n: int = 8) -> list[float]:
    """Saves n frames side by side (small) and returns each frame's brightness."""
    dur = probe(video)["duration"]
    frames, bright = [], []
    for k in range(n):
        t = dur * (k + 0.5) / n
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1",
                              "-vf", "scale=180:320", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                             capture_output=True, check=True).stdout
        im = Image.frombytes("RGB", (180, 320), raw)
        frames.append(im)
        bright.append(round(sum(ImageStat.Stat(im.convert("L")).mean), 1))
    sheet = Image.new("RGB", (180 * n, 320))
    for k, im in enumerate(frames):
        sheet.paste(im, (180 * k, 0))
    sheet.save(out, quality=80)
    return bright


def check_video(video: Path, sheet: Path) -> dict:
    info = probe(video)
    info["brightness"] = contact_sheet(video, sheet)
    problems = []
    if (info["width"], info["height"]) != (1080, 1920):
        problems.append(f"resolution {info['width']}x{info['height']} (need 1080x1920)")
    if not 30 <= info["duration"] <= 100:
        problems.append(f"duration {info['duration']:.1f}s (need 30-100s)")
    if not info["has_audio"]:
        problems.append("no audio")
    if sum(b < 12 for b in info["brightness"]) >= 3:
        problems.append("several black frames")
    info["problems"] = problems
    return info


def check_youtube(video_id: str, wait_s: int = 600) -> dict:
    from .youtube import get_service
    yt = get_service()
    t0 = time.time()
    while True:
        items = yt.videos().list(part="status,processingDetails,contentDetails", id=video_id).execute().get("items", [])
        if not items:
            res = {"found": False}
        else:
            st, pd = items[0]["status"], items[0].get("processingDetails", {})
            res = {"found": True, "uploadStatus": st.get("uploadStatus"), "privacy": st.get("privacyStatus"),
                   "processing": pd.get("processingStatus"), "duration": items[0]["contentDetails"].get("duration")}
            if res["uploadStatus"] in ("processed", "rejected", "failed", "deleted"):
                break
        if time.time() - t0 > wait_s:
            break
        time.sleep(30)
    res["ok"] = res.get("found") and res.get("uploadStatus") == "processed"
    return res
