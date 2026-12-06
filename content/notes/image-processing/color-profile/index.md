---
title: "Color Profile - プロファイルの無い画像は sRGB として解釈される"
date: 2026-12-06
draft: false
series: ["技術ノート", "Image Processing"]
tags: ["image-processing", "icc-profile", "color", "python"]
weight: 40
wrapTables: true
topics: ["Color"]
---

夕方の港を撮った 1 枚の JPEG を 2 通りで表示しました。左はファイルに埋め込まれたカラープロファイルに従って表示したもの、右はプロファイルだけを外して表示したものです。画素の数値は 1 つも変えていません。

{{< figure src="images/cover.webp" alt="夕暮れの港と氷の浮かぶ川を撮った同じ写真を左右に並べた図。左はプロファイルに従って表示したもので、空が橙色から桃色に染まり、川面にも橙色が映っている。右はプロファイルを外して表示したもので、空の橙色が消えて灰色がかった紫になり、全体が青白くくすんでいる" caption="ProPhoto RGB のプロファイルが付いた写真で、プロファイルに従って表示した場合と外して表示した場合（写真は Wilfredor による CC0 の作品を切り抜き・縮小）" align="center" >}}

右の写真では、夕焼けの橙色が消えて、全体が青白くくすんでいます。原因は画素の R・G・B の数値だけでは色が決まらないことです。数値がどの色を指すかは色空間（color space）で決まり、その色空間をファイルの中で表すのがカラープロファイルです。ブラウザはプロファイルの無い画像を Web で標準に使う色空間 sRGB の数値とみなして表示します。この写真の数値は sRGB より色の範囲が広い ProPhoto RGB の数値なので、sRGB とみなすと鮮やかさが落ちます。

<br>

本記事では、写真をアップロード・縮小・配信する処理を作ろうとしている人と、色のくすんだ画像に出会った人に向けて、次の疑問に答えます。

- 画素の数値が同じでも、なぜ色が変わるのか。
- プロファイルはファイルのどこに、何が書いてあるのか。
- プロファイルを外すと、どの写真で、どれくらい色が変わるのか。
- どのライブラリやツールの、どの処理でプロファイルが外れるのか。
- プロファイルを残すべきか、sRGB に変換すべきか。

