"""Blender renderer: true 3D blocky characters + sets + camera moves, rendered headless per shot.

Enable per episode with "renderer": "blender" (or video.renderer: blender in config.yaml).
Each shot may carry a "blender" block (scene, cast actions, camera); see README.
Narration, captions and muxing reuse the cinematic pipeline (rvp/cine.py, rvp/core.py).
"""
from __future__ import annotations

import glob
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

from ..core import AUDIO_EXT, FONT_FILE, FONTS_DIR_FF, ROOT, build_ass, load_config, pick_file

HERE = Path(__file__).resolve().parent

COLORS = {
    "red": "#d62d20", "dark red": "#8b1a1a", "orange": "#f97316", "yellow": "#facc15", "gold": "#f5b301",
    "green": "#16a34a", "lime": "#84cc16", "teal": "#14b8a6", "blue": "#2563eb", "light blue": "#7dd3fc",
    "navy": "#1e3a8a", "purple": "#7c3aed", "violet": "#8b5cf6", "pink": "#ec4899", "white": "#f8fafc",
    "black": "#111111", "grey": "#9ca3af", "gray": "#9ca3af", "silver": "#cbd5e1", "brown": "#8b5a2b",
    "tan": "#d2b48c", "beige": "#e7d3b0", "blonde": "#e8c15a", "blond": "#e8c15a", "ginger": "#c2410c",
    "denim": "#3b5b92", "cyan": "#22d3ee", "magenta": "#d946ef", "mint": "#6ee7b7",
}
SKIN = {"yellow": "#f5c542", "light": "#ffdbac", "pale": "#ffe4c4", "tan": "#e0ac69", "brown": "#a86b3c",
        "dark": "#6b4226", "olive": "#c8a165", "white": "#ffe9d6", "peach": "#f6c7a0"}
GARMENT = {  # word -> (param, extras)
    "hair": ("hair_color", {}), "ponytail": ("hair_color", {"hair": "ponytail"}), "bun": ("hair_color", {"hair": "bun"}),
    "skin": ("skin", {}), "hoodie": ("shirt", {"hood": True}), "sweater": ("shirt", {}), "shirt": ("shirt", {}),
    "t-shirt": ("shirt", {}), "tshirt": ("shirt", {}), "jacket": ("shirt", {}), "cardigan": ("shirt", {"cardigan": True}),
    "dress": ("shirt", {"skirt_same": True}), "top": ("shirt", {}), "coat": ("shirt", {}), "uniform": ("shirt", {}),
    "skirt": ("skirt", {}), "pants": ("pants", {}), "jeans": ("pants", {}), "shorts": ("pants", {}),
    "trousers": ("pants", {}), "sneakers": ("shoes", {}), "shoes": ("shoes", {}), "boots": ("shoes", {}),
    "cap": ("hat_color", {"hat": "cap"}), "helmet": ("hat_color", {"hat": "helmet"}), "glasses": ("glasses_color", {"glasses": True}),
    "backpack": ("backpack", {}), "vest": ("vest", {}), "afro": ("hair_color", {}), "hat": ("hat_color", {}),
    "coat": ("shirt", {}),
}


