---
title: "EXIF Orientation - 写真の向きは画素ではなくタグで伝わる"
date: 2026-12-06
draft: false
series: ["技術ノート", "Image Processing"]
tags: ["image-processing", "exif", "metadata", "python"]
weight: 30
wrapTables: true
topics: ["Metadata"]
---

スマートフォンを縦に構えて撮った写真を Web アプリにアップロードすると、ブラウザでは縦に見えるのに、サーバーで作ったサムネイルだけが横を向くことがあります。画像認識のモデルに写真を渡したら、横向きの写真で学習・推論していた、という話も同じ原因です。

2019 年に、技術者向けのニュース共有サイト Hacker News で 599 points（投票の数）を集めた投稿「[A dumb reason computer vision apps aren’t working: Exif Orientation](https://medium.com/@ageitgey/the-dumb-reason-your-fancy-computer-vision-app-isnt-working-exif-orientation-73166c7d39da)」は、この話を扱っています。

原因は、カメラが画素を回さずに保存することがある点です。カメラによっては、画素を撮像素子の向きのまま横長に並べ、正しい向きをメタデータの 1 項目に書きます。メタデータは撮影日時や位置情報、カメラの機種なども入る付加情報で、規格は [Exif](https://www.cipa.jp/e/std/std-sec.html)（Exchangeable image file format）です。Exif の項目はタグと呼ばれ、向きを表すタグを Orientation と呼びます。画素だけを見るソフトウェアと、Orientation に従って回すソフトウェアでは、同じファイルが違う向きに見えます。

縦長に切り抜いたフクロウの写真を反時計回りに 90° 回して横長の画素にし、Orientation に「時計回りに 90° 回して表示する」を表す 6 を書いた JPEG を作りました。カメラが縦に構えて撮った時と同じ形のファイルです。画素は 1200×900 の横長です。このファイルを 5 通りで表示しました。

{{< figure src="images/cover.webp" alt="同じ JPEG を 5 通りで表示した結果。Chrome の img 要素はタグに従って回し、杭の上に立つフクロウが正しい向きで見える。Pillow の Image.open で読んだ画素と、Pillow で縮めて保存したサムネイルと、exiftool でメタデータを全て消したファイルは、反時計回りに 90° 回転していて、フクロウの頭が左にある。回した後に元の Exif を付けて保存したファイルは、時計回りに 90° 回転していて、頭が右にある" caption="Orientation が 6 の JPEG を 5 通りで表示した結果（写真は Charles J. Sharp による CC BY-SA 4.0 の作品を切り抜き・縮小）" align="center" >}}

ブラウザは Orientation に従って回すので、正しい向きで見えます。Python の画像ライブラリ Pillow で読み込んだ画素はそのままでは横向きで、縮めて保存するとタグが消え、横向きのサムネイルができます。メタデータを編集するツールの ExifTool でメタデータを全て消したファイルも、横向きになります。画素を回した後に元のメタデータを付け直すと、今度は 2 回回って、逆向きに 90° 回転した写真になります。

<br>

本記事では、写真をアップロード・縮小・表示する処理を作ろうとしている人と、横を向いた画像に出会った人に向けて、次の疑問に答えます。

- 向きはファイルのどこに、どう書いてあるのか。
- Orientation の 8 つの値はそれぞれ何を表すのか。
- よく使うライブラリは読み込む時に向きを直すのか。
- 縮めて保存すると、なぜ横を向いたり、2 回回ったりするのか。
- ブラウザと、JPEG 以外の形式では、どう扱われるのか。

実験は全て自分の PC で動かしました。写真は Charles J. Sharp が CC BY-SA 4.0 で公開している [Wikimedia Commons の写真](https://commons.wikimedia.org/wiki/File:Southern_burrowing_owl_(Athene_cunicularia_cunicularia)_Colonia.jpg)です。使った道具は [Pillow](https://pillow.readthedocs.io/) 13.0.0、[OpenCV](https://opencv.org/) 4.12.0、[libvips](https://www.libvips.org/) 8.18.8、[ImageMagick](https://imagemagick.org/) 7.1.2、[ExifTool](https://exiftool.org/) 13.50、Google Chrome 158 です。

---

### 画素とタグ

カメラは撮像素子の向きのまま画素を並べてファイルに書き、構えた向きを Orientation に書くことがあります。Android の [CaptureRequest.JPEG_ORIENTATION](https://developer.android.com/reference/android/hardware/camera2/CaptureRequest#JPEG_ORIENTATION) の文書には、カメラは向きを JPEG の Exif に書くか、画素を回すかのどちらかを選ぶと書いてあります。ImageMagick の [-auto-orient](https://imagemagick.org/command-line-options/#auto-orient) の説明によると、Orientation は多くの場合、デジタルカメラの重力センサーを使って書かれます。

{{< figure src="images/stored.webp" alt="左はファイルに入っている 1200×900 の画素で、フクロウは反時計回りに 90° 回転していて、頭が左にある。真ん中の箱は Exif の Orientation が 6 であることを示し、右向きの矢印に「時計回りに 90° 回して表示する」と添えてある。右は表示した結果の 900×1200 で、フクロウが杭の上に正しい向きで立つ" caption="画素は横長のまま保存し、表示する時に Orientation に従って回す" align="center" width="680" >}}

画像を回す役割は、表示するソフトウェアに任されています。

JPEG のファイルは FF で始まる 2 バイトの印（マーカー）で区切った区画の並びです。Exif は APP1 と呼ばれる区画に入り、その中の IFD（Image File Directory）という一覧に、タグ番号・値の型・個数・値を 12 バイトにまとめたエントリが並びます。Orientation のタグ番号は 0x0112 です。実験に使った JPEG の先頭 60 バイトを意味の区切りごとに並べると、次の図になります。

{{< figure src="images/bytes.webp" alt="JPEG の先頭 60 バイトを意味の区切りごとに 1 行ずつ並べた表。0 バイト目の FF D8 は画像の始まり、2 バイト目からは APP0、20 バイト目の FF E1 00 22 は APP1 の始まりと長さ、24 バイト目は Exif の文字と 0 が 2 つ、30 バイト目はバイト順 MM と 42、34 バイト目は最初の IFD の位置、38 バイト目はエントリの数 1。40 バイト目から 12 バイトは色を付けて強調してあり、タグ番号 01 12、値の型 00 03、値の個数 00 00 00 01、値 00 06 00 00。52 バイト目は次の IFD が無いこと、56 バイト目の FF DB は量子化テーブル（DQT）で、この後、ほかのテーブルを挟んで画像の符号化データが続く" caption="実験に使った JPEG の先頭 60 バイト（色を付けた 12 バイトが Orientation のエントリ）" align="center" width="760" >}}

色を付けた 12 バイトが Orientation のエントリで、値 6 が入っています。画素を回すには符号化データを全部作り直す必要がありますが、向きを変えるだけなら、値が入った 2 バイト（00 06）を書き換えれば済みます。

---

### 8 つの値

Orientation の値は 1〜8 の 8 つです。値ごとの意味は Exif の規格と、ExifTool が公開している[タグ一覧](https://exiftool.org/TagNames/EXIF.html)で読めます。表示する時に掛ける変換で並べると、次の図になります。どの値のファイルも変換を掛けると正しい向きのフクロウになります。

{{< figure src="images/eight.webp" alt="Orientation の値 1 から 8 ごとに、ファイルに入っている画素を並べた 8 枚。1 は正しい向き、2 は左右反転、3 は逆さま、4 は上下反転。5 から 8 は横長で、5 と 7 は 90° 回転して左右も反転、6 は反時計回りに 90° 回転、8 は時計回りに 90° 回転。各画像の下に、表示する時に掛ける変換が書いてある" caption="Orientation の値ごとに、ファイルに入っている画素と、表示する時に掛ける変換" align="center" width="700" >}}

カメラを縦に構えた写真では、時計回りか反時計回りの 90° を表す 6 か 8 が付きます。2・4・5・7 は反転を含み、鏡に映した向きになります。実験のコード（lab）では 8 つの値の JPEG を作り、Pillow と libvips の両方で、向きを直すと 8 つとも正しい向きに戻ることを確かめました。

5〜8 では、表示する時に縦と横の長さが入れ替わります。画像の幅と高さを先に読んで縮小後の大きさを決めるコードは、この入れ替わりを見落としやすいです。

---

### 読み込む時に向きを直すか

ライブラリが画像を読み込む時に、Orientation に従って画素を回すかどうかは、ライブラリごとに違います。Orientation が 6 の JPEG（画素は 1200×900）を読み込み、返ってきた画素の向きを比べました。

| ライブラリ | 読み込み方 | 返る画素 |
|---|---|---|
| Pillow | `Image.open` | 1200×900、横向き |
| Pillow | `ImageOps.exif_transpose` を通す | 900×1200、正しい向き |
| OpenCV | `cv2.imread` | 900×1200、正しい向き |
| OpenCV | `IMREAD_IGNORE_ORIENTATION` を付ける | 1200×900、横向き |
| libvips | `new_from_file` | 1200×900、横向き |
| libvips | `autorot` を通す | 900×1200、正しい向き |

Pillow と libvips はそのままでは画素を回しません。OpenCV の `imread` は、[ヘッダーの説明](https://github.com/opencv/opencv/blob/4.x/modules/imgcodecs/include/opencv2/imgcodecs.hpp)にある通り、何も指定しなければ回します。つまり、同じ写真を Pillow で読み込むか OpenCV で読み込むかで、モデルに渡る画像の向きが変わるわけです。

Pillow では、[`ImageOps.exif_transpose`](https://pillow.readthedocs.io/en/stable/reference/ImageOps.html#PIL.ImageOps.exif_transpose) で画素を回します。この関数は回した後に Orientation を消すので、回した画像を保存しても、もう一度回されることはありません。

```python
from PIL import Image, ImageOps

img = Image.open("owl_o6.jpg")
print(img.size, img.getexif().get(0x0112))  # (1200, 900) 6

up = ImageOps.exif_transpose(img)  # 画素を回し、Orientation を消す
print(up.size, up.getexif().get(0x0112))  # (900, 1200) None

up.thumbnail((256, 256))
up.save("thumb.jpg")  # 192x256 の正しい向きのサムネイル
```

---

### 書き出す時に向きを間違う箇所

向きを間違うのは、画素を回さないままタグだけが消える時と、画素を回したのにタグが残る時です。縮小のフィルタは [Image Resampling](../image-resampling/) のノートで扱ったので、ここでは向きだけを見ます。Pillow で縮めて保存する流れで、サムネイルを作る処理のどこでタグが消えるかを並べました。

```mermaid
flowchart LR
  A["元のファイル<br>画素は横<br>タグ 6"] --> B["Image.open<br>画素は横のまま"]
  B --> C["thumbnail<br>横のまま縮める"]
  C --> D["save<br>Exif を書かない"]
  D --> E["サムネイル<br>画素は横<br>タグなし"]
  E --> F["ビューアー<br>回さずに表示<br>（横を向く）"]
```

Pillow の `save` は `exif` 引数を渡さない限り Exif を書きません。タグが消えたので、どのビューアーも回さずに表示します。メタデータを全て消す処理も同じで、ImageMagick の `-strip` や、ExifTool の `-all=` で消したファイルは、横を向きました。写真の位置情報を消すつもりでメタデータを丸ごと消すと、向きも一緒に消えます。この 2 つは、写真の色を決める[カラープロファイル](/notes/image-processing/color-profile/)も消します。

<br>

反対に、画素を回した後に元のメタデータを付け直すと、2 回回ります。撮影日時やカメラの情報を残そうとして、読み込んだ時の Exif をそのまま保存に渡すと起きます。読み込んだ時の `img.info["exif"]`（回す前の Exif を収めたバイト列）を付けて、`exif_transpose` で回した画像を保存した流れです。

{{< figure src="images/double.webp" alt="4 つの手順を矢印でつないだ図。1 はファイルで、画素は横、タグ 6。2 は exif_transpose で画素を回して正しい向きになり、タグなし。3 は save に元の info を渡して保存し、画素は正しい向きのまま、タグ 6 が戻る。4 はビューアーで表示した結果で、タグに従ってもう 90° 回り、フクロウは時計回りに 90° 回転していて、頭が右にある" caption="回した画素に、回す前の Orientation を付けて保存すると 2 回回る" align="center" width="760" >}}

画素は正しい向きなのに、タグには回す前の 6 が残っています。ビューアーはタグに従ってさらに時計回りに 90° 回すので、最初とは逆に、時計回りに 90° 回転した向きで表示されます。撮影日時などを残したい時は、`save(exif=up.getexif())` のように、回した後の画像から取った Exif を渡します。回した後の Exif には Orientation が入らないので、正しい向きのままでした。

縮めた後にタグをどう扱うかは、ツールごとに違います。lab で試し、保存したファイルをタグに従うビューアーで表示した結果は次の通りです。

| 処理 | 保存したファイル | 表示 |
|---|---|---|
| Pillow の `thumbnail` → `save` | 画素は横、タグなし | 横を向く |
| Pillow の `thumbnail` → `save(exif=元の Exif)` | 画素は横、タグ 6 | 正しい向き |
| libvips の `thumbnail` | 画素を回す、タグ 1 | 正しい向き |
| ImageMagick の `-resize 25%` | 画素は横、タグ 6 | 正しい向き |
| ImageMagick の `-auto-orient -strip -resize 25%` | 画素を回す、タグなし | 正しい向き |

libvips の [thumbnail](https://www.libvips.org/API/current/ctor.Image.thumbnail.html) は既定で Orientation に従って画素を回します。lab では、タグが 1（そのまま）で書かれました。ImageMagick の `-resize` は画素を回さずタグを残すので、タグに従うビューアーでは正しく見えます。

正しく見える 4 つのうち、画素そのものが正しい向きなのは libvips と `-auto-orient` だけです。タグを残しただけのファイルは後でタグを見ないソフトウェアに渡すと、また横を向きます。

---

### ブラウザでの表示

Chrome は img 要素の画像を Orientation に従って回して表示しました。CSS の [image-orientation](https://www.w3.org/TR/css-images-3/#the-image-orientation) プロパティの初期値が、メタデータの向きに従う `from-image` だからです。

`image-orientation: none` を指定すると回さなくなりますが、効かない画像があります。lab では最初に HTML を file:// で開いて撮りました。file:// のページでは画像が別オリジン（スキーム・ホスト・ポートのどれかがページと違う配信元）から来た扱いになり、`none` を指定しても回して表示されました。ローカルの HTTP サーバーから、ページと同じオリジンで配ると、横向きで表示されました。

{{< figure src="images/browser.webp" alt="Chrome で Orientation が 6 の画像を表示した 4 枚。1 枚目は既定の from-image で、同じオリジンの画像を回して正しい向きで表示。2 枚目は image-orientation: none を指定し、同じオリジンの画像を回さずに横向きで表示。3 枚目は none を指定しても、file:// で開いた別オリジンの画像は回して表示。4 枚目は eXIf チャンクを IDAT の後ろへ移した PNG で、既定のまま回さずに横向きで表示" caption="Chrome 158 で Orientation が 6 の画像を表示した結果" align="center" width="760" >}}

別オリジンの画像を回すかどうかをページから変えられると、次の流れで、別オリジンから来た画像に付いたタグが分かってしまいます。

```mermaid
flowchart LR
  A["ページ<br>別オリジンの画像を<br>img で表示"] --> B["image-orientation: none<br>を指定"]
  B --> C["スクリプトが<br>img の幅と高さを測る"]
  C --> D["縦と横が入れ替わった<br>→ 向きのタグがある"]
```

この流れは、別オリジンから読み込んだ中身をスクリプトから読めないようにする決まり（同一オリジンポリシー）に反するため、CSS の作業部会で[議論](https://github.com/w3c/csswg-drafts/issues/5165)されました。

ブラウザの共通テスト [Web Platform Tests](https://github.com/web-platform-tests/wpt/blob/master/css/css-images/image-orientation/image-orientation-none-cross-origin.html) では、CORS を通さずに読み込んだ別オリジンの画像では `none` を無視して回し、CORS を通した画像や、blob・data URL の画像には `none` を効かせることを求めています。

<br>

CSS Images 3 の [Image Metadata](https://www.w3.org/TR/css-images-3/#url-metadata) の節では、画像データより後ろにある向きのメタデータは無視するのが望ましいとされています。画像の途中までを受け取った時点で表示を始めるためです。

JPEG では、先に示したバイト列の図のように、APP1 が画像の符号化データより前にあります。PNG のファイルは、種類の名前が付いたチャンクの並びで、画像データは IDAT、Exif は eXIf というチャンクに入ります。eXIf を IDAT の後ろへ移すと、Chrome は向きを使わず、横向きで表示しました。

{{< figure src="images/chunks.webp" alt="PNG のチャンクを先頭から順に並べた 2 行。上の行は IHDR、iCCP、eXIf、IDAT、IEND の順で、IDAT の手前に赤い線があり、ここで描き始める時点では向きが分かっているので回す、と添えてある。下の行は IHDR、iCCP、IDAT、eXIf、IEND の順で、IDAT の手前の赤い線の時点では eXIf をまだ受け取っていないので、向きが分からず回さない、と添えてある" caption="eXIf の位置と、画像を描き始める時点の関係（CSS Images 3 の考え方を PNG に当てはめた模式図）" align="center" width="760" >}}

[PNG の仕様](https://www.w3.org/TR/png-3/#5ChunkOrdering)は eXIf を IDAT より前に置くと決めています。

---

### JPEG 以外の形式

Exif は JPEG 以外の形式にも入れられます。PNG では eXIf チャンク、WebP では EXIF チャンクに入れます。Exif の中身は TIFF という画像形式と同じ並び方で、バイト列の図にある 4D 4D 00 2A は、TIFF ファイルの先頭と同じです。TIFF ファイルは Orientation を IFD に直接持ちます。

AVIF のファイルは箱（box）と呼ぶ単位の並びで、向きは Exif ではなく irot（回転）と imir（反転）という箱で持ちます。Pillow で AVIF に Orientation 6 を渡して保存すると、irot に反時計回りの 270°（時計回りの 90° と同じ）が書かれました。

| 形式 | 向きを入れる場所 | 中身 |
|---|---|---|
| JPEG | APP1 の区画 | Exif の IFD にある Orientation |
| PNG | eXIf チャンク | Exif の IFD にある Orientation |
| WebP | EXIF チャンク | Exif の IFD にある Orientation |
| TIFF | ファイルの IFD | Orientation |
| AVIF | irot・imir の箱 | 回転の角度と反転の向き |

それぞれの形式で、画素を 1200×900 のまま、時計回りに 90° と記録したファイルを作りました。Pillow は `exif_transpose`、OpenCV は `imread`、libvips は `autorot`、ImageMagick は `-auto-orient` で向きを直して読み込み、Chrome は img 要素で表示した結果です。

| 形式 | Pillow | OpenCV | libvips | ImageMagick | Chrome |
|---|---|---|---|---|---|
| JPEG | 正しい | 正しい | 正しい | 正しい | 正しい |
| PNG | 正しい | 正しい | 正しい | 正しい | 正しい |
| WebP | 正しい | 横向き | 正しい | 正しい | 横向き |
| AVIF | 正しい | 横向き | 正しい | 正しい | 正しい |
| TIFF | 正しい | 読み込めない | 正しい | 正しい | 対象外 |

Chrome は TIFF を表示できないので、対象外にしました。WebP では Chrome も OpenCV も向きを使いませんでした。Chrome の結果は EXIF チャンクを画像データの前へ移しても変わりません。[WebP の仕様（RFC 9649）](https://www.rfc-editor.org/rfc/rfc9649.html#section-2.7.1.5)は Exif の入れ方を決めていますが、向きを表示に使うかどうかは決めていません。

OpenCV 4.12.0 は Orientation が 6 の TIFF を読み込めず、`IMREAD_IGNORE_ORIENTATION` を付けても失敗しました。OpenCV の [Issue #30635](https://github.com/opencv/opencv/issues/30635) によると、縦横が入れ替わる 5〜8 の TIFF で起き、4.11 から入った退行で、2026-12-06 時点で直っていません。正方形の画像では起きません。

自作の画像変換ツール [truss](https://github.com/nao1215/truss) でも、JPEG の向きは直るのに、PNG・WebP・TIFF に付けた向きは無視して、横向きのまま変換していたことがありました（今は直してあります）。JPEG だけで確かめると、ほかの形式の向きは試されないまま残ります。

---

### 縮小する前に確かめること

写真を縮小する処理では、処理の全体で、読み込んだ直後に画素を回すか、タグを残して保存するかを 1 つに決めます。画素を回してタグを消しておけば、後でどのソフトウェアに渡しても同じ向きに見えます。

- Orientation が 6 の JPEG で、アップロードからサムネイル表示までを通して試す
- 読み込んだ直後に、Pillow なら `ImageOps.exif_transpose`、libvips なら `autorot` で画素を回す
- メタデータを消す処理は向きを直した後に置く
- 回した画像に、回す前の Exif を付け直さない
- JPEG 以外（PNG・WebP・TIFF・AVIF）も受け付けるなら、形式ごとに同じファイルで確かめる
- WebP で配るなら、Chrome は向きを使わないので、画素を回してから書き出す
- PNG に向きを残すなら、eXIf が IDAT より前にあるかを確かめる
- `image-orientation: none` に頼るなら、CORS を通さない別オリジンの画像には効かないことを覚えておく

実験のコードは [lab](https://github.com/nao1215/debimate/tree/main/content/notes/image-processing/exif-orientation/lab) にあります。
