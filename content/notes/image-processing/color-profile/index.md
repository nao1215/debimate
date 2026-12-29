---
title: "Color Profile - 色空間の指定が無い画像は sRGB として表示される"
date: 2026-12-06
draft: false
series: ["技術ノート", "Image Processing"]
tags: ["image-processing", "icc-profile", "color", "python"]
weight: 40
wrapTables: true
topics: ["Color"]
---

カラープロファイルは、画素の数値がどの色を指すかを表示するソフトウェアに伝えるデータです。夕方の港を撮った 1 枚の JPEG について、プロファイルに従って表示した場合と、プロファイルだけを外して表示した場合で並べました。プロファイルを外す操作では、画素の数値は 1 つも変えていません。

{{< figure src="images/cover.webp" alt="夕暮れの港と氷の浮かぶ川を撮った同じ写真を左右に並べた図。左はプロファイルに従って表示したもので、空が橙色から桃色に染まり、川面にも橙色が映っている。右はプロファイルを外して表示したもので、空の橙色が消えて灰色がかった紫になり、全体が青白くくすんでいる" caption="ProPhoto RGB のプロファイルが付いた写真で、プロファイルに従って表示した場合と外して表示した場合（左はプロファイルに従って sRGB の画面に合わせた色に変換し、右は数値をそのまま sRGB とみなして並べた。写真は Wilfredor による CC0 の作品を切り抜き・縮小）" align="center" >}}

右の写真では、夕焼けの橙色が消えて、全体が青白くくすんでいます。画素の R・G・B の数値がどの色を指すかは色空間（color space）で決まり、カラープロファイルはその色空間を表します。ブラウザは、色空間の指定が無い画像を Web で標準に使う色空間 sRGB の数値とみなして表示します。この写真の数値は sRGB より色の範囲が広い ProPhoto RGB の数値なので、sRGB とみなすと鮮やかさが落ちます。

<br>

本記事では、写真をアップロード・縮小・配信する処理を作ろうとしている人と、色のくすんだ画像に出会った人に向けて、次の疑問に答えます。

- 画素の数値が同じでも、なぜ色が変わるのか。
- プロファイルを外すと、どの写真で、どれくらい色が変わるのか。
- どのライブラリやツールの、どの処理でプロファイルが外れるのか。
- プロファイルを残すべきか、sRGB に変換すべきか。

