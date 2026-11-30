"""Animated episodes: beats JSON -> per-character voices, lip-synced blocky characters, scenes, captions."""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import time
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .characters import CharacterArtist, make_look, pose_for
from .core import FONTS_DIR_FF, ROOT, AUDIO_EXT, build_ass, load_config, narrate, pick_file, run
from .scenes import scene_image

from .core import FONT_FILE as FONT
SR = 24000
GAP = 0.22   # silence between lines
LEAD = 0.25  # silence before first line
TAIL = 0.9


def _font(size):
    try:
        return ImageFont.truetype(FONT, size)
    except OSError:
        return ImageFont.load_default()


def _ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def _layout(n):
    return {1: [0.5], 2: [0.3, 0.7], 3: [0.2, 0.5, 0.8], 4: [0.14, 0.38, 0.62, 0.86]}.get(n, [0.12 + 0.76 * i / max(1, n - 1) for i in range(n)])


def _voice_for(key, cast, cfg):
    base = dict(cfg["voice"])
    if key in cast:
        base.update(cast[key].get("voice", {}))
    return base


def _decode(mp3: Path, wav: Path) -> bytes:
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-ar", str(SR), "-ac", "1", "-sample_fmt", "s16", str(wav)])
    with wave.open(str(wav)) as w:
        return w.readframes(w.getnframes())


