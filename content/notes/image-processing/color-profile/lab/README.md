# Color Profile のノートの実験

Python 3.13 と [uv](https://docs.astral.sh/uv/) で動かす。使うライブラリは pyproject.toml と uv.lock の通り（Pillow 13.0.0、OpenCV 4.12.0、libvips 8.18.8（pyvips の同梱バイナリ）、numpy 2.2.6、colour-science 0.4.6）。
tools.py と browser.py は ImageMagick 7.1.2-18（Q16）、ExifTool 13.50、Google Chrome 158（headless、GPU なし）も使う。
2026-12-06 に Ubuntu 26.04.1（カーネル 7.0.0-44）で取った。

| ファイル | 内容 |
|---|---|
| common.py | 画素をプロファイルに従って Lab に直す処理、プロファイルを外す・sRGB に変換する処理、ΔE00 |
| strip.py | 写真ごとに、プロファイルを外した時と sRGB に変換した時の、本来の色との ΔE00。出力は output/strip.txt |
| tools.py | Adobe RGB の写真を Pillow・OpenCV・libvips・ImageMagick・ExifTool で縮小・保存し、残ったプロファイルと色差を見る。出力は output/tools.txt |
| browser.py | tools.py が書き出した 3 つのファイルを Chrome で表示して撮り、プロファイルに従ったかを見る。出力は output/browser.txt |
| survey.py | フォルダの中の JPEG のプロファイルの種類と大きさを数える。出力は output/survey.txt（Wikimedia Commons や Unsplash などで公開されている JPEG 132 枚で数えた） |

色は全て CIE Lab に直して比べる。写真の本来の色は、埋め込まれたプロファイルで Lab に直した色。
プロファイルが無い画像は sRGB の数値とみなして Lab に直す（ブラウザと同じ解釈）。
libvips での sRGB への変換は相対的な測色（relative colorimetric）で、sRGB の外の色は sRGB の色域の中に写される（ΔE00 で最も近い色になるとは限らない）。
tools.py の「Pillow の ImageCms で sRGB に変換」の行は、`profileToProfile` の `renderingIntent` を省いた既定（知覚的、perceptual）で変換した。

写真は Wikimedia Commons と Unsplash から photos/ に置く（リポジトリには入れていない）。

| 置く名前 | プロファイル | 元の写真 |
|---|---|---|
| photos/canna.jpg | sRGB IEC61966-2.1 | [Cannaceae Canna L. Golden Gate.JPG](https://commons.wikimedia.org/wiki/File:Cannaceae_Canna_L._Golden_Gate.JPG)（Michael Gäbler、CC BY 3.0） |
| photos/autumn.jpg | Display P3 | [Unsplash quQkvAEFVy8](https://unsplash.com/photos/quQkvAEFVy8)（Unsplash License） |
| photos/canyon.jpg | Adobe RGB (1998) | [Grand Canyon South Rim at Sunset.jpg](https://commons.wikimedia.org/wiki/File:Grand_Canyon_South_Rim_at_Sunset.jpg)（Mgimelfarb、CC0） |
| photos/bali.jpg | Adobe RGB (1998) | [Bali Khila Rajgad Maharashtra.jpg](https://commons.wikimedia.org/wiki/File:Bali_Khila_Rajgad_Maharashtra.jpg)（Cj.samson、CC BY 3.0） |
| photos/fishing.jpg | Adobe RGB (1998) | [Fishing 2.jpg](https://commons.wikimedia.org/wiki/File:Fishing_2.jpg)（Tarotastic、CC BY 2.0） |
| photos/teal.jpg | Adobe RGB (1998) | [Unsplash qEfoiYoUp0I](https://unsplash.com/photos/qEfoiYoUp0I)（Unsplash License） |
| photos/quebec.jpg | ProPhoto RGB | [Gare fluviale de Québec, Quebec city, Canada.jpg](https://commons.wikimedia.org/wiki/File:Gare_fluviale_de_Qu%C3%A9bec,_Quebec_city,_Canada.jpg)（Wilfredor、CC0） |

元のページの写真より小さく縮めて使ったものがある。

```sh
uv run python strip.py > output/strip.txt
uv run python tools.py > output/tools.txt
uv run python browser.py > output/browser.txt
uv run python survey.py <写真のフォルダ> > output/survey.txt
```
