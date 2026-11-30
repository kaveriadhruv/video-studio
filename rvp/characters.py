"""Original blocky cartoon characters, drawn procedurally with Pillow."""
from __future__ import annotations

import math
import random
from collections import OrderedDict

from PIL import Image, ImageDraw

SS = 2  # supersampling factor for smooth edges
OUTLINE = (28, 28, 38)

SKINS = ["#f6c945", "#f1c27d", "#e0ac69", "#c68642", "#8d5524", "#ffdbac"]
SHIRTS = ["#e74c3c", "#3498db", "#2ecc71", "#9b59b6", "#f39c12", "#1abc9c", "#ff6fa8", "#34495e"]
PANTS = ["#2c3e50", "#34495e", "#1f3a93", "#4a4a4a", "#6d4c41", "#145a32"]
HAIRS = ["#2b1d14", "#5a3825", "#e0b050", "#111111", "#b5522b", "#ff77aa", "#6a5acd"]


def hexc(s) -> tuple:
    if isinstance(s, (tuple, list)):
        return tuple(s)
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def make_look(key: str, spec: dict) -> dict:
    rnd = random.Random(key)
    return {
        "key": key,
        "name": spec.get("name", key.title()),
        "skin": hexc(spec.get("skin") or rnd.choice(SKINS)),
        "shirt": hexc(spec.get("shirt") or rnd.choice(SHIRTS)),
        "pants": hexc(spec.get("pants") or rnd.choice(PANTS)),
        "accent": hexc(spec.get("accent") or rnd.choice(SHIRTS)),
        "hair": spec.get("hair", rnd.choice(["short", "spiky", "long", "bob", "bun"])),
        "hair_color": hexc(spec.get("hair_color") or rnd.choice(HAIRS)),
        "hat": spec.get("hat"),  # cap | beanie | crown | headphones | tophat | None
        "hat_color": hexc(spec.get("hat_color") or rnd.choice(SHIRTS)),
        "shirt_style": spec.get("shirt_style", "plain"),  # plain | stripe | hoodie | star
    }


def pose_for(action: str, t: float, T: float, phase: float) -> dict:
    """Pose for an action. t = time inside the beat, T = global time. Lengths are in units u."""
    br = math.sin(2 * math.pi * 0.45 * T + phase)
    p = dict(arm_l=6 + 2 * br, arm_r=6 + 2 * br, leg_l=3, leg_r=3, lift_l=0.0, lift_r=0.0,
             dy=0.03 * br, dx=0.0, head_dy=0.0)
    if action == "talk":
        p["arm_r"] = 12 + 30 * abs(math.sin(1.6 * t + phase))
        p["arm_l"] = 8 + 12 * abs(math.sin(1.1 * t + phase + 1))
    elif action == "wave":
        p["arm_r"] = 155 + 18 * math.sin(9 * t)
    elif action == "point":
        p["arm_r"] = 88
    elif action == "shrug":
        p["arm_l"] = p["arm_r"] = 55
        p["dy"] -= 0.08 * abs(math.sin(3 * t))
    elif action == "jump":
        h = math.sin(math.pi * ((t % 0.8) / 0.8))
        p.update(dy=-1.1 * h, arm_l=20 + 120 * h, arm_r=20 + 120 * h, lift_l=0.5 * h, lift_r=0.5 * h)
    elif action == "celebrate":
        p.update(arm_l=160 + 10 * math.sin(8 * t), arm_r=160 - 10 * math.sin(8 * t),
                 dy=-0.5 * abs(math.sin(5 * t)))
    elif action == "shocked":
        k = min(1.0, t / 0.15)
        p.update(arm_l=6 + 124 * k, arm_r=6 + 124 * k)
        if t < 0.3:
            p["dy"] = -0.45 * math.sin(math.pi * t / 0.3)
    elif action == "sad":
        p.update(arm_l=2, arm_r=2, head_dy=0.1, dy=0.05 + 0.02 * br)
    elif action == "angry":
        p.update(arm_l=30, arm_r=30, dx=0.05 * math.sin(45 * t))
    elif action == "dance":
        a = math.sin(6 * t)
        p.update(arm_l=95 + 60 * a, arm_r=95 - 60 * a, lift_l=0.6 * max(0, a), lift_r=0.6 * max(0, -a),
                 dy=-0.12 * abs(a))
    elif action == "laugh":
        p.update(dy=-0.07 * abs(math.sin(14 * t)), arm_l=18, arm_r=18)
    elif action == "walk":
        a = math.sin(11 * t)
        p.update(lift_l=0.55 * max(0, a), lift_r=0.55 * max(0, -a), arm_l=10 + 14 * max(0, -a),
                 arm_r=10 + 14 * max(0, a), dy=-0.06 * abs(a))
    return p


