"""超解像のモデルの学習のノート（ml/super-resolution）の実験と図。

小さな CNN（約 5 万パラメータ）を、劣化させた画像と元画像のペアで 4 倍の超解像に学習する。
損失（L1 だけ・L1＋知覚損失・L1＋知覚損失＋GAN）と、学習データの劣化（縮めただけ・ぼかしと
ノイズと JPEG を 2 回重ねたもの）を変えて、元画像との差（PSNR）と見た目の差（LPIPS）を比べる。

学習には Wikimedia Commons の秀逸な画像（Featured pictures）のうち CC0・CC BY・CC BY-SA の画像を使う。
画像は学習にだけ使い、配布しない（題・作者・ライセンスは datasets/super-resolution/manifest.tsv）。
評価には画像処理のノートの lab と同じ 12 枚の元画像（写真・顔・文字・UI）を使う。

動かし方（CPU。torch と lpips は画像処理のノートの lab の環境を借りる）:

    LAB=content/notes/image-processing/image-upscaling/lab
    (cd $LAB && uv sync && uv run python prepare.py)        # 評価用の work/gt・work/lr を作る
    uv run --project $LAB python projects/ml/scripts/notes/super-resolution_gen.py fetch
    uv run --project $LAB python projects/ml/scripts/notes/super-resolution_gen.py train
    uv run --project $LAB python projects/ml/scripts/notes/super-resolution_gen.py figures

2026-12-07 に Python 3.13、torch 2.15.0（CPU 版）、torchvision 0.29.2、lpips 0.1.4、Pillow 13.0.0 で実行した。
fetch は画像を projects/ml/datasets/super-resolution/raw/ に、train は重みと学習の記録を
raw/runs/ に書き出す（どちらも git に入れない）。figures は Page Bundle に WebP の図を書き出す。
"""
import io
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "projects/ml/datasets/super-resolution"
RAW = DATA / "raw"
RUNS = RAW / "runs"
LAB = ROOT / "content/notes/image-processing/image-upscaling/lab"
NOTE_DIR = ROOT / "projects/ml/notes/ml/super-resolution"
UA = "debimate-notes-lab/0.1 (ml notes experiment)"
SCALE = 4


# ============================================================
# 学習用の画像を集める
# ============================================================
def get(url):
    """429 が返ったら Retry-After の秒数だけ待って取り直す。"""
    for _ in range(10):
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(int(e.headers.get("Retry-After", "30")) + 5)
    raise RuntimeError(url)


