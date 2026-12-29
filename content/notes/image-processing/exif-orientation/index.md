---
title: "EXIF Orientation - 向きのタグを読まないソフトウェアでは写真が横を向く"
date: 2026-12-06
draft: false
series: ["技術ノート", "Image Processing"]
tags: ["image-processing", "exif", "metadata", "python"]
weight: 30
wrapTables: true
topics: ["Metadata"]
---

スマートフォンを縦に構えて撮った写真を Web アプリにアップロードすると、ブラウザでは縦に見えるのに、サーバーで作ったサムネイルだけが横を向くことがあります。画像認識のモデルに写真を渡す処理でも、同じ原因で、横向きの画素のまま学習・推論することがあります。

原因は、カメラが画素を回さずに保存することがある点です。カメラによっては、画素を横長のまま並べ、正しい向きをメタデータの 1 項目に書きます。[Exif](https://www.cipa.jp/e/std/std-sec.html)（Exchangeable image file format）は、撮影日時や位置情報、カメラの機種などのメタデータを記録する規格の 1 つです。Exif の項目はタグと呼ばれ、向きを表すタグを Orientation と呼びます。画素だけを見るソフトウェアと、Orientation に従って回すソフトウェアでは、同じファイルが違う向きに見えます。

縦長に切り抜いたフクロウの写真を反時計回りに 90° 回して横長の画素にし、Orientation に「時計回りに 90° 回して表示する」を表す 6 を書いた JPEG を作りました。カメラを縦に構えて撮影し、画素を回さずに保存した場合を再現したファイルで、画素は 1200×900 の横長です。このファイルを 5 通りで読み込み・保存しました。保存したファイルは、Orientation に従って向きを直してから並べています。

{{< figure src="images/cover.webp" alt="同じ JPEG を 5 通りで表示した結果。Chrome の img 要素はタグに従って回し、杭の上に立つフクロウが正しい向きで見える。Pillow の Image.open で読んだ画素と、Pillow で縮小して保存したサムネイルと、exiftool でメタデータを全て消したファイルは、反時計回りに 90° 回転していて、フクロウの頭が左にある。回した後に元の Exif を付けて保存したファイルは、時計回りに 90° 回転していて、頭が右にある" caption="Orientation が 6 の JPEG を 5 通りで表示した結果（写真は Charles J. Sharp による CC BY-SA 4.0 の作品を切り抜き・縮小）" align="center" >}}

ブラウザは Orientation に従って回すので、正しい向きで見えます。Python の画像ライブラリ [Pillow](https://pillow.readthedocs.io/) で読み込んだ画素はそのままでは横向きで、縮小して保存するとタグが消え、横向きのサムネイルができます。メタデータを編集するツールの [ExifTool](https://exiftool.org/) でメタデータを全て消したファイルも、横向きになります。画素を回した後に元のメタデータを付け直すと、Orientation 6 に従ってもう一度時計回りに 90° 回され、フクロウの頭が右を向きます。

<br>

本記事では、写真をアップロード・縮小・表示する処理を作ろうとしている人と、横を向いた画像に出会った人に向けて、次の疑問に答えます。

- Orientation の 8 つの値はそれぞれ何を表すのか。
- よく使うライブラリは読み込む時に向きを直すのか。
- 縮小して保存すると、なぜ横を向いたり、2 回回ったりするのか。
- 向きはファイルのどこに書いてあり、JPEG 以外の形式ではどう扱われるのか。
- ブラウザはいつ向きを使うのか。

写真は Charles J. Sharp が CC BY-SA 4.0 で公開している [Wikimedia Commons の写真](https://commons.wikimedia.org/wiki/File:Southern_burrowing_owl_(Athene_cunicularia_cunicularia)_Colonia.jpg)です。使ったソフトウェアのバージョンは [lab](https://github.com/nao1215/debimate/tree/main/content/notes/image-processing/exif-orientation/lab) の README に書きました。

---

### 画素とタグ

カメラは、画素を回して保存することも、画素を回さずに向きを Orientation に書くこともあります。Android の [CaptureRequest.JPEG_ORIENTATION](https://developer.android.com/reference/android/hardware/camera2/CaptureRequest#JPEG_ORIENTATION) の文書には、カメラは向きを JPEG の Exif に書くか、画素を回すかのどちらかを選ぶと書いてあります。ImageMagick の [-auto-orient](https://imagemagick.org/command-line-options/#auto-orient) の説明によると、Orientation は多くの場合、デジタルカメラの重力センサーを使って書かれます。

{{< figure src="images/stored.webp" alt="左はファイルに入っている 1200×900 の画素で、フクロウは反時計回りに 90° 回転していて、頭が左にある。真ん中の箱は Exif の Orientation が 6 であることを示し、右向きの矢印に「時計回りに 90° 回して表示する」と添えてある。右は表示した結果の 900×1200 で、フクロウが杭の上に正しい向きで立つ" caption="画素は横長のまま保存し、表示する時に Orientation に従って回す" align="center" width="680" >}}

画素を回さずに保存したファイルでは、画像を回す役割は、表示するソフトウェアに任されます。

Orientation の値は 1〜8 の 8 つです。値ごとの意味は Exif の規格と、ExifTool が公開している[タグ一覧](https://exiftool.org/TagNames/EXIF.html)で読めます。値ごとに、ファイルに入っている画素を並べました。各画像は補正する前の画素で、下の文字は表示する時に掛ける変換です。どの値のファイルも、変換を掛けると正しい向きのフクロウになります。

{{< figure src="images/eight.webp" alt="Orientation の値 1 から 8 ごとに、ファイルに入っている画素を並べた 8 枚。1 は正しい向き、2 は左右反転、3 は逆さま、4 は上下反転。5 から 8 は横長で、5 と 7 は 90° 回転して左右も反転、6 は反時計回りに 90° 回転、8 は時計回りに 90° 回転。各画像の下に、表示する時に掛ける変換が書いてある" caption="Orientation の値ごとに、ファイルに入っている画素と、表示する時に掛ける変換" align="center" width="700" >}}

縦に構えて撮った写真を横長の画素のまま保存する場合は、90° の回転を表す 6 か 8 が使われます。2・4・5・7 は反転を含み、鏡に映した向きになります。lab では 8 つの値の JPEG を作り、Pillow と libvips の両方で、向きを直すと 8 つとも正しい向きに戻ることを確かめました。

5〜8 では、表示する時に縦と横の長さが入れ替わります。画像の幅と高さを先に読んで縮小後の大きさを決めるコードは、この入れ替わりを見落としやすいです。

---

### 読み込む時に向きを直すか

ライブラリが画像を読み込む時に、Orientation に従って画素を回すかどうかは、ライブラリごとに違います。Orientation が 6 の JPEG（画素は 1200×900）を Pillow・[OpenCV](https://opencv.org/)・[libvips](https://www.libvips.org/) で読み込み、返ってきた画素の向きを比べました。

| ライブラリ | 読み込み方 | 返る画素 |
|---|---|---|
| Pillow | `Image.open` | 1200×900、横向き |
| Pillow | `ImageOps.exif_transpose` を通す | 900×1200、正しい向き |
| OpenCV | `cv2.imread` | 900×1200、正しい向き |
| OpenCV | `IMREAD_IGNORE_ORIENTATION` を付ける | 1200×900、横向き |
| libvips | `new_from_file` | 1200×900、横向き |
| libvips | `autorot` を通す | 900×1200、正しい向き |

この JPEG を Pillow の `Image.open` と libvips の `new_from_file` で読み込むと、画素は横向きのままでした。OpenCV の `imread` は、[ヘッダーの説明](https://github.com/opencv/opencv/blob/4.x/modules/imgcodecs/include/opencv2/imgcodecs.hpp)にある通り、何も指定しなければ回します。同じ写真でも、Pillow で読み込むか OpenCV で読み込むかで、モデルに渡る画像の向きが変わります。

Pillow では、[`ImageOps.exif_transpose`](https://pillow.readthedocs.io/en/stable/reference/ImageOps.html#PIL.ImageOps.exif_transpose) で画素を回します。この関数は回した後に Orientation を消すので、回した画像を保存しても、もう一度回されることはありません。実験の JPEG を作るところから、サムネイルを保存するところまでのコードです。

```python
from PIL import Image, ImageOps

# 実験の入力を作る。縦長の写真を反時計回りに 90° 回し、Orientation 6 を書く
upright = Image.open("upright.png")  # 900x1200 の正しい向きの写真
exif = Image.Exif()
exif[0x0112] = 6  # Orientation のタグ番号は 0x0112
upright.transpose(Image.Transpose.ROTATE_90).save("owl_o6.jpg", quality=90, exif=exif)

img = Image.open("owl_o6.jpg")
print(img.size, img.getexif().get(0x0112))  # (1200, 900) 6

up = ImageOps.exif_transpose(img)  # 画素を回し、Orientation を消す
print(up.size, up.getexif().get(0x0112))  # (900, 1200) None

up.thumbnail((256, 256))
up.save("thumb.jpg")  # 192x256 の正しい向きのサムネイル
```

---

### 書き出す時に向きを間違う箇所

向きを補正する前に Orientation が消えると、必要な補正が失われます。補正した後に古い Orientation を付け直すと、同じ補正が重ねて掛かります。Pillow で縮小して保存する流れで、サムネイルを作る処理のどこでタグが消えるかを並べました。

```mermaid
flowchart LR
  A["元のファイル<br>画素は横<br>Orientation 6"] --> B["Image.open<br>画素は横のまま"]
  B --> C["thumbnail<br>横のまま縮める"]
  C --> D["save<br>Exif を書かない"]
  D --> E["サムネイル<br>画素は横<br>Orientation なし"]
  E --> F["表示するソフトウェア<br>回さずに表示<br>（横を向く）"]
```

Pillow の `save` は `exif` 引数を渡さない限り Exif を書きません。Orientation が消えたので、どのソフトウェアも回さずに表示します。メタデータを全て消す処理も同じで、ImageMagick の `-strip` や、ExifTool の `-all=` で消したファイルは、横を向きました。写真の位置情報を消すつもりでメタデータを丸ごと消すと、向きも一緒に消えます。この 2 つは、写真の色を決める[カラープロファイル](/notes/image-processing/color-profile/)も消します。

<br>

反対に、画素を回した後に元のメタデータを付け直すと、2 回回ります。撮影日時やカメラの情報を残そうとして、読み込んだ時の Exif をそのまま保存に渡すと起きます。読み込んだ時の `img.info["exif"]`（回す前の Exif を収めたバイト列）を付けて、`exif_transpose` で回した画像を保存しました。

{{< figure src="images/double.webp" alt="4 つの手順を矢印でつないだ図。1 はファイルで、画素は横、Orientation 6。2 は exif_transpose で画素を回して正しい向きになり、Orientation なし。3 は save に元の info を渡して保存し、画素は正しい向きのまま、Orientation 6 が戻る。4 はタグに従って直した結果で、もう 90° 回り、フクロウは時計回りに 90° 回転していて、頭が右にある" caption="回した画素に、回す前の Orientation を付けて保存すると 2 回回る" align="center" width="760" >}}

画素は正しい向きなのに、Orientation には回す前の 6 が残っています。タグに従ってもう一度時計回りに 90° 回され、フクロウの頭が右を向きます。撮影日時などを残したい時は、`save(exif=up.getexif())` のように、回した後の画像から取った Exif を渡します。回した後の Exif には Orientation が入らないので、正しい向きのままでした。

縮小した後にタグをどう扱うかは、ツールごとに違います。lab で各ツールに縮小させ、保存したファイルを Pillow で開いて Orientation に従って直した向きは、次の通りです。

| 処理 | 保存したファイル | Orientation に従って直した向き |
|---|---|---|
| Pillow の `thumbnail` → `save` | 画素は横、Orientation なし | 横を向く |
| Pillow の `thumbnail` → `save(exif=元の Exif)` | 画素は横、Orientation 6 | 正しい向き |
| libvips の `thumbnail` | 画素を回す、Orientation 1 | 正しい向き |
| ImageMagick の `-resize 25%` | 画素は横、Orientation 6 | 正しい向き |
| ImageMagick の `-auto-orient -strip -resize 25%` | 画素を回す、Orientation なし | 正しい向き |

libvips の [thumbnail](https://www.libvips.org/API/current/ctor.Image.thumbnail.html) はデフォルトで Orientation に従って画素を回し、Orientation を 1（そのまま）にして書きました。ImageMagick の `-resize` は画素を回さず Orientation を残すので、タグに従うソフトウェアでは正しく見えます。

正しく見える 4 つのうち、画素そのものが正しい向きなのは libvips と `-auto-orient` だけです。タグを残しただけのファイルは、後でタグを見ないソフトウェアに渡すと、また横を向きます。

---

### 向きを書く場所

JPEG のファイルは、FF で始まる 2 バイトの目印（マーカー）で区切った区画の並びです。Exif は APP1 と呼ばれる区画に入り、その中の IFD（Image File Directory）という一覧に、タグ番号・値の型・個数・値を 12 バイトにまとめたエントリが並びます。Orientation のタグ番号は 0x0112 です。実験に使った JPEG の先頭 60 バイトを意味の区切りごとに並べると、次の図になります。

{{< figure src="images/bytes.webp" alt="JPEG の先頭 60 バイトを意味の区切りごとに 1 行ずつ並べた図。0 バイト目の FF D8 は画像の始まり、2 バイト目からは APP0、20 バイト目の FF E1 00 22 は APP1 の始まりと長さ、24 バイト目は Exif の文字と 0 が 2 つ、30 バイト目はバイト順 MM と 42、34 バイト目は最初の IFD の位置、38 バイト目はエントリの数 1。40 バイト目から 12 バイトは色を付けて強調してあり、タグ番号 01 12、値の型 00 03、値の個数 00 00 00 01、値 00 06 00 00。52 バイト目は次の IFD が無いこと、56 バイト目の FF DB は量子化テーブル（DQT）で、この後、ほかのテーブルを挟んで画像の符号化データが続く" caption="実験に使った JPEG の先頭 60 バイト（色を付けた 12 バイトが Orientation のエントリ）" align="center" width="760" >}}

色を付けた 12 バイトが Orientation のエントリで、値 6 が入っています。Orientation を書き換えるだけなら、JPEG の画像データを変えずに表示の向きを変えられます。このファイルでは、値を格納した 2 バイトが `00 06` です。

Exif の中身は TIFF という画像形式と同じ並び方で、図の 4D 4D 00 2A は TIFF ファイルの先頭と同じです。Exif は JPEG 以外の形式にも入れられます。PNG のファイルは、種類の名前が付いたチャンクの並びで、Exif は eXIf というチャンクに入ります。WebP では EXIF チャンクに入れます。TIFF ファイルは Orientation を IFD に直接持ちます。

AVIF のファイルは箱（box）と呼ぶ単位の並びで、向きは Exif ではなく irot（回転）と imir（反転）という箱で持ちます。

| 形式 | 向きを入れる場所 | 中身 |
|---|---|---|
| JPEG | APP1 の区画 | Exif の IFD にある Orientation |
| PNG | eXIf チャンク | Exif の IFD にある Orientation |
| WebP | EXIF チャンク | Exif の IFD にある Orientation |
| TIFF | ファイルの IFD | Orientation |
| AVIF | irot・imir の箱 | 回転の角度と反転の向き |

それぞれの形式で、画素を 1200×900 のまま、時計回りに 90° と記録したファイルを作りました。Pillow で AVIF に Orientation 6 を渡して保存すると、irot に反時計回りの 270°（時計回りの 90° と同じ）が書かれました。Pillow は `exif_transpose`、OpenCV は `imread`、libvips は `autorot`、ImageMagick は `-auto-orient` で向きを直して読み込み、Chrome は img 要素で表示した結果です。

| 形式 | Pillow | OpenCV | libvips | ImageMagick | Chrome |
|---|---|---|---|---|---|
| JPEG | 正しい | 正しい | 正しい | 正しい | 正しい |
| PNG | 正しい | 正しい | 正しい | 正しい | 正しい |
| WebP | 正しい | 横向き | 正しい | 正しい | 横向き |
| AVIF | 正しい | 横向き | 正しい | 正しい | 正しい |
| TIFF | 正しい | 読み込めない | 正しい | 正しい | 対象外 |

Pillow は AVIF を読み込む時に、irot・imir を Exif の Orientation として扱える形に直すので、AVIF にも同じ `exif_transpose` が使えます。Chrome は TIFF を表示できないので、対象外にしました。

WebP では Chrome も OpenCV も向きを使いませんでした。Chrome の結果は EXIF チャンクを画像データの前へ移しても変わりません。[WebP の仕様（RFC 9649）](https://www.rfc-editor.org/rfc/rfc9649.html#section-2.7.1.5)は Exif の入れ方を決めていますが、向きを表示に使うかどうかは決めていません。

OpenCV 4.12.0 は Orientation が 6 の TIFF を読み込めず、`IMREAD_IGNORE_ORIENTATION` を付けても失敗しました。OpenCV の [Issue #30635](https://github.com/opencv/opencv/issues/30635) によると、縦横が入れ替わる 5〜8 の TIFF で起き、4.11 から入った退行で、2026-12-06 時点で直っていません。正方形の画像では起きません。

自作の画像変換ツール [truss](https://github.com/nao1215/truss) でも、JPEG の向きは直るのに、PNG・WebP・TIFF に付けた向きは無視して、横向きのまま変換していたことがありました（今は直してあります）。JPEG だけで確かめると、ほかの形式の向きは試されないまま残ります。

---

### ブラウザでの表示

Chrome は img 要素の画像を Orientation に従って回して表示しました。CSS の [image-orientation](https://www.w3.org/TR/css-images-3/#the-image-orientation) プロパティの初期値が、メタデータの向きに従う `from-image` だからです。

`image-orientation: none` を指定すると回さなくなりますが、効かない画像があります。ページと画像の配信元（オリジン）が違う時です。lab では最初に HTML と画像を file:// で開いて撮り、実験した Chrome では、この画像がページと同じオリジンとして扱われず、`none` を指定しても回して表示されました。ローカルの HTTP サーバーから、ページと同じオリジンで配ると、横向きで表示されました。

{{< figure src="images/browser.webp" alt="Chrome で Orientation が 6 の画像を表示した 3 枚。1 枚目はデフォルトの from-image で、同じオリジンの画像を回して正しい向きで表示。2 枚目は image-orientation: none を指定し、同じオリジンの画像を回さずに横向きで表示。3 枚目は none を指定しても、file:// で開いた別オリジン扱いの画像は回して表示" caption="Chrome 158 で Orientation が 6 の画像を表示した結果" align="center" width="760" >}}

別オリジンの画像を回すかどうかをページから変えられると、ページのスクリプトが、別オリジンから来た画像の情報を知ることができてしまいます。正方形でない画像なら、`from-image` と `none` で表示した幅と高さを比べると、縦横を入れ替える向きのタグがあるかを推測できます。

```mermaid
flowchart LR
  A["別オリジンの画像を<br>from-image で表示して<br>幅と高さを測る"] --> C["2 つの幅と高さを比べる"]
  B["同じ画像を<br>none で表示して<br>幅と高さを測る"] --> C
  C --> D["入れ替わっていれば<br>縦横を入れ替える<br>向きのタグがある"]
```

別オリジンから読み込んだ中身をスクリプトから読めないようにする決まり（同一オリジンポリシー）に反するので、この問題は CSS の作業部会で[議論](https://github.com/w3c/csswg-drafts/issues/5165)されました。CORS（Cross-Origin Resource Sharing）は、別オリジンからの読み込みをサーバーのレスポンスヘッダーで許可する仕組みです。

ブラウザの共通テスト [Web Platform Tests](https://github.com/web-platform-tests/wpt/blob/master/css/css-images/image-orientation/image-orientation-none-cross-origin.html) では、別オリジンの画像を CORS を使わずに読み込んだ場合は `none` を無視して回し、`crossorigin` 属性を付けて CORS で許可された画像には `none` を効かせることを求めています。

<br>

CSS Images 3 の [Image Metadata](https://www.w3.org/TR/css-images-3/#url-metadata) の節では、画像データより後段にある向きのメタデータは無視するのが望ましいとされています。JPEG では、バイト列の図のように、APP1 が画像の符号化データより前にあります。[PNG の仕様](https://www.w3.org/TR/png-3/#5ChunkOrdering)も、eXIf を画像データの IDAT チャンクより前に置くと決めています。

仕様に反する並びで比べるため、eXIf を IDAT の後段へ移した PNG も作りました。図の IHDR は幅と高さ、iCCP はカラープロファイル、IEND はファイルの終わりを表すチャンクです。

{{< figure src="images/chunks.webp" alt="PNG のチャンクを先頭から順に並べた 2 行。上の行は IHDR、iCCP、eXIf、IDAT、IEND の順で、IDAT の手前の赤い線（画像データの開始位置）より前に eXIf があり、Chrome は回して表示した。下の行は IHDR、iCCP、IDAT、eXIf、IEND の順で、赤い線より後段に eXIf があり、Chrome は回さずに横向きで表示した" caption="eXIf の位置と、Chrome での表示" align="center" width="760" >}}

eXIf を IDAT の後段へ移した PNG を Chrome は回さず、横向きで表示しました。

---

### 縮小する前に確かめること

写真を縮小する処理では、保存する画素を正しい向きに揃え、Orientation を消すか 1 にして書き出します。そうしておけば、タグを読むソフトウェアと読まないソフトウェアで向きが変わりません。

- Orientation が 6 の JPEG で、アップロードからサムネイル表示までを通して試す
- 読み込んだ直後に、Pillow なら `ImageOps.exif_transpose`、libvips なら `autorot` で画素を回す
- メタデータを消す処理は向きを直した後に置く
- 回した画像に、回す前の Exif を付け直さない
- JPEG 以外も受け付けるなら、形式ごとに向きのタグを付けた画像で確かめる
- WebP で配るなら、向きのタグを読まないソフトウェアでも正しく見えるよう、画素を回してから書き出す
- PNG に向きを残すなら、eXIf が IDAT より前にあるかを確かめる
- `image-orientation: none` は、CORS で許可していない別オリジンの画像に効かない
