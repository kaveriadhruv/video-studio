"""Frame-by-frame check of a rendered 3D episode: every frame is decoded (small) and tested for
- flat frames (camera inside an object, black/blank frames),
- sudden jumps inside a shot (pops, flicker) - jumps are only allowed at shot cuts,
and contact sheets are saved around every cut for a visual look."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

W, H = 90, 160


def frames(video: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(video), "-vf", f"scale={W}:{H}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)


def review(video: Path, cuts: list[float], fps: int = 30, sheet_dir: Path | None = None) -> dict:
    f = frames(video).astype(np.float32)
    # ignore the caption band (lower-middle) so word changes don't count as jumps
    body = np.concatenate([f[:, :int(H * 0.55)], f[:, int(H * 0.8):]], axis=1)
    std = body.reshape(len(f), -1, 3).std(1).mean(1)
    diff = np.abs(np.diff(body, axis=0)).mean((1, 2, 3))
    cut_frames = {int(round(c * fps)) for c in cuts}
    near_cut = lambda k: any(abs(k - c) <= 1 for c in cut_frames)
    med = float(np.median(diff)) + 1e-6
    problems = []
    flat = [k for k in range(len(f)) if std[k] < 6 and not near_cut(k)]
    if flat:
        problems.append(f"{len(flat)} flat/blocked frames near {sorted({round(k / fps, 1) for k in flat})[:6]}s")
    # a pop/flicker is a spike: one frame change much bigger than the motion just before and after it
    nb = np.maximum(np.concatenate([[0], diff[:-1]]), np.concatenate([diff[1:], [0]]))
    jumps = [k + 1 for k in range(len(diff)) if diff[k] > max(15.0, 3 * nb[k], 8 * med) and not near_cut(k + 1)]
    if jumps:
        problems.append(f"{len(jumps)} sudden pops inside shots at {sorted({round(k / fps, 2) for k in jumps})[:6]}s")
    if sheet_dir:
        sheet_dir.mkdir(parents=True, exist_ok=True)
        cs = sorted(cut_frames)
        sheet = Image.new("RGB", (W * 6, H * len(cs)))
        for r, c in enumerate(cs):
            for j, k in enumerate(range(c - 3, c + 3)):
                if 0 <= k < len(f):
                    sheet.paste(Image.fromarray(f[k].astype(np.uint8)), (j * W, r * H))
        sheet.save(sheet_dir / "cuts.jpg", quality=85)
    return {"frames": len(f), "problems": problems, "max_jump": round(float(diff.max()), 1),
            "median_motion": round(med, 2), "min_detail": round(float(std.min()), 1)}


if __name__ == "__main__":
    import sys
    v = Path(sys.argv[1])
    cuts = json.loads((v.parent / "work" / "cuts.json").read_text())
    print(review(v, cuts, sheet_dir=v.parent / "review"))