def parse_character(desc: str) -> dict:
    """Map a free-text character description to blocky avatar parameters."""
    d = desc.lower().replace(",", " ").replace(".", " ")
    words = d.split()
    p = {"skin": "#f5c542", "shirt": "#3b82f6", "pants": "#1f2937", "shoes": "#f8fafc", "hair": "short",
         "hair_color": "#4a2c17"}
    if re.search(r"\b(girl|woman|mom|mother|lady|grandma|she)\b", d):
        p["hair"] = "long"
    if re.search(r"\b(teacher|adult|man|woman|dad|father|mom|mother|grandpa|grandma|coach|principal|officer)\b", d):
        p["scale"] = 1.15
    if "curly" in words:
        p["curly"] = True
    for k in ("spiky", "bald", "bun", "ponytail", "long"):
        if k in words and (k != "long" or "hair" in words):
            p["hair"] = "none" if k == "bald" else k
    if "beard" in words:
        p["beard"] = True
    for i, w in enumerate(words):
        w2 = w.rstrip("s") if w not in GARMENT else w
        if w not in GARMENT and w2 not in GARMENT:
            continue
        param, extra = GARMENT.get(w, GARMENT.get(w2))
        p.update(extra)
        col = None
        for j in range(i - 1, max(-1, i - 5), -1):  # colour word shortly before the garment
            if words[j] in GARMENT or words[j] in ("and", "with"):
                break
            two = " ".join(words[j:j + 2])
            if param == "skin" and words[j] in SKIN:
                col = SKIN[words[j]]
            elif two in COLORS:
                col = COLORS[two]
            elif words[j] in COLORS:
                col = COLORS[words[j]]
            if col:
                break
        if col:
            p[param] = col
    for words_, k, v in (("afro", "afro_puff", True), ("trench coat", "coat", None), ("chef hat", "hat", "chef_hat"),
                         ("detective cap", "hat", "detective_cap"), ("wizard hat", "hat", "wizard_hat"), ("top hat", "hat", "tophat"),
                         ("party hat", "hat", "party_hat"), ("cowboy hat", "hat", "cowboy_hat"), ("beanie", "hat", "beanie"),
                         ("crown", "hat", "crown"), ("space helmet", "hat", "space_helmet"), ("sunglasses", "sunglasses", True),
                         ("apron", "apron", "#ffffff"), ("cape", "cape", None), ("scarf", "scarf", None), ("bow tie", "bowtie", "#dc2626")):
        if words_ in d:
            if v is None:  # colour from the word before ("red cape"), else a sensible default
                m = re.search(r"(\w+) " + words_, d)
                v = COLORS.get(m.group(1)) if m else None
                v = v or {"coat": "#c9a46a", "cape": "#dc2626", "scarf": "#ef4444"}[k]
            p[k] = v
    if p.get("afro_puff") and p.get("hair") == "long":
        p["hair"] = "short"
    for item in ("magnifying glass", "microphone", "flashlight", "wand", "book", "phone", "trophy"):
        if item in d:
            p["signature"] = item.replace("magnifying glass", "magnifier").replace("microphone", "mic")
    if p.pop("skirt_same", False):
        p["skirt"] = p["shirt"]
    if p.get("skirt") and "pants" not in d and "jeans" not in d:
        p["pants"] = p["skin"]
    if "robot" in words:
        p = {"kind": "robot", "color": next((COLORS[w] for w in words if w in COLORS and w in ("silver", "grey", "gray", "white", "blue", "red", "yellow", "green", "gold", "black")), "#cbd5e1")}
        m = re.search(r"(\w+) (glowing )?eyes", d)
        if m and m.group(1) in COLORS:
            p["eyes"] = COLORS[m.group(1)]
        return p
    if "dog" in words or "puppy" in words:
        p = {"kind": "dog", "fur": next((COLORS[w] for w in words if w in COLORS), "#c68642")}
    return p


def resolve_blocks(ep: dict) -> dict:
    """Every shot gets its 3D block: the structured "scene" spec (LIBRARY.md), a legacy "blender" block, or one
    derived from the image prompt for older scripts. Block key "set" names the location."""
    from .auto import auto_block
    for i, s in enumerate(ep["shots"]):
        if isinstance(s.get("scene"), dict):
            s["blender"] = dict(s["scene"])
        if not s.get("blender"):
            s["blender"] = auto_block(ep, i)
        b = s["blender"]
        if "set" in b:
            b["scene"] = b["set"]
        s["_auto"] = b  # the next shot may continue this place / time of day
    for s in ep["shots"]:
        s.pop("_auto", None)
    return ep


def find_blender(cfg: dict) -> str:
    cands = [os.environ.get("BLENDER_BIN"), cfg.get("blender", {}).get("bin"), shutil.which("blender")]
    cands += sorted(glob.glob(os.path.expandvars(r"%LOCALAPPDATA%\Programs\blender\*\blender.exe")))[-1:]
    cands += ["/opt/blender/blender", "C:/Program Files/Blender Foundation/Blender 4.5/blender.exe"]
    for c in cands:
        if c and Path(c).exists():
            return c
    raise RuntimeError("Blender not found: set BLENDER_BIN or blender.bin in config.yaml")


