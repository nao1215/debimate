# Chroma Subsampling のノートの実験

Python 3.13 と [uv](https://docs.astral.sh/uv/) で動かす。使うライブラリは pyproject.toml と uv.lock の通り（Pillow 13.0.0（libjpeg-turbo 3.2.0、libwebp 1.6.0、libavif 1.4.2 を同梱）、libvips 8.18.8（pyvips の同梱バイナリ）、numpy 2.2.6、scipy 1.16.3、colour-science 0.4.6、matplotlib 3.10.7）。
tools.py と sweep.py は ImageMagick 7.1.2-18（Q16）、cjpeg（IJG 9f、Ubuntu の libjpeg-progs 1:9f-2build1）、FFmpeg 8.0.1、Google Chrome 158.0.8127.88（headless、GPU なし）も使う。
2026-12-06 に Ubuntu 26.04.1（カーネル 7.0.0-44）で取った。

| ファイル | 内容 |
|---|---|
| common.py | 入力画像の読み込み、Pillow での JPEG の書き出しとデコード、SOF セグメントと AVIF の av1C ボックスからのサンプリングの取り出し、ΔE00 |
| make_inputs.py | 入力画像を inputs/ に PNG で作る。写真は photos/ の JPEG を整数倍で縮小し、UI の画像 3 枚は Pillow・Chrome・matplotlib で描く |
| measure.py | 7 枚を quality 50・75・90・95・100 と 4:4:4・4:2:2・4:2:0 の組で保存し、容量と ΔE00 を測る。出力は output/measure.txt |
| regions.py | 赤い文字の画像を文字の色と背景の色の組ごとに分けて数え、4:2:0 で変わった画素の明るさ L* の変化も見る。出力は output/regions.txt |
| tools.py | quality だけを指定した時のサンプリングを、Pillow（JPEG・WebP・AVIF）・libvips・ImageMagick・cjpeg・FFmpeg・Chrome で調べる。JPEG を入力にして縮小した時に引き継がれるかも見る。出力は output/tools.txt |
| sweep.py | スクリーンショットを quality 70〜100 で 1 ずつ保存し、ツールごとの容量とサンプリングを記録する。出力は output/sweep.txt |

色の差は、元の PNG とデコードした画像の sRGB の値を CIE Lab に直し、画素ごとに CIEDE2000（ΔE00）で測る。
ge5 は ΔE00 が 5 以上の画素の割合（%）、mean は全画素の平均、p99 は 99 パーセンタイル。

写真は Wikimedia Commons の JPEG で、photos/ に元のファイル名のまま置く（リポジトリには入れていない）。

| 短い名前 | 元の写真 | 縮小 |
|---|---|---|
| kingfisher | [Alcedo azurea - Julatten.jpg](https://commons.wikimedia.org/wiki/File:Alcedo_azurea_-_Julatten.jpg)（JJ Harrison、CC BY 3.0） | 1/2 |
| fox | [Alaska Red Fox (Vulpes vulpes).jpg](https://commons.wikimedia.org/wiki/File:Alaska_Red_Fox_(Vulpes_vulpes).jpg)（Gregory "Slobirdr" Smith、CC BY-SA 2.0） | 1/2 |
| salineras | [Salineras de Maras, Maras, Perú, 2015-07-30, DD 12.JPG](https://commons.wikimedia.org/wiki/File:Salineras_de_Maras,_Maras,_Per%C3%BA,_2015-07-30,_DD_12.JPG)（Diego Delso、CC BY-SA 4.0） | 1/4 |
| chipmunk | [Streifenhoernchen.jpg](https://commons.wikimedia.org/wiki/File:Streifenhoernchen.jpg)（AndiW、パブリックドメイン） | 1/2 |

元の JPEG の圧縮の跡を減らすため、整数倍で縮小（LANCZOS）した PNG を入力にした。
ノートの図のうち写真から作ったもの（inputs.webp・photo.webp）は、元の写真のライセンス（CC BY-SA を含む）に従う。

```sh
uv run python make_inputs.py
uv run python measure.py > output/measure.txt
uv run python regions.py > output/regions.txt
uv run python tools.py > output/tools.txt
uv run python sweep.py > output/sweep.txt
```

ImageMagick は、入力が JPEG の時は文書の通り入力から推定した quality を使う。文書には quality 90 以上で色差を間引かないとあるが、入力が JPEG の時は入力のサンプリングを引き継ぎ、quality 95・4:2:0 の入力からは 4:2:0 の出力ができた（tools.py の後半）。
Chrome の toDataURL は、quality を省くと 0.92 を渡した時と同じバイト数の出力になった。
