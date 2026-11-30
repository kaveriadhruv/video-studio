"""Backup image generator: free FLUX.1-schnell on Hugging Face ZeroGPU."""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

from gradio_client import Client

from .core import ROOT

SPACE = "black-forest-labs/FLUX.1-schnell"


def _token() -> str:
    m = re.search(r"hf_[A-Za-z0-9]+", (ROOT / "credentials" / "hf_token.txt").read_text(encoding="utf-8"))
    if not m:
        raise SystemExit("No hf_ token found in credentials/hf_token.txt")
    return m.group(0)


def generate(shots: dict, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    client = Client(SPACE, token=_token(), verbose=False)
    W, H = 768, 1344  # smaller = ~half the free GPU quota per image; upscaled to 1080p later
    for s in shots["shots"]:
        dst = out_dir / f"{s['id']}.png"
        if dst.exists():
            continue
        res = client.predict(prompt=s["prompt"], seed=int(s.get("seed", 0)), randomize_seed=False,
                             width=W, height=H, num_inference_steps=4, api_name="/infer")
        src = res[0] if isinstance(res, (list, tuple)) else res
        shutil.copy(src, dst)
        print(s["id"], "ok", flush=True)
    return out_dir


if __name__ == "__main__":
    generate(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), Path(sys.argv[2]))