実験は全て自分の PC で動かしました。写真はプロファイルの違う 7 枚です。Wikimedia Commons の 5 枚は CC0・CC BY 2.0・CC BY 3.0、Unsplash の 2 枚は Unsplash License で公開されています。作者と元のページは [lab の README](https://github.com/nao1215/debimate/tree/main/content/notes/image-processing/color-profile/lab) に載せています。使った道具は [Pillow](https://pillow.readthedocs.io/) 13.0.0、[OpenCV](https://opencv.org/) 4.12.0、[libvips](https://www.libvips.org/) 8.18.8、[ImageMagick](https://imagemagick.org/) 7.1.2、[ExifTool](https://exiftool.org/) 13.50、Google Chrome 158 です。

---

### 画素の数値と色空間

RGB 画像では、画素は赤・緑・青の 3 つの数値（8 ビットなら 0〜255）で色を表します。ただし、数値は座標であって色そのものではありません。(255, 0, 0) が指す赤がどれくらい鮮やかな赤かは、色空間が決めます。色空間は、赤・緑・青の 3 つの原色がどの色か、3 つが最大になった白がどの色か、数値と光量の関係（トーンカーブ）の 3 つで決まります。

Web の標準は [sRGB](https://webstore.iec.ch/en/publication/6169)（IEC 61966-2-1）です。sRGB の数値と光量の関係は [Gamma-Correct Resizing](/notes/image-processing/gamma-correct-resizing/) のノートで扱いました。写真には、sRGB より原色が鮮やかで、表せる色の範囲（色域）が広い色空間もよく使われます。iPhone などのディスプレイと写真で使われる Display P3、印刷向けの写真で使われる Adobe RGB (1998)、RAW 現像ソフトウェアで使われる ProPhoto RGB です。

同じ数値を 4 つの色空間の数値として解釈し、sRGB に変換して並べました。

{{< figure src="images/numbers.webp" alt="2 行 4 列の色見本。1 行目は画素の数値 (230, 120, 40) を sRGB、Display P3、Adobe RGB、ProPhoto RGB の数値として解釈した色。sRGB はくすんだ橙、Display P3 と Adobe RGB はより鮮やかな橙、ProPhoto RGB は赤に近い強い橙で、sRGB との差はそれぞれ 4.0、5.1、12.0。2 行目は (40, 160, 200) で、sRGB は落ち着いた水色、ProPhoto RGB は明るいシアンになり、差は 3.8、7.4、22.1。sRGB に変換すると 1 を超えて動く色には赤い字で注記がある" caption="同じ画素の数値を 4 つの色空間の数値として解釈した色（差は ΔE00）" align="center" >}}

差の数値は色の違いを人の見え方に合わせて測る色差の式 [CIEDE2000](https://doi.org/10.1002/col.1049)（ΔE00）の値です。0 なら同じ色で、大きいほど離れた色です。本記事の写真では、2 前後の差は並べるとわずかに分かり、5 を超えるとはっきり分かりました。

同じ (230, 120, 40) でも、ProPhoto RGB の数値として解釈すると、sRGB として解釈した色から 12.0 離れます。赤い注記の色は sRGB に変換すると色差が 1 を超えて動く色で、sRGB で表せる一番近い色で描いています。差の大きさと、変換で色がどれだけ動くかは別です。差の大きい Adobe RGB の橙は sRGB の端に寄せても 1 未満しか動きません。

色空間ごとの色の範囲は色度図に描くと比べられます。色度図は明るさを除いた色味を平面に置いた図で、外側の曲線より内側にあるのが、人の目に見える色です。各色空間は 3 つの原色を頂点とする三角形の色味を表せます。ただし、色度図は明るさを除いているので、三角形に入る色味でも、明るさとの組み合わせによっては表せないことがあります。

{{< figure src="images/gamut.webp" alt="CIE 1931 の xy 色度図。人の目に見える色の範囲を表す馬蹄形の曲線の中に、sRGB、Display P3、Adobe RGB、ProPhoto RGB の三角形を重ねている。sRGB の三角形が一番小さく、Display P3 と Adobe RGB はそれより広く、ProPhoto RGB は曲線の外まで広がっている。青緑の空を背景にした人物写真の画素を点で描くと、空の青緑の点が sRGB の三角形の左の辺の外側に集まり、赤で示されている" caption="4 つの色空間の範囲と、Adobe RGB の写真が持つ画素の色（xy 色度図）" align="center" >}}

点は Adobe RGB のプロファイルが付いた「青緑の空と人物」の写真の画素です。赤い点は、sRGB に変換すると色差が 1 を超えて動く画素で、sRGB から大きく外れた色を持つ画素です。空の青緑は sRGB の三角形より外にあります。三角形の内側にも赤い点があるのは、色味は内側でも、その明るさでは sRGB の範囲から外れる色だからです。sRGB で表せない色を持つ写真を sRGB の画面に出すには、どこかで色を sRGB の範囲に収める必要があります。

<br>

カラープロファイルは、画像の色空間をソフトウェアが変換に使える形で書いたデータです。形式は [International Color Consortium](https://www.color.org/) が [ICC.1](https://www.color.org/specification/ICC.1-2022-05.pdf) で定めていて、ICC プロファイルとも呼ばれます。

表示するソフトウェアは、画像のプロファイルで画素の数値を機器によらない色の座標に直し、ディスプレイのプロファイルでその色を画面の数値に直します。中継に使う座標を PCS（Profile Connection Space）と呼び、CIE XYZ か CIE Lab を使います。CIE Lab は、明るさ（L）と、赤と緑の向き（a）、黄と青の向き（b）の 3 つの数で色を表す座標で、ΔE00 もこの座標で測ります。

```mermaid
flowchart LR
    A["画素の数値"] --> B{"プロファイルが<br>あるか"}
    B -- ある --> C["画像のプロファイルで<br>PCS の色に直す"]
    B -- 無い --> D["sRGB の数値とみなして<br>PCS の色に直す"]
    C --> E["ディスプレイのプロファイルで<br>画面の数値に直す"]
    D --> E
```

プロファイルが無い時に sRGB とみなすのが、冒頭の写真がくすんだ原因です。

---

### ファイルに入ったプロファイル

JPEG では、プロファイルはアプリケーションマーカーの APP2 に入ります。マーカーは JPEG のファイルを区切る 2 バイトの目印で、APP2 は 0xFF 0xE2 です。マーカーと、それに続く 2 バイトの長さと中身をまとめてセグメントと呼びます。Adobe RGB の写真から、APP2 の先頭をバイト列のまま示します。

{{< figure src="images/app2.webp" alt="JPEG の APP2 セグメントの先頭のバイト列と意味の表。0 バイト目の ff e2 が APP2 のマーカー、2 バイト目の 02 40 が長さ 576 バイト、4 バイト目からの 12 バイトが ICC_PROFILE と 0、16 バイト目の 01 01 が 1 番目のセグメントで全部で 1 個、18 バイト目の 00 00 02 30 がプロファイルの大きさ 560 バイト、22 バイト目の ADBE が優先する変換モジュールの種類、30 バイト目の mntr が種類でディスプレイ用、34 バイト目の RGB が画素の色空間、38 バイト目の XYZ が中継に使う色空間、54 バイト目の acsp が ICC プロファイルの目印" caption="Adobe RGB の写真に入っている APP2 セグメントの先頭（何バイト目はセグメントの先頭から数えた）" align="center" >}}

APP2 は先頭に `ICC_PROFILE` という文字列を置き、その後に何番目のセグメントか、全部で何個かを 1 バイトずつ書きます。1 つのセグメントは 64 KB 足らずしか入らないので、大きなプロファイルは複数の APP2 に分けて入れます。

書き方は ICC の技術文書 [Embedding ICC profiles in image files](https://www.color.org/technotes/ICC-Technote-ProfileEmbedding.pdf) が定めています。

その後の 560 バイトがプロファイルそのもので、先頭の 128 バイトのヘッダーに大きさ・種類・色空間・PCS が並び、プロファイルの先頭から 36 バイト目に目印の `acsp` があります。プロファイルはセグメントの 18 バイト目から始まり、図はセグメントの先頭から数えているので、`acsp` は 18＋36＝54 バイト目に見えます。原色や白の色、トーンカーブはヘッダーに続くタグに入っています。

形式ごとの入れ場所は次の通りです。

| 形式 | 入れる場所 |
|---|---|
| JPEG | APP2 セグメント。先頭に `ICC_PROFILE` |
| PNG | `iCCP` チャンク（zlib で圧縮） |
| WebP | 拡張形式の `ICCP` チャンク |
| AVIF | `colr` ボックス（box） |

PNG・WebP・AVIF の詳しい構造はそれぞれ [PNG の仕様](https://www.w3.org/TR/png-3/)、[RFC 9649](https://www.rfc-editor.org/rfc/rfc9649)、[AVIF の仕様](https://aomediacodec.github.io/av1-avif/) にあります。チャンクとボックスは、PNG・WebP・AVIF のファイルを区切る単位で、JPEG のセグメントに当たります。PNG には sRGB であることだけを示す `sRGB` チャンクもあります。WebP は `VP8X` チャンクのフラグでプロファイルの有無を示します。AVIF の `colr` ボックスには ICC プロファイルか、色空間の番号（`nclx`）が入ります。`nclx` は、プロファイルを埋め込む代わりに、原色やトーンカーブを規格で決まった番号で示す書き方です。

プロファイルの大きさは数百バイトから数 KB です。Wikimedia Commons や Unsplash などで公開されている JPEG 132 枚を数えると、プロファイルは 456〜9,044 バイトでした。111 枚にプロファイルがあり、そのうち sRGB 以外は Adobe RGB の 12 枚、Display P3・ProPhoto RGB などの 3 枚です。プロファイルの無い 21 枚は sRGB とみなして表示されます。

---

### プロファイルを外した時の色

Chrome が実際にプロファイルを使って表示するかを確かめました。Adobe RGB のプロファイルが付いた JPEG、そのプロファイルを外した JPEG、sRGB に変換した JPEG の 3 つを `img` 要素で 1 枚ずつ表示して画面を撮りました。Chrome の `--force-color-profile=srgb` で、画面を sRGB のディスプレイとして扱わせています。

撮った画面は、2 通りの画素と比べました。1 つはファイルのプロファイルに従って sRGB に変換した画素で、Chrome がプロファイルを使って表示すれば、画面はこれと一致します。もう 1 つはファイルに入った数値そのもので、プロファイルを使わずに表示すれば、画面はこれと一致します。プロファイルの無いファイルでは、2 つは同じ画素になります。

| ファイル | プロファイルに従った画素との差 | ファイルに入った数値との差 |
|---|---|---|
| Adobe RGB のプロファイル付き | 0.04 | 8.01 |
| プロファイルを外したもの | 0.00 | 0.00 |
| sRGB に変換したもの | 0.00 | 0.00 |

この表の差だけは ΔE00 ではなく、撮った画面と比べた画素で R・G・B の値（0〜255）がどれだけ違うかの平均です。Chrome は、プロファイルがあればそれに従って変換し、無ければ数値をそのまま sRGB として出しました。色を定める CSS の仕様 [CSS Color Module Level 4](https://www.w3.org/TR/css-color-4/#untagged) も、プロファイルの無い画像を sRGB として扱うと定めています。

<br>

次に、プロファイルを外すと色がどれくらい変わるかを写真ごとに測りました。写真が本来持つ色は、埋め込まれたプロファイルで画素を CIE Lab に直して求めます。プロファイルを外した場合は、同じ数値を sRGB として Lab に直し、本来の色との ΔE00 を画素ごとに求めて平均しました。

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

`icc_import` はプロファイルで画素を Lab に直す関数で、`icc_transform` は、指定したプロファイルの数値に画素を変換する関数です。`dE00` が画素ごとの ΔE00 を返します。結果は次の通りです。

{{< figure src="images/strip.webp" alt="7 枚の写真ごとに、写真が本来持つ色との色差（ΔE00 の平均）を横棒で比べた図。赤がプロファイルを外した場合、青が sRGB に変換した場合。カンナの花（sRGB）はどちらも 0.01。秋の人物（Display P3）は外すと 2.22、変換すると 0.19。グランドキャニオン（Adobe RGB）は 2.85 と 0.28、山と青空（Adobe RGB）は 3.40 と 0.29、夕方の釣り（Adobe RGB）は 3.77 と 0.48、青緑の空と人物（Adobe RGB）は 5.46 と 1.93、夕方の港（ProPhoto RGB）は 9.54 と 0.53" caption="プロファイルを外した場合と sRGB に変換した場合の色差（写真ごとの平均）" align="center" >}}

sRGB のプロファイルが付いた写真は、外しても色差が 0.01 で、変わりません。外して sRGB とみなされても、元から sRGB だからです。Adobe RGB の写真は 2.85〜5.46、ProPhoto RGB の写真は 9.54 でした。つまり、色空間の範囲が sRGB から離れるほど、外した時のずれが大きくなります。同じ Adobe RGB でも差に幅があるのは、写真に鮮やかな色がどれだけあるかが違うからで、鮮やかな色ほど大きくずれます。

意外だったのは Display P3 の写真です。この写真では、sRGB に変換して色差が 1 を超えて動く画素が、約 295 万画素のうち 48 画素しかありません。つまり、この写真の色はほぼ全て sRGB の範囲に収まります。sRGB に変換した場合の色差も平均で 0.19 でした。0 にならないのは、変換した結果を 0〜255 の整数に丸めるからで、16 ビットで変換すると 0.04 になります。それでも、プロファイルを外すと 2.22 ずれます。

sRGB の範囲に収まる色でも、Display P3 の数値と sRGB の数値は違うからです。並べると、外した方は肌と服の赤みが弱く見えます。

{{< figure src="images/pairs.webp" alt="2 枚の写真について、左にプロファイルに従って表示したもの、右にプロファイルを外して表示したものとして並べた図。上の写真は Display P3 の秋の人物の写真で、右は肌と橙色の服の赤みがわずかに弱い。下の写真は Adobe RGB の青緑の空を背景にした人物の写真で、右は空の青緑がくすんだ灰色がかった青緑になっている" caption="Display P3 と Adobe RGB の写真で、プロファイルを外した場合の見え方（写真は Unsplash License の作品を切り抜き・縮小）" align="center" >}}

---

### プロファイルが外れる処理

プロファイルは画素とは別の場所に入っているメタデータです。そのため、画素だけを扱うライブラリや、メタデータを消す処理を通ると外れます。

よく使うライブラリとツールで、Adobe RGB の「山と青空」の写真を縮小して保存しました。保存したファイルについて、残ったプロファイルと、表示した色が写真の本来持つ色からどれだけずれるかを調べました。色差は、縮小と [JPEG の圧縮](/notes/image-processing/chroma-subsampling/)で生じる細かい差を除くため、元の写真と保存した結果は、どちらも幅 64 画素まで縮めてから比べています。そのため、写真ごとの図の 3.40 とは少し違う値になります。

縮小は、Pillow が `thumbnail`、OpenCV が `resize`、libvips が `thumbnail`、ImageMagick が `-resize` です。縮小の方式による違いは [Image Resampling](/notes/image-processing/image-resampling/) のノートで扱ったので、ここではプロファイルだけを見ます。

| 処理 | 残ったプロファイル（色差） |
|---|---|
| Pillow の `save`（JPEG） | なし（3.29） |
| Pillow の `save`（WebP） | なし（3.33） |
| Pillow の `save`（PNG） | Adobe RGB（0.38） |
| Pillow の `save`（AVIF） | Adobe RGB（0.93） |
| Pillow の `save`（JPEG、`icc_profile` を渡す） | Adobe RGB（0.52） |
| Pillow の `ImageCms` で sRGB に変換 → `save` | なし（0.53） |
| OpenCV の `imwrite`（JPEG） | なし（3.29） |
| libvips の保存（既定） | Adobe RGB（0.44） |
| libvips の保存（`keep=none`） | なし（3.27） |
| ImageMagick の `-resize`・`-thumbnail` | Adobe RGB（0.49） |
| ImageMagick の `-strip` | なし（3.29） |
| ImageMagick の `-profile sRGB -strip` | なし（0.49） |
| ExifTool の `-all=`（縮小しない） | なし（3.28） |
| ExifTool の `-all= --icc_profile:all`（縮小しない） | Adobe RGB（0.00） |

sRGB に変換せずにプロファイルが外れた行は、どれも色差が 3.3 前後で、外した写真の色に揃います。プロファイルを残すか、sRGB に変換してから外した行は、0.5 前後です。この中の幅は保存方法による違いで、縮小も保存のし直しもしない ExifTool は 0.00、可逆圧縮の PNG は 0.38、非可逆圧縮の JPEG と AVIF は 0.44〜0.93 でした。

Pillow は同じ `save` でも形式によって振る舞いが違います。読み込んだ画像の `info` にプロファイルが入っていても、書き出すかどうかは保存の処理が決めます。Pillow 13.0.0 のソースではプロファイルを次の場所から取っていました。

| 保存する形式 | プロファイルを取る場所 | `icc_profile` を渡さない時 |
|---|---|---|
| JPEG・WebP | `save` に渡した `icc_profile` だけ | 書き出さない |
| PNG・AVIF | `icc_profile`、無ければ画像の `info` | 読み込んだプロファイルを書き出す |

OpenCV の `imread` はプロファイルを使わずに数値だけを読み込み、`imwrite` はプロファイルを書きません。

ExifTool の `-all=` は、位置情報などを消す時によく使うオプションですが、Exif だけでなく ICC プロファイルも消します。ImageMagick の `-strip` も同じです。[EXIF Orientation](/notes/image-processing/exif-orientation/) のノートで扱った向きのタグと同じく、メタデータを消す処理を通すと、色の情報も一緒に消えます。

ImageMagick の[文書](https://imagemagick.org/command-line-options/#thumbnail)は、`-thumbnail` がカラープロファイルも消すと書いています。ただし、実験に使った 7.1.2-18 では Adobe RGB のプロファイルが残りました。バージョンによって違う可能性があるので、使うバージョンで確かめてください。

自作の画像変換ツール [truss](https://github.com/nao1215/truss) でも、v0.20.0 より前は、画像を最適化するコマンドが既定のモードで色域の広い写真のプロファイルを何も知らせずに外し、色の変わった画像を出力していました。

---

### プロファイルを残すか、sRGB に変換するか

プロファイルを外さない方法は 2 つあります。プロファイルを残したまま保存するか、画素を sRGB に変換してから保存するかです。外すだけの場合と並べると、画素の数値・プロファイル・表示される色は次のように変わります。

```mermaid
flowchart LR
    A["Adobe RGB の写真<br>数値とプロファイル"] --> B["プロファイルを残す<br>数値: そのまま<br>プロファイル: Adobe RGB"]
    A --> C["プロファイルを外すだけ<br>数値: そのまま<br>プロファイル: なし"]
    A --> D["sRGB に変換してプロファイルを外す<br>数値: sRGB の数値<br>プロファイル: なし"]
    B --> E["本来の色<br>広い色域の画面では<br>sRGB の外の色も出る"]
    C --> F["sRGB とみなされ<br>色がくすむ"]
    D --> G["sRGB で表せる範囲で<br>本来の色"]
```

sRGB に変換すると、sRGB で表せない色は sRGB で表せる一番近い端の色に寄せられます。それでも、写真ごとに色差を比べた図の青い棒の通り、失う色はわずかでした。変換で色差が 1 を超えて動く画素が 7% ある夕方の釣りでも 0.48 で、そうした画素が 72% ある青緑の空と人物でも 1.93 です。

1 という境目は JPEG の圧縮や丸めで生じる小さな差を数えないために置いています。sRGB の外にあっても、端に寄せた時に 1 未満しか動かない画素は数えていません。青緑の空と人物では空の青緑のほとんどが sRGB の外にあり、空の色は 2〜3 動きます。並べてわずかに分かる程度のずれが、空の全体に起きます。

{{< figure src="images/convert.webp" alt="左は青緑の空を背景にした人物の写真を sRGB に変換したもの。右は画素ごとに、変換で色がどれだけ動いたかを ΔE00 の濃さで示した図で、空の部分は 2〜3 の赤で一面に塗られ、人物と雲はほぼ白で動いていない。変換で ΔE00 が 1 を超えた画素は 72%" caption="Adobe RGB の写真を sRGB に変換した時に、色が動いた画素" align="center" >}}

<br>

変換した後はプロファイルを外しても色は変わりません。変換した画像は sRGB の数値なので、外して sRGB とみなされても同じ色になります。実験でも、変換してから外した場合の色差は 7 枚とも変換しただけの場合と同じでした。

<br>

どちらを選ぶかは表示する画面と容量で決まります。

sRGB で表せない色は Display P3 などの広い色域を表示できるディスプレイでしか見えません。sRGB の範囲しか表示できないディスプレイでは、プロファイルを残しても、表示する時に sRGB の範囲に収められます。広い色域のディスプレイで写真の色をそのまま見せたい原寸の画像は、プロファイルを残す方が向いています。

サムネイルのように小さいサイズで大量に配信する画像は、sRGB に変換してプロファイルを外す方が向いています。Adobe RGB のプロファイルは 560 バイトで、480 画素に縮小した JPEG（約 30 KB）の 2% ほどです。カメラが付ける sRGB のプロファイルには約 9 KB のものもあり、数 KB のアイコンでは画素より大きくなります。

2011 年に技術者向けのニュース共有サイト Hacker News で 107 points（投票の数）を集めた投稿「[A 106 kilobyte color profile for a 3 kilobyte image file](https://bbot.org/blog/archives/2011/11/05/shooting_yourself_in_the_foot_with_great_verve_and_accuracy/)」は、画像データが 3 KB ほどの PNG に、106 KB の sRGB プロファイルが入っていた話です。

Pillow で縮小して sRGB に変換するコードは次の通りです。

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

写真を縮小する処理では、処理の全体で、プロファイルを残すか、sRGB に変換するかを 1 つに決めます。決めた後は色域の広い写真を 1 枚用意して、アップロードから表示までを通して試します。

- 受け付ける写真のプロファイルを `exiftool -ICC_Profile:ProfileDescription` などで確かめる
- sRGB に変換するなら、縮小の直後に変換し、その後でメタデータを消す
- Pillow の JPEG・WebP の保存では、プロファイルを残すなら `icc_profile` を渡す
- メタデータを消すオプション（`-all=`、`-strip`、`keep=none`）がプロファイルも消すことを覚えておく
- 保存する形式ごとに、プロファイルが残るかを同じ写真で確かめる

実験のコードは [lab](https://github.com/nao1215/debimate/tree/main/content/notes/image-processing/color-profile/lab) にあります。
