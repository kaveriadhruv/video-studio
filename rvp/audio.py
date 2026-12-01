"""Sound for Blender episodes: cleaned-up narration, procedurally generated background music (no licences needed),
synthesized sound effects, ducking and loudness normalisation to -14 LUFS.

Everything is generated from code with numpy, so it is free and needs no downloads.
"""
from __future__ import annotations

import json
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 48000
# more natural edge-tts voices (same speakers, newer models)
VOICE_UPGRADE = {"en-US-AvaNeural": "en-US-AvaMultilingualNeural", "en-US-AndrewNeural": "en-US-AndrewMultilingualNeural",
                 "en-US-EmmaNeural": "en-US-EmmaMultilingualNeural", "en-US-BrianNeural": "en-US-BrianMultilingualNeural"}


def better_voice(voice: dict) -> dict:
    v = dict(voice)
    v["name"] = VOICE_UPGRADE.get(v.get("name"), v.get("name"))
    return v


def _read(path: Path) -> np.ndarray:
    with wave.open(str(path)) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        if w.getnchannels() == 2:
            a = a.reshape(-1, 2).mean(1)
    return a


def _write(path: Path, a: np.ndarray):
    a = np.clip(a, -1, 1)
    st = np.stack([a, a], 1) if a.ndim == 1 else a
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype(np.int16).tobytes())


def _ff(*args):
    p = subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *args], capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr[-2000:])
    return p


def _lowpass(x, cutoff, taps=255):
    n = np.arange(taps) - (taps - 1) / 2
    h = np.sinc(2 * cutoff / SR * n) * np.hamming(taps)
    return np.convolve(x, h / h.sum(), mode="same")