class CharacterArtist:
    """Draws a character sprite; caches recent poses."""

    def __init__(self, look: dict, u: float):
        self.look, self.u = look, u
        self.cache: OrderedDict = OrderedDict()

    def sprite(self, pose: dict, emotion: str, mouth: float, blink: bool, tear_phase: float = 0.0):
        q = lambda v, s: round(v / s) * s
        key = (q(pose["arm_l"], 3), q(pose["arm_r"], 3), q(pose["leg_l"], 3), q(pose["leg_r"], 3),
               q(pose["lift_l"], 0.1), q(pose["lift_r"], 0.1), q(pose["head_dy"], 0.02),
               emotion, q(mouth, 0.2), blink, q(tear_phase, 0.2) if emotion == "crying" else 0)
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        img = self._draw(*key)
        self.cache[key] = img
        if len(self.cache) > 160:
            self.cache.popitem(last=False)
        return img

    # anchor = feet centre inside the sprite (in output px)
    @property
    def anchor(self):
        return (2.5 * self.u, 8.2 * self.u - 0.15 * self.u)

    def _draw(self, arm_l, arm_r, leg_l, leg_r, lift_l, lift_r, head_dy, emotion, mouth, blink, tear_phase):
        L, s = self.look, self.u * SS
        W, H = int(5.0 * s), int(8.2 * s)
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        lw = max(2, int(0.07 * s))
        cx, ground = W / 2, H - 0.15 * s
        hip = ground - 2 * s
        sh = hip - 2 * s

        def rect_rot(px, py, x0, y0, x1, y1, ang, fill):
            a = math.radians(ang)
            ca, sa = math.cos(a), math.sin(a)
            pts = [(px + x * ca - y * sa, py + x * sa + y * ca) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
            d.polygon(pts, fill=fill, outline=OUTLINE, width=lw)

        # legs
        shoe = shade(L["pants"], 0.55)
        for side, ang, lift in ((-1, leg_l, lift_l), (1, leg_r, lift_r)):
            ln = 2 * s * (1 - 0.3 * lift)
            a = ang if side < 0 else -ang
            rect_rot(cx + side * 0.5 * s, hip, -0.5 * s, 0, 0.5 * s, ln, a, L["pants"])
            rect_rot(cx + side * 0.5 * s, hip, -0.5 * s, ln - 0.35 * s, 0.5 * s, ln, a, shoe)

        # long hair behind head
        hw, hh = 1.75 * s, 1.5 * s
        hb = sh + 0.08 * s + head_dy * s
        ht, hl, hr = hb - hh, cx - hw / 2, cx + hw / 2
        if L["hair"] in ("long", "bob"):
            bottom = hb + (0.7 * s if L["hair"] == "long" else 0.05 * s)
            d.rounded_rectangle((hl - 0.15 * s, ht - 0.12 * s, hr + 0.15 * s, bottom), radius=0.35 * s,
                                fill=L["hair_color"], outline=OUTLINE, width=lw)

        # torso
        d.rounded_rectangle((cx - s, sh, cx + s, hip), radius=0.12 * s, fill=L["shirt"], outline=OUTLINE, width=lw)
        st = L["shirt_style"]
        if st == "stripe":
            d.rectangle((cx - s + lw, sh + 0.8 * s, cx + s - lw, sh + 1.15 * s), fill=L["accent"])
        elif st == "hoodie":
            d.rounded_rectangle((cx - 0.6 * s, sh + 1.1 * s, cx + 0.6 * s, sh + 1.7 * s), radius=0.1 * s,
                                outline=shade(L["shirt"], 0.6), width=lw)
            for k in (-0.25, 0.25):
                d.line((cx + k * s, sh + 0.1 * s, cx + k * s, sh + 0.7 * s), fill=(240, 240, 240), width=lw)
        elif st == "star":
            _star(d, cx, sh + 0.95 * s, 0.45 * s, L["accent"], lw)

        # arms
        for side, ang in ((-1, arm_l), (1, arm_r)):
            a = ang if side < 0 else -ang
            px, py = cx + side * 1.5 * s, sh + 0.45 * s
            rect_rot(px, py, -0.5 * s, -0.45 * s, 0.5 * s, 1.55 * s, a, L["shirt"])
            rect_rot(px, py, -0.5 * s, 1.1 * s, 0.5 * s, 1.55 * s, a, L["skin"])

        # head
        d.rounded_rectangle((hl, ht, hr, hb), radius=0.35 * s, fill=L["skin"], outline=OUTLINE, width=lw)
        _face(d, cx, ht, hh, s, lw, L, emotion, mouth, blink, tear_phase)
        _hair_front(d, L, cx, ht, hl, hr, s, lw)
        _hat(d, L, cx, ht, hb, hl, hr, s, lw)
        return img.reduce(SS)


def _star(d, x, y, r, fill, lw):
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.45
        a = -math.pi / 2 + i * math.pi / 5
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    d.polygon(pts, fill=fill, outline=OUTLINE, width=max(1, lw // 2))


def _face(d, cx, ht, hh, s, lw, L, emo, mouth, blink, tear_phase):
    ey = ht + 0.6 * hh
    my = ey + 0.45 * s
    dark, white = (25, 25, 30), (255, 255, 255)
    for side in (-1, 1):
        ex = cx + side * 0.4 * s
        if blink and emo != "shocked":
            d.line((ex - 0.12 * s, ey, ex + 0.12 * s, ey), fill=dark, width=int(lw * 1.3))
        elif emo == "laugh":
            d.arc((ex - 0.14 * s, ey - 0.1 * s, ex + 0.14 * s, ey + 0.16 * s), 200, 340, fill=dark, width=int(lw * 1.4))
        elif emo == "shocked":
            d.ellipse((ex - 0.2 * s, ey - 0.22 * s, ex + 0.2 * s, ey + 0.2 * s), fill=white, outline=dark, width=lw)
            d.ellipse((ex - 0.08 * s, ey - 0.08 * s, ex + 0.08 * s, ey + 0.08 * s), fill=dark)
        else:
            d.ellipse((ex - 0.1 * s, ey - 0.15 * s, ex + 0.1 * s, ey + 0.15 * s), fill=dark)
            d.ellipse((ex - 0.02 * s, ey - 0.11 * s, ex + 0.05 * s, ey - 0.04 * s), fill=white)
            if emo == "smug":
                d.rectangle((ex - 0.13 * s, ey - 0.2 * s, ex + 0.13 * s, ey - 0.02 * s), fill=L["skin"])
                d.line((ex - 0.13 * s, ey - 0.02 * s, ex + 0.13 * s, ey - 0.02 * s), fill=dark, width=lw)
        # eyebrows
        o, i = ex + side * 0.16 * s, ex - side * 0.16 * s
        if emo in ("sad", "crying"):
            d.line((o, ey - 0.28 * s, i, ey - 0.4 * s), fill=dark, width=int(lw * 1.3))
        elif emo == "angry":
            d.line((o, ey - 0.42 * s, i, ey - 0.26 * s), fill=dark, width=int(lw * 1.6))
        elif emo == "shocked":
            d.arc((ex - 0.18 * s, ey - 0.52 * s, ex + 0.18 * s, ey - 0.3 * s), 200, 340, fill=dark, width=int(lw * 1.3))
        if emo in ("happy", "laugh"):
            d.ellipse((ex + side * 0.1 * s - 0.15 * s, my - 0.12 * s, ex + side * 0.1 * s + 0.15 * s, my + 0.02 * s),
                      fill=mix(L["skin"], (255, 120, 140), 0.45))
        if emo == "crying":
            tx = ex + side * 0.02 * s
            drop = (tear_phase % 1.0) * 0.6 * s
            d.rounded_rectangle((tx - 0.06 * s, ey + 0.12 * s, tx + 0.06 * s, ey + 0.55 * s), radius=0.05 * s,
                                fill=(120, 200, 255))
            d.ellipse((tx - 0.08 * s, ey + 0.2 * s + drop, tx + 0.08 * s, ey + 0.38 * s + drop), fill=(120, 200, 255))
    red = (110, 25, 35)
    if mouth > 0.08:
        mw, mh = 0.4 * s * (0.85 + 0.3 * mouth), 0.06 * s + 0.3 * s * mouth
        d.ellipse((cx - mw / 2, my - mh / 2, cx + mw / 2, my + mh / 2), fill=red, outline=dark, width=lw)
    elif emo in ("happy", "neutral"):
        span = 0.3 if emo == "happy" else 0.2
        d.arc((cx - span * s, my - 0.22 * s, cx + span * s, my + 0.08 * s), 25, 155, fill=dark, width=int(lw * 1.3))
    elif emo in ("sad", "crying"):
        d.arc((cx - 0.22 * s, my - 0.02 * s, cx + 0.22 * s, my + 0.25 * s), 205, 335, fill=dark, width=int(lw * 1.3))
    elif emo == "angry":
        d.line((cx - 0.2 * s, my + 0.06 * s, cx + 0.2 * s, my + 0.02 * s), fill=dark, width=int(lw * 1.5))
    elif emo == "shocked":
        d.ellipse((cx - 0.12 * s, my - 0.08 * s, cx + 0.12 * s, my + 0.2 * s), fill=red, outline=dark, width=lw)
    elif emo == "smug":
        d.arc((cx - 0.05 * s, my - 0.2 * s, cx + 0.3 * s, my + 0.05 * s), 20, 120, fill=dark, width=int(lw * 1.3))
    elif emo == "laugh":
        d.chord((cx - 0.3 * s, my - 0.18 * s, cx + 0.3 * s, my + 0.3 * s), 0, 180, fill=red, outline=dark, width=lw)


def _hair_front(d, L, cx, ht, hl, hr, s, lw):
    h, col = L["hair"], L["hair_color"]
    if h in (None, "none", "bald") or L["hat"] in ("cap", "beanie", "tophat"):
        return
    d.rounded_rectangle((hl - 0.06 * s, ht - 0.12 * s, hr + 0.06 * s, ht + 0.42 * s), radius=0.3 * s,
                        fill=col, outline=OUTLINE, width=lw)
    if h == "spiky":
        n = 5
        for i in range(n):
            x0 = hl + i * (hr - hl) / n
            x1 = x0 + (hr - hl) / n
            d.polygon([(x0, ht + 0.05 * s), (x1, ht + 0.05 * s), ((x0 + x1) / 2 + 0.08 * s, ht - 0.45 * s)],
                      fill=col, outline=OUTLINE, width=lw)
        d.rectangle((hl, ht - 0.05 * s, hr, ht + 0.3 * s), fill=col)
    elif h == "bun":
        d.ellipse((cx - 0.35 * s, ht - 0.65 * s, cx + 0.35 * s, ht + 0.0 * s), fill=col, outline=OUTLINE, width=lw)


def _hat(d, L, cx, ht, hb, hl, hr, s, lw):
    hat, col = L["hat"], L["hat_color"]
    if not hat:
        return
    if hat == "cap":
        d.rounded_rectangle((hl - 0.05 * s, ht - 0.3 * s, hr + 0.05 * s, ht + 0.35 * s), radius=0.3 * s,
                            fill=col, outline=OUTLINE, width=lw)
        d.rounded_rectangle((cx, ht + 0.22 * s, hr + 0.5 * s, ht + 0.4 * s), radius=0.08 * s,
                            fill=shade(col, 0.8), outline=OUTLINE, width=lw)
    elif hat == "beanie":
        d.rounded_rectangle((hl - 0.05 * s, ht - 0.45 * s, hr + 0.05 * s, ht + 0.4 * s), radius=0.4 * s,
                            fill=col, outline=OUTLINE, width=lw)
        d.rectangle((hl - 0.05 * s, ht + 0.2 * s, hr + 0.05 * s, ht + 0.42 * s), fill=shade(col, 0.75),
                    outline=OUTLINE, width=lw)
        d.ellipse((cx - 0.2 * s, ht - 0.7 * s, cx + 0.2 * s, ht - 0.3 * s), fill=(250, 250, 250), outline=OUTLINE, width=lw)
    elif hat == "crown":
        y0, y1 = ht - 0.55 * s, ht + 0.05 * s
        pts = [(hl + 0.1 * s, y1), (hl + 0.1 * s, y0), (cx - 0.4 * s, ht - 0.2 * s), (cx, y0 - 0.1 * s),
               (cx + 0.4 * s, ht - 0.2 * s), (hr - 0.1 * s, y0), (hr - 0.1 * s, y1)]
        d.polygon(pts, fill=(255, 205, 40), outline=OUTLINE, width=lw)
        d.ellipse((cx - 0.1 * s, ht - 0.25 * s, cx + 0.1 * s, ht - 0.05 * s), fill=(230, 40, 80))
    elif hat == "tophat":
        d.rectangle((cx - 0.6 * s, ht - 1.0 * s, cx + 0.6 * s, ht + 0.05 * s), fill=(30, 30, 35), outline=OUTLINE, width=lw)
        d.rectangle((cx - 0.6 * s, ht - 0.3 * s, cx + 0.6 * s, ht - 0.12 * s), fill=col)
        d.rectangle((hl - 0.15 * s, ht - 0.05 * s, hr + 0.15 * s, ht + 0.12 * s), fill=(30, 30, 35), outline=OUTLINE, width=lw)
    elif hat == "headphones":
        d.arc((hl - 0.1 * s, ht - 0.35 * s, hr + 0.1 * s, hb), 180, 360, fill=OUTLINE, width=int(lw * 3))
        for x in (hl - 0.18 * s, hr - 0.1 * s):
            d.rounded_rectangle((x, ht + 0.45 * hh_ratio(hb, ht), x + 0.28 * s, ht + 0.45 * hh_ratio(hb, ht) + 0.55 * s),
                                radius=0.1 * s, fill=col, outline=OUTLINE, width=lw)


def hh_ratio(hb, ht):
    return hb - ht
