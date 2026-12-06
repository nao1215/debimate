# Premultiplied Alpha のノートの実験

Python 3.13 と [uv](https://docs.astral.sh/uv/) で動かす。使うライブラリは pyproject.toml と uv.lock の通り（Pillow 13.0.0、OpenCV 4.12.0、libvips 8.18.8（pyvips の同梱バイナリ）、numpy 2.2.6、scipy 1.16.3、colour-science 0.4.6）。
tools.py は ImageMagick 7.1.2-18（Q16）、browser.py は Google Chrome 158（headless、GPU なし）も使う。
2026-12-06 に Ubuntu 26.04.1（カーネル 7.0.0-44）で取った。

| ファイル | 内容 |
|---|---|
| common.py | 透過 PNG の読み込み、透明な画素の RGB の差し替え、灰色の背景への合成、ΔE00 |
| survey.py | 透明な画素（α が 0）に入っている RGB を数える。出力は output/survey.txt |
| fringe.py | 透明な画素の RGB を 4 通りにして OpenCV の resize で縮小し、乗算済みアルファで縮小した結果と比べる。出力は output/fringe.txt |
| tools.py | 透明な画素を黒にした入力と白にした入力を、Pillow・OpenCV・libvips・ImageMagick の縮小・回転・ぼかしに通して比べる。出力は output/tools.txt |
| browser.py | 同じ比べ方を Chrome の CSS と Canvas の drawImage による縮小で行う。Canvas に putImageData で書き込んだ値を getImageData で取り出し、値が変わるかも見る。出力は output/browser.txt |
| precision.py | 8 ビットの乗算済みアルファに直して戻した時に残る値の種類を数える。出力は output/precision.txt |

色の差は、結果を灰色 (128, 128, 128) の背景に重ねて sRGB の値を CIE Lab に直し、CIEDE2000（ΔE00）で測る。
比べるのは、縮小・回転・ぼかしの結果で半透明（0 < α < 255）になった画素だけ。

写真は Wikimedia Commons の透過 PNG で、photos/ に元のファイル名のまま置く（リポジトリには入れていない）。ファイルの SHA-1 は Commons の元のファイルと一致する。

| 短い名前 | 元の写真 |
|---|---|
| dahlia | [Blue Flower Transparent Background.png](https://commons.wikimedia.org/wiki/File:Blue_Flower_Transparent_Background.png)（The People's Internet、CC0） |
| bouquet | [Bosje bloemen.png](https://commons.wikimedia.org/wiki/File:Bosje_bloemen.png)（Delphine Ménard – notafish、CC BY-SA 3.0） |
| cactus | [Cactus flower extracted.png](https://commons.wikimedia.org/wiki/File:Cactus_flower_extracted.png)（Andrikkos、CC0） |
| cake | [Erdbeerkuchen.png](https://commons.wikimedia.org/wiki/File:Erdbeerkuchen.png)（Ecelan、CC BY-SA 4.0） |
| raspberry | [Rasberries.png](https://commons.wikimedia.org/wiki/File:Rasberries.png)（Tiia Monto、CC BY-SA 3.0） |
| sunflower | [SunflowerIMG 2257 WP2.png](https://commons.wikimedia.org/wiki/File:SunflowerIMG_2257_WP2.png)（Atsme (Betty Wills)、CC BY-SA 4.0） |

ノートの図のうち花束の写真から作ったもの（cover.webp・edges.webp）と、6 枚を並べた hidden.webp は、元の写真のライセンス（CC BY-SA を含む）に従う。

```sh
uv run python survey.py > output/survey.txt
uv run python fringe.py > output/fringe.txt
uv run python tools.py > output/tools.txt
uv run python browser.py > output/browser.txt
uv run python precision.py > output/precision.txt
```

libvips は、numpy の配列から作った画像（new_from_memory）を sRGB ではなく multiband として扱い、4 つ目のバンドをアルファと見なさない。
その時は thumbnail_image も乗算済みアルファを使わなかった（透明な画素を黒と白にした結果の ΔE00 が花束で平均 5.63）。
tools.py では copy(interpretation="srgb") で、ファイルから読み込んだ時と同じ扱いにしている。