def _smooth(x, k):
    """Centered moving average (fast, cumulative sum)."""
    k = max(1, int(k))
    c = np.cumsum(np.pad(x, (k // 2 + 1, k - k // 2), mode="edge"))
    return (c[k:] - c[:-k])[:len(x)] / k


def _midi(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def _pluck(f, dur, amp=1.0):
    t = np.arange(int(dur * SR)) / SR
    env = np.exp(-t * 5.5) * np.minimum(1, t / 0.004)
    tone = np.sin(2 * np.pi * f * t) + 0.45 * np.sin(4 * np.pi * f * t) * np.exp(-t * 6) + 0.18 * np.sin(6 * np.pi * f * t) * np.exp(-t * 9)
    return amp * env * tone


def _pad(freqs, dur, amp=1.0):
    t = np.arange(int(dur * SR)) / SR
    env = np.minimum(1, t / 0.6) * np.minimum(1, (dur - t) / 0.6).clip(0)
    out = np.zeros_like(t)
    for f in freqs:
        for d in (-0.15, 0.0, 0.17):  # slight detune = warm chorus
            out += np.sin(2 * np.pi * (f + d) * t)
    return amp * env * out / (3 * len(freqs))


def _add(buf, sig, at):
    i = int(at * SR)
    if i >= len(buf) or i < 0:
        return
    n = min(len(sig), len(buf) - i)
    buf[i:i + n] += sig[:n]


def music(total: float, mood: str, seed: int = 0) -> np.ndarray:
    """Loopable gentle background bed. mood: bright | night."""
    rng = np.random.default_rng(seed)
    out = np.zeros(int(total * SR) + SR)
    if mood == "night":
        beat, prog = 0.75, [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]  # Am F C G, slow
    else:
        beat, prog = 0.6, [(60, 64, 67), (55, 59, 62), (57, 60, 64), (53, 57, 60)]  # C G Am F
    bar = beat * 4
    t, k = 0.0, 0
    while t < total + bar:
        ch = prog[k % 4]
        _add(out, _pad([_midi(m - 12) for m in ch], bar + 0.6, 0.55 if mood == "night" else 0.35), t)
        _add(out, _pluck(_midi(ch[0] - 24), bar, 0.5) * 0.8, t)  # bass
        if mood == "night":
            for b in (0, 2.5):
                if rng.random() < 0.8:
                    _add(out, _pluck(_midi(ch[int(rng.integers(0, 3))] + 12), 2.0, 0.22), t + b * beat)
        else:
            pattern = [0, 1, 2, 1, 0, 2, 1, 2]
            for e in range(8):
                _add(out, _pluck(_midi(ch[pattern[e]] + 12), 0.9, 0.28 if e % 2 == 0 else 0.2), t + e * beat / 2)
            for e in range(8):  # soft shaker
                n = rng.standard_normal(int(0.04 * SR)) * np.exp(-np.arange(int(0.04 * SR)) / SR * 90)
                _add(out, n * (0.03 if e % 2 else 0.018), t + e * beat / 2)
        t += bar
        k += 1
    out = _lowpass(out, 7000)
    return out[:int(total * SR)] / (np.abs(out).max() + 1e-9)


# ---------- sound effects ----------

def sfx(kind: str, rng) -> np.ndarray:
    x = _sfx(kind, rng)
    k = min(len(x), int(0.03 * SR))
    x[-k:] *= np.linspace(1, 0, k)  # every effect ends at silence: no clicks
    return x


def _sfx(kind: str, rng) -> np.ndarray:
    if kind == "whoosh":
        d = 0.55
        t = np.arange(int(d * SR)) / SR
        n = rng.standard_normal(len(t))
        lo, hi = _lowpass(n, 700), _lowpass(n, 3500)
        x = t / d
        sig = lo * (1 - x) + (hi - lo) * np.sin(np.pi * x) * 0.6 + lo * x * 0.4
        return 0.9 * sig * np.sin(np.pi * x) ** 2 / (np.abs(sig).max() + 1e-9)
    if kind == "pop":
        d = 0.09
        t = np.arange(int(d * SR)) / SR
        f = 900 * np.exp(-t * 18) + 250
        env = np.exp(-t * 45) * np.minimum(1, t / 0.002) * np.minimum(1, (d - t) / 0.02)  # no clicks
        return 0.8 * np.sin(2 * np.pi * np.cumsum(f) / SR) * env
    if kind == "chime":
        out = np.zeros(int(1.6 * SR))
        for i, m in enumerate((84, 88, 91, 96)):
            _add(out, _pluck(_midi(m), 1.4, 0.35), i * 0.07)
        return out
    if kind == "rumble":
        d = 0.8
        t = np.arange(int(d * SR)) / SR
        return 1.6 * _lowpass(rng.standard_normal(len(t)), 110) * np.exp(-t * 4) * np.minimum(1, t / 0.02)
    if kind == "flutter":
        d = 1.0
        t = np.arange(int(d * SR)) / SR
        n = _lowpass(rng.standard_normal(len(t)), 2500)
        return 0.6 * n * (0.5 + 0.5 * np.sin(2 * np.pi * 18 * t)) ** 3 * np.exp(-t * 2.5)
    if kind == "sparkle":
        out = np.zeros(int(1.2 * SR))
        for i in range(6):
            _add(out, _pluck(_midi(int(rng.integers(86, 100))), 0.5, 0.25), i * 0.09)
        return out
    return np.zeros(1)


def events_for(ep: dict, starts: list[float]) -> list[tuple[str, float, float]]:
    """(kind, time, gain) cues derived from each shot's blender block."""
    ev, prev = [], None
    for i, s in enumerate(ep["shots"]):
        b = s.get("blender") or {}
        t = starts[i]
        scene = (b.get("scene"), b.get("time"))
        if prev is not None and scene != prev:
            ev.append(("whoosh", max(0, t - 0.25), 0.22))
        prev = scene
        if b.get("shake"):
            ev.append(("rumble", t + 0.02, 0.45))
        props = [p if isinstance(p, str) else p.get("type") for p in b.get("props", [])]
        if "birds" in props:
            ev.append(("flutter", t + 0.15, 0.3))
        if "confetti" in props:
            for k in range(5):
                ev.append(("pop", t + 0.1 + k * 0.13, 0.3))
        if "glow_path" in props or "stars" in props:
            ev.append(("sparkle", t + 0.2, 0.18))
        if any((a or {}).get("hold") == "trophy" for a in b.get("cast", {}).values()):
            ev.append(("chime", t + 0.3, 0.3))
    return ev


def mood_of(shot: dict) -> str:
    b = shot.get("blender") or {}
    return "night" if b.get("time") == "night" or b.get("fog") else "bright"


def loudness(path: Path) -> dict:
    p = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "loudnorm=I=-14:TP=-2:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    txt = p.stderr
    return json.loads(txt[txt.rindex("{"):txt.rindex("}") + 1])


def build_mix(ep: dict, work: Path, spans, total: float, music_level: float = 0.22, music_on: bool = True) -> Path:
    """work/voice.wav -> work/mix.wav (48 kHz stereo, -14 LUFS, true peak <= -2 dBTP)."""
    _ff("-i", str(work / "voice.wav"), "-af",
        "highpass=f=75,lowpass=f=13000,equalizer=f=250:t=q:w=1.2:g=-2,equalizer=f=3200:t=q:w=1.0:g=2,"
        "acompressor=threshold=-21dB:ratio=3:attack=6:release=90:makeup=2.5", "-ar", str(SR), "-ac", "1",
        str(work / "voice_clean.wav"))
    voice = _read(work / "voice_clean.wav")
    n = int(total * SR)
    voice = np.pad(voice, (0, max(0, n - len(voice))))[:n]
    voice /= np.abs(voice).max() + 1e-9
    voice *= 0.7
    mix = voice.copy()
    starts = [0.0] + [a for a, _ in spans[1:]]
    if music_on:
        beds = {m: music(total, m, seed=k) for k, m in enumerate(("bright", "night"))}
        # per-shot mood with 0.6 s crossfades
        w_night = np.zeros(n)
        for i, s in enumerate(ep["shots"]):
            a = int(starts[i] * SR)
            b = int((starts[i + 1] if i + 1 < len(starts) else total) * SR)
            w_night[a:b] = 1.0 if mood_of(s) == "night" else 0.0
        k = int(0.6 * SR)
        w_night = _smooth(w_night, k)
        bed = beds["bright"] * (1 - w_night) + beds["night"] * w_night
        # duck under the narration
        env = _smooth(np.abs(voice), 0.25 * SR)
        duck = 1.0 - 0.45 * np.clip(env / (env.max() * 0.25 + 1e-9), 0, 1)
        fade = np.minimum(1, np.arange(n) / (0.8 * SR)) * np.minimum(1, (n - np.arange(n)) / (1.2 * SR))
        mix += bed * music_level * duck * fade
    rng = np.random.default_rng(7)
    for kind, t, g in events_for(ep, starts):
        _add(mix, sfx(kind, rng) * g, t)
    _write(work / "mix_raw.wav", mix / max(1.0, np.abs(mix).max()))
    m = loudness(work / "mix_raw.wav")  # two-pass loudnorm: linear gain to -14 LUFS, limiter keeps true peak <= -2
    _ff("-i", str(work / "mix_raw.wav"), "-af",
        f"loudnorm=I=-14:TP=-2:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
        f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true",
        "-ar", str(SR), str(work / "mix.wav"))
    return work / "mix.wav"
