"""Procedural blocky-world backgrounds. Each scene: (W, H, horizon_y, seed) -> RGB image."""
from __future__ import annotations

import random
from functools import lru_cache

from PIL import Image, ImageDraw

from .characters import OUTLINE, shade

SCENES = ["park", "bedroom", "obby", "city", "night", "school"]


def _grad(W, H, top, bot, y0=0, y1=None, img=None):
    img = img or Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    y1 = y1 or H
    for y in range(y0, y1):
        t = (y - y0) / max(1, y1 - y0 - 1)
        d.line([(0, y), (W, y)], fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)))
    return img


def _studs(d, W, y0, y1, base, step):
    lite, dark = shade(base, 1.12), shade(base, 0.9)
    for y in range(int(y0), int(y1), step):
        d.line([(0, y), (W, y)], fill=dark, width=2)
    for x in range(0, W, step):
        d.line([(x, y0), (x, y1)], fill=dark, width=2)
    r = step * 0.26
    for y in range(int(y0), int(y1), step):
        for x in range(0, W, step):
            cx, cy = x + step / 2, y + step / 2
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=lite)


def _clouds(d, W, ymax, rnd, n=5, col=(255, 255, 255)):
    for _ in range(n):
        x, y, s = rnd.uniform(-50, W), rnd.uniform(ymax * 0.12, ymax * 0.7), rnd.uniform(0.6, 1.3) * W * 0.12
        for dx, dy, k in ((0, 0, 1), (s * 0.6, -s * 0.25, 0.8), (s * 1.1, 0, 0.9)):
            d.rounded_rectangle((x + dx, y + dy, x + dx + s * k, y + dy + s * 0.45 * k), radius=s * 0.2, fill=col)


def _block_tree(d, x, base, s):
    d.rectangle((x - s * 0.15, base - s * 0.9, x + s * 0.15, base), fill=(120, 80, 45), outline=OUTLINE, width=3)
    for dx, dy, k in ((-0.45, -1.5, 0.6), (0.0, -1.85, 0.7), (0.4, -1.45, 0.55)):
        w = s * k
        g = (60, 170, 70) if dy != -1.85 else (75, 190, 85)
        d.rectangle((x + dx * s - w / 2, base + dy * s - w / 2 + s * 0.3, x + dx * s + w / 2, base + dy * s + w / 2 + s * 0.3),
                    fill=g, outline=OUTLINE, width=3)


