# Runs on Kaggle GPU. SHOTS_JSON is injected by rvp/kaggle_gen.py.
import json, os, subprocess, sys, time
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "diffusers>=0.30", "transformers", "accelerate", "peft", "safetensors"], check=True)
subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "torchao"], check=True)
import torch
from diffusers import StableDiffusionXLPipeline, EulerDiscreteScheduler
from huggingface_hub import hf_hub_download

SHOTS = json.loads(r'''SHOTS_JSON''')
os.makedirs("/kaggle/working/out", exist_ok=True)
pipe = StableDiffusionXLPipeline.from_pretrained("stabilityai/stable-diffusion-xl-base-1.0",
                                                 torch_dtype=torch.float16, variant="fp16").to("cuda")
pipe.load_lora_weights(hf_hub_download("ByteDance/SDXL-Lightning", "sdxl_lightning_8step_lora.safetensors"))
pipe.fuse_lora()
pipe.unload_lora_weights()
sl = SHOTS.get("style_lora")
if sl:
    pipe.load_lora_weights(sl["repo"], weight_name=sl["file"], adapter_name="style")
pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config, timestep_spacing="trailing")
W, H = SHOTS.get("width", 768), SHOTS.get("height", 1344)
neg = SHOTS.get("negative", "")
t0 = time.time()
for s in SHOTS["shots"]:
    if sl:
        pipe.set_adapters(["style"], [float(s.get("lora_scale", sl.get("scale", 0.8)))])
    g = torch.Generator("cuda").manual_seed(int(s.get("seed", 0)))
    img = pipe(prompt=s["prompt"], negative_prompt=neg, width=W, height=H, num_inference_steps=8,
               guidance_scale=0, generator=g).images[0]
    img.save(f"/kaggle/working/out/{s['id']}.png")
    print(s["id"], f"{time.time() - t0:.0f}s", flush=True)
print("DONE")

