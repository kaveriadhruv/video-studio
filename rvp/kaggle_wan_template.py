# Wan 2.2 TI2V-5B image-to-video on Kaggle GPU. SHOTS_JSON injected (images base64 jpg).
import base64, io, json, os, subprocess, sys, time
os.environ['HF_TOKEN'] = 'HF_TOKEN_VALUE'
os.environ['PYTORCH_CUDA_ALLOC_CONF'] = 'expandable_segments:True'
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "diffusers>=0.35", "transformers", "accelerate", "ftfy", "imageio", "imageio-ffmpeg"], check=True)
subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "torchao"], check=True)
import torch
from PIL import Image
from diffusers import WanImageToVideoPipeline, AutoencoderKLWan
from diffusers.utils import export_to_video
SHOTS = json.loads(r'''SHOTS_JSON''')
os.makedirs("/kaggle/working/out", exist_ok=True)
mid = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
dt = torch.float16
vae = AutoencoderKLWan.from_pretrained(mid, subfolder="vae", torch_dtype=torch.float16)
pipe = WanImageToVideoPipeline.from_pretrained(mid, vae=vae, torch_dtype=dt)
pipe.enable_model_cpu_offload()
try:
    pipe.vae.enable_tiling()
except Exception as e:
    print("no vae tiling", e)
W, H, N = SHOTS.get("width", 480), SHOTS.get("height", 832), SHOTS.get("frames", 49)
neg = "blurry, distorted face, deformed, morphing, extra limbs, low quality, static"
import gc
embs = {}
with torch.no_grad():
    for s in SHOTS["shots"]:
        pe, ne = pipe.encode_prompt(prompt=s["prompt"], negative_prompt=neg, device="cuda")
        embs[s["id"]] = (pe.cpu(), ne.cpu())
pipe.text_encoder = None
gc.collect(); torch.cuda.empty_cache()
t0 = time.time()
for s in SHOTS["shots"]:
    img = Image.open(io.BytesIO(base64.b64decode(s["image"]))).convert("RGB").resize((W, H))
    pe, ne = embs[s["id"]]
    frames = pipe(image=img, prompt_embeds=pe.to("cuda", dt), negative_prompt_embeds=ne.to("cuda", dt), width=W, height=H, num_frames=N,
                  num_inference_steps=30, guidance_scale=5.0,
                  generator=torch.Generator("cpu").manual_seed(int(s.get("seed", 0)))).frames[0]
    export_to_video(frames, f"/kaggle/working/out/{s['id']}.mp4", fps=24)
    del frames; gc.collect(); torch.cuda.empty_cache()
    print(s["id"], f"{time.time() - t0:.0f}s", flush=True)
print("DONE")