def park(W, H, hz, rnd):
    img = _grad(W, H, (95, 175, 255), (200, 235, 255), 0, hz)
    d = ImageDraw.Draw(img)
    d.ellipse((W * 0.72, H * 0.05, W * 0.72 + W * 0.18, H * 0.05 + W * 0.18), fill=(255, 225, 90))
    _clouds(d, W, hz, rnd)
    for i in range(4):
        cx = rnd.uniform(0, W)
        d.ellipse((cx - W * 0.4, hz - H * 0.06, cx + W * 0.4, hz + H * 0.08), fill=(70, 160, 80))
    d.rectangle((0, hz, W, H), fill=(88, 190, 80))
    _studs(d, W, hz, H, (88, 190, 80), max(40, W // 22))
    for x in (W * 0.1, W * 0.88, W * 0.55):
        _block_tree(d, x, hz + H * 0.02, H * 0.1)
    return img


def bedroom(W, H, hz, rnd):
    img = Image.new("RGB", (W, H), (175, 160, 230))
    d = ImageDraw.Draw(img)
    for x in range(0, W, max(30, W // 18)):
        d.rectangle((x, 0, x + W // 40, hz), fill=(165, 150, 220))
    wx, wy, ww, wh = W * 0.08, hz * 0.25, W * 0.32, hz * 0.4
    _grad(W, H, (110, 190, 255), (210, 240, 255), int(wy), int(wy + wh), img)
    d.rectangle((0, 0, wx, hz), fill=(175, 160, 230))
    d.rectangle((wx + ww, wy, W, wy + wh), fill=(175, 160, 230))
    for x in range(0, W, max(30, W // 18)):
        if x > wx + ww:
            d.rectangle((x, wy, x + W // 40, wy + wh), fill=(165, 150, 220))
    d.rectangle((wx, wy, wx + ww, wy + wh), outline=(250, 250, 250), width=14)
    d.line((wx + ww / 2, wy, wx + ww / 2, wy + wh), fill=(250, 250, 250), width=10)
    d.line((wx, wy + wh / 2, wx + ww, wy + wh / 2), fill=(250, 250, 250), width=10)
    px = W * 0.62
    d.rectangle((px, hz * 0.2, px + W * 0.22, hz * 0.2 + W * 0.28), fill=(255, 210, 80), outline=OUTLINE, width=5)
    d.polygon([(px + W * 0.11, hz * 0.2 + W * 0.05), (px + W * 0.17, hz * 0.2 + W * 0.22), (px + W * 0.04, hz * 0.2 + W * 0.12),
               (px + W * 0.18, hz * 0.2 + W * 0.12), (px + W * 0.05, hz * 0.2 + W * 0.22)], fill=(240, 80, 90))
    d.rectangle((0, hz, W, H), fill=(190, 130, 80))
    for y in range(int(hz), H, max(40, H // 24)):
        d.line((0, y, W, y), fill=(160, 105, 60), width=4)
    # desk + monitor
    dx = W * 0.62
    d.rectangle((dx, hz - H * 0.09, dx + W * 0.34, hz - H * 0.075), fill=(120, 80, 50), outline=OUTLINE, width=4)
    d.rectangle((dx + W * 0.02, hz - H * 0.075, dx + W * 0.04, hz + H * 0.02), fill=(120, 80, 50))
    d.rectangle((dx + W * 0.30, hz - H * 0.075, dx + W * 0.32, hz + H * 0.02), fill=(120, 80, 50))
    d.rectangle((dx + W * 0.08, hz - H * 0.2, dx + W * 0.27, hz - H * 0.1), fill=(30, 30, 40), outline=OUTLINE, width=5)
    d.rectangle((dx + W * 0.095, hz - H * 0.19, dx + W * 0.255, hz - H * 0.11), fill=(80, 200, 255))
    d.rectangle((dx + W * 0.15, hz - H * 0.15, dx + W * 0.19, hz - H * 0.11), fill=(60, 180, 70))
    d.rectangle((dx + W * 0.165, hz - H * 0.1, dx + W * 0.185, hz - H * 0.09), fill=(30, 30, 40))
    # bed
    d.rectangle((0, hz - H * 0.07, W * 0.3, hz + H * 0.04), fill=(80, 120, 220), outline=OUTLINE, width=5)
    d.rectangle((0, hz - H * 0.1, W * 0.1, hz - H * 0.06), fill=(250, 250, 250), outline=OUTLINE, width=4)
    return img


def obby(W, H, hz, rnd):
    img = _grad(W, H, (70, 150, 255), (180, 225, 255), 0, H)
    d = ImageDraw.Draw(img)
    _clouds(d, W, hz, rnd, 4)
    cols = [(255, 80, 80), (255, 200, 40), (60, 200, 90), (80, 140, 255), (200, 90, 255)]
    for i in range(9):
        x, y = rnd.uniform(0, W), rnd.uniform(hz * 0.3, hz * 0.95)
        w, h = rnd.uniform(0.08, 0.18) * W, H * 0.022
        c = rnd.choice(cols)
        d.polygon([(x, y), (x + w, y), (x + w + h, y - h), (x + h, y - h)], fill=shade(c, 1.2))
        d.rectangle((x, y, x + w, y + h), fill=c, outline=OUTLINE, width=3)
    d.rectangle((0, hz, W, H * 0.9), fill=(160, 165, 180))
    _studs(d, W, hz, H * 0.9, (160, 165, 180), max(40, W // 22))
    fx = W * 0.82
    d.rectangle((fx, hz - H * 0.13, fx + 10, hz), fill=(240, 240, 240))
    d.polygon([(fx + 10, hz - H * 0.13), (fx + W * 0.12, hz - H * 0.11), (fx + 10, hz - H * 0.09)], fill=(60, 200, 90))
    _grad(W, H, (255, 120, 30), (220, 40, 20), int(H * 0.9), H, img)
    return img


def city(W, H, hz, rnd):
    img = _grad(W, H, (120, 190, 255), (220, 240, 255), 0, hz)
    d = ImageDraw.Draw(img)
    _clouds(d, W, hz * 0.5, rnd, 3)
    x = -20
    while x < W:
        bw, bh = rnd.uniform(0.15, 0.3) * W, rnd.uniform(0.25, 0.55) * hz
        c = rnd.choice([(150, 160, 180), (200, 170, 140), (120, 140, 170), (180, 110, 100), (110, 120, 140)])
        d.rectangle((x, hz - bh, x + bw, hz), fill=c, outline=OUTLINE, width=4)
        ws = bw / 5
        for wy in range(int(hz - bh + ws * 0.6), int(hz - ws), int(ws * 1.3)):
            for k in range(4):
                wx = x + ws * 0.5 + k * ws * 1.1
                if wx + ws * 0.6 < x + bw:
                    d.rectangle((wx, wy, wx + ws * 0.6, wy + ws * 0.7), fill=(255, 235, 150) if rnd.random() < 0.3 else (90, 150, 210))
        x += bw + rnd.uniform(4, 20)
    d.rectangle((0, hz, W, hz + H * 0.06), fill=(200, 200, 205))
    d.rectangle((0, hz + H * 0.06, W, H), fill=(70, 72, 80))
    for xx in range(0, W, W // 4):
        d.rectangle((xx, H * 0.86, xx + W // 8, H * 0.87), fill=(255, 210, 50))
    return img


def night(W, H, hz, rnd):
    img = _grad(W, H, (10, 14, 45), (45, 45, 100), 0, hz)
    d = ImageDraw.Draw(img)
    for _ in range(120):
        x, y, r = rnd.uniform(0, W), rnd.uniform(0, hz * 0.8), rnd.choice([1.5, 2, 3])
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 230))
    mx, my, mr = W * 0.75, H * 0.12, W * 0.09
    d.ellipse((mx - mr, my - mr, mx + mr, my + mr), fill=(245, 245, 220))
    for ox, oy, r in ((-0.3, -0.2, 0.2), (0.25, 0.25, 0.15), (0.1, -0.35, 0.1)):
        d.ellipse((mx + ox * mr - r * mr, my + oy * mr - r * mr, mx + ox * mr + r * mr, my + oy * mr + r * mr), fill=(220, 220, 200))
    x = -10
    while x < W:
        hw, hh = rnd.uniform(0.18, 0.3) * W, rnd.uniform(0.08, 0.14) * H
        d.rectangle((x, hz - hh, x + hw, hz), fill=(30, 30, 55), outline=(15, 15, 30), width=4)
        d.polygon([(x - 10, hz - hh), (x + hw / 2, hz - hh - hw * 0.4), (x + hw + 10, hz - hh)], fill=(45, 30, 50))
        d.rectangle((x + hw * 0.3, hz - hh * 0.7, x + hw * 0.5, hz - hh * 0.4), fill=(255, 210, 90))
        x += hw + rnd.uniform(10, 40)
    d.rectangle((0, hz, W, H), fill=(30, 80, 45))
    _studs(d, W, hz, H, (30, 80, 45), max(40, W // 22))
    return img


def school(W, H, hz, rnd):
    img = Image.new("RGB", (W, H), (235, 222, 195))
    d = ImageDraw.Draw(img)
    d.rectangle((0, hz - H * 0.1, W, hz), fill=(140, 110, 80))
    bx0, by0, bx1, by1 = W * 0.08, hz * 0.22, W * 0.92, hz * 0.62
    d.rectangle((bx0, by0, bx1, by1), fill=(40, 90, 60), outline=(130, 90, 50), width=16)
    try:
        from PIL import ImageFont
        f = ImageFont.truetype("C:/Windows/Fonts/comic.ttf", int(W * 0.07))
        d.text((bx0 + W * 0.06, by0 + hz * 0.08), "2 + 2 = ?", font=f, fill=(240, 240, 240))
    except OSError:
        pass
    cx, cy, r = W * 0.5, hz * 0.11, W * 0.05
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255), outline=OUTLINE, width=5)
    d.line((cx, cy, cx, cy - r * 0.7), fill=OUTLINE, width=5)
    d.line((cx, cy, cx + r * 0.5, cy), fill=OUTLINE, width=5)
    t = max(40, W // 12)
    for y in range(int(hz), H, t):
        for x in range(0, W, t):
            if ((x // t) + (y // t)) % 2 == 0:
                d.rectangle((x, y, x + t, y + t), fill=(210, 210, 215))
            else:
                d.rectangle((x, y, x + t, y + t), fill=(170, 175, 185))
    return img


@lru_cache(maxsize=16)
def scene_image(name: str, W: int, H: int, hz: int, seed: int = 7) -> Image.Image:
    fn = globals().get(name if name in SCENES else "park")
    return fn(W, H, hz, random.Random(f"{name}{seed}"))
