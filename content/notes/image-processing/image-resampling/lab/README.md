# Image Resampling のノートの実験

Python 3.13 と [uv](https://docs.astral.sh/uv/) で動かす。使うライブラリは pyproject.toml と uv.lock の通り（Pillow 13.0.0、OpenCV 4.12.0、numpy 2.2.6）。2026-12-06 に脆弱性の修正のため Pillow を 12.1.1 から上げ、出力のテキストと CSV が変わらないことを確かめた。速さ（output/speed.txt）と本文の Pillow 12.1.1 は上げる前の実測のまま。
2026-12-05 に Ubuntu 26.04.1（カーネル 7.0.0-44）、AMD Ryzen AI Max+ 395 で取った。時間は 1 スレッドで、21 回の中央値。

| ファイル | 内容 |
|---|---|
| resample.py | カーネルを広げるかどうかだけを切り替えられる縮小・拡大（numpy） |
| zoneplate.py | 2048×2048 のゾーンプレートを各方式で縮め、偽の模様と、中心に残る縞の濃淡を測る。結果は output/zoneplate_8.csv（1/8）と output/sweep.csv（縮小率 1.5〜10） |
| photo.py | 教会の写真を OpenCV と Pillow で 1/8 に縮める |
| attack.py | 亀の写真の 8×8 画素ごとに真ん中の 2×2 画素をフクロウの色にし、OpenCV の INTER_LINEAR と Pillow の BILINEAR で 1/8 に縮める。出力は output/attack.txt |
| upscale.py | 亀の頭を 64×48 にして 4 つの方式で 8 倍に拡大し、明るさ 64 と 192 の段差の行き過ぎを測る。出力は output/upscale.txt |
| speed.py | 5017×3345 の写真を 1/8 に縮める時間。出力は output/speed.txt |
| area_integer.py | OpenCV の INTER_AREA で、縮小率がちょうど 8 の時とそうでない時の時間を比べる。出力は output/area_integer.txt |

写真は Wikimedia Commons から photos/ に置く（どれも CC BY-SA 4.0。リポジトリには入れていない）。

| 置く名前 | 元の写真 |
|---|---|
| photos/church.jpg | [Reformierte Kirche Scuol. 11-10-2024. (actm.) 02.jpg](https://commons.wikimedia.org/wiki/File:Reformierte_Kirche_Scuol._11-10-2024._(actm.)_02.jpg)（Agnes Monkelbaan） |
| photos/tortoise.jpg | [Radiated tortoise (Astrochelys radiata) Tsimanampetsotsa.jpg](https://commons.wikimedia.org/wiki/File:Radiated_tortoise_(Astrochelys_radiata)_Tsimanampetsotsa.jpg)（Charles J. Sharp） |
| photos/owl.jpg | [Eurasian eagle-owl (44034).jpg](https://commons.wikimedia.org/wiki/File:Eurasian_eagle-owl_(44034).jpg)（Rhododendrites） |

```sh
uv run python zoneplate.py > output/zoneplate.txt
uv run python photo.py photos/church.jpg
uv run python attack.py > output/attack.txt
uv run python upscale.py > output/upscale.txt
uv run python speed.py > output/speed.txt
```