def api(params):
    return json.loads(get("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)))


def fetch(n_images=48):
    """Featured pictures のうち、CC0・CC BY・CC BY-SA の JPEG を新しい順に n_images 枚、幅 1280 の縮小版で取る。"""
    (RAW / "images").mkdir(parents=True, exist_ok=True)
    rows, cont = [], {}
    while len(rows) < n_images:
        res = api({
            "action": "query", "format": "json", "generator": "categorymembers",
            "gcmtitle": "Category:Featured_pictures_on_Wikimedia_Commons", "gcmtype": "file",
            "gcmlimit": 20, "gcmsort": "timestamp", "gcmdir": "desc",
            "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata",
            "iiextmetadatafilter": "LicenseShortName|Artist", "iiurlwidth": 1280, **cont,
        })
        for page in res["query"]["pages"].values():
            info = page["imageinfo"][0]
            meta = info.get("extmetadata", {})
            lic = meta.get("LicenseShortName", {}).get("value", "")
            if not lic.startswith("CC") or "NC" in lic or "ND" in lic or info["mime"] != "image/jpeg" or info["width"] < 1600 or info["height"] < 1000:
                continue
            artist = meta.get("Artist", {}).get("value", "")
            rows.append({"title": page["title"], "license": lic, "page": info["descriptionurl"],
                         "thumb": info["thumburl"], "artist": artist})
            if len(rows) >= n_images:
                break
        cont = res.get("continue", {})
        if not cont:
            break
        time.sleep(5)
    for i, row in enumerate(rows):
        dst = RAW / "images" / f"{i:03d}.jpg"
        if not dst.exists():
            dst.write_bytes(get(row["thumb"]))
            time.sleep(2)
        row["file"] = dst.name
        print(i, row["title"], flush=True)
    with open(DATA / "manifest.tsv", "w") as f:
        f.write("file\ttitle\tartist\tlicense\tpage\n")
        for row in rows:
            artist = " ".join(re.sub(r"<[^>]+>", " ", row["artist"]).split())
            f.write(f"{row['file']}\t{row['title']}\t{artist}\t{row['license']}\t{row['page']}\n")



# ============================================================
# 学習データ: 元画像の切り出しと、劣化させた入力のペア
# ============================================================
HR = 128            # 元画像から切り出す大きさ。入力は 1/4 の 32×32
BATCH = 16


def load_images():
    return [np.asarray(Image.open(p).convert("RGB")) for p in sorted((RAW / "images").glob("*.jpg"))]


def crop(images, rng):
    a = images[rng.integers(len(images))]
    y, x = rng.integers(a.shape[0] - HR), rng.integers(a.shape[1] - HR)
    a = a[y:y + HR, x:x + HR]
    if rng.random() < 0.5:
        a = a[:, ::-1]
    return np.ascontiguousarray(np.rot90(a, rng.integers(4)))


def degrade_bicubic(hr, rng):
    """縮めるだけ。画像処理のノートの入力と同じ Pillow の BICUBIC。"""
    return Image.fromarray(hr).resize((HR // SCALE, HR // SCALE), Image.Resampling.BICUBIC)


def jpeg(img, quality):
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=int(quality))
    return Image.open(buf).convert("RGB")


def add_noise(img, sigma, rng):
    a = np.asarray(img, dtype=np.float32)
    if rng.random() < 0.4:   # 4 割は明るさだけのノイズ（3 チャンネルに同じ値）
        n = rng.normal(0, sigma, a.shape[:2])[..., None]
    else:
        n = rng.normal(0, sigma, a.shape)
    return Image.fromarray(np.clip(a + n, 0, 255).round().astype(np.uint8))


def degrade_jpeg(hr, rng):
    """縮めてから JPEG で保存し直す。品質は 30〜95 から選ぶ。"""
    return jpeg(degrade_bicubic(hr, rng), rng.uniform(30, 95))


RESAMPLE = [Image.Resampling.BICUBIC, Image.Resampling.BILINEAR, Image.Resampling.BOX]


def degrade_real(hr, rng, steps=None):
    """Real-ESRGAN の 2 段の劣化を簡単にしたもの。ぼかし → 拡大縮小 → ノイズ → JPEG を 2 回重ねる。
    steps にリストを渡すと、途中の画像を (名前, 画像) で足していく（図のため）。"""
    img = Image.fromarray(hr)
    for blur, scale, sigma in [((0.2, 3.0), (0.15, 1.5), (1, 30)), ((0.2, 1.5), (0.3, 1.2), (1, 25))]:
        img = img.filter(ImageFilter.GaussianBlur(rng.uniform(*blur)))
        if steps is not None: steps.append(("ぼかし", img))
        size = max(8, round(img.width * rng.uniform(*scale)))
        img = img.resize((size, size), RESAMPLE[rng.integers(3)])
        if steps is not None: steps.append(("拡大縮小", img))
        img = add_noise(img, rng.uniform(*sigma), rng)
        if steps is not None: steps.append(("ノイズ", img))
        img = jpeg(img, rng.uniform(30, 95))
        if steps is not None: steps.append(("JPEG", img))
    img = img.resize((HR // SCALE, HR // SCALE), RESAMPLE[rng.integers(3)])
    img = jpeg(img, rng.uniform(30, 95))
    if steps is not None: steps.append(("32×32 に縮めて JPEG", img))
    return img


def batch(images, degrade, rng):
    hr = [crop(images, rng) for _ in range(BATCH)]
    lr = [np.asarray(degrade(h, rng)) for h in hr]
    t = lambda xs: torch.from_numpy(np.stack(xs)).permute(0, 3, 1, 2).float() / 255
    return t(lr), t(hr)


# ============================================================
# モデル: 約 5 万パラメータの CNN と、見分けるモデル
# ============================================================
def make_models():
    global torch, nn, F
    import torch
    import torch.nn as nn
    import torch.nn.functional as F

    class TinySR(nn.Module):
        """入力をバイキュービックで 4 倍にした画像に、CNN が推測した細部を足す。"""

        def __init__(self, ch=32, n=4):
            super().__init__()
            layers = [nn.Conv2d(3, ch, 5, padding=2), nn.ReLU()]
            for _ in range(n):
                layers += [nn.Conv2d(ch, ch, 3, padding=1), nn.ReLU()]
            layers += [nn.Conv2d(ch, 3 * SCALE * SCALE, 3, padding=1), nn.PixelShuffle(SCALE)]
            self.body = nn.Sequential(*layers)

        def forward(self, x):
            base = F.interpolate(x, scale_factor=SCALE, mode="bicubic", align_corners=False)
            return base + self.body(x)

    class Discriminator(nn.Module):
        """128×128 の画像を 16×16 の区画ごとに、本物の写真か生成した画像かを見分ける。"""

        def __init__(self):
            super().__init__()
            sn = nn.utils.spectral_norm
            self.body = nn.Sequential(
                sn(nn.Conv2d(3, 32, 3, 1, 1)), nn.LeakyReLU(0.2),
                sn(nn.Conv2d(32, 64, 4, 2, 1)), nn.LeakyReLU(0.2),
                sn(nn.Conv2d(64, 128, 4, 2, 1)), nn.LeakyReLU(0.2),
                sn(nn.Conv2d(128, 128, 4, 2, 1)), nn.LeakyReLU(0.2),
                sn(nn.Conv2d(128, 1, 3, 1, 1)),
            )

        def forward(self, x):
            return self.body(x)

    class VGGLoss(nn.Module):
        """知覚損失: ImageNet で学習した VGG16 の relu2_2 と relu3_3 の特徴の差（L1）。"""

        def __init__(self):
            super().__init__()
            from torchvision.models import VGG16_Weights, vgg16
            self.vgg = vgg16(weights=VGG16_Weights.IMAGENET1K_V1).features[:16].eval()
            for p in self.vgg.parameters():
                p.requires_grad_(False)
            self.register_buffer("mean", torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1))
            self.register_buffer("std", torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1))

        def features(self, x):
            x = (x - self.mean) / self.std
            out = []
            for i, layer in enumerate(self.vgg):
                x = layer(x)
                if i in (8, 15):   # relu2_2, relu3_3
                    out.append(x)
            return out

        def forward(self, sr, hr):
            with torch.no_grad():
                target = self.features(hr)
            return sum(F.l1_loss(a, b) for a, b in zip(self.features(sr), target))

    return TinySR, Discriminator, VGGLoss


# ============================================================
# 評価: 画像処理のノートの lab と同じ 12 枚・同じ指標
# ============================================================
def lab_metrics():
    sys.path.insert(0, str(LAB))
    import metrics   # noqa: E402  PSNR・SSIM・LPIPS（AlexNet）・鮮明さ
    return metrics


def upscale(model, lr_img):
    x = torch.from_numpy(np.asarray(lr_img, dtype=np.float32) / 255).permute(2, 0, 1)[None]
    with torch.no_grad():
        y = model(x)[0].clamp(0, 1).permute(1, 2, 0).numpy()
    return Image.fromarray((y * 255).round().astype(np.uint8))


def evaluate(model, m, conds=("clean",), save_dir=None):
    """12 枚を 4 倍に戻し、元画像との PSNR・SSIM・LPIPS・鮮明さを平均する。"""
    model.eval()
    res = {}
    for cond in conds:
        rows = []
        for name in m.KIND:
            out = upscale(model, Image.open(LAB / "work/lr" / cond / f"{name}.png").convert("RGB"))
            if save_dir:
                (save_dir / cond).mkdir(parents=True, exist_ok=True)
                out.save(save_dir / cond / f"{name}.png")
            gt = m.load(LAB / "work/gt" / f"{name}.png")
            sr = np.asarray(out, dtype=np.float64)[m.BORDER:-m.BORDER, m.BORDER:-m.BORDER]
            rows.append({"name": name, "psnr": m.psnr(gt, sr), "ssim": m.ssim(gt, sr),
                         "lpips": m.lpips_dist(gt, sr), "sharpness": m.gradient(sr) / m.gradient(gt)})
        res[cond] = {"mean": {k: float(np.mean([r[k] for r in rows])) for k in ("psnr", "ssim", "lpips", "sharpness")},
                     "rows": rows}
    model.train()
    return res


# ============================================================
# 学習
# ============================================================
PRETRAIN = 30000     # L1 だけで学習する回数（縮めただけの劣化）
FINETUNE = 5000      # そこから損失を変えて続ける回数
EVAL_EVERY = 500


def train_run(name, model, degrade, steps, w_perc=0.0, w_gan=0.0, lr=2e-4, seed=0, conds=("clean",)):
    """L1 に、重み w_perc の知覚損失と重み w_gan の GAN の損失を足して steps 回学習する。"""
    TinySR, Discriminator, VGGLoss = make_models()
    rng = np.random.default_rng(seed)
    torch.manual_seed(seed)
    images = load_images()
    m = lab_metrics()
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    vgg = VGGLoss() if w_perc > 0 else None
    if w_gan > 0:
        disc = Discriminator()
        opt_d = torch.optim.Adam(disc.parameters(), lr=lr)
        bce = nn.BCEWithLogitsLoss()
    log = []
    t0 = time.time()
    for step in range(1, steps + 1):
        lr_t, hr_t = batch(images, degrade, rng)
        sr = model(lr_t)
        l1 = F.l1_loss(sr, hr_t)
        loss = l1
        rec = {"step": step, "l1": l1.item()}
        if vgg is not None:
            perc = vgg(sr, hr_t)
            loss = loss + w_perc * perc
            rec["perc"] = perc.item()
        if w_gan > 0:
            fake = disc(sr)
            adv = bce(fake, torch.ones_like(fake))   # 見分けるモデルに「本物」と判定させたい
            loss = loss + w_gan * adv
            rec["adv"] = adv.item()
        opt.zero_grad()
        loss.backward()
        opt.step()
        if w_gan > 0:   # 見分けるモデルを 1 回更新する: 元画像は本物、生成した画像は偽物
            real, fake = disc(hr_t), disc(sr.detach())
            d_loss = bce(real, torch.ones_like(real)) + bce(fake, torch.zeros_like(fake))
            opt_d.zero_grad()
            d_loss.backward()
            opt_d.step()
            rec["d"] = d_loss.item()
        if step % EVAL_EVERY == 0 or step == steps:
            ev = evaluate(model, m, conds)
            rec["eval"] = {c: ev[c]["mean"] for c in conds}
            print(name, step, f"{time.time() - t0:.0f}s",
                  {c: {k: round(v, 3) for k, v in ev[c]["mean"].items()} for c in conds}, flush=True)
        log.append(rec)
    out = RUNS / name
    out.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), out / "model.pt")
    (out / "log.json").write_text(json.dumps(log))
    final = evaluate(model, m, ("clean", "jpeg"), save_dir=out / "sr")
    (out / "final.json").write_text(json.dumps(final, indent=1))
    return model


def train(which=None):
    import copy
    TinySR, _, _ = make_models()
    torch.set_num_threads(12)
    print("パラメータ数", sum(p.numel() for p in TinySR().parameters()))
    runs = which or ["pretrain", "l1", "perc", "gan", "jpeg_l1", "real_l1"]
    if "pretrain" in runs:
        train_run("pretrain", TinySR(), degrade_bicubic, PRETRAIN)
    base = TinySR()
    if any(r in runs for r in ("l1", "perc", "gan")):
        base.load_state_dict(torch.load(RUNS / "pretrain/model.pt"))
    # 3 つとも同じ重みから、同じ乱数の順で切り出した同じデータで続ける
    if "l1" in runs:
        train_run("l1", copy.deepcopy(base), degrade_bicubic, FINETUNE, lr=1e-4, seed=1)
    if "perc" in runs:
        train_run("perc", copy.deepcopy(base), degrade_bicubic, FINETUNE, w_perc=1.0, lr=1e-4, seed=1)
    if "gan" in runs:
        train_run("gan", copy.deepcopy(base), degrade_bicubic, FINETUNE, w_perc=1.0, w_gan=0.1, lr=1e-4, seed=1)
    if "jpeg_l1" in runs:   # 劣化を変えて、同じ回数を一から学習する
        train_run("jpeg_l1", TinySR(), degrade_jpeg, PRETRAIN + FINETUNE, seed=0, conds=("clean", "jpeg"))
    if "real_l1" in runs:
        train_run("real_l1", TinySR(), degrade_real, PRETRAIN + FINETUNE, seed=0, conds=("clean", "jpeg"))



# ============================================================
# 図
# ============================================================
RUN_LABEL = {"bicubic": "バイキュービック", "l1": "L1 だけ", "perc": "L1＋知覚損失",
             "gan": "L1＋知覚損失＋GAN", "real_l1": "劣化を重ねて学習"}
COLOR = {"l1": "#7aa6c2", "perc": "#59a14f", "gan": "#e15759", "real_l1": "#b07aa1", "bicubic": "#888888"}


def plt_setup():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "Noto Sans CJK JP", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False})
    return plt


