"""2.5D parallax: a depth map makes near objects move more than the background (no AI morphing)."""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from PIL import Image


@lru_cache(maxsize=1)
def _model():
    from transformers import pipeline
    return pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device="cpu")


def depth_map(img: Image.Image) -> np.ndarray:
    """Returns float32 depth in [0,1] (1 = near), same size as img."""
    small = img.copy()
    small.thumbnail((518, 518))
    d = np.asarray(_model()(small)["depth"], dtype=np.float32)
    d = (d - d.min()) / max(1e-6, d.max() - d.min())
    import cv2
    d = cv2.GaussianBlur(d, (0, 0), 3)  # soft edges = fewer tearing artifacts
    return cv2.resize(d, img.size, interpolation=cv2.INTER_LINEAR)


def parallax_frame(img_np: np.ndarray, depth: np.ndarray, box, W: int, H: int, t: float, motion: str) -> Image.Image:
    """Crop `box` from the padded image and add depth-based parallax for progress t in [0,1]."""
    import cv2
    x0, y0, x1, y1 = box
    xs = np.linspace(x0, x1, W, dtype=np.float32)
    ys = np.linspace(y0, y1, H, dtype=np.float32)
    mx, my = np.meshgrid(xs, ys)
    d = cv2.remap(depth, mx, my, cv2.INTER_LINEAR)
    e = t * t * (3 - 2 * t) - 0.5  # -0.5 .. 0.5
    amp = 0.035 * W
    dx = dy = 0.0
    if motion in ("pan_left", "pan_right", "zoom_in", "zoom_out"):
        dx = (1 if motion != "pan_left" else -1) * amp * e
    if motion in ("pan_up", "pan_down"):
        dy = (1 if motion == "pan_down" else -1) * amp * e
    # near pixels shift more; plus a slight "push-in" on near objects
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    push = 1 + 0.04 * (t if motion != "zoom_out" else 1 - t) * d
    sx = cx + (mx - cx) / push - dx * d
    sy = cy + (my - cy) / push - dy * d
    out = cv2.remap(img_np, sx, sy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return Image.fromarray(out)