def build_spec(ep: dict, cfg: dict, spans, words, total, fps: int) -> dict:
    bcfg = cfg.get("blender", {})
    chars = {}
    for k, v in ep.get("characters", {}).items():
        chars[k] = dict(parse_character(v), **ep.get("blender_cast", {}).get(k, {}))
    shots = []
    for i, s in enumerate(ep["shots"]):
        a = 0.0 if i == 0 else spans[i][0]
        b = spans[i][1]
        dur = b - a
        rel = [(w["start"] - a, w["end"] - a) for w in words if a <= w["start"] < b]
        shots.append({"index": i, "frames": int(dur * fps) + 8, "words": rel, "blender": s["blender"]})
        if "dog" in s["blender"].get("cast", {}) and "dog" not in chars:
            chars["dog"] = {"kind": "dog"}
    mx = int(os.environ.get("BLENDER_MAXFRAMES", 0))  # benchmarking only
    if mx:
        for s in shots:
            s["frames"] = min(s["frames"], mx)
    env = os.environ.get
    return {"size": cfg["video"]["short_size"], "engine": env("BLENDER_ENGINE", bcfg.get("engine", "eevee")),
            "samples": int(env("BLENDER_SAMPLES", bcfg.get("samples", 24))),
            "raytracing": env("BLENDER_RAYTRACING", str(bcfg.get("raytracing", True))).lower() == "true",
            "percent": int(os.environ.get("BLENDER_PERCENT", bcfg.get("percent", 100))),
            "characters": chars, "shots": shots}


GRADES = {  # per-shot colour looks (ffmpeg), e.g. "grade": "flashback"
    "flashback": ",colorchannelmixer=.393:.769:.189:0:.349:.686:.168:0:.272:.534:.131,vignette=PI/5",
    "sepia": ",colorchannelmixer=.393:.769:.189:0:.349:.686:.168:0:.272:.534:.131",
    "dream": ",gblur=sigma=1.2,eq=saturation=1.25:brightness=0.04,vignette=PI/4",
    "warm": ",colorbalance=rs=.08:gs=.02:bs=-.06",
    "cool": ",colorbalance=rs=-.05:bs=.08",
    "bw": ",hue=s=0",
}


def add_backdrops(ep: dict, spec: dict, bdir: Path):
    """Optional hybrid: "backdrop": "<image prompt>" paints a free AI background (HF FLUX) behind the 3D set."""
    want = [(s["index"], ep["shots"][s["index"]]["blender"].get("backdrop")) for s in spec["shots"]]
    want = [(i, p) for i, p in want if p]
    if not want:
        return
    jobs = {"shots": [{"id": f"b{i:02d}", "seed": 7 + i, "prompt": f"{p}, colorful 3D cartoon background, no people, no text, vertical"}
                      for i, p in want if not (bdir / f"b{i:02d}.png").exists()]}
    try:
        if jobs["shots"]:
            from ..hf_gen import generate
            generate(jobs, bdir)
    except Exception as e:  # no quota / no token: keep the plain 3D set
        print(f"      backdrop images skipped ({str(e)[:120]})")
    for s in spec["shots"]:
        f = bdir / f"b{s['index']:02d}.png"
        if f.exists():
            s["backdrop_image"] = str(f.resolve())


def parse_shots(sel: str | None, n: int) -> list[int]:
    if not sel:
        return list(range(n))
    out = []
    for part in sel.split(","):
        if "-" in part:
            x, y = part.split("-")
            out += range(int(x), int(y) + 1)
        elif "/" in part:  # "k/m": every m-th shot starting at k (matrix jobs)
            k, m = map(int, part.split("/"))
            out += range(k, n, m)
        else:
            out.append(int(part))
    return [i for i in out if i < n]