def save(fig, name):
    import matplotlib.pyplot as plt
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200, bbox_inches="tight", facecolor="#ffffff")
    plt.close(fig)
    buf.seek(0)
    NOTE_DIR.mkdir(parents=True, exist_ok=True)
    Image.open(buf).convert("RGB").save(NOTE_DIR / name, "WEBP", quality=90, method=6)


def sr_image(run, cond, name):
    if run == "gt":
        return Image.open(LAB / "work/gt" / f"{name}.png").convert("RGB")
    if run == "input":
        return Image.open(LAB / "work/lr" / cond / f"{name}.png").convert("RGB")
    if run in ("bicubic", "swinir", "realesrnet", "realesrgan", "swinir_gan"):
        return Image.open(LAB / "work/sr" / cond / run / f"{name}.png").convert("RGB")
    return Image.open(RUNS / run / "sr" / cond / f"{name}.png").convert("RGB")


def cut(img, box, zoom):
    x, y, w, h = box
    if img.width < 512:   # 入力（128×128）は 4 倍の座標で切り、画素のまま 4 倍にして並べる
        img = img.resize((img.width * SCALE, img.height * SCALE), Image.Resampling.NEAREST)
    return img.crop((x, y, x + w, y + h)).resize((w * zoom, h * zoom), Image.Resampling.NEAREST)