def build_timeline(ep, cfg, work: Path):
    """TTS every beat, stitch audio, return beats with absolute timing + all words."""
    cast = ep["cast"]
    pcm = bytearray(b"\x00\x00" * int(LEAD * SR))
    beats, all_words = [], []
    stage, scene = list(cast.keys())[:2], ep.get("scene", "park")
    for i, b in enumerate(ep["beats"]):
        spk = b.get("speaker", "narrator")
        stage = b.get("on_stage", stage)
        if spk != "narrator" and spk not in stage:
            stage = stage + [spk]
        scene = b.get("scene", scene)
        mp3 = work / f"b{i:02d}.mp3"
        words = narrate(b["text"], _voice_for(spk, cast, cfg), mp3)
        audio = _decode(mp3, work / f"b{i:02d}.wav")
        start = len(pcm) / 2 / SR
        dur = len(audio) / 2 / SR
        pcm += audio + b"\x00\x00" * int((GAP + b.get("pause", 0)) * SR)
        for w in words:
            w = dict(w, start=w["start"] + start, end=w["end"] + start)
            all_words.append(w)
        beats.append(dict(b, speaker=spk, on_stage=list(stage), scene=scene, start=start, talk_end=start + dur,
                          words=[dict(w, start=w["start"] + start, end=w["end"] + start) for w in words]))
    pcm += b"\x00\x00" * int(TAIL * SR)
    total = len(pcm) / 2 / SR
    for i, b in enumerate(beats):
        b["end"] = beats[i + 1]["start"] if i + 1 < len(beats) else total
    with wave.open(str(work / "voice.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(bytes(pcm))
    return beats, all_words, total


class Stage:
    def __init__(self, ep, size, short):
        self.W, self.H = size
        self.short = short
        self.hz = int(self.H * (0.55 if short else 0.62))
        self.fy = int(self.H * (0.67 if short else 0.86))   # feet line
        self.char_h = self.H * (0.30 if short else 0.50)
        self.cast = ep["cast"]
        self.looks = {k: make_look(k, v) for k, v in self.cast.items()}
        self.artists: dict[tuple, CharacterArtist] = {}
        self.phase = {k: (i * 1.7) % 6.28 for i, k in enumerate(self.cast)}
        self.tag_font = _font(int(self.char_h * 0.075))
        sw = int(self.char_h * 0.62)
        self.shadow = Image.new("RGBA", (sw, sw // 4), (0, 0, 0, 0))
        ImageDraw.Draw(self.shadow).ellipse((0, 0, sw - 1, sw // 4 - 1), fill=(0, 0, 0, 70))

    def artist(self, key, scale):
        k = (key, round(scale, 2))
        if k not in self.artists:
            self.artists[k] = CharacterArtist(self.looks[key], self.char_h * scale / 5.6)
        return self.artists[k]

    def positions(self, beat):
        xs = _layout(len(beat["on_stage"]))
        return {k: xs[i] for i, k in enumerate(beat["on_stage"])}


def _mouth(beat, T):
    for w in beat["words"]:
        if w["start"] <= T <= w["end"] + 0.03:
            return 0.25 + 0.75 * abs(math.sin(math.pi * (T - w["start"]) * 7.5))
    return 0.0


def render_frame(st: Stage, beats, bi, T, emo_state, scale_override=None, thumb=False):
    b = beats[bi]
    prev = beats[bi - 1] if bi > 0 else None
    t = T - b["start"]
    frame = scene_image(b["scene"], st.W, st.H, st.hz).copy()
    pos = st.positions(b)
    ppos = st.positions(prev) if prev and prev["scene"] == b["scene"] else {}
    n = len(b["on_stage"])
    scale = scale_override or (1.0 if n <= 2 else 0.8 if n == 3 else 0.66)
    others = b.get("others", {})
    tags, speaker_x = [], st.W / 2
    for key in b["on_stage"]:
        art = st.artist(key, scale)
        u = art.u
        is_spk = key == b["speaker"]
        if is_spk:
            emotion = b.get("emotion", emo_state.get(key, "happy"))
            action = b.get("action", "talk")
        else:
            o = others.get(key, {})
            emotion = o.get("emotion", emo_state.get(key, "neutral"))
            action = o.get("action", "idle")
        tx = pos[key] * st.W
        if key in ppos:  # slide to new spot
            x = (ppos[key] + (pos[key] - ppos[key]) * _ease(t / 0.35)) * st.W
        elif prev is not None and not thumb and t < 0.7:  # walk in from nearest side
            side = -0.25 if pos[key] < 0.5 else 1.25
            x = (side + (pos[key] - side) * _ease(t / 0.7)) * st.W
            action = "walk"
        else:
            x = tx
        ph = st.phase[key]
        pose = pose_for(action, t, T, ph)
        if is_spk and t < 0.2 and action == "talk":
            pose["dy"] -= 0.18 * math.sin(math.pi * t / 0.2)
        mouth = _mouth(b, T) if is_spk else 0.0
        if emotion == "laugh" and is_spk:
            mouth = 0
        blink = ((T + ph) % 3.4) < 0.11
        spr = art.sprite(pose, emotion, mouth, blink, tear_phase=T * 1.5)
        ax, ay = art.anchor
        px, py = int(x - ax + pose["dx"] * u), int(st.fy - ay + pose["dy"] * u)
        sw = st.shadow
        frame.paste(sw, (int(x - sw.width / 2), int(st.fy - sw.height / 2)), sw)
        frame.paste(spr, (px, py), spr)
        if is_spk:
            speaker_x = x
        lk = st.looks[key]
        top = 6.15 if (lk["hat"] in ("crown", "beanie") or lk["hair"] in ("spiky", "bun")) else 5.75
        if lk["hat"] == "tophat":
            top = 6.6
        tags.append((x, st.fy + (pose["dy"] - top) * u, lk["name"], is_spk))
    d = ImageDraw.Draw(frame)
    for x, y, name, spk in ([] if thumb else tags):
        tw = d.textlength(name, font=st.tag_font)
        d.text((x - tw / 2, y - st.tag_font.size * 1.1), name, font=st.tag_font,
               fill=(255, 225, 40) if spk else (255, 255, 255), stroke_width=4, stroke_fill=(0, 0, 0))
    if thumb:
        return frame
    # camera: gentle push-in toward speaker each beat
    z = 1.0 + 0.06 * _ease(t / max(0.5, b["end"] - b["start"]))
    if b.get("zoom"):
        z += 0.12 * _ease(t / 0.25)
    if z > 1.001:
        cw, ch = st.W / z, st.H / z
        cxp = st.W / 2 + (speaker_x - st.W / 2) * 0.4
        cyp = st.fy - st.char_h * 0.55
        x0 = min(max(0, cxp - cw / 2), st.W - cw)
        y0 = min(max(0, cyp - ch / 2), st.H - ch)
        frame = frame.resize((st.W, st.H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))
    if prev and prev["scene"] != b["scene"] and t < 0.15:
        frame = Image.blend(frame, Image.new("RGB", frame.size, (255, 255, 255)), 1 - t / 0.15)
    return frame


def render_animated(episode_path: Path) -> Path:
    cfg = load_config()
    ep = json.loads(episode_path.read_text(encoding="utf-8"))
    short = ep.get("format", "short") == "short"
    size = tuple(cfg["video"]["short_size" if short else "long_size"])
    W, H = size
    fps = cfg["video"]["fps"]
    out_dir = ROOT / "output" / ep["id"]
    work = out_dir / "work"
    work.mkdir(parents=True, exist_ok=True)

    print(f"[1/4] Voicing {len(ep['beats'])} lines...")
    beats, words, total = build_timeline(ep, cfg, work)

    print("[2/4] Captions...")
    (work / "subs.ass").write_text(build_ass(words, size, cfg, short, ep.get("hook"),
                                             margin_frac=0.21 if short else 0.04), encoding="utf-8")

    print(f"[3/4] Animating {total:.1f}s @ {fps}fps...")
    st = Stage(ep, size, short)
    music = pick_file(ROOT / cfg["video"]["music_dir"], AUDIO_EXT)
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-i", "work/voice.wav"]
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music)]
        af = f"[1:a]volume=1.0[a1];[2:a]volume={cfg['video']['music_volume']}[a2];[a1][a2]amix=inputs=2:duration=first:dropout_transition=0[a]"
    else:
        af = "[1:a]anull[a]"
    cmd += ["-filter_complex", f"[0:v]ass=work/subs.ass:fontsdir={FONTS_DIR_FF}[v];{af}",
            "-map", "[v]", "-map", "[a]", "-t", f"{total:.2f}", "-c:v", "libx264", "-preset", "medium",
            "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "video.mp4"]
    proc = subprocess.Popen(cmd, cwd=out_dir, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    emo_state: dict = {}
    nframes = int(total * fps)
    bi, t0 = 0, time.time()
    try:
        for f in range(nframes):
            T = f / fps
            while bi + 1 < len(beats) and T >= beats[bi + 1]["start"]:
                b = beats[bi]
                emo_state[b["speaker"]] = b.get("emotion", emo_state.get(b["speaker"], "happy"))
                for k, o in b.get("others", {}).items():
                    if "emotion" in o:
                        emo_state[k] = o["emotion"]
                bi += 1
            proc.stdin.write(render_frame(st, beats, bi, T, emo_state).tobytes())
            if f % (fps * 5) == 0:
                print(f"      {T:5.1f}s / {total:.1f}s  ({time.time() - t0:.0f}s elapsed)")
        proc.stdin.close()
        err = proc.stderr.read().decode(errors="replace")
        if proc.wait() != 0:
            raise RuntimeError(err[-3000:])
    except BrokenPipeError:
        raise RuntimeError(proc.stderr.read().decode(errors="replace")[-3000:])

    print("[4/4] Thumbnail + metadata...")
    make_animated_thumbnail(ep, beats, out_dir / "thumbnail.jpg")
    meta = {
        "title": ep["title"][:100],
        "description": (ep.get("description", "") + "\n\n" + cfg["channel"]["description_footer"]).strip()[:4900],
        "tags": list(dict.fromkeys(ep.get("tags", []) + cfg["channel"]["default_tags"]))[:30],
        "publish_at": ep.get("publish_at"),
        "duration_s": round(total, 1),
        "format": "short" if short else "long",
        "placeholder_background": False,
    }
    (out_dir / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    shutil.copy(episode_path, out_dir / "episode.json")
    print(f"Done -> {out_dir / 'video.mp4'} ({total:.1f}s, rendered in {time.time() - t0:.0f}s)")
    return out_dir


def make_animated_thumbnail(ep, beats, out: Path):
    TW, TH = 1280, 720
    st = Stage(ep, (TW, TH), short=False)
    st.fy, st.char_h = int(TH * 1.0), TH * 0.62
    st.tag_font = _font(1)
    thumb = ep.get("thumbnail", {})
    bi = next((i for i, b in enumerate(beats) if b.get("thumb")), None)
    if bi is None:
        bi = next((i for i, b in enumerate(beats) if b.get("emotion") in ("shocked", "angry", "crying")), 0)
    b = dict(beats[bi], words=[], scene=thumb.get("scene", beats[bi]["scene"]))
    if thumb.get("on_stage"):
        b["on_stage"] = thumb["on_stage"]
    emo = {k: v for k, v in thumb.get("emotions", {}).items()}
    if emo:
        b["emotion"] = emo.get(b["speaker"], b.get("emotion"))
        b["others"] = {k: {"emotion": v, "action": "shocked" if v == "shocked" else "idle"} for k, v in emo.items()}
    img = render_frame(st, [b], 0, b["start"] + 0.5, {}, scale_override=1.0, thumb=True)
    d = ImageDraw.Draw(img)
    text = (ep.get("thumbnail_text") or ep["title"]).upper()
    font = _font(92)
    lines, cur = [], ""
    for wd in text.split():
        test = (cur + " " + wd).strip()
        if d.textlength(test, font=font) > TW - 80 and cur:
            lines.append(cur); cur = wd
        else:
            cur = test
    lines.append(cur)
    for i, line in enumerate(lines[:3]):
        tw = d.textlength(line, font=font)
        d.text(((TW - tw) / 2, 18 + i * 104), line, font=font, fill=(255, 230, 0) if i % 2 else (255, 255, 255),
               stroke_width=9, stroke_fill=(0, 0, 0))
    img.save(out, quality=92)
