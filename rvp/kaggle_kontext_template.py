# FLUX.1 Kontext (GGUF Q5) on Kaggle: new shots of the SAME character from a reference image. SHOTS_JSON injected.
import base64, io, json, os, subprocess, sys, time
os.environ['HF_TOKEN'] = 'HF_TOKEN_VALUE'
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "diffusers>=0.35", "transformers", "accelerate", "gguf", "sentencepiece", "protobuf"], check=True)
subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "torchao"], check=True)
import torch
from PIL import Image
from diffusers import FluxKontextPipeline, FluxTransformer2DModel, GGUFQuantizationConfig
SHOTS = json.loads(r'''SHOTS_JSON''')
os.makedirs("/kaggle/working/out", exist_ok=True)
dt = torch.bfloat16
tr = FluxTransformer2DModel.from_single_file(
    "https://huggingface.co/QuantStack/FLUX.1-Kontext-dev-GGUF/blob/main/flux1-kontext-dev-Q5_K_S.gguf",
    quantization_config=GGUFQuantizationConfig(compute_dtype=dt), config="black-forest-labs/FLUX.1-Kontext-dev",
    subfolder="transformer", torch_dtype=dt)
pipe = FluxKontextPipeline.from_pretrained("black-forest-labs/FLUX.1-Kontext-dev", transformer=tr, torch_dtype=dt)
pipe.enable_model_cpu_offload()
ref = Image.open(io.BytesIO(base64.b64decode(SHOTS["ref"]))).convert("RGB")
W, H = SHOTS.get("width", 768), SHOTS.get("height", 1344)
t0 = time.time()
for s in SHOTS["shots"]:
    img = pipe(image=ref, prompt=s["prompt"], width=W, height=H, guidance_scale=2.5, num_inference_steps=24,
               generator=torch.Generator("cpu").manual_seed(int(s.get("seed", 0)))).images[0]
    img.save(f"/kaggle/working/out/{s['id']}.png")
    print(s["id"], f"{time.time() - t0:.0f}s", flush=True)
print("DONE")