def grid(rows, cols, labels, name, cell_w=2.2, cell_h=None, row_titles=None, suptitle=None):
    """rows: [[PIL 画像, ...], ...] を、列の見出し labels を付けて並べる。"""
    plt = plt_setup()
    h_ratio = rows[0][0].height / rows[0][0].width
    cell_h = cell_h or cell_w * h_ratio
    fig, axes = plt.subplots(len(rows), cols, figsize=(cell_w * cols, cell_h * len(rows) + 0.4), squeeze=False)
    for i, row in enumerate(rows):
        for j, im in enumerate(row):
            ax = axes[i][j]
            ax.imshow(im)
            ax.set_xticks([]); ax.set_yticks([])
            for sp in ax.spines.values():
                sp.set_visible(True); sp.set_color("#cccccc")
            if i == 0:
                ax.set_title(labels[j], fontsize=10)
            if row_titles and j == 0:
                ax.set_ylabel(row_titles[i], fontsize=10)
    fig.tight_layout(pad=0.4)
    save(fig, name)


def load_final(run):
    return json.loads((RUNS / run / "final.json").read_text())


def lab_rows():
    return json.loads((LAB / "output/metrics.json").read_text())


def lab_mean(method, cond, key):
    rs = [r[key] for r in lab_rows() if r["method"] == method and r["cond"] == cond]
    return float(np.mean(rs))


