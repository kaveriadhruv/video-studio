# FLUX.1-schnell (GGUF Q5) on Kaggle GPU. SHOTS_JSON injected.
import json, os, subprocess, sys, time
os.environ['HF_TOKEN'] = 'HF_TOKEN_VALUE'
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "diffusers>=0.32", "transformers", "accelerate", "gguf", "sentencepiece", "protobuf"], check=True)
subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "torchao"], check=True)
import torch
from diffusers import FluxPipeline, FluxTransformer2DModel, GGUFQuantizationConfig
SHOTS = json.loads(r'''SHOTS_JSON''')
os.makedirs("/kaggle/working/out", exist_ok=True)
dt = torch.float16
tr = FluxTransformer2DModel.from_single_file(
    "https://huggingface.co/city96/FLUX.1-schnell-gguf/blob/main/flux1-schnell-Q5_K_S.gguf",
    quantization_config=GGUFQuantizationConfig(compute_dtype=dt), torch_dtype=dt)
pipe = FluxPipeline.from_pretrained("black-forest-labs/FLUX.1-schnell", transformer=tr, torch_dtype=dt)
pipe.enable_model_cpu_offload()
W, H = SHOTS.get("width", 768), SHOTS.get("height", 1344)
t0 = time.time()
for s in SHOTS["shots"]:
    img = pipe(prompt=s["prompt"], width=W, height=H, num_inference_steps=4, guidance_scale=0.0,
               max_sequence_length=256, generator=torch.Generator("cpu").manual_seed(int(s.get("seed", 0)))).images[0]
    img.save(f"/kaggle/working/out/{s['id']}.png")
    print(s["id"], f"{time.time() - t0:.0f}s", flush=True)
print("DONE")
