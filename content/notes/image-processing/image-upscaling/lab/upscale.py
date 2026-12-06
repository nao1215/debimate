"""1/4 に縮めた入力を、補間と超解像のモデルで 4 倍に戻す。

uv run python upscale.py
  work/lr/<条件>/<名前>.png を読み込み、work/sr/<条件>/<方法>/<名前>.png に書き出す。
  モデルの重みは weights/ に置く（README.md の表）。CPU で動かす。
"""
import time
from pathlib import Path

import numpy as np
import spandrel
import torch
from PIL import Image

HERE = Path(__file__).parent
WORK = HERE / "work"
SCALE = 4

# 方法の名前: 補間の方式か、重みのファイル名
METHODS = {
    "bicubic": Image.Resampling.BICUBIC,
    "lanczos": Image.Resampling.LANCZOS,
    "swinir": "001_classicalSR_DF2K_s64w8_SwinIR-M_x4.pth",
    "realesrnet": "RealESRNet_x4plus.pth",
    "realesrgan": "RealESRGAN_x4plus.pth",
    "swinir_gan": "003_realSR_BSRGAN_DFO_s64w8_SwinIR-M_x4_GAN.pth",
}


def load(weight):
    model = spandrel.ModelLoader().load_from_file(HERE / "weights" / weight)
    assert model.scale == SCALE, (weight, model.scale)
    return model.model.eval()


def run_model(model, img):
    x = torch.from_numpy(np.asarray(img, dtype=np.float32) / 255).permute(2, 0, 1)[None]
    with torch.no_grad():
        y = model(x)[0].clamp(0, 1).permute(1, 2, 0).numpy()
    return Image.fromarray((y * 255).round().astype(np.uint8))


def main():
    torch.set_num_threads(16)
    for method, how in METHODS.items():
        model = load(how) if isinstance(how, str) else None
        for cond_dir in sorted((WORK / "lr").iterdir()):
            dst = WORK / "sr" / cond_dir.name / method
            dst.mkdir(parents=True, exist_ok=True)
            for p in sorted(cond_dir.glob("*.png")):
                t = time.time()
                img = Image.open(p).convert("RGB")
                if model is None:
                    out = img.resize((img.width * SCALE, img.height * SCALE), how)
                else:
                    out = run_model(model, img)
                out.save(dst / p.name)
                print(cond_dir.name, method, p.stem, f"{time.time() - t:.1f}s", flush=True)


if __name__ == "__main__":
    main()