def fig_pairs():
    """学習のペア: 元画像の切り出しと、3 つの劣化で作った入力。"""
    images = load_images()
    rng = np.random.default_rng(3)
    hr = crop(images, rng)
    steps = []
    degrade_real(hr, np.random.default_rng(7), steps)
    plt = plt_setup()
    fig, axes = plt.subplots(2, 6, figsize=(12.5, 4.9))
    top = [("元画像の切り出し", Image.fromarray(hr)),
           ("縮小しただけ", degrade_bicubic(hr, rng)),
           ("縮小して JPEG\n（品質 40 の例）", jpeg(degrade_bicubic(hr, rng), 40)),
           ("Real-ESRGAN 風の劣化", steps[-1][1])]
    # Real-ESRGAN 風の劣化の途中（1 回目の 4 つと、2 回目の拡大縮小・ノイズ）
    bottom = [(f"{'1' if i < 4 else '2'} 回目の{steps[i][0]}", steps[i][1]) for i in (0, 1, 2, 3, 5, 6)]
    for r, row in enumerate([top, bottom]):
        for c in range(6):
            ax = axes[r][c]
            ax.set_xticks([]); ax.set_yticks([])
            if c >= len(row):
                ax.axis("off")
                continue
            t, im = row[c]
            ax.imshow(im.resize((128, 128), Image.Resampling.NEAREST))
            ax.set_title(f"{t}\n{im.width}×{im.height}", fontsize=9)
    fig.tight_layout(pad=0.6)
    save(fig, "sr_pairs.webp")


def evals(run):
    return [r for r in json.loads((RUNS / run / "log.json").read_text()) if "eval" in r]


PANELS = [("psnr", "PSNR（dB、上ほど元画像に近い）"), ("lpips", "LPIPS（下ほど見た目が近い）")]


def fig_pretrain():
    """L1 だけの学習の途中の PSNR と LPIPS（12 枚の平均）。"""
    plt = plt_setup()
    pre = evals("pretrain")
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4))
    for ax, (key, title) in zip(axes, PANELS):
        ax.plot([r["step"] for r in pre], [r["eval"]["clean"][key] for r in pre],
                color=COLOR["l1"], lw=2, marker="o", ms=3, label="L1 で学習")
        ax.axhline(lab_mean("bicubic", "clean", key), color="#999999", ls="--", lw=1, label="バイキュービック")
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("学習の回数（1 回 16 枚）")
        ax.grid(alpha=0.3)
    axes[0].legend(frameon=False, fontsize=9, loc="lower right")
    fig.tight_layout()
    save(fig, "sr_pretrain.webp")


