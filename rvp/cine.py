"""Cinematic episodes: AI images per shot + camera motion + narrator + one-word captions."""
from __future__ import annotations

import json
import math
import random
import shutil
import subprocess
import time
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .core import AUDIO_EXT, FONT_FILE, FONTS_DIR_FF, ROOT, build_ass, load_config, narrate, pick_file, run

SR = 24000
MOTIONS = ["zoom_in", "zoom_out", "pan_left", "pan_right", "pan_up", "pan_down"]


def _ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def build_prompts(ep) -> dict:
    chars = ep.get("characters", {})
    style = ep.get("style", "")
    shots = []
    for i, s in enumerate(ep["shots"]):
        p = s["prompt"]
        for k, v in chars.items():
            p = p.replace("{" + k + "}", v)
        shots.append({"id": f"s{i:02d}", "seed": s.get("seed", 1000 + i * 37), "prompt": f"{style}, {p}" if style else p})
    return {"width": 1088, "height": 1920, "shots": shots}


def get_images(ep, img_dir: Path):
    spec = build_prompts(ep)
    missing = [s for s in spec["shots"] if not (img_dir / f"{s['id']}.png").exists()]
    if not missing:
        return
    spec["shots"] = missing
    try:
        from .hf_gen import generate
        generate(spec, img_dir)
    except Exception as e:  # quota / outage -> Kaggle
        print(f"  Hugging Face failed ({str(e)[:120]}); falling back to Kaggle")
        from .kaggle_gen import generate as kgen
        spec.update(model="flux")
        kgen(spec, img_dir)


CW, CH, CF = 480, 832, 33  # Wan 2.2 clip size / frames (fits free 16GB GPU)


def get_clips(ep, img_dir: Path, clip_dir: Path):
    import base64, io
    shots = []
    for i, s in enumerate(ep["shots"]):
        if (clip_dir / f"c{i:02d}.mp4").exists():
            continue
        im = Image.open(img_dir / f"s{i:02d}.png").convert("RGB").resize((CW, CH), Image.LANCZOS)
        b = io.BytesIO(); im.save(b, "JPEG", quality=85)
        move = s.get("move") or s["prompt"]
        for k, v in ep.get("characters", {}).items():
            move = move.replace("{" + k + "}", "the blocky character")
        shots.append({"id": f"{ep['id']}_c{i:02d}", "seed": i + 1, "image": base64.b64encode(b.getvalue()).decode(),
                      "prompt": move + ", smooth 3D cartoon animation, characters moving naturally, gentle camera motion"})
    from .kaggle_gen import generate, wait_download, _kaggle, USER, SLUG
    try:  # a job from an earlier attempt may still be running: collect it instead of starting a duplicate
        st = _kaggle("kernels", "status", f"{USER}/{SLUG}").lower()
        if "queued" in st or "running" in st:
            print("      earlier Kaggle job still running; waiting for it", flush=True)
            wait_download(clip_dir, 200)
            _tidy_clips(ep, clip_dir)
            shots = [x for x in shots if not (clip_dir / f"{x['id'].split('_')[-1]}.mp4").exists()]
    except Exception as e:
        print(f"      could not reuse earlier job: {str(e)[:100]}")
    for k in range(0, len(shots), 7):  # Kaggle rejects big scripts; 7 small images per job
        print(f"      clip batch {k // 7 + 1}/{(len(shots) + 6) // 7}", flush=True)
        generate({"model": "wan", "width": CW, "height": CH, "frames": CF, "shots": shots[k:k + 7]}, clip_dir, timeout_min=210)
        _tidy_clips(ep, clip_dir)


def _tidy_clips(ep, clip_dir: Path):
    """Keep only this episode's clips, renamed epNNN_cXX.mp4 -> cXX.mp4."""
    for f in list(clip_dir.glob("*.mp4")):
        if f.name.startswith(ep["id"] + "_"):
            f.replace(clip_dir / f.name.split("_", 1)[1])
        elif "_" in f.name:
            f.unlink()


