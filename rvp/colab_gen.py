"""Build a self-contained Colab job notebook; results come back as a private Kaggle dataset."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

from .core import ROOT
from .kaggle_gen import USER

DATASET = f"{USER}/video-studio-out"


def build_notebook(shots: dict, gpu: str = "L4") -> tuple[Path, str]:
    from .hf_gen import _token
    job_id = uuid.uuid4().hex[:8]
    tpl = {"flux": "kaggle_flux_template.py", "i2v": "kaggle_i2v_template.py"}.get(shots.get("model"), "kaggle_gen_template.py")
    code = (ROOT / "rvp" / tpl).read_text(encoding="utf-8")
    code = code.replace("SHOTS_JSON", json.dumps(shots)).replace("HF_TOKEN_VALUE", _token())
    code = code.replace("/kaggle/working/out", "/content/out")
    if gpu in ("L4", "A100"):  # these support bf16 natively and have more VRAM
        code = code.replace("torch.float16", "torch.bfloat16")
    kaggle_tok = re.search(r"KGAT_[A-Za-z0-9]+", (ROOT / "credentials" / "kaggle_token.txt").read_text()).group(0)
    upload = f'''import json, os, subprocess, sys
os.environ["KAGGLE_API_TOKEN"] = "{kaggle_tok}"
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "kaggle>=1.8"], check=True)
open("/content/out/job_{job_id}.txt", "w").write("done")
json.dump({{"title": "video-studio-out", "id": "{DATASET}", "licenses": [{{"name": "CC0-1.0"}}]}},
          open("/content/out/dataset-metadata.json", "w"))
r = subprocess.run(["kaggle", "datasets", "version", "-p", "/content/out", "-m", "{job_id}", "-r", "zip"], capture_output=True, text=True)
print(r.stdout, r.stderr)
if r.returncode != 0 or "error" in (r.stdout + r.stderr).lower():
    print(subprocess.run(["kaggle", "datasets", "create", "-p", "/content/out", "-r", "zip"], capture_output=True, text=True))
print("UPLOADED {job_id}")'''
    cell = lambda src: {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": src}
    nb = {"nbformat": 4, "nbformat_minor": 0,
          "metadata": {"accelerator": "GPU", "colab": {"gpuType": gpu, "provenance": []},
                       "kernelspec": {"name": "python3", "display_name": "Python 3"}},
          "cells": [cell(f"# Video Studio job {job_id}\nimport os; os.makedirs('/content/out', exist_ok=True)"),
                    cell(code), cell(upload)]}
    path = Path(tempfile.gettempdir()) / f"video_studio_job_{job_id}.ipynb"
    path.write_text(json.dumps(nb), encoding="utf-8")
    return path, job_id


def file_ref(path: Path) -> str:
    h = hashlib.sha256(path.read_bytes()).hexdigest()
    return f"sha256:{h}:{path.resolve().as_posix()}"


def wait_results(job_id: str, out_dir: Path, timeout_min: int = 120) -> Path:
    tmp = Path(tempfile.gettempdir()) / "video_studio_colab_out"
    t0 = time.time()
    while time.time() - t0 < timeout_min * 60:
        shutil.rmtree(tmp, ignore_errors=True)
        p = subprocess.run([sys.executable, "-m", "kaggle", "datasets", "download", DATASET, "-p", str(tmp), "--unzip"],
                           capture_output=True, text=True)
        if p.returncode == 0 and list(tmp.rglob(f"job_{job_id}.txt")):
            out_dir.mkdir(parents=True, exist_ok=True)
            n = 0
            for f in list(tmp.rglob("*.mp4")) + list(tmp.rglob("*.png")):
                shutil.copy(f, out_dir / f.name); n += 1
            print(f"Downloaded {n} files -> {out_dir}")
            return out_dir
        print(f"  [{(time.time() - t0) / 60:4.1f} min] waiting for Colab job {job_id}", flush=True)
        time.sleep(60)
    raise TimeoutError("Colab results not found")


if __name__ == "__main__":
    if sys.argv[1] == "build":
        nbp, jid = build_notebook(json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")),
                                  sys.argv[3] if len(sys.argv) > 3 else "L4")
        print(jid, file_ref(nbp))
    elif sys.argv[1] == "wait":
        wait_results(sys.argv[2], Path(sys.argv[3]))