def render_blender(episode_path: Path, shots: str | None = None, clips_only: bool = False) -> Path:
    from ..cine import voice_track
    cfg = load_config()
    ep = json.loads(episode_path.read_text(encoding="utf-8"))
    resolve_blocks(ep)
    W, H = cfg["video"]["short_size"]
    fps = cfg["video"]["fps"]
    out_dir = ROOT / "output" / ep["id"]
    work, clip_dir = out_dir / "work", out_dir / "blender"
    work.mkdir(parents=True, exist_ok=True)
    clip_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    print("[1/4] Narration (sets shot timing)...")
    from ..audio import better_voice, build_mix
    ep_v = dict(ep, voice=better_voice(dict(cfg["voice"], **ep.get("voice", {}))))
    spans, words, total = voice_track(ep_v, cfg, work)
    spec = build_spec(ep, cfg, spans, words, total, fps)
    add_backdrops(ep, spec, out_dir / "backdrops")
    (work / "blender_blocks.json").write_text(json.dumps([s["blender"] for s in ep["shots"]], indent=1), encoding="utf-8")
    want = parse_shots(shots, len(ep["shots"]))
    import hashlib
    code = (HERE / "build.py").read_bytes() + (HERE / "library.py").read_bytes()
    for s in spec["shots"]:  # a clip is reused only while its shot, characters and the builder code are unchanged
        stable = {k: v for k, v in s.items() if k not in ("frames", "words", "hash")}  # narration timing may jitter
        key_ = json.dumps([stable, spec["characters"], spec["size"], spec["engine"], spec["samples"]], sort_keys=True).encode()
        s["hash"] = hashlib.sha1(code + key_).hexdigest()[:16] + f" {s['frames']}"

    def fresh(s):
        mp4, h = clip_dir / f"b{s['index']:02d}.mp4", clip_dir / f"b{s['index']:02d}.hash"
        if not mp4.exists():
            return False
        if not h.exists():  # clip from before content hashing: rebuild to be safe
            return False
        old = h.read_text().split()
        return old[0] == s["hash"].split()[0] and int(old[1]) >= s["frames"] - 6  # same shot, long enough
    todo = [s for s in spec["shots"] if s["index"] in want and not fresh(s)]
    limit = int(os.environ.get("BLENDER_MAX_LOCAL", cfg.get("blender", {}).get("max_local_shots", 99)))
    if not clips_only and len(todo) > limit:
        raise RuntimeError(f"{len(todo)} Blender clips missing (limit {limit} here)")
    if todo:
        print(f"[2/4] Blender: rendering {len(todo)} shots ({spec['engine']})...", flush=True)
        spec["shots"] = todo
        (work / "blender_spec.json").write_text(json.dumps(spec, indent=1), encoding="utf-8")
        cmd = [find_blender(cfg), "-b", "--factory-startup", "-noaudio", "-P", str(HERE / "build.py"), "--",
               str(work / "blender_spec.json"), str(clip_dir)]
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        tail = []
        for line in p.stdout:
            tail = (tail + [line])[-40:]
            if line.startswith(("SHOT_DONE", "FRAME")) or "Error" in line:
                print(f"      {line.strip()}  ({time.time() - t0:.0f}s)", flush=True)
        if p.wait() != 0:
            raise RuntimeError("Blender failed:\n" + "".join(tail))
    if clips_only:
        return out_dir
    missing = [i for i in range(len(ep["shots"])) if not (clip_dir / f"b{i:02d}.mp4").exists()]
    if missing:
        raise RuntimeError(f"missing Blender clips: {missing}")

    print("[3/4] Captions + mux...")
    cap = dict(cfg)
    cap["subtitles"] = dict(cfg["subtitles"], words_per_chunk=1, size_short=110)
    cut_times = [spans[i][0] for i in range(1, len(ep["shots"]))]
    ass = build_ass(words, (W, H), cap, True, None, margin_frac=0.30, cuts=cut_times)
    from ..core import _esc, _ts
    for i, s in enumerate(ep["shots"]):  # on-screen labels ("MIDNIGHT", "FLASHBACK", ...) at the top of the frame
        lab = s["blender"].get("label")
        if lab:
            a, b = (0.0 if i == 0 else spans[i][0]), spans[i][1]
            tags = r"\an8\pos(%d,%d)\fs150\c&H0000E1FF&\3c&H00301010&\bord8\fad(150,150)" % (W // 2, int(H * 0.055))
            ass += f"Dialogue: 2,{_ts(a + 0.05)},{_ts(b - 0.05)},Cap,,0,0,0,,{{{tags}}}{_esc(lab.upper())}\n"
    (work / "subs.ass").write_text(ass, encoding="utf-8")
    n = len(ep["shots"])
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    for i in range(n):
        cmd += ["-i", f"blender/b{i:02d}.mp4"]
    build_mix(ep, work, spans, total, cfg.get("blender", {}).get("music_level", 0.22), cfg.get("blender", {}).get("music", True))
    cmd += ["-i", "work/mix.wav"]
    fc = []
    # frame-exact cuts: shot i covers frames [round(start_i*fps), round(start_i+1*fps)), so cuts never drift
    edges = [0] + [round(spans[i][0] * fps) for i in range(1, n)] + [round(total * fps) + 1]
    for i in range(n):
        nf = edges[i + 1] - edges[i]
        grade = GRADES.get(ep["shots"][i]["blender"].get("grade", ""), "")
        fc.append(f"[{i}:v]scale={W}:{H},fps={fps},tpad=stop_mode=clone:stop_duration=2,trim=end_frame={nf},setpts=PTS-STARTPTS{grade}[v{i}]")
    fc.append("".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[vc]")
    fc.append(f"[vc]ass=work/subs.ass:fontsdir={FONTS_DIR_FF}[v]")
    fc.append(f"[{n}:a]anull[a]")
    cmd += ["-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]", "-t", f"{total:.2f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", "video.mp4"]
    p = subprocess.run(cmd, cwd=out_dir, capture_output=True, text=True, errors="replace")
    if p.returncode:
        raise RuntimeError(p.stderr[-3000:])

    cuts = [edges[i] / fps for i in range(1, n)]
    (work / "cuts.json").write_text(json.dumps(cuts), encoding="utf-8")
    from .review import review
    rv = review(out_dir / "video.mp4", cuts, fps, out_dir / "review")
    print(f"      frame review: {rv}")

    print("[4/4] Thumbnail + metadata...")
    from PIL import Image, ImageDraw, ImageFont
    ti = ep.get("thumb_shot", 0)
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", "1.0", "-i", str(clip_dir / f"b{ti:02d}.mp4"),
                          "-frames:v", "1", "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    th = Image.frombytes("RGB", (W, H), raw).crop((0, 420, 1080, 420 + 608)).resize((1280, 720), Image.LANCZOS)
    dr = ImageDraw.Draw(th)
    font = ImageFont.truetype(FONT_FILE, 96)
    lines, cur = [], ""
    for wd in (ep.get("thumbnail_text") or ep["title"]).upper().split():
        test = (cur + " " + wd).strip()
        if dr.textlength(test, font=font) > 1180 and cur:
            lines.append(cur); cur = wd
        else:
            cur = test
    lines.append(cur)
    for k, line in enumerate(lines[:3]):
        tw = dr.textlength(line, font=font)
        dr.text(((1280 - tw) / 2, 20 + k * 108), line, font=font, fill=(255, 230, 0) if k % 2 else (255, 255, 255),
                stroke_width=9, stroke_fill=(0, 0, 0))
    th.save(out_dir / "thumbnail.jpg", quality=92)
    meta = {"title": ep["title"][:100],
            "description": (ep.get("description", "") + "\n\n" + cfg["channel"]["description_footer"]).strip()[:4900],
            "tags": list(dict.fromkeys(ep.get("tags", []) + cfg["channel"]["default_tags"]))[:30],
            "publish_at": ep.get("publish_at"), "duration_s": round(total, 1), "format": "short",
            "placeholder_background": False, "renderer": "blender", "review": rv}
    (out_dir / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    shutil.copy(episode_path, out_dir / "episode.json")
    print(f"Done -> {out_dir / 'video.mp4'} ({total:.1f}s, {time.time() - t0:.0f}s)")
    return out_dir
