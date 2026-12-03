"""Video pipeline: script JSON -> narration -> subtitles -> rendered MP4 (+ thumbnail)."""
from __future__ import annotations

import asyncio
import json
import random
import shutil
import subprocess
from pathlib import Path

import edge_tts
import yaml
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
import os as _os
if _os.name == "nt":
    FONT_FILE, FONTS_DIR_FF = "C:/Windows/Fonts/ariblk.ttf", "C\\\\:/Windows/Fonts"
else:  # Linux cloud runner: bundled open-license font
    FONT_FILE = str(ROOT / "assets" / "fonts" / "LuckiestGuy-Regular.ttf")
    FONTS_DIR_FF = str(ROOT / "assets" / "fonts")
VIDEO_EXT = {".mp4", ".mkv", ".mov", ".webm", ".avi"}
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".ogg"}


def load_config() -> dict:
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    if _os.name != "nt":
        cfg["subtitles"]["font"] = "Luckiest Guy"
    return cfg


def run(cmd: list[str], cwd: Path | None = None) -> str:
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd)}\n{p.stderr[-3000:]}")
    return p.stdout


def media_duration(path: Path) -> float:
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)])
    return float(out.strip())


# ---------- narration ----------

async def _tts(text: str, voice: dict, mp3: Path) -> list[dict]:
    comm = edge_tts.Communicate(text, voice["name"], rate=voice.get("rate", "+0%"),
                                pitch=voice.get("pitch", "+0Hz"), boundary="WordBoundary")
    words = []
    with open(mp3, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / 1e7
                words.append({"text": chunk["text"], "start": start, "end": start + chunk["duration"] / 1e7})
    return words


def narrate(text: str, voice: dict, mp3: Path) -> list[dict]:
    import time
    words, err = [], None
    for attempt in range(6):  # edge-tts sometimes drops the connection (1006); retry with backoff
        try:
            words = asyncio.run(_tts(text, voice, mp3))
            if words:
                break
        except Exception as e:
            err = e
        time.sleep(3 * (attempt + 1))
    if not words:
        if err:
            raise err
        raise RuntimeError("TTS returned no word timings")
    return words


# ---------- subtitles (ASS, karaoke-style highlight) ----------

def _ts(t: float) -> str:
    t = max(t, 0)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _esc(s: str) -> str:
    return s.replace("\\", "").replace("{", "(").replace("}", ")")


def build_ass(words: list[dict], size: tuple[int, int], cfg: dict, short: bool, hook: str | None,
              margin_frac: float | None = None, cuts: list[float] | None = None) -> str:
    """cuts: shot-change times; a caption never stays on screen past the next cut (Blender episodes)."""
    sub = cfg["subtitles"]
    w, h = size
    fs = sub["size_short"] if short else sub["size_long"]
    margin_v = int(h * (margin_frac if margin_frac is not None else (0.38 if short else 0.08)))
    hi, txt = sub["highlight_color"], sub["text_color"]
    lines = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {w}", f"PlayResY: {h}", "WrapStyle: 0", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Cap,{sub['font']},{fs},{txt},{txt},&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,7,3,2,60,60,{margin_v},1",
        f"Style: Hook,{sub['font']},{int(fs * 0.85)},{hi},{hi},&H00000000,&HA0000000,1,0,0,0,100,100,0,0,3,6,0,8,60,60,{int(h * 0.11)},1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    if hook:
        lines.append(f"Dialogue: 1,{_ts(0)},{_ts(min(3.5, words[-1]['end']))},Hook,,0,0,0,,{{\\fad(150,250)}}{_esc(hook.upper())}")
    n = sub["words_per_chunk"]
    chunks = [words[i:i + n] for i in range(0, len(words), n)]
    for ci, chunk in enumerate(chunks):
        chunk_end = chunks[ci + 1][0]["start"] if ci + 1 < len(chunks) else chunk[-1]["end"] + 0.4
        for wi, word in enumerate(chunk):
            start = word["start"]
            end = chunk[wi + 1]["start"] if wi + 1 < len(chunk) else chunk_end
            if cuts:
                nxt = [c for c in cuts if c > start + 0.05]
                if nxt:
                    end = min(end, max(word["end"], nxt[0] - 0.02))
            parts = []
            for k, other in enumerate(chunk):
                t = _esc(other["text"].upper())
                parts.append(f"{{\\c{hi}\\fscx110\\fscy110}}{t}{{\\c{txt}\\fscx100\\fscy100}}" if k == wi else t)
            pop = "{\\t(0,80,\\fscx104\\fscy104)\\t(80,160,\\fscx100\\fscy100)}" if wi == 0 else ""
            lines.append(f"Dialogue: 0,{_ts(start)},{_ts(end)},Cap,,0,0,0,,{pop}{' '.join(parts)}")
    return "\n".join(lines) + "\n"


# ---------- render ----------

def pick_file(folder: Path, exts: set[str]) -> Path | None:
    files = [p for p in folder.glob("*") if p.suffix.lower() in exts] if folder.exists() else []
    return random.choice(files) if files else None


def uses_blender(ep: dict, cfg: dict | None = None) -> bool:
    """Blender is the default for "shots" episodes (video.renderer); "renderer": "ai" opts out; a failed
    Blender attempt (status/<id>.json blender_failed) switches that episode to the AI pipeline for good."""
    cfg = cfg or load_config()
    if (ep.get("renderer") or cfg["video"].get("renderer", "ai")) != "blender":
        return False
    stf = ROOT / "status" / f"{ep['id']}.json"
    st = json.loads(stf.read_text()) if stf.exists() else {}
    # episodes already started on the AI pipeline before the switch keep going there
    return not (st.get("blender_failed") or (st.get("first_attempt") and st.get("renderer") != "blender"))


def render(episode_path: Path, force_placeholder: bool = False) -> Path:
    cfg = load_config()
    ep = json.loads(episode_path.read_text(encoding="utf-8"))
    if "shots" in ep and uses_blender(ep, cfg):
        stf = ROOT / "status" / f"{ep['id']}.json"
        try:
            from .blender import render_blender
            return render_blender(episode_path)
        except Exception as e:  # 3D render failed: retry on the next runs (finished shots are cached), then AI images
            st = json.loads(stf.read_text()) if stf.exists() else {}
            st["blender_failures"] = st.get("blender_failures", 0) + 1
            st["blender_error"] = str(e)[-300:]
            give_up = st["blender_failures"] >= cfg.get("blender", {}).get("max_attempts", 3)
            if give_up:
                st["blender_failed"] = True
            stf.parent.mkdir(exist_ok=True)
            stf.write_text(json.dumps(st, indent=2))
            if not give_up:
                raise RuntimeError(f"Blender render failed (attempt {st['blender_failures']}), will retry: {str(e)[-300:]}")
            print(f"Blender failed {st['blender_failures']} times ({str(e)[-200:]}); falling back to AI images")
    if "shots" in ep:
        from .cine import render_cinematic
        return render_cinematic(episode_path)
    if "beats" in ep:
        from .anim import render_animated
        return render_animated(episode_path)
    short = ep.get("format", "short") == "short"
    size = tuple(cfg["video"]["short_size" if short else "long_size"])
    w, h = size
    fps = cfg["video"]["fps"]

    out_dir = ROOT / "output" / ep["id"]
    work = out_dir / "work"
    work.mkdir(parents=True, exist_ok=True)

    voice = dict(cfg["voice"], **ep.get("voice", {}))
    print(f"[1/4] Narrating ({voice['name']})...")
    words = narrate(ep["narration"], voice, work / "voice.mp3")
    (work / "words.json").write_text(json.dumps(words, indent=1), encoding="utf-8")
    dur = media_duration(work / "voice.mp3") + 0.6

    print("[2/4] Building subtitles...")
    (work / "subs.ass").write_text(build_ass(words, size, cfg, short, ep.get("hook")), encoding="utf-8")

    print("[3/4] Rendering video...")
    footage = None if force_placeholder else pick_file(ROOT / cfg["video"]["footage_dir"], VIDEO_EXT)
    music = pick_file(ROOT / cfg["video"]["music_dir"], AUDIO_EXT)
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    if footage:
        fdur = media_duration(footage)
        start = random.uniform(0, max(0.0, fdur - dur - 1)) if fdur > dur + 1 else 0
        src = ["-ss", f"{start + dur * 0.4:.2f}", "-i", str(footage)]
        cmd += ["-ss", f"{start:.2f}", "-stream_loop", "-1", "-i", str(footage)]
        print(f"      footage: {footage.name} @ {start:.1f}s")
    else:
        print("      footage: NONE found in footage/ -> using animated placeholder background")
        src = ["-f", "lavfi", "-i", f"gradients=s={w}x{h}:c0=0x1b2a6b:c1=0xd8343a:c2=0x10a860:n=3:speed=0.02:r={fps}"]
        cmd += ["-f", "lavfi", "-i", f"gradients=s={w}x{h}:c0=0x1b2a6b:c1=0xd8343a:c2=0x10a860:n=3:speed=0.02:r={fps}"]
    cmd += ["-i", "work/voice.mp3"]
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music)]

    # cover-crop to target size, then burn subtitles
    vf = (f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,fps={fps},"
          f"ass=work/subs.ass:fontsdir={FONTS_DIR_FF}[v]")
    if music:
        af = (f"[1:a]volume=1.0[a1];[2:a]volume={cfg['video']['music_volume']}[a2];"
              f"[a1][a2]amix=inputs=2:duration=first:dropout_transition=0[a]")
    else:
        af = "[1:a]anull[a]"
    cmd += ["-filter_complex", f"{vf};{af}", "-map", "[v]", "-map", "[a]", "-t", f"{dur:.2f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "video.mp4"]
    run(cmd, cwd=out_dir)

    print("[4/4] Thumbnail + metadata...")
    make_thumbnail(src, ep.get("thumbnail_text") or ep["title"], out_dir / "thumbnail.jpg")
    meta = {
        "title": ep["title"][:100],
        "description": (ep.get("description", "") + "\n\n" + cfg["channel"]["description_footer"]).strip()[:4900],
        "tags": list(dict.fromkeys(ep.get("tags", []) + cfg["channel"]["default_tags"]))[:30],
        "publish_at": ep.get("publish_at"),
        "duration_s": round(dur, 1),
        "format": "short" if short else "long",
        "placeholder_background": footage is None,
    }
    (out_dir / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    shutil.copy(episode_path, out_dir / "episode.json")
    print(f"Done -> {out_dir / 'video.mp4'} ({dur:.1f}s)")
    return out_dir


def make_thumbnail(src_args: list[str], text: str, out: Path) -> None:
    frame = out.with_suffix(".frame.png")
    run(["ffmpeg", "-y", "-loglevel", "error", *src_args,
         "-frames:v", "1", "-vf", "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720", str(frame)])
    img = Image.open(frame).convert("RGB")
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype(FONT_FILE, 110)
    except OSError:
        font = ImageFont.load_default()
    words, lines, cur = text.upper().split(), [], ""
    for wd in words:
        test = (cur + " " + wd).strip()
        if d.textlength(test, font=font) > 1150 and cur:
            lines.append(cur)
            cur = wd
        else:
            cur = test
    lines.append(cur)
    y = 360 - len(lines) * 65
    for i, line in enumerate(lines):
        tw = d.textlength(line, font=font)
        d.text(((1280 - tw) / 2, y + i * 130), line, font=font, fill=(255, 230, 0) if i % 2 else (255, 255, 255),
               stroke_width=10, stroke_fill=(0, 0, 0))
    img.save(out, quality=92)
    frame.unlink(missing_ok=True)
