# Image Upscaling のノートの実験

元の画像（512×512）を 1/4 の 128×128 に縮め、補間と超解像のモデルで 4 倍に戻して、元の画像と比べる。
Python 3.13 と [uv](https://docs.astral.sh/uv/) で動かす。ライブラリは pyproject.toml と uv.lock の通り（torch 2.15.0 の CPU 版、spandrel 0.4.2、lpips 0.1.4、scikit-image 0.26.0、Pillow 13.0.0）。
OCR は Tesseract 5.5.0（英語）を使う。2026-12-06 に Ubuntu 26.04.1（カーネル 7.0.0-44）の CPU で取った。

## 手順

```sh
uv sync
# weights/ にモデルの重みを置く（下の表）
uv run python prepare.py                 # work/gt と work/lr を作る
uv run python upscale.py                 # work/sr を作る
uv run python metrics.py > output/metrics.txt   # output/metrics.json も書き出す
uv run python ocr.py > output/ocr.txt
uv run python iris.py > output/iris.txt
uv run python ../figures.py              # ノートの図（../images/）
```

## ファイル

| ファイル | 内容 |
|---|---|
| prepare.py | 写真 6 枚から元の画像を切り出し、文字と UI の画像 6 枚を描く。Pillow の BICUBIC で 1/4 に縮めた入力（clean）と、それを JPEG の品質 60 で保存し直した入力（jpeg）を作る |
| upscale.py | 入力を 6 つの方法で 4 倍に戻す。補間 2 つ（BICUBIC・LANCZOS）とモデル 4 つ |
| metrics.py | PSNR（RGB）、SSIM（輝度）、LPIPS（AlexNet）、鮮明さ（輝度の勾配の平均を元の画像の値で割ったもの）。画像の端の 4 画素は除く |
| ocr.py | 英語の文字の画像の各行を Tesseract に渡し、元の文字列との編集距離で文字の誤り率を数える |
| iris.py | オオヤマネコの左目の虹彩の平均色と、元の画像との色差（CIEDE2000） |
| output/ | 上の 3 つの出力。metrics.json は画像ごと・方法ごと・条件ごとの全ての値 |
| work/ | 画像（リポジトリには入れていない。prepare.py と upscale.py で作り直せる） |

work/ の中は次の形で、/ml/ のノートから実験を足す時もこの形に揃えると metrics.py と figures.py がそのまま使える。

```text
work/gt/<名前>.png                 元の画像 512×512
work/lr/<条件>/<名前>.png          入力 128×128（条件は clean と jpeg）
work/sr/<条件>/<方法>/<名前>.png   4 倍に戻した画像 512×512
```

新しい方法（自分で学習したモデルなど）を足す時は、upscale.py の METHODS に名前と重みを足し、metrics.py と ocr.py の METHODS に同じ名前を足す。
新しい劣化の条件を足す時は、prepare.py の main に条件を足す。画像の名前と種類（photo・face・text・ui）は prepare.py の KIND にある。

## モデル

重みは weights/ に置く（リポジトリには入れていない）。どれも 4 倍のモデルで、[spandrel](https://github.com/chaiNNer-org/spandrel) で読み込む。

| 名前 | 重み | 配布元 | 学習の違い |
|---|---|---|---|
| swinir | 001_classicalSR_DF2K_s64w8_SwinIR-M_x4.pth | [SwinIR v0.0](https://github.com/JingyunLiang/SwinIR/releases/tag/v0.0) | バイキュービックで縮めた画像と元の画像のペアで、画素の差（L1）だけで学習 |
| swinir_gan | 003_realSR_BSRGAN_DFO_s64w8_SwinIR-M_x4_GAN.pth | 同上 | BSRGAN の劣化（ぼかし・ノイズ・JPEG など）で作ったペアで、L1・知覚損失・GAN で学習 |
| realesrnet | RealESRNet_x4plus.pth | [Real-ESRGAN v0.1.1](https://github.com/xinntao/Real-ESRGAN/releases/tag/v0.1.1) | Real-ESRGAN の劣化で作ったペアで、L1 だけで学習。realesrgan と同じネットワーク |
| realesrgan | RealESRGAN_x4plus.pth | [Real-ESRGAN v0.1.0](https://github.com/xinntao/Real-ESRGAN/releases/tag/v0.1.0) | realesrnet から始め、L1・知覚損失・GAN で学習 |

SHA-256:

```text
4e78e33f22c1aa8a773db0cf4a7381bae97c2362c717f155439ebc690cbd9215  001_classicalSR_DF2K_s64w8_SwinIR-M_x4.pth
b9afb61e65e04eb7f8aba5095d070bbe9af28df76acd0c9405aeb33b814bcfc6  003_realSR_BSRGAN_DFO_s64w8_SwinIR-M_x4_GAN.pth
4fa0d38905f75ac06eb49a7951b426670021be3018265fd191d2125df9d682f1  RealESRGAN_x4plus.pth
a820b9bde89a874d7599d545567308ce6c128fc8754a53208eda016d40aa81df  RealESRNet_x4plus.pth
```

realesrnet と realesrgan はネットワークが同じで損失が違う。swinir と swinir_gan は本体の構造が同じで、拡大する末端の層（swinir は pixelshuffle、swinir_gan は nearest+conv）と、損失と学習データの劣化が違う。/ml/ のノートで損失の違いを比べる材料にできる。

## 画像

写真は photos/ に元のファイル名のまま置く（リポジトリには入れていない）。prepare.py の PHOTOS に、掛ける倍率と切り出す位置がある。

| 名前 | 元の写真 |
|---|---|
| fox | [Alaska Red Fox (Vulpes vulpes).jpg](https://commons.wikimedia.org/wiki/File:Alaska_Red_Fox_(Vulpes_vulpes).jpg)（Gregory "Slobirdr" Smith、CC BY-SA 2.0） |
| lynx | [Lynx kitten.jpg](https://commons.wikimedia.org/wiki/File:Lynx_kitten.jpg)（Bernard Landgraf、CC BY-SA 3.0） |
| salt | [Salineras de Maras, Maras, Perú, 2015-07-30, DD 12.JPG](https://commons.wikimedia.org/wiki/File:Salineras_de_Maras,_Maras,_Per%C3%BA,_2015-07-30,_DD_12.JPG)（Diego Delso、CC BY-SA 4.0） |
| face1 | [Unsplash の写真 hM9XHmpeg7E](https://unsplash.com/photos/hM9XHmpeg7E)（Unsplash License） |
| face2 | [Unsplash の写真 rDEOVtE7vOs](https://unsplash.com/photos/rDEOVtE7vOs)（Unsplash License） |
| face3 | [Unsplash の写真 GG8i22DQTHw](https://unsplash.com/photos/GG8i22DQTHw)（Unsplash License） |

Unsplash の写真の撮影者は各ページに載っている。
文字（text_en・text_ja・text_code）と UI（ui_form・ui_table・ui_icons）の画像は prepare.py で描いた。

ノートの図のうち、写真から作ったもの（cover.webp・eyes.webp・jpeg.webp）は、元の写真のライセンス（CC BY-SA を含む）に従う。
