# Image-to-video with LTX-Video on Kaggle GPU. SHOTS_JSON injected (images as base64 jpg).
import base64, io, json, os, subprocess, sys, time
os.environ['HF_TOKEN'] = 'HF_TOKEN_VALUE'
os.environ['PYTORCH_CUDA_ALLOC_CONF'] = 'expandable_segments:True'
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "diffusers>=0.32", "transformers", "accelerate", "sentencepiece", "imageio", "imageio-ffmpeg"], check=True)
subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "torchao"], check=True)
import torch
from PIL import Image
from diffusers import LTXImageToVideoPipeline
from diffusers.utils import export_to_video
SHOTS = json.loads(r'''SHOTS_JSON''')
os.makedirs("/kaggle/working/out", exist_ok=True)
pipe = LTXImageToVideoPipeline.from_pretrained("Lightricks/LTX-Video", torch_dtype=torch.bfloat16)
pipe.enable_model_cpu_offload()
pipe.vae.enable_tiling()
W, H, N = SHOTS.get("width", 512), SHOTS.get("height", 896), SHOTS.get("frames", 73)
neg = "worst quality, inconsistent motion, blurry, jittery, distorted, deformed"
t0 = time.time()
for s in SHOTS["shots"]:
    img = Image.open(io.BytesIO(base64.b64decode(s["image"]))).convert("RGB").resize((W, H))
    frames = pipe(image=img, prompt=s["prompt"], negative_prompt=neg, width=W, height=H, num_frames=N,
                  num_inference_steps=30, guidance_scale=3.0,
                  generator=torch.Generator("cpu").manual_seed(int(s.get("seed", 0)))).frames[0]
    export_to_video(frames, f"/kaggle/working/out/{s['id']}.mp4", fps=24)
    print(s["id"], f"{time.time() - t0:.0f}s", flush=True)
print("DONE")