実験には、プロファイルの違う写真 7 枚を使いました。作者とライセンス、使ったソフトウェアのバージョンは [lab の README](https://github.com/nao1215/debimate/tree/main/content/notes/image-processing/color-profile/lab) に載せています。

---

### 画素の数値と色空間

RGB 画像では、画素は赤・緑・青の 3 つの数値（8 ビットなら 0〜255）で色を表します。ただし、数値は座標であって色そのものではありません。(255, 0, 0) が指す赤がどれくらい鮮やかな赤かは、色空間が決めます。本記事で扱う RGB の色空間は、赤・緑・青の 3 つの原色がどの色か、3 つが最大になった白がどの色か、数値と光量の関係（トーンカーブ）の 3 つで決まります。

Web の標準は [sRGB](https://webstore.iec.ch/en/publication/6169)（IEC 61966-2-1）です。sRGB の数値と光量の関係は [Gamma-Correct Resizing](/notes/image-processing/gamma-correct-resizing/) のノートで扱いました。写真には、sRGB より表せる色の範囲（色域）が広い色空間もよく使われます。iPhone などのディスプレイと写真で使われる Display P3、印刷向けの写真で使われる Adobe RGB (1998)、RAW 現像ソフトウェアで使われる ProPhoto RGB です。

同じ数値を 4 つの色空間の数値として解釈すると、指す色は次のように変わります。色見本は sRGB の画面で見た色に直して描いたので、sRGB で表せない色は、sRGB の色域内にある色に置き換わっています。

{{< figure src="images/numbers.webp" alt="2 行 4 列の色見本。1 行目は画素の数値 (230, 120, 40) を sRGB、Display P3、Adobe RGB、ProPhoto RGB の数値として解釈した色。sRGB はくすんだ橙、Display P3 と Adobe RGB はより鮮やかな橙、ProPhoto RGB は赤に近い強い橙で、sRGB との差はそれぞれ 4.0、5.1、12.0。2 行目は (40, 160, 200) で、sRGB は落ち着いた水色、ProPhoto RGB は明るいシアンになり、差は 3.8、7.4、22.1" caption="同じ画素の数値を 4 つの色空間の数値として解釈した色（差は ΔE00）" align="center" >}}

図の差は、色の違いを人の見え方に合わせて計測する色差の式 [CIEDE2000](https://doi.org/10.1002/col.1049)（ΔE00）の値です。0 なら同じ色で、大きいほど離れた色です。本記事の写真を並べた限りでは、写真全体の平均が 2 前後だとわずかに違いが分かり、5 を超えるとはっきり分かりました。同じ (230, 120, 40) でも、ProPhoto RGB の数値として解釈すると、sRGB として解釈した色から 12.0 離れます。

<br>

色空間ごとの色域は、色度図に描くと比べられます。色度図は明るさを除いた色味を平面に置いた図で、外側の曲線より内側にあるのが、人の目に見える色です。各色空間は、3 つの原色を頂点とする三角形に囲まれた色味を表せます。

{{< figure src="images/gamut.webp" alt="CIE 1931 の xy 色度図。人の目に見える色の範囲を表す馬蹄形の曲線の中に、sRGB、Display P3、Adobe RGB、ProPhoto RGB の三角形を重ねている。sRGB の三角形が一番小さく、Display P3 と Adobe RGB はそれより広く、ProPhoto RGB は曲線の外まで広がっている" caption="4 つの色空間の色域（xy 色度図）" align="center" >}}

sRGB の三角形が一番小さく、Display P3 と Adobe RGB はそれより広い範囲を覆います。ProPhoto RGB は、色域を広く取るために、人の目に見えない架空の色を原色に使っているので、三角形が曲線の外にはみ出します。色度図は明るさを除いているので、三角形に入る色味でも、明るさとの組み合わせによっては表せないことがあります。

<br>

カラープロファイルの形式は [International Color Consortium](https://www.color.org/) が [ICC.1](https://www.color.org/specification/ICC.1-2022-05.pdf) で定めていて、ICC プロファイルとも呼ばれます。

表示するソフトウェアは、画像のプロファイルで画素の数値を機器によらない色の座標に直し、ディスプレイのプロファイルでその色を画面の数値に直します。中継に使う座標を PCS（Profile Connection Space）と呼び、CIE XYZ か CIE Lab を使います。CIE Lab は、明るさ L* と、a*・b* の 2 つの値で色を表す座標です。a* は負が緑・正が赤、b* は負が青・正が黄を表します。ΔE00 もこの座標で計測します。

```mermaid
flowchart LR
    A["画素の数値"] --> B{"色空間の指定が<br>あるか"}
    B -- ある --> C["指定された色空間で<br>PCS の色に直す"]
    B -- 無い --> D["sRGB の数値とみなして<br>PCS の色に直す"]
    C --> E["ディスプレイのプロファイルで<br>画面の数値に直す"]
    D --> E
```

色空間は、ICC プロファイルのほか、形式ごとのメタデータでも指定できます。例えば、AVIF と PNG には、原色やトーンカーブを規格で決まった番号で示す書き方があり、プロファイルを埋め込まなくても Display P3 などを指定できます。本記事の写真は全て JPEG で、色空間は ICC プロファイルで指定されています。

---

### プロファイルを外した時の色

まず、Chrome が実際にプロファイルを使って表示するかを確かめました。Adobe RGB のプロファイルが付いた JPEG、そのプロファイルを外した JPEG、sRGB に変換してプロファイルを付けずに保存した JPEG の 3 つを `img` 要素で 1 枚ずつ表示して画面を撮りました。Chrome の `--force-color-profile=srgb` で、画面を sRGB のディスプレイとして扱わせています。

撮った画面は、2 通りの画素と比べました。1 つはファイルのプロファイルに従って sRGB に変換した画素で、Chrome がプロファイルを使って表示すれば、画面はこれと一致します。もう 1 つはファイルに入った数値そのもので、プロファイルを使わずに表示すれば、画面はこれと一致します。表の値は、撮った画面と比べた画素で、R・G・B の値（0〜255）がどれだけ違うかの平均です。

| ファイル | プロファイルに従った画素との差 | ファイルに入った数値との差 |
|---|---|---|
| Adobe RGB のプロファイル付き | 0.04 | 8.01 |
| プロファイルを外したもの | 0.00 | 0.00 |
| sRGB に変換したもの | 0.00 | 0.00 |

プロファイルの無い 2 つのファイルでは、2 通りの画素は同じになります。Chrome は、プロファイルがあればそれに従って変換し、無ければ数値をそのまま sRGB として出しました。色を定める CSS の仕様 [CSS Color Module Level 4](https://www.w3.org/TR/css-color-4/#untagged) も、色空間の指定が無い画像を sRGB として扱うと定めています。

<br>

次に、プロファイルを外すと色がどれくらい変わるかを写真ごとに計測しました。写真が本来持つ色は、埋め込まれたプロファイルで画素を CIE Lab に直して求めます。プロファイルを外した場合は、同じ数値を sRGB として Lab に直し、本来の色との ΔE00 を画素ごとに求めて平均しました。libvips を Python から呼ぶ pyvips で、1 枚の写真（bali.jpg は 7 枚のうち「山と青空」）に対して書いたコードは次の通りです。

```python
import pyvips


def true_lab(img):
    """埋め込まれたプロファイルに従って画素を Lab に直す。画素が本来指す色。"""
    return img.icc_import(embedded=True, pcs="lab", intent="relative")


def shown_lab(img):
    """表示する側の解釈で Lab に直す。プロファイルがあればそれ、無ければ sRGB とみなす。"""
    if img.get_typeof("icc-profile-data") != 0:
        return img.icc_import(embedded=True, pcs="lab", intent="relative")
    return img.icc_import(input_profile="srgb", pcs="lab", intent="relative")


img = pyvips.Image.new_from_file("photos/bali.jpg")
stripped = img.copy()
stripped.remove("icc-profile-data")  # 画素の数値は変えず、プロファイルだけを外す
converted = img.icc_transform("srgb", embedded=True, intent="relative")  # sRGB に変換する

ref = true_lab(img)
print(ref.dE00(shown_lab(stripped)).avg())   # 外した時の色差の平均
print(ref.dE00(shown_lab(converted)).avg())  # 変換した時の色差の平均
```

`icc_import` はプロファイルで画素を Lab に直す関数で、`icc_transform` は、指定したプロファイルの数値に画素を変換する関数です。`dE00` が画素ごとの ΔE00 を返します。7 枚に当てた結果は次の通りです。

{{< figure src="images/strip.webp" alt="7 枚の写真ごとに、写真が本来持つ色との色差（ΔE00 の平均）を横棒で比べた図。赤がプロファイルを外した場合、青が sRGB に変換した場合。カンナの花（sRGB）はどちらも 0.01。秋の人物（Display P3）は外すと 2.22、変換すると 0.19。グランドキャニオン（Adobe RGB）は 2.85 と 0.28、山と青空（Adobe RGB）は 3.40 と 0.29、夕方の釣り（Adobe RGB）は 3.77 と 0.48、青緑の空と人物（Adobe RGB）は 5.46 と 1.93、夕方の港（ProPhoto RGB）は 9.54 と 0.53" caption="プロファイルを外した場合と sRGB に変換した場合の色差（写真ごとの平均）" align="center" >}}

sRGB のプロファイルが付いた写真は、外しても色差が 0.01 で、変わりません。外して sRGB とみなされても、元から sRGB だからです。プロファイルを外すと、色差の平均は、Adobe RGB の写真で 2.85〜5.46、ProPhoto RGB の写真で 9.54 でした。同じ Adobe RGB でも、写真によって差が 2 倍近く違います。

Display P3 の写真では、sRGB に変換した場合の色差は平均 0.19 で、変換で ΔE00 が 1 を超える画素は約 295 万画素のうち 48 画素でした。8 ビットの整数に丸めることも差の一因で、16 ビットで変換すると平均は 0.04 になります。それでも、プロファイルを外すと平均 2.22 ずれます。色が sRGB の色域内でも、同じ色を指す Display P3 の数値と sRGB の数値は違うからです。並べると、外した方は肌と服の赤みが弱く見えます。

{{< figure src="images/pairs.webp" alt="2 枚の写真について、左にプロファイルに従って表示したもの、右にプロファイルを外して表示したものとして並べた図。上の写真は Display P3 の秋の人物の写真で、右は肌と橙色の服の赤みがわずかに弱い。下の写真は Adobe RGB の青緑の空を背景にした人物の写真で、右は空の青緑がくすんだ灰色がかった青緑になっている" caption="Display P3 と Adobe RGB の写真で、プロファイルを外した場合の見え方（写真は Unsplash License の作品を切り抜き・縮小）" align="center" >}}

---

### プロファイルの入れ場所

プロファイルは、画素とは別の場所に入っているメタデータです。形式ごとの入れ場所は次の通りです。

| 形式 | プロファイルを入れる場所 |
|---|---|
| JPEG | APP2 セグメント。先頭に `ICC_PROFILE` |
| PNG | `iCCP` チャンク（zlib で圧縮） |
| WebP | 拡張形式の `ICCP` チャンク |
| AVIF | `colr` ボックス（box） |

セグメントは JPEG、チャンクは PNG と WebP、ボックスは AVIF のファイルを区切る単位です。詳しい構造は [PNG の仕様](https://www.w3.org/TR/png-3/)、[RFC 9649](https://www.rfc-editor.org/rfc/rfc9649)、[AVIF の仕様](https://aomediacodec.github.io/av1-avif/) にあります。

Wikimedia Commons や Unsplash などで公開されている JPEG 132 枚を調べると、111 枚にプロファイルがあり、大きさは 456〜9,044 バイトでした。sRGB 以外は Adobe RGB の 12 枚と、Display P3・ProPhoto RGB などの 3 枚です。

<br>

<details>
<summary>補足: JPEG の APP2 セグメントの中身</summary>

JPEG のファイルは、マーカーと呼ぶ 2 バイトの目印で区切られています。マーカーと、それに続く 2 バイトの長さと中身をまとめてセグメントと呼び、APP2 のマーカーは 0xFF 0xE2 です。Adobe RGB の写真に入っていた APP2 セグメントの先頭は次の通りです。何バイト目かはセグメントの先頭からカウントしています。

| 何バイト目 | バイト列 | 意味 |
|---|---|---|
| 0 | `ff e2` | APP2 のマーカー |
| 2 | `02 40` | 長さ（576 バイト） |
| 4 | `ICC_PROFILE` と 0 | ICC プロファイルを入れた APP2 の目印（12 バイト） |
| 16 | `01 01` | 1 番目のセグメントで、全部で 1 個 |
| 18 | `00 00 02 30` | プロファイルの大きさ（560 バイト）。ここからプロファイル |
| 22 | `ADBE` | 優先する変換モジュールの種類 |
| 30 | `mntr` | プロファイルの種類（ディスプレイ用） |
| 34 | `RGB` | 画素が使う色空間の種類 |
| 38 | `XYZ` | 中継に使う座標（PCS） |
| 54 | `acsp` | ICC プロファイルの目印 |

1 つのセグメントには 64 KB 足らずしか入らないので、大きなプロファイルは複数の APP2 に分け、16 バイト目に何番目か・全部で何個かを書きます。書き方は ICC の技術文書 [Embedding ICC profiles in image files](https://www.color.org/technotes/ICC-Technote-ProfileEmbedding.pdf) が定めています。プロファイルの先頭 128 バイトはヘッダーで、目印の `acsp` はプロファイルの先頭から 36 バイト目、セグメントの先頭からは 18＋36＝54 バイト目にあります。原色や白の色、トーンカーブはヘッダーに続くタグに入っています。

</details>

---

### プロファイルが外れる処理

プロファイルは画素とは別の場所にあるので、画素だけを扱うライブラリや、メタデータを消す処理を通ると外れます。よく使うライブラリとツールで、Adobe RGB の「山と青空」の写真を縮小して保存しました。縮小は、Pillow が `thumbnail`、OpenCV が `resize`、libvips が `thumbnail`、ImageMagick が `-resize` です。

保存したファイルに残ったプロファイルを調べ、保存したファイルをそのプロファイル（無ければ sRGB）に従って Lab に直し、元の写真が本来持つ色との平均の ΔE00 を求めました。縮小方法の違いで生じる細部の差を弱めるため、比べる前に両方を幅 64 画素まで縮小しています。そのため、写真ごとの図の 3.40 とは少し違う値になります。

| 処理 | 残ったプロファイル（色差） |
|---|---|
| Pillow の `save`（JPEG） | なし（3.29） |
| Pillow の `save`（WebP） | なし（3.33） |
| Pillow の `save`（PNG） | Adobe RGB（0.38） |
| Pillow の `save`（AVIF） | Adobe RGB（0.93） |
| Pillow の `save`（JPEG、`icc_profile` を渡す） | Adobe RGB（0.52） |
| Pillow の `ImageCms` で sRGB に変換 → `save` | なし（0.53） |
| OpenCV の `imwrite`（JPEG） | なし（3.29） |
| libvips の保存（デフォルト） | Adobe RGB（0.44） |
| libvips の保存（`keep=none`） | なし（3.27） |
| ImageMagick の `-resize`・`-thumbnail` | Adobe RGB（0.49） |
| ImageMagick の `-strip` | なし（3.29） |
| ImageMagick の `-profile sRGB -strip` | なし（0.49） |
| ExifTool の `-all=`（縮小しない） | なし（3.28） |
| ExifTool の `-all= --icc_profile:all`（縮小しない） | Adobe RGB（0.00） |

sRGB に変換せずにプロファイルが外れた行は、どれも色差が 3.3 前後で、プロファイルを外した写真の色に揃います。プロファイルを残すか、sRGB に変換してから外した行は、0.5 前後です。0.5 前後の値どうしの違いは、縮小の方法と圧縮のし直しの違いから来ます。縮小も保存のし直しもしない ExifTool は 0.00、可逆圧縮の PNG は 0.38、非可逆圧縮の JPEG と AVIF は 0.44〜0.93 でした。

<br>

Pillow は同じ `save` でも形式によって動作が違います。読み込んだ画像の `info` にプロファイルが入っていても、書き出すかどうかは保存の処理が決めます。Pillow 13.0.0 のソースではプロファイルを次の場所から取っていました。

| 保存する形式 | プロファイルを取る場所 | `icc_profile` を渡さない時 |
|---|---|---|
| JPEG・WebP | `save` に渡した `icc_profile` だけ | 書き出さない |
| PNG・AVIF | `icc_profile`、無ければ画像の `info` | 読み込んだプロファイルを書き出す |

OpenCV の `imread` はプロファイルを使わずに数値だけを読み込み、`imwrite` はプロファイルを書きません。

ExifTool の `-all=` は、位置情報などを消す時によく使うオプションですが、Exif だけでなく ICC プロファイルも消します。ImageMagick の `-strip` も同じです。[EXIF Orientation](/notes/image-processing/exif-orientation/) のノートで扱った向きのタグと同じく、メタデータを消す処理を通すと、色の情報も一緒に消えます。

ImageMagick の[文書](https://imagemagick.org/command-line-options/#thumbnail)は、`-thumbnail` がカラープロファイルも消すと書いています。ただし、実験に使った 7.1.2-18 の[ソース](https://github.com/ImageMagick/ImageMagick/blob/7.1.2-18/MagickCore/resize.c#L4661-L4673)は、カラープロファイル（`icc` と `icm`）以外のプロファイルだけを消していて、Adobe RGB のプロファイルは残りました。

自作の画像変換ツール [truss](https://github.com/nao1215/truss) でも、v0.20.0 より前は、画像を最適化するコマンドがデフォルトのモードで色域の広い写真のプロファイルを何も知らせずに外し、色の変わった画像を出力していました。

---

### プロファイルを残すか、sRGB に変換するか

意図しない色の変化を避けるには、プロファイルを残したまま保存するか、画素を sRGB に変換してから保存します。外すだけの場合と並べると、画素の数値・プロファイル・表示される色は次のように変わります。

```mermaid
flowchart LR
    A["Adobe RGB の写真<br>数値とプロファイル"] --> B["プロファイルを残す<br>数値: そのまま<br>プロファイル: Adobe RGB"]
    A --> C["プロファイルを外すだけ<br>数値: そのまま<br>プロファイル: なし"]
    A --> D["sRGB に変換してプロファイルを外す<br>数値: sRGB の数値<br>プロファイル: なし"]
    B --> E["本来の色<br>広い色域の画面では<br>sRGB の外の色も出る"]
    C --> F["sRGB とみなされ<br>元の色と違う色になる"]
    D --> G["sRGB の色域の中で<br>本来の色に近い色"]
```

sRGB に変換すると、sRGB で表せない色は、sRGB の色域内にある色に写されます。どの色に写すかは、ICC で rendering intent と呼ぶ変換の指定で決まります。本記事では、libvips で変換する時に relative colorimetric を指定しました。sRGB で表せる色はそのまま保ち、表せない色だけを色域の中に収める指定ですが、収めた色が ΔE00 で最も近い色になるとは限りません。

Adobe RGB の写真「青緑の空と人物」の画素を色度図に重ねると、次のようになります。赤い点は、sRGB に変換した時に ΔE00 が 1 を超えて色が変わる画素です。1 という境目は、変換と 8 ビットへの丸めで生じる小さな差をカウントしないために置きました。

{{< figure src="images/gamut_photo.webp" alt="CIE 1931 の xy 色度図に、4 つの色空間の三角形と、青緑の空を背景にした人物写真の画素を点で重ねた図。空の青緑の点が sRGB の三角形の左の辺の外側に集まり、赤で示されている。三角形の内側にも赤い点がある" caption="Adobe RGB で保存された写真の画素と、sRGB への変換で ΔE00 が 1 を超える画素（xy 色度図）" align="center" >}}

空の青緑は sRGB の三角形より外にあります。三角形の内側にも赤い点があるのは、色味は内側でも、その明るさでは sRGB で表せない色だからです。

{{< figure src="images/convert.webp" alt="左は青緑の空を背景にした人物の写真を sRGB に変換したもの。右は画素ごとに、変換で色がどれだけ動いたかを ΔE00 の濃さで示した図で、空の部分は 2〜3 の赤で一面に塗られ、人物と雲はほぼ白で動いていない。変換で ΔE00 が 1 を超えた画素は 72%" caption="Adobe RGB の写真を sRGB に変換した時に、色が動いた画素（幅 900 画素に縮小して計算）" align="center" >}}

この写真では、変換で ΔE00 が 1 を超える画素が 72% あり、空の色は 2〜3 動きました。平均は 1.93 で、プロファイルを外した場合の 5.46 より小さくなります。7 枚とも、sRGB に変換した方がプロファイルを外すより平均の色差は小さくなりました。ただし、平均が小さくても、一部の画素では大きく変わります。例えば、夕方の港を撮った写真は、変換した時の平均が 0.53 でしたが、最大は 20.8 でした。

<br>

変換した後はプロファイルを外しても色は変わりません。変換した画像は sRGB の数値なので、外して sRGB とみなされても同じ色になります。実験でも、変換してから外した場合の色差は 7 枚とも変換しただけの場合と同じでした。

<br>

どちらを選ぶかは表示する画面と容量で決まります。

| 画像 | 向く方法 |
|---|---|
| 広い色域のディスプレイで色をそのまま見せたい原寸の画像 | プロファイルを残す |
| 小さいサイズで大量に配信するサムネイル | sRGB に変換してプロファイルを外す |

sRGB で表せない色は、Display P3 などの広い色域を表示できるディスプレイでしか見えません。sRGB の範囲しか表示できないディスプレイでは、プロファイルを残しても、表示する時に sRGB の範囲に収められます。広い色域のディスプレイで写真の色をそのまま見せたい原寸の画像は、プロファイルを残す方が向いています。

サムネイルのように小さいサイズで大量に配信する画像は、sRGB に変換してプロファイルを外す方が向いています。本記事の Adobe RGB の写真に入っていたプロファイルは 560 バイトで、480 画素に縮小した JPEG（約 30 KB）の 2% ほどです。カメラが付ける sRGB のプロファイルには約 9 KB のものもあり、数 KB のアイコンでは画素より大きくなります。極端な例では、画像データが 3 KB ほどの PNG に 106 KB の sRGB プロファイルが入っていたという[報告](https://bbot.org/blog/archives/2011/11/05/shooting_yourself_in_the_foot_with_great_verve_and_accuracy/)もあります。

Pillow で縮小して sRGB に変換するコードは次の通りです。プロファイルの無い画像は、すでに sRGB の数値とみなして変換を省いています。

```python
from io import BytesIO

from PIL import Image, ImageCms

im = Image.open("photo.jpg")
im.thumbnail((480, 480))
if icc := im.info.get("icc_profile"):
    src = ImageCms.ImageCmsProfile(BytesIO(icc))
    im = ImageCms.profileToProfile(im, src, ImageCms.createProfile("sRGB"))
im.save("thumb.jpg", quality=90)  # sRGB の数値なので、プロファイルが無くても色は変わらない
```

---

### 縮小する前に確かめること

写真を縮小する処理では、原寸の画像とサムネイルのように、出力の用途ごとに、プロファイルを残すか sRGB に変換するかを決めます。決めた後は色域の広い写真を 1 枚用意して、アップロードから表示までを通して試します。

- 受け付ける写真のプロファイルを `exiftool -ICC_Profile:ProfileDescription` などで確かめる
- sRGB に変換するなら、入力のプロファイルで変換した後にメタデータを消す
- Pillow の JPEG・WebP の保存では、プロファイルを残すなら `icc_profile` を渡す
- メタデータを消すオプション（`-all=`、`-strip`、`keep=none`）がプロファイルも消すことを覚えておく
- 保存する形式ごとに、プロファイルが残るかを同じ写真で確かめる

実験のコードは [lab](https://github.com/nao1215/debimate/tree/main/content/notes/image-processing/color-profile/lab) にあります。