def load_clip(path: Path, W: int, H: int, dur: float | None = None, fps: int = 30) -> list:
    """Decode a clip to full-size frames; if dur is given, smoothly stretch it to that length (motion interpolation)."""
    vf = []
    if dur:
        cdur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                     str(path)], capture_output=True, text=True).stdout.strip() or 1)
        vf.append(f"setpts=PTS*{max(1.0, dur / cdur):.4f}")
        vf.append(f"minterpolate=fps={fps}:mi_mode=mci:mc_mode=aobmc:vsbmc=1")
    vf += [f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos", f"crop={W}:{H}", "unsharp=5:5:0.6"]
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-vf", ",".join(vf),
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    n = len(raw) // (W * H * 3)
    return [Image.frombytes("RGB", (W, H), raw[k * W * H * 3:(k + 1) * W * H * 3]) for k in range(n)]


def _decode(mp3: Path, wav: Path) -> bytes:
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-ar", str(SR), "-ac", "1", "-sample_fmt", "s16", str(wav)])
    with wave.open(str(wav)) as w:
        return w.readframes(w.getnframes())


def voice_track(ep, cfg, work: Path):
    voice = dict(cfg["voice"], **ep.get("voice", {}))
    pcm = bytearray(b"\x00\x00" * int(0.15 * SR))
    words, spans = [], []
    for i, s in enumerate(ep["shots"]):
        start = len(pcm) / 2 / SR
        if s.get("text"):
            w = narrate(s["text"], voice, work / f"v{i:02d}.mp3")
            audio = _decode(work / f"v{i:02d}.mp3", work / f"v{i:02d}.wav")
            words += [dict(x, start=x["start"] + start, end=x["end"] + start) for x in w]
            pcm += audio
        pcm += b"\x00\x00" * int((0.12 + s.get("pause", 0)) * SR)
        spans.append(start)
    pcm += b"\x00\x00" * int(0.6 * SR)
    total = len(pcm) / 2 / SR
    with wave.open(str(work / "voice.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(bytes(pcm))
    ends = spans[1:] + [total]
    return list(zip(spans, ends)), words, total


def prep_image(path: Path, W: int, H: int, pad: float = 1.18) -> Image.Image:
    img = Image.open(path).convert("RGB")
    tw, th = int(W * pad), int(H * pad)
    s = max(tw / img.width, th / img.height)
    img = img.resize((math.ceil(img.width * s), math.ceil(img.height * s)), Image.LANCZOS)
    x, y = (img.width - tw) // 2, (img.height - th) // 2
    img = img.crop((x, y, x + tw, y + th))
    return img.filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2))


def motion_box(motion, t, iw, ih, W, H):
    """Crop box inside the padded image for progress t in [0,1]."""
    e = _ease(t)
    if motion in ("zoom_in", "zoom_out"):
        z0, z1 = (1.0, 1.16) if motion == "zoom_in" else (1.16, 1.0)
        z = z0 + (z1 - z0) * e
        cw, ch = iw / z, ih / z
        return ((iw - cw) / 2, (ih - ch) / 2, (iw + cw) / 2, (ih + ch) / 2)
    cw, ch = W * 1.04, H * 1.04
    mx, my = iw - cw, ih - ch
    x, y = mx / 2, my / 2
    if motion == "pan_left":
        x = mx * (1 - e)
    elif motion == "pan_right":
        x = mx * e
    elif motion == "pan_up":
        y = my * (1 - e)
    elif motion == "pan_down":
        y = my * e
    return (x, y, x + cw, y + ch)


def render_cinematic(episode_path: Path) -> Path:
    cfg = load_config()
    ep = json.loads(episode_path.read_text(encoding="utf-8"))
    W, H = cfg["video"]["short_size"]
    fps = cfg["video"]["fps"]
    out_dir = ROOT / "output" / ep["id"]
    work, img_dir = out_dir / "work", out_dir / "images"
    work.mkdir(parents=True, exist_ok=True)

    print(f"[1/4] Images for {len(ep['shots'])} shots...")
    get_images(ep, img_dir)
    animate = ep.get("animate", False) and cfg["video"].get("allow_ai_animation", False)
    clip_dir = out_dir / "clips"
    if animate:
        print("      animating shots on Kaggle (this takes a while)...")
        try:
            get_clips(ep, img_dir, clip_dir)
            if any(not (clip_dir / f"c{i:02d}.mp4").exists() for i in range(len(ep["shots"]))):
                raise RuntimeError("some clips missing")
        except Exception as e:
            # keep retrying full animation (clips are cached between runs); fall back only after the deadline
            import datetime
            stf = ROOT / "status" / f"{ep['id']}.json"
            st = json.loads(stf.read_text()) if stf.exists() else {}
            now = datetime.datetime.utcnow()
            first = datetime.datetime.fromisoformat(st.setdefault("first_attempt", now.isoformat()))
            stf.parent.mkdir(exist_ok=True)
            stf.write_text(json.dumps(st, indent=2))
            hours = (now - first).total_seconds() / 3600
            if hours < cfg["video"].get("animate_deadline_hours", 10):
                raise RuntimeError(f"animation not finished ({str(e)[:120]}); will resume next run ({hours:.1f}h so far)")
            print(f"      animation failed for {hours:.1f}h; using 3D depth motion instead")
            animate = False

    print("[2/4] Narration + captions...")
    spans, words, total = voice_track(ep, cfg, work)
    cap = dict(cfg)
    cap["subtitles"] = dict(cfg["subtitles"], words_per_chunk=1, size_short=110)
    (work / "subs.ass").write_text(build_ass(words, (W, H), cap, True, None, margin_frac=0.30), encoding="utf-8")

    print(f"[3/4] Rendering {total:.1f}s...")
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
            "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "video.mp4"]
    proc = subprocess.Popen(cmd, cwd=out_dir, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    rnd = random.Random(ep["id"])
    imgs, motions = {}, []
    for i, s in enumerate(ep["shots"]):
        motions.append(s.get("motion") or rnd.choice(MOTIONS))
    XF = 0.18  # crossfade seconds
    t0 = time.time()
    use_depth = cfg["video"].get("depth_parallax", False) and not animate
    depths = {}

    def frame_at(i, T):
        if i not in imgs:
            imgs[i] = load_clip(clip_dir / f"c{i:02d}.mp4", W, H, spans[i][1] - spans[i][0] + XF, fps) if animate else prep_image(img_dir / f"s{i:02d}.png", W, H)
            if use_depth:
                import numpy as np
                from .depth import depth_map
                depths[i] = (np.asarray(imgs[i]), depth_map(imgs[i]))
            for k in list(imgs):
                if k < i - 1:
                    del imgs[k]
        a, b = spans[i]
        img = imgs[i]
        if isinstance(img, list):  # animated clip, stretched to fit the shot
            prog = max(0.0, min(1.0, (T - a) / max(0.1, b - a + XF)))
            return img[min(len(img) - 1, int(prog * (len(img) - 1)))]
        prog = (T - a) / max(0.1, b - a + XF)
        box = motion_box(motions[i], prog, img.width, img.height, W, H)
        if use_depth:
            from .depth import parallax_frame
            fr = parallax_frame(depths[i][0], depths[i][1], box, W, H, max(0.0, min(1.0, prog)), motions[i])
        else:
            fr = img.resize((W, H), Image.BILINEAR, box=box)
        if ep["shots"][i].get("shake") and T - a < 0.4:
            k = (0.4 - (T - a)) / 0.4 * 18
            fr = fr.transform(fr.size, Image.AFFINE, (1, 0, k * math.sin(T * 70), 0, 1, k * math.cos(T * 55)))
        return fr

    try:
        i = 0
        for f in range(int(total * fps)):
            T = f / fps
            while i + 1 < len(spans) and T >= spans[i + 1][0]:
                i += 1
            fr = frame_at(i, T)
            if i > 0 and T - spans[i][0] < XF:
                fr = Image.blend(frame_at(i - 1, T), fr, (T - spans[i][0]) / XF)
            proc.stdin.write(fr.tobytes())
        proc.stdin.close()
        err = proc.stderr.read().decode(errors="replace")
        if proc.wait() != 0:
            raise RuntimeError(err[-3000:])
    except BrokenPipeError:
        raise RuntimeError(proc.stderr.read().decode(errors="replace")[-3000:])

    print("[4/4] Thumbnail + metadata...")
    ti = ep.get("thumb_shot", 0)
    th = prep_image(img_dir / f"s{ti:02d}.png", 1080, 1920, 1.0)
    th = th.crop((0, 420, 1080, 420 + 608)).resize((1280, 720), Image.LANCZOS)
    d = ImageDraw.Draw(th)
    font = ImageFont.truetype(FONT_FILE, 96)
    text = (ep.get("thumbnail_text") or ep["title"]).upper()
    lines, cur = [], ""
    for wd in text.split():
        test = (cur + " " + wd).strip()
        if d.textlength(test, font=font) > 1180 and cur:
            lines.append(cur); cur = wd
        else:
            cur = test
    lines.append(cur)
    for k, line in enumerate(lines[:3]):
        tw = d.textlength(line, font=font)
        d.text(((1280 - tw) / 2, 20 + k * 108), line, font=font, fill=(255, 230, 0) if k % 2 else (255, 255, 255),
               stroke_width=9, stroke_fill=(0, 0, 0))
    th.save(out_dir / "thumbnail.jpg", quality=92)
    meta = {
        "title": ep["title"][:100],
        "description": (ep.get("description", "") + "\n\n" + cfg["channel"]["description_footer"]).strip()[:4900],
        "tags": list(dict.fromkeys(ep.get("tags", []) + cfg["channel"]["default_tags"]))[:30],
        "publish_at": ep.get("publish_at"), "duration_s": round(total, 1), "format": "short",
        "placeholder_background": False,
    }
    (out_dir / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    shutil.copy(episode_path, out_dir / "episode.json")
    print(f"Done -> {out_dir / 'video.mp4'} ({total:.1f}s, {time.time() - t0:.0f}s)")
    return out_dir
