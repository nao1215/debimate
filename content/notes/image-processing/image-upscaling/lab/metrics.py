"""4 倍に戻した画像を元の画像と比べる。

uv run python metrics.py > output/metrics.txt
  work/sr/<条件>/<方法>/<名前>.png と work/gt/<名前>.png を比べ、output/metrics.json にも書き出す。

  PSNR   RGB の 3 チャンネルで求めた平均二乗誤差から。大きいほど元の画像に近い（dB）
  SSIM   輝度（ITU-R BT.601 の Y）で求めた構造の類似度。1 に近いほど元の画像に近い
  LPIPS  学習したネットワーク（AlexNet）の特徴で比べた距離。小さいほど見た目が元の画像に近い
  平均勾配比 輝度の勾配（Sobel フィルター）の大きさの平均を、元の画像の値で割ったもの。1 なら平均が元の画像と等しい（輪郭の位置や形が同じとは限らない）
画像の端の 4 画素は比べない（超解像の論文でよく使う扱い）。
"""
import json
import warnings
from pathlib import Path

import lpips
import numpy as np
import torch
from PIL import Image
from scipy import ndimage
from skimage.metrics import structural_similarity

from prepare import KIND

warnings.filterwarnings("ignore", category=UserWarning)

HERE = Path(__file__).parent
WORK = HERE / "work"
BORDER = 4
METHODS = ["bicubic", "lanczos", "swinir", "realesrnet", "realesrgan", "swinir_gan"]


def load(p):
    a = np.asarray(Image.open(p).convert("RGB"), dtype=np.float64)
    return a[BORDER:-BORDER, BORDER:-BORDER]


def luma(a):
    return 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]


def psnr(a, b):
    mse = np.mean((a - b) ** 2)
    return 10 * np.log10(255**2 / mse)


def ssim(a, b):
    return structural_similarity(luma(a), luma(b), data_range=255)


def gradient(a):
    y = luma(a)
    return np.mean(np.hypot(ndimage.sobel(y, 0), ndimage.sobel(y, 1)))


LPIPS = lpips.LPIPS(net="alex", verbose=False)


def lpips_dist(a, b):
    def t(x):
        return torch.from_numpy(x / 127.5 - 1).permute(2, 0, 1)[None].float()

    with torch.no_grad():
        return LPIPS(t(a), t(b)).item()


def main():
    rows = []
    for cond in ("clean", "jpeg"):
        for method in METHODS:
            for name, kind in KIND.items():
                gt = load(WORK / "gt" / f"{name}.png")
                sr = load(WORK / "sr" / cond / method / f"{name}.png")
                rows.append({
                    "cond": cond, "method": method, "name": name, "kind": kind,
                    "psnr": psnr(gt, sr), "ssim": ssim(gt, sr), "lpips": lpips_dist(gt, sr),
                    "sharpness": gradient(sr) / gradient(gt),
                })
    (HERE / "output").mkdir(exist_ok=True)
    (HERE / "output" / "metrics.json").write_text(json.dumps(rows, indent=1))

    print("画像ごと")
    print(f"{'条件':6} {'方法':11} {'画像':10} {'PSNR':>6} {'SSIM':>6} {'LPIPS':>6} {'平均勾配比':>6}")
    for r in rows:
        print(f"{r['cond']:6} {r['method']:11} {r['name']:10} {r['psnr']:6.2f} {r['ssim']:6.3f} {r['lpips']:6.3f} {r['sharpness']:6.2f}")

    print()
    print("種類ごとの平均（各 3 枚）")
    for cond in ("clean", "jpeg"):
        for kind in ("photo", "face", "text", "ui", "all"):
            print(f"[{cond} {kind}]")
            for method in METHODS:
                rs = [r for r in rows if r["cond"] == cond and r["method"] == method and (kind == "all" or r["kind"] == kind)]
                m = {k: np.mean([r[k] for r in rs]) for k in ("psnr", "ssim", "lpips", "sharpness")}
                print(f"  {method:11} PSNR {m['psnr']:6.2f}  SSIM {m['ssim']:.3f}  LPIPS {m['lpips']:.3f}  平均勾配比 {m['sharpness']:.2f}")


if __name__ == "__main__":
    main()
