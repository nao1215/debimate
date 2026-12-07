# Gamma-Correct Resizing のノートの実験

Python 3.13 と [uv](https://docs.astral.sh/uv/) で動かす。使うライブラリは pyproject.toml と uv.lock の通り（Pillow 13.0.0、OpenCV 4.12.0、numpy 2.2.6）。2026-12-06 に脆弱性の修正のため Pillow を 12.1.1 から上げ、出力のテキストと CSV が変わらないことを確かめた。
tools.sh は ImageMagick 7.1.2-18（Q16）と Google Chrome 158（headless、GPU なし）を使う。
2026-12-05 に Ubuntu 26.04.1（カーネル 7.0.0-44）で取った。

| ファイル | 内容 |
|---|---|
| srgb.py | sRGB 値と光量（線形光）の変換、sRGB 値のままの縮小と光量に直してからの縮小 |
| stripes.py | 白黒 1 画素の縞と赤緑の市松模様を 1/2 に縮め、真ん中の画素の値を出す。出力は output/stripes.txt |
| tools.sh | stripes.py の縞を ImageMagick と Chrome で 1/2 に縮める。出力は output/tools.txt |
| photo.py | 写真を 2 通りで縮め、線形 RGB の平均と、2 枚の差と、相対輝度の高い方を出す。出力は output/photo_ojo.txt と output/photo_church.txt |
| survey.py | たくさんの写真を 2 通りで 1/8 に縮め、写真ごとの差を数える。出力は output/survey.txt と output/survey.csv |
| text.py | 白地に黒・黒地に白の文字を 2 通りで 1/4 に縮め、光量の平均を比べる。出力は output/text.txt |
| precision.py | 光量を 8 ビットと 16 ビットで持って sRGB 値に戻し、残る階調を数える。出力は output/precision.txt と output/precision.csv |

写真は Wikimedia Commons から photos/ に置く（リポジトリには入れていない）。

| 置く名前 | 元の写真 |
|---|---|
| photos/ojo.jpg | [Ojo de San Pedro, Chile, 2016-02-09, DD 30.JPG](https://commons.wikimedia.org/wiki/File:Ojo_de_San_Pedro,_Chile,_2016-02-09,_DD_30.JPG)（Diego Delso、CC BY-SA 4.0） |
| photos/church.jpg | [Reformierte Kirche Scuol. 11-10-2024. (actm.) 02.jpg](https://commons.wikimedia.org/wiki/File:Reformierte_Kirche_Scuol._11-10-2024._(actm.)_02.jpg)（Agnes Monkelbaan、CC BY-SA 4.0） |

survey.py に渡した 52 枚は、Wikimedia Commons から集めた鳥・動物・風景・旅行先の写真で、ファイル名は output/survey.csv の通り。

```sh
uv run python stripes.py > output/stripes.txt
sh tools.sh > output/tools.txt
uv run python photo.py photos/ojo.jpg 8 > output/photo_ojo.txt
uv run python photo.py photos/church.jpg 8 > output/photo_church.txt
uv run python survey.py 写真... > output/survey.txt
uv run python text.py > output/text.txt
uv run python precision.py > output/precision.txt
```