def fig_curves():
    """事前学習の重みから損失を変えて続けた時の PSNR と LPIPS（12 枚の平均）。"""
    plt = plt_setup()
    start = evals("pretrain")[-1]["eval"]["clean"]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6))
    for ax, (key, title) in zip(axes, PANELS):
        for run in ("l1", "perc", "gan"):
            log = evals(run)
            ax.plot([0] + [r["step"] for r in log], [start[key]] + [r["eval"]["clean"][key] for r in log],
                    color=COLOR[run], lw=2, marker="o", ms=3, label=RUN_LABEL[run])
        ax.axhline(lab_mean("bicubic", "clean", key), color="#999999", ls="--", lw=1, label="バイキュービック")
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("L1 で 30,000 回学習した後の回数")
        ax.grid(alpha=0.3)
    axes[1].legend(frameon=False, fontsize=9)
    fig.tight_layout()
    save(fig, "sr_curves.webp")


def fig_tradeoff():
    """PSNR と LPIPS の散布図。自分で学習した 3 つと、画像処理のノートの公開モデル。"""
    plt = plt_setup()
    fig, ax = plt.subplots(figsize=(6.4, 4.6))
    pub = {"swinir": "SwinIR", "realesrnet": "Real-ESRNet", "realesrgan": "Real-ESRGAN",
           "swinir_gan": "SwinIR（GAN）", "bicubic": "バイキュービック"}
    for mth, lab in pub.items():
        x, y = lab_mean(mth, "clean", "psnr"), lab_mean(mth, "clean", "lpips")
        ax.scatter(x, y, s=60, facecolor="white", edgecolor="#888888", zorder=3)
        ax.annotate(lab, (x, y), xytext=(6, -3), textcoords="offset points", fontsize=9, color="#666666")
    for run in ("l1", "perc", "gan"):
        m = load_final(run)["clean"]["mean"]
        ax.scatter(m["psnr"], m["lpips"], s=80, color=COLOR[run], zorder=4)
        ax.annotate(RUN_LABEL[run], (m["psnr"], m["lpips"]), xytext=(6, 4), textcoords="offset points",
                    fontsize=9, color=COLOR[run])
    ax.invert_yaxis()
    ax.set_xlabel("PSNR（dB、右ほど元画像に近い）")
    ax.set_ylabel("LPIPS（上ほど見た目が近い）")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    save(fig, "sr_tradeoff.webp")


# 図で切り出す範囲（元画像 512×512 の座標で x, y, 幅, 高さ）
CROPS = {
    "cover": [("lynx", (150, 150, 200, 130)), ("fox", (150, 150, 200, 130))],
    "grid": [("fox", (300, 160, 40, 40))],
    "jpeg": [("text_en", (0, 105, 200, 130)), ("face1", (150, 150, 200, 130))],
}
LOSS_RUNS = ["gt", "l1", "perc", "gan"]
LOSS_LABELS = ["元画像", "L1 だけ", "L1＋知覚損失", "L1＋知覚損失＋GAN"]


def grid_strength(run, names=("fox", "lynx", "salt", "face1", "face2", "face3")):
    """4 画素周期の格子の強さ: 明るさの 2 次元フーリエ変換で、周期 4 画素の成分を周りの成分で割った値の平均。"""
    out = []
    for n in names:
        a = np.asarray(sr_image(run, "clean", n).convert("L"), dtype=np.float64)
        spec = np.abs(np.fft.fft2(a - a.mean()))
        k = spec.shape[0] // 4
        peak = np.mean([spec[0, k], spec[k, 0], spec[k, k], spec[-k, k]])
        near = np.mean([spec[0, k + 3], spec[k + 3, 0], spec[k + 3, k + 3], spec[3, k], spec[k, 3]])
        out.append(peak / near)
    return float(np.mean(out))


def fig_compare(name, crops, runs, labels, cond="clean", zoom=2, cell_w=2.4):
    rows = [[cut(sr_image(r, cond, img), box, zoom) for r in runs] for img, box in crops]
    grid(rows, len(runs), labels, name, cell_w=cell_w)


