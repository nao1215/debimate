# EXIF Orientation のノートの実験

Python 3.14 と [uv](https://docs.astral.sh/uv/) で動かす。使うライブラリは pyproject.toml と uv.lock の通り（Pillow 12.1.1、OpenCV 4.12.0、libvips 8.18.8（pyvips の同梱バイナリ）、numpy 2.2.6）。
tools.py と placement.py は ImageMagick 7.1.2-18（Q16）、ExifTool 13.50、Google Chrome 158（headless、GPU なし）も使う。
2026-12-06 に Ubuntu 26.04.1（カーネル 7.0.0-44）で取った。

| ファイル | 内容 |
|---|---|
| orient.py | Orientation の値と画素の回し方の対応、表示された向きの判定 |
| samples.py | 写真を縦長に切り抜き、Orientation 1〜8 の JPEG と、Orientation 6 の PNG・WebP・TIFF・AVIF を output/ に作る |
| tools.py | Orientation の付いた画像を、Pillow・OpenCV・libvips・ImageMagick・ExifTool・Chrome で開いたり縮めたりして、見える向きを判定する。出力は output/tools.txt |
| placement.py | Exif のチャンクを画像データの前と後ろに置いた PNG・WebP を作り、Chrome で表示した向きを判定する。出力は output/placement.txt |

向きの判定は、正しい向きの絵（output/upright.png）を 8 通りに回したり反転したりしたもののうち、画素の差が一番小さいものを選ぶ。
ファイルを書き出す処理は、書き出したファイルを Orientation に従って表示した時の向きで判定する。

写真は Wikimedia Commons から photos/owl.jpg に置く（リポジトリには入れていない）。

| 置く名前 | 元の写真 |
|---|---|
| photos/owl.jpg | [Southern burrowing owl (Athene cunicularia cunicularia) Colonia.jpg](https://commons.wikimedia.org/wiki/File:Southern_burrowing_owl_(Athene_cunicularia_cunicularia)_Colonia.jpg)（Charles J. Sharp、CC BY-SA 4.0） |

```sh
uv run python samples.py photos/owl.jpg
uv run python tools.py > output/tools.txt
uv run python placement.py > output/placement.txt
```
