"""Generate images on Kaggle's free GPU: push a script kernel, wait, download outputs."""
from __future__ import annotations

import json
import shutil
import tempfile
import subprocess
import sys
import time
from pathlib import Path

from .core import ROOT

USER = "dhruvkaveria"
SLUG = "video-studio-gen"


def _kaggle(*args) -> str:
    p = subprocess.run([sys.executable, "-m", "kaggle", *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise RuntimeError(p.stdout + p.stderr)
    return p.stdout


def generate(shots: dict, out_dir: Path, timeout_min: int = 200) -> Path:
    job = Path(tempfile.gettempdir()) / "video_studio_kaggle"
    shutil.rmtree(job, ignore_errors=True)
    job.mkdir(parents=True)
    code = (ROOT / "rvp" / {"flux": "kaggle_flux_template.py", "i2v": "kaggle_i2v_template.py", "wan": "kaggle_wan_template.py", "kontext": "kaggle_kontext_template.py"}.get(shots.get("model"), "kaggle_gen_template.py")).read_text(encoding="utf-8")
    code = code.replace("SHOTS_JSON", json.dumps(shots))
    if "HF_TOKEN_VALUE" in code:
        from .hf_gen import _token
        code = code.replace("HF_TOKEN_VALUE", _token())
    (job / "gen.py").write_text(code, encoding="utf-8")
    (job / "kernel-metadata.json").write_text(json.dumps({
        "id": f"{USER}/{SLUG}", "title": SLUG, "code_file": "gen.py", "language": "python",
        "kernel_type": "script", "is_private": True, "enable_gpu": True, "enable_internet": True,
        "dataset_sources": [], "competition_sources": [], "kernel_sources": []}))
    for attempt in range(60):  # wait for free session slot (max 2 at a time)
        try:
            out = _kaggle("kernels", "push", "-p", str(job)).strip()
        except RuntimeError as e:  # e.g. 400 Bad Request while both session slots are busy: wait and retry
            out = "error: " + str(e)[-600:]
            try:
                print("  kernel status:", _kaggle("kernels", "status", f"{USER}/{SLUG}").strip()[-120:], flush=True)
            except RuntimeError as e2:
                print("  kernel status failed:", str(e2)[-200:], flush=True)
        print(out[-600:], flush=True)
        if "error" not in out.lower():
            break
        time.sleep(120)
    else:
        raise RuntimeError("Could not start Kaggle job")
    time.sleep(20)
    return wait_download(out_dir, timeout_min)


def wait_download(out_dir: Path, timeout_min: int = 200) -> Path:
    job = Path(tempfile.gettempdir()) / "video_studio_kaggle"
    t0 = time.time()
    t_run = None
    while True:
        time.sleep(30)
        try:
            st = _kaggle("kernels", "status", f"{USER}/{SLUG}").lower()
        except RuntimeError as e:  # network blip: keep waiting
            print("  status check failed, retrying:", str(e)[-80:])
            continue
        print(f"  [{(time.time() - t0) / 60:4.1f} min] {st.strip()[-60:]}", flush=True)
        if t_run is None and ("running" in st or "complete" in st):
            t_run = time.time()
            import datetime
            ist = datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)
            log = ROOT / "status" / "kaggle_waits.csv"
            new = not log.exists()
            with open(log, "a", encoding="utf-8") as f:
                if new:
                    f.write("started_ist,queue_minutes\n")
                f.write(f"{ist:%Y-%m-%d %H:%M},{(t_run - t0) / 60:.1f}\n")
        if "complete" in st:
            break
        if "error" in st or "cancel" in st:
            _kaggle("kernels", "output", f"{USER}/{SLUG}", "-p", str(job / "log"), "-o")
            raise RuntimeError(f"Kaggle job failed; logs in {job / 'log'}")
        if time.time() - t0 > timeout_min * 60:
            raise TimeoutError("Kaggle job timed out")
    tmp = job / "result"
    _kaggle("kernels", "output", f"{USER}/{SLUG}", "-p", str(tmp), "-o")
    out_dir.mkdir(parents=True, exist_ok=True)
    for f in list(tmp.rglob("*.png")) + list(tmp.rglob("*.mp4")):
        shutil.copy(f, out_dir / f.name)
    print(f"Downloaded {len(list(out_dir.glob('*.png')))} images -> {out_dir}")
    return out_dir


if __name__ == "__main__":
    if sys.argv[1] == "--resume":
        wait_download(Path(sys.argv[2])); sys.exit()
    generate(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), Path(sys.argv[2]))