def fig_feature(box=(250, 230, 150, 110)):
    """画素の差と VGG の特徴の差で、ぼかした画像とずらした画像のどちらが元画像に近いか。"""
    from PIL import ImageChops
    _, _, VGGLoss = make_models()
    vgg = VGGLoss()
    t = lambda im: torch.from_numpy(np.asarray(im, dtype=np.float32) / 255).permute(2, 0, 1)[None]
    names = ["fox", "lynx", "salt", "face1", "face2", "face3"]   # 写真と顔の 6 枚
    m = 8   # ずらした時に回り込む端を除く

    def dist(make):
        px, ft = [], []
        for n in names:
            gt = sr_image("gt", "clean", n)
            x = make(n, gt)
            a, b = np.asarray(gt, np.float32)[m:-m, m:-m], np.asarray(x, np.float32)[m:-m, m:-m]
            px.append(np.abs(a - b).mean())
            with torch.no_grad():
                ft.append(float(vgg(t(x)[..., m:-m, m:-m], t(gt)[..., m:-m, m:-m])))
        return float(np.mean(px)), float(np.mean(ft))

    blur = [dist(lambda n, gt, r=r: gt.filter(ImageFilter.GaussianBlur(r))) for r in (0.5, 1.0, 1.5, 2.0)]
    shift = [dist(lambda n, gt, d=d: ImageChops.offset(gt, d, 0)) for d in (1, 2, 3)]
    l1 = dist(lambda n, gt: sr_image("l1", "clean", n))
    print("ぼかし（半径 0.5〜2）", [tuple(round(v, 3) for v in b) for b in blur])
    print("ずらし（1〜3 画素）", [tuple(round(v, 3) for v in d) for d in shift])
    print("L1 だけで学習した出力", tuple(round(v, 3) for v in l1))

    plt = plt_setup()
    fig = plt.figure(figsize=(11, 3.6))
    gs = fig.add_gridspec(1, 4, width_ratios=[1, 1, 1, 1.9])
    x, y, w, h = box
    gt = sr_image("gt", "clean", "lynx")
    for i, (im, title) in enumerate([(gt, "元画像"), (sr_image("l1", "clean", "lynx"), "L1 だけで学習した出力"),
                                     (ImageChops.offset(gt, 2, 0), "元画像を 2 画素ずらした画像")]):
        ax = fig.add_subplot(gs[0, i])
        ax.imshow(im.crop((x, y, x + w, y + h)))
        ax.set_title(title, fontsize=9)
        ax.set_xticks([]); ax.set_yticks([])
    ax = fig.add_subplot(gs[0, 3])
    ax.plot(*zip(*blur), color="#7aa6c2", marker="o", label="ぼかし（半径 0.5〜2）")
    ax.plot(*zip(*shift), color="#e15759", marker="s", label="ずらし（1〜3 画素）")
    ax.scatter(*l1, color="#444444", s=70, zorder=4, label="L1 だけで学習した出力")
    ax.annotate("2 画素", shift[1], xytext=(-40, 6), textcoords="offset points", fontsize=9, color="#e15759")
    ax.set_xlabel("画素の差（L1、0〜255）")
    ax.set_ylabel("VGG の特徴の差")
    ax.grid(alpha=0.3)
    ax.legend(frameon=False, fontsize=9, loc="lower right")
    fig.tight_layout()
    save(fig, "sr_feature.webp")


def fig_candidates(n_cand=50, box=(300, 160, 64, 64)):
    """縮めると同じ画像になる大きい画像の候補と、その画素ごとの平均・中央値。
    厳密に同じ小さい画像にするため、ここだけ 4×4 画素の単純な平均で縮める。"""
    gt = np.asarray(sr_image("gt", "clean", "fox"), dtype=np.float64)
    x, y, w, h = box
    patch = gt[y:y + h, x:x + w]

    def block_mean(a):   # 4×4 画素ごとの平均（縮小）を、同じ大きさに戻して返す
        m = a.reshape(h // 4, 4, w // 4, 4, 3).mean(axis=(1, 3))
        return np.repeat(np.repeat(m, 4, axis=0), 4, axis=1)

    base = block_mean(patch)            # 4×4 ごとの平均。これが縮めた画像に当たる
    rng = np.random.default_rng(0)
    cands = []
    for i in range(n_cand):            # 毛並みの別の場所から細部を借り、4×4 ごとの平均を 0 にして足す
        if i == 0:
            src = patch
        else:
            sx, sy = rng.integers(40, 512 - w - 40), rng.integers(40, 300 - h)
            src = gt[sy:sy + h, sx:sx + w]
        detail = src - block_mean(src)
        cands.append(base + detail)   # 0〜255 を少しはみ出すことがある。表示の時だけ切る
    cands = np.stack(cands)
    for c in cands:   # どの候補も 4×4 ごとの平均は同じ
        assert np.abs(block_mean(c) - base).max() < 1e-9
    mean, med = cands.mean(axis=0), np.median(cands, axis=0)
    lr = Image.fromarray(base[::4, ::4].round().astype(np.uint8))
    print("候補の数", n_cand, "4×4 ごとの平均の最大のずれ", round(float(max(np.abs(block_mean(c) - base).max() for c in cands)), 2))

    plt = plt_setup()
    fig, axes = plt.subplots(2, 4, figsize=(9, 5.2))
    axes = list(axes[0]) + list(axes[1])
    axes[-1].axis("off")
    show = [(cands[0], "候補 1（元画像）"), (cands[1], "候補 2"), (cands[2], "候補 3"), (cands[3], "候補 4"),
            (np.asarray(lr.resize((w, h), Image.Resampling.NEAREST), dtype=np.float64), "縮小した画像\n（4 候補とも同じ）"),
            (mean, f"候補 {n_cand} 個の平均\n（L2 の答え）"), (med, f"候補 {n_cand} 個の中央値\n（L1 の答え）")]
    for ax, (a, t) in zip(axes, show):
        ax.imshow(np.clip(a, 0, 255).round().astype(np.uint8))
        ax.set_title(t, fontsize=11)
        ax.set_xticks([]); ax.set_yticks([])
    fig.tight_layout(pad=0.4)
    save(fig, "sr_candidates.webp")


def fig_pixelshuffle():
    """PixelShuffle: 16 チャンネルの値を 4×4 画素に並べ、入力の 1 画素ごとに同じ並びを繰り返す。"""
    from matplotlib.patches import Rectangle
    import matplotlib.cm as cm
    plt = plt_setup()
    colors = [cm.tab20(i) for i in range(16)]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6), gridspec_kw={"width_ratios": [1.25, 1]})
    ax = axes[0]
    for k in range(16):                       # 16 チャンネル × 入力 2×2 画素
        ox, oy = (k % 8) * 1.25, (k // 8) * 1.6
        for i in range(2):
            for j in range(2):
                ax.add_patch(Rectangle((ox + j * 0.5, oy + i * 0.5), 0.5, 0.5, facecolor=colors[k], edgecolor="white"))
        ax.text(ox + 0.5, oy + 1.25, f"{k + 1}", ha="center", fontsize=8)
    ax.set_xlim(-0.2, 10); ax.set_ylim(3.3, -0.3); ax.axis("off")
    ax.set_title("最後の畳み込みの出力（1 色分 16 チャンネル、入力 2×2 画素分）", fontsize=9)
    ax = axes[1]
    for i in range(8):
        for j in range(8):
            k = (i % 4) * 4 + (j % 4)
            ax.add_patch(Rectangle((j, i), 1, 1, facecolor=colors[k], edgecolor="white"))
    for t in (4,):
        ax.axhline(t, color="#333333", lw=2); ax.axvline(t, color="#333333", lw=2)
    ax.set_xlim(0, 8); ax.set_ylim(8, 0); ax.set_aspect("equal"); ax.axis("off")
    ax.set_title("PixelShuffle の後（8×8 画素）。4 画素ごとに同じ並び", fontsize=9)
    fig.tight_layout()
    save(fig, "sr_pixelshuffle.webp")



def fig_jpeg(crops):
    """劣化の作り方だけを変えた 3 つのモデルに、JPEG で保存し直した入力を渡す。"""
    runs = ["gt", "input", "l1", "jpeg_l1", "real_l1"]
    rows = [[cut(sr_image(r, "jpeg", img), box, 2) for r in runs] for img, box in crops]
    grid(rows, len(runs), ["元画像", "JPEG の入力", "縮小しただけで学習", "縮小して JPEG で学習", "Real-ESRGAN 風の劣化で学習"],
         "sr_jpeg.webp", cell_w=2.4)


def figures():
    fig_compare("sr_cover.webp", CROPS["cover"], LOSS_RUNS, LOSS_LABELS)
    fig_compare("sr_grid.webp", CROPS["grid"], LOSS_RUNS, LOSS_LABELS, zoom=6, cell_w=2.4)
    for run in ("gt", "l1", "perc", "gan"):
        print("格子の強さ", run, round(grid_strength(run), 1))
    fig_feature()
    fig_candidates()
    fig_pixelshuffle()
    fig_pairs()
    fig_pretrain()
    fig_curves()
    fig_tradeoff()
    fig_jpeg(CROPS["jpeg"])
    for run in ("l1", "perc", "gan", "jpeg_l1", "real_l1"):
        f = load_final(run)
        for c in ("clean", "jpeg"):
            print(run, c, {k: round(v, 3) for k, v in f[c]["mean"].items()})


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "fetch":
        fetch()
    elif cmd == "train":
        train(sys.argv[2:] or None)
    elif cmd == "figures":
        figures()
