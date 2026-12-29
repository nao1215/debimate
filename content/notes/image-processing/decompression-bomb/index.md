---
title: "Decompression Bomb - 小さな画像ファイルでもデコードに大量のメモリを使う"
date: 2026-12-06
draft: false
series: ["技術ノート", "Image Processing"]
tags: ["image-processing", "security", "memory", "python"]
weight: 70
wrapTables: true
topics: ["Security"]
---

Decompression Bomb は、小さな圧縮データから大量のデータを展開させるファイルです。画像では、数 KB〜数 MB のファイルが、デコードすると数 GB の画素配列になります。ユーザーがアップロードした画像を縮小する Web サービスでは、1 枚の入力で処理するプロセスがメモリを使い切ることがあります。

展開すると大きくなる画像を自分の PC で作り、Python の画像ライブラリ [Pillow](https://pillow.readthedocs.io/) でデコードして、使ったメモリを計測しました。メモリは、プロセスが実際に物理メモリに載せている量である RSS（Resident Set Size）のピークで計測しています。

{{< figure src="images/cover.webp" alt="横軸にファイルの大きさ、縦軸にデコードした時の RSS のピークを取った対数の散布図。WebP 可逆 16383×16383 は 10.3 KB で 4.02 GB、PNG RGBA 20000×20000 は 1.5 MB で 1.51 GB、JPEG プログレッシブ 20000×20000 は 1.5 MB で 1.14 GB、PNG 1 ビット 20000×20000 は 47.7 KB で 400 MB、PNG グレー 20000×20000 は 380.7 KB で 398 MB、JPEG ベースライン 20000×20000 は 4.5 MB で 401 MB。これらはデフォルトの MAX_IMAGE_PIXELS では Image.open で止まる赤い × で、PNG RGBA 13000×13000 だけは 642.3 KB で 661 MB を使い、警告だけでデコードされる黄土色の丸" caption="展開すると大きくなる画像を Pillow でデコードした時のメモリ（止まる画像は MAX_IMAGE_PIXELS = None で計測した値）" align="center" >}}

10.3 KB の WebP はデコードに 4 GB を使いました。Pillow には対策が入っていて、図の赤い × の画像は、デフォルトの設定のままなら開く時点で止まります。それでも、13000×13000 の PNG は警告が出るだけでデコードされ、661 MB を使いました。

<br>

本記事では、ユーザーから受け取った画像を縮小・変換する処理を作ろうとしている人と、画像の処理でメモリが急に増えた人に向けて、次の疑問に答えます。

- 小さな画像ファイルのデコードに、なぜ大量のメモリが要るのか。
- PNG・GIF・WebP・JPEG・SVG では、ファイルを小さく保ったまま何を大きくできるのか。
- Pillow の対策は、いつ、何を止めるのか。
- 画像処理ライブラリの [libvips](https://www.libvips.org/) と、画像を変換するコマンドの [ImageMagick](https://imagemagick.org/) は、何で止めるのか。
- メモリの上限を超えたプロセスはどう止まるのか。

<br>

実験では、PC 全体のメモリを使い切らないよう、計測するプロセスを全て別のプロセスにし、確保できるアドレス空間に上限を付けました。アドレス空間は、プロセスが確保したメモリの量で、まだ物理メモリに載せていない分もカウントします。上限は原則 3 GB で、一部の測定だけ 8 GB にしました。アドレス空間は確保しただけのメモリもカウントするので、スレッドを多く使う libvips では、3 GB だと失敗する処理があったからです。この上限を超える確保は失敗するので、PC 全体には影響しません。

メモリとファイルの大きさの KB・MB・GB は、1,024 倍ごとの単位です。使ったバージョンと実験のコードは [lab](https://github.com/nao1215/debimate/tree/main/content/notes/image-processing/decompression-bomb/lab) にあります。計測方法を短くしたコードは次の通りです。

```python
import os
import subprocess
import sys
import time

LOAD = """
import sys
from PIL import Image
Image.MAX_IMAGE_PIXELS = None  # Pillow の閾値を外す。既定の値で測る時はこの行を消す
Image.open(sys.argv[1]).load()
"""


def run(code, path, limit=3 << 30):
    """code を別のプロセスで動かし、(RSS のピーク MB, 秒, 終了コード) を返す。"""
    cmd = ["prlimit", f"--as={limit}", "--", sys.executable, "-c", code, path]
    t0 = time.monotonic()
    p = subprocess.Popen(cmd)
    _, status, usage = os.wait4(p.pid, 0)  # 終わるまで待ち、資源の使用量を受け取る
    return usage.ru_maxrss / 1024, time.monotonic() - t0, os.waitstatus_to_exitcode(status)


print(run(LOAD, "png_rgba8_20000.png"))
```

`prlimit --as` が子プロセスにアドレス空間の上限を付け、`wait4` が返す `ru_maxrss` が RSS のピークです。秒は子プロセスを起動してから終わるまでで、Python の起動とライブラリの読み込みも含みます。

---

### ファイルの大きさと画素配列

デコードした画像は、画素ごとの値を並べた配列（画素配列）としてメモリに置かれます。RGBA は、赤・緑・青と透明度の 4 つの成分で画素を表す形で、各成分を 8 ビットで持つと 1 画素 4 バイトです。画素配列の大きさは「幅 × 高さ × 1 画素のバイト数」なので、20000×20000 の画像を RGBA で持つと 16 億バイト、1,526 MB になります。デコードする間の RSS には、この画素配列のほかに、デコーダーが作業に使うメモリやライブラリ自身も入ります。

一方、ファイルの大きさは圧縮した後のデータで決まります。PNG の画素は行ごとにフィルターを掛けた後、全体を 1 つの [zlib](https://www.zlib.net/)（Deflate）のデータとして圧縮されます。同じ値が続く行は、圧縮した後のデータがごく小さくなります。全ての画素が 0 で、20000×20000、1 画素 1 ビットのグレー画像を PNG にすると、ファイルは 47.7 KB でした。

{{< figure src="images/stages.webp" alt="3 本の横棒の対数のグラフ。PNG ファイルは実測 47.7 KB、zlib で展開した行（1 画素 1 ビット）は計算値 47.7 MB で約 1,024 倍、Pillow の画素配列（1 画素 1 バイト）は計算値 381.5 MB でさらに 8 倍。デコードした時の RSS のピークは実測 400 MB" caption="1 ビットの PNG がデコードで大きくなる 2 つの段階" align="center" >}}

大きくなる段階は 2 つあります。zlib の展開で、47.7 KB が約 1,024 倍の 47.7 MB になります。zlib の[技術的な詳細を説明する文書](https://www.zlib.net/zlib_tech.html)では、zlib の形式で圧縮できる比率の上限は約 1032:1 で、このファイルはほぼ上限まで圧縮されています。

次に、PNG ファイルでは 8 画素を 1 バイトに詰めていますが、Pillow は 1 ビットの白黒画像を表すモード "1" でも 1 画素を 1 バイトで持ちます。そのため、画素のデータは 8 倍の 381.5 MB になります。RSS のピークは 400 MB で、ファイルの 8,000 倍を超えました。

同じ 20000×20000 で、1 画素のビット数と色の成分だけを替えた PNG も計測しました。全ての画素は 0 です。

| PNG の画素 | ファイル | Pillow で計測した RSS のピーク |
|---|---|---|
| グレー 1 ビット | 47.7 KB | 400 MB |
| グレー 8 ビット | 380.7 KB | 398 MB |
| RGB 8 ビット | 1.1 MB | 1,544 MB |
| RGBA 8 ビット | 1.5 MB | 1,543 MB |

RSS のピークは、ファイルの大きさではなく、Pillow が 1 画素を何バイトで持つかに沿って変わりました。RGB と RGBA が同じなのは、Pillow が RGB の画素も 4 バイトで持つからです。1 ビットのファイルは 8 ビットで作ったファイルの 8 分の 1 ですが、RSS は同じです。

---

### 形式ごとに大きくできるもの

PNG 以外の形式でも、小さなファイルで大量のメモリを要求できます。何を大きくするかは形式ごとに違います。GIF の論理画面は、全てのフレームを描く範囲として GIF のヘッダに書く幅と高さです。SVG は図形を記述するテキストで、画素を持ちません。

| 作ったファイル | 大きさ | 大きくしたもの |
|---|---|---|
| PNG 20000×20000 | 47.7 KB〜1.5 MB | 画素数（値は全て 0） |
| PNG 100000×100000 | 74 バイト | ヘッダの幅と高さだけ |
| GIF 65535×65535 | 35 バイト | 論理画面だけ。フレームは 1×1 |
| WebP 16383×16383 | 10.3 KB | 画素数（可逆圧縮、全て黒） |
| JPEG 20000×20000 | 1.5 MB / 4.5 MB | 画素数（全て灰色） |
| SVG 100000×100000 | 140 バイト | width と height の数字だけ |
| PNG 1×1 | 1.0 MB | 展開すると 1 GB になるテキスト |

可逆の WebP は [libwebp](https://chromium.googlesource.com/webm/libwebp) が扱える最大の幅と高さ、16383×16383 で作りました。全て黒の画像は 10.3 KB になり、Pillow でデコードすると RSS のピークは 4.02 GB でした（このケースだけ上限を 8 GB にしています）。RGB 画像の画素配列は 1 画素 4 バイトで約 1 GB なので、残りの約 3 GB はデコードの途中で使われたメモリです。内訳は確かめていません。

JPEG はプログレッシブが 1.5 MB、ベースラインが 4.5 MB です。GIF・SVG と 74 バイトの PNG は、ファイルに大きな幅と高さが書かれているのに、実際に入っている画素のデータや描く命令はわずかです。最後の PNG は、画素は 1×1 ですが、テキストを zlib で圧縮して入れる zTXt チャンクを持ちます。

{{< figure src="images/formats.webp" alt="4 つの枠を横に並べた図。GIF（35 バイト）は論理画面 65535×65535 の破線の枠の左上に、1×1 のフレームだけがある。SVG（140 バイト）は width・height 100000 の枠いっぱいに、viewBox 全体を塗る四角を 1 つ描く命令だけがある。PNG（74 バイト）はヘッダの幅と高さ 100000 の枠の上端に短い線があるだけで、画素のデータは 1 行分にも足りない。PNG（1.0 MB）は 1×1 の画素と、展開すると 1 GB になるテキストのチャンク（zTXt）を持つ" caption="ファイルに書かれた大きさと、ファイルに実際に入っているデータ" align="center" >}}

SVG を画素配列に描く処理は、width と height に合わせて画素配列のメモリを確保します。74 バイトの PNG は、画素のデータが 1 行分にも足りない不完全なファイルです。

GIF では、論理画面の大きさで画像を用意するデコーダーがあります。今回の GIF は、Pillow では 65535×65535 の画像として開かれ、閾値を外して上限 3 GB でデコードすると MemoryError になりました。一方、libvips はこの GIF を 1×1 の画像として読みました。

<br>

JPEG は同じ画像でも、ベースラインとプログレッシブで使うメモリが違いました。JPEG は画像を 8×8 画素のブロックに分け、ブロックごとに周波数の成分（DCT 係数）として持ちます。ベースラインの JPEG は、ブロックを上から順に完成させてデコードします。プログレッシブの JPEG は、粗い画像から細かい画像へ、画像の全体を何回かに分けてファイルに収めます。この 1 回分をスキャン（scan）と呼びます。

Pillow の `draft` は、JPEG を幅と高さが 1/2・1/4・1/8 の大きさで直接デコードさせる指定です。縮小してデコードできる理由は [Image Resampling](/notes/image-processing/image-resampling/) のノートで扱いました。右のグラフには、`draft` で 1/8 を指定してから `load` した結果と、libvips で 256×256 に縮小した結果も並べています。

{{< figure src="images/progressive.webp" alt="左は 6×6 のマスでデコードの順を表した模式図。ベースラインは上の 2 行だけが完成し、上の行から順にブロックが完成する。プログレッシブは全てのマスが少しずつ埋まり、1 回のスキャンが画像の全体に及ぶので最後のスキャンまで全てのブロックを持つ。右は 20000×20000 のグレーの JPEG の RSS のピークの棒グラフ。Pillow の load（20000×20000）はベースライン 401 MB、プログレッシブ 1,163 MB。Pillow の draft＋load（2500×2500）は 25 MB と 788 MB。libvips の thumbnail（256×256）は 41 MB と 800 MB" caption="ベースラインとプログレッシブで違う JPEG のデコード（グラフの括弧内は出力の大きさ）" align="center" >}}

プログレッシブの JPEG では、1 回のスキャンが画像の全体に及びます。最後のスキャンをデコードするまで、どのブロックも完成しないので、デコーダーは全てのブロックについて係数を持ち続けます。[libjpeg の文書](https://github.com/libjpeg-turbo/libjpeg-turbo/blob/main/doc/libjpeg.txt)では、プログレッシブの JPEG をデコードするには画像全体の DCT 係数のバッファーが要り、グレーなら 1 画素 2 バイトとしています。20000×20000 なら 763 MB です。

ベースラインでは 1/8 でデコードすると RSS のピークは 25 MB に下がりましたが、プログレッシブでは 788 MB で、係数を持つメモリは縮小しても減りません。

---

### Pillow の 2 段階の閾値

[Image.open の説明](https://pillow.readthedocs.io/en/stable/reference/Image.html#PIL.Image.open)によると、Pillow は Decompression Bomb による DoS 攻撃から守るため、画像の画素数が閾値の `MAX_IMAGE_PIXELS` を超えると DecompressionBombWarning を出し、2 倍を超えると DecompressionBombError にします。`MAX_IMAGE_PIXELS` のデフォルト値は 89,478,485 画素です。

[Pillow のソース](https://github.com/python-pillow/Pillow/blob/13.0.0/src/PIL/Image.py)では `1024 * 1024 * 1024 // 4 // 3` と書かれ、1 画素 3 バイトの画像で約 0.25 GB になる大きさとコメントされています。これを超えると DecompressionBombWarning、2 倍の 178,956,970 画素を超えると DecompressionBombError です。1 辺の長さを変えた RGBA の PNG で、2 つの閾値の前後を計測しました。

{{< figure src="images/thresholds.webp" alt="横軸に画素数（百万画素）、縦軸に RSS のピークを取ったグラフ。89,478,485 画素より左の青い帯はそのままデコード、89,478,485〜178,956,970 画素の黄土色の帯は DecompressionBombWarning を出してデコード、178,956,970 画素より右の赤い帯は Image.open で DecompressionBombError。9000×9000 は 326 MB、10000×10000 は 400 MB、13000×13000 は 661 MB でデコードされた。13400×13400 と 13500×13500 は止まり、止まった時の RSS は 20 MB 前後、MAX_IMAGE_PIXELS = None なら 700 MB 前後" caption="デフォルトの MAX_IMAGE_PIXELS のまま、RGBA の PNG を Pillow で load した結果" align="center" >}}

10000×10000 と 13000×13000 は警告が出ただけで、最後までデコードされました。13000×13000 は 1 億 6,900 万画素で、エラーになる閾値の手前です。RGBA なら 1 枚で 661 MB を使います。警告は Python の `warnings` モジュールで出るので、デフォルトでは警告を表示して処理を続けます。

13400×13400 から上は `Image.open` の時点で止まりました。止まった時の RSS は 20 MB 前後です。`Image.open` はファイルのヘッダだけを取り出して、画素のデータは `load` を呼ぶか画像を使う時までデコードしません。ヘッダの幅と高さを掛けた画素数を閾値と比べるので、画素のデータをデコードする前に止まります。

ヘッダの幅と高さだけが大きい 74 バイトの PNG も、同じく `Image.open` で止まりました。閾値を外して `load` すると、100 億画素の画素配列を確保しようとして、上限 3 GB では MemoryError になりました。

<br>

`MAX_IMAGE_PIXELS` は画素数と比べる基準で、メモリの使用量を計測したり制限したりはしません。デフォルトの閾値でも、1 枚で数百 MB を使う画像は通ります。同時に何枚も処理するサーバーでは、警告で済む大きさの画像だけでもメモリが足りなくなります。例えば、13000×13000 の RGBA を 4 枚同時に処理すると、画素配列だけで 2.5 GB を超えます。受け付ける画像の大きさが決まっているなら、上限を下げて警告も例外にします。

```python
import warnings

from PIL import Image

warnings.simplefilter("error", Image.DecompressionBombWarning)
Image.MAX_IMAGE_PIXELS = 50_000_000  # 受け付ける画素数の上限。用途に合わせて決める

with Image.open(path) as im:  # ここでヘッダの幅と高さが上限と比べられる
    im.thumbnail((256, 256))
```

<br>

Pillow は画素以外のデータにも上限を持っています。zTXt を入れた 1×1 の PNG は、テキストのチャンク 1 つあたり展開して 1 MB まで（`PngImagePlugin.MAX_TEXT_CHUNK`）という制限に掛かり、`Image.open` が ValueError で止まりました。この制限は [CVE-2014-9601](https://www.cve.org/CVERecord?id=CVE-2014-9601) を受けて入りました。Pillow 2.7.0 より前は、圧縮したテキストのチャンクでメモリを使い切らせることができました。

[CVE-2021-27921](https://www.cve.org/CVERecord?id=CVE-2021-27921)・[CVE-2021-27922](https://www.cve.org/CVERecord?id=CVE-2021-27922)・[CVE-2021-27923](https://www.cve.org/CVERecord?id=CVE-2021-27923) では、Pillow が、BLP・ICNS・ICO という画像を中に格納する形式で、格納された画像の大きさを確かめていませんでした。[Pillow 8.1.2](https://pillow.readthedocs.io/en/stable/releasenotes/8.1.2.html) で直っています。

`Image.open` が閾値と比べるのは、ヘッダに書かれた画像全体の大きさです。中に別の画像を持つ形式では、中の画像をデコードする前に、形式ごとのデコーダーが改めて大きさを確かめる必要があります。確かめずにデコードする処理が 1 つでも残っていれば、その処理で大きな画像がデコードされます。

---

### libvips は少しずつデコードする

libvips には Pillow のような画素数の上限がありません。その代わりに、画像の全体をメモリに置かずに処理します。縮小に使う `thumbnail` はファイルを上から少しずつデコードし、縮小に使い終えた入力の行を手放します。

Pillow の `load` と libvips の `thumbnail` で 20000×20000、RGBA の PNG を処理し、RSS を 10 ms ごとに計測しました。Pillow は閾値を外し、アドレス空間の上限を 3 GB と 1 GB にして 1 回ずつ計測しました。libvips の上限は 3 GB です。

{{< figure src="images/rss_animation.webp" alt="20000×20000、RGBA の PNG（1.5 MB）を処理した時の RSS の変化。線が時間とともに伸びていく動画。Pillow の load（アドレス空間の上限 3GB）の青い線は 3 秒かけて直線的に 1,543 MB まで上がって終わる。libvips の thumbnail の緑の線は 0.2 秒で 330 MB 前後まで上がり、そのまま横ばいで 1.2 秒で終わる（ピーク 371 MB）。Pillow の load（アドレス空間の上限 1GB）の赤い線は 0.2 秒で 860 MB 前後まで上がり、MemoryError で止まる" caption="同じ PNG を処理した時の RSS（子プロセスを起動してからの時間。10 ms ごとに計測した値を 0.25 倍速で再生）" align="center" >}}

上限を 3 GB にした Pillow では、デコードが進むのに合わせて RSS が直線的に増え、画素配列と同じ 1.5 GB に届きました。libvips の RSS は最初の 0.2 秒で 330 MB 前後まで増えた後、ほぼ横ばいでした。上限を 1 GB にした Pillow は、画素配列を確保できずに MemoryError で止まりました。メモリに置く範囲の違いを図にすると次の通りです。

{{< figure src="images/stream.webp" alt="12 行の帯を 3 つ並べた模式図。Pillow の load は上から 8 行がメモリに置いている行で残り 4 行はまだデコードしていない行。デコードした行を全て持ち続け、メモリは画素数に比例する。libvips の thumbnail は上の 6 行が縮小に使って手放した行、次の 2 行がデコード中の数行、残りがまだデコードしていない行。インターレースの PNG は 12 行全てがメモリに置いている行で、最後の回まで揃わない行があるので thumbnail でも全体を持つ" caption="処理の方法とファイルの形式で変わる、メモリに置く行の範囲" align="center" >}}

インターレースの PNG は、画像の離れた位置にある画素を何回かに分けてファイルに収める形式です。PNG では [Adam7](https://www.w3.org/TR/png-3/#8Interlace) という方式で 7 回に分けます。最後の 7 回目まで半分の行が揃わないので、プログレッシブの JPEG と同じく、画像の全体を持つことになります。

| ファイル（WebP 以外は 20000×20000） | libvips の thumbnail で計測した RSS のピーク |
|---|---|
| PNG グレー 8 ビット | 112 MB |
| PNG グレー 8 ビット、インターレース | 435 MB |
| JPEG ベースライン | 41 MB |
| JPEG プログレッシブ | 800 MB |
| WebP 可逆 16383×16383 | 155 MB |

インターレースの PNG では、グレー 8 ビットの画素配列だけで約 381 MB になり、RSS のピークは 435 MB でした。少しずつデコードして手放せるのは、上から順にデコードできるファイルだけです。

<br>

画素数の上限が無いので、ヘッダの幅と高さだけが大きい 74 バイトの PNG も libvips は止めませんでした。画素のデータが途中で切れていても、デフォルトでは警告にとどめ、デコードできなかった行が残ったまま処理を続けるからです。100 億画素を RGBA で全て持てば約 37 GB になります。少しずつデコードするので、メモリは 37 GB よりはるかに小さく済みますが、処理は止まりません。

`fail_on="truncated"` を指定すると、切れたデータで止まりました。上限 3 GB で、次の 2 つを子プロセスで実行した結果です。

```python
# path はヘッダの幅と高さだけが 100000×100000 の PNG（74 バイト）
t = pyvips.Image.thumbnail(path, 256, fail_on="none")
t.write_to_memory()  # 26.97 秒、1,721 MB を使って 256×256 を返す

t = pyvips.Image.thumbnail(path, 256, fail_on="truncated")
t.write_to_memory()  # 0.09 秒、260 MB で pyvips.Error（libpng read error）
```

libvips は、出力を求めた時に画素の処理を進めます。`write_to_memory` で縮小した画素を取り出すまでが、計測した処理です。

<br>

libvips は、外から受け取ったファイルに使うには危ない処理に「untrusted」のフラグを付けていて、環境変数 `VIPS_BLOCK_UNTRUSTED` を設定すると、その処理を使えなくします。使った libvips では SVG のローダー（svgload）にこのフラグが付いていて、100000×100000 の SVG は「not a known file format」（知らない形式）で拒否されました。

`VIPS_BLOCK_UNTRUSTED` を設定しなければ、SVG も描けます。`thumbnail` は SVG を縮小した大きさで描くので 30 MB で済みました。`new_from_file` で `access="sequential"` を指定して開き、全体の平均を求めると、100000×100000 の全体を描くので、上限 8 GB で 12 秒と 1,606 MB を使いました。

---

### ImageMagick の policy.xml

ImageMagick は、使ってよい資源の上限を [policy.xml](https://imagemagick.org/security-policy/) に書きます。Ubuntu 26.04 で入れた ImageMagick のパッケージは、/etc/ImageMagick-7/policy.xml に次の上限を入れていました。

| 名前 | 値 | 意味 |
|---|---|---|
| width・height | 32KP | 幅と高さの上限（32,000 画素）。超えると例外 |
| area | 256MP | メモリに置ける画素数。超えるとディスクに置く |
| memory | 1024MiB | ヒープに確保する量の上限 |
| map | 2048MiB | メモリマップに確保する量の上限 |
| disk | 2GiB | ディスクに置く量の上限。超えると例外 |

area・memory・map・disk は、画素のデータを置く場所（ピクセルキャッシュ）についての上限です。policy.xml の先頭にあるコメントでは、ImageMagick を入れた時のデフォルトは、上限を付けない「open」のポリシーとされています。上の値は Ubuntu のパッケージが付けたものです。

コマンドの `-limit` は上限を下げることはできますが、policy.xml を超えて上げることはできません。

この policy.xml のまま、アドレス空間の上限 3 GB を付けて、作ったファイルを `magick <ファイル> -resize 256x256 out.png` で縮小しました。

| ファイル | 結果 |
|---|---|
| SVG 100000×100000 | width or height exceeds limit で止まった |
| PNG 100000×100000（ヘッダだけ） | PNG のヘッダを検査する段階で Invalid IHDR data で止まった |
| PNG・JPEG 20000×20000 | 0.01 秒で cache resources exhausted で止まった |
| WebP 16383×16383 | 4.8 秒で縮小し終えた。RSS のピークは 2.5 GB |

「cache resources exhausted」（キャッシュの資源を使い切った）は、ピクセルキャッシュを置く場所を確保できなかったことを示すエラーです。`-debug cache` を付けると、グレー 8 ビットの PNG は、約 763 MB のピクセルキャッシュをディスク上のファイルに置こうとした直後に止まっていました。policy.xml の上限とアドレス空間の上限のどちらで止まったかは確かめていません。

WebP の 1.5 GB のピクセルキャッシュは、ディスク上のファイルに対応付けたメモリの領域（メモリマップ）に置かれていました。memory の上限 1024MiB は、ピクセルキャッシュをヒープに確保する量の上限です。メモリマップに置いたピクセルキャッシュや、デコーダーが使うメモリは含まないので、プロセスの RSS は memory の上限を超えました。

---

### 上限を超えた時の止まり方

ライブラリの上限をすり抜けた画像は、OS が付けるメモリの上限で止めることになります。上限の付け方は 2 つあり、止まり方が違います。図は、Pillow で画素配列を確保した時に起きたことを並べたものです。

{{< figure src="images/stop.webp" alt="上下 2 列の流れ図。上の列は cgroup の上限（systemd-run -p MemoryMax）で、デコードが画素配列に書き込む、使ったメモリが上限に届き回収しても上限以内にならない、カーネルの OOM killer が SIGKILL で止める（例外は出ない）。回収はキャッシュなどを捨ててメモリを空けること。下の列はアドレス空間の上限（prlimit --as、setrlimit の RLIMIT_AS）で、画素配列を確保しようとする、確保すると上限を超えるので malloc・mmap が失敗する、プロセスの中でエラーになる（Pillow は MemoryError）。注に、cgroup は実際に使ったメモリ、アドレス空間は確保した量（スレッドのスタックなど、まだ使っていない分も含む）でカウントする" caption="cgroup の上限とアドレス空間の上限で、止まり方が違う" align="center" >}}

1 つは Linux の [cgroup](https://docs.kernel.org/admin-guide/cgroup-v2.html) で付けるメモリの上限です。cgroup は、プロセスをまとめたグループ単位で資源の使用量を制限します。コンテナに付けるメモリの上限もこの仕組みです。グループが実際に使ったメモリが上限に届き、カーネルがファイルのキャッシュなどを捨てて空けても上限以内にならないと、カーネルの [OOM killer](/notes/computer-systems/oom-killer/) がグループに属するプロセスを選んで SIGKILL で止めます。

`systemd-run -p MemoryMax=1G -p MemorySwapMax=0` で上限を 1 GB にし、スワップも禁じて、20000×20000 で RGBA の PNG を Pillow で `load` した時に、カーネルが出したログです。

```text
python3 invoked oom-killer: gfp_mask=0xcc0(GFP_KERNEL), order=0, oom_score_adj=200
oom-kill:constraint=CONSTRAINT_MEMCG,...
Memory cgroup out of memory: Killed process 2997903 (python3) total-vm:1612728kB, anon-rss:1046248kB, ...
```

`CONSTRAINT_MEMCG` は、PC 全体ではなく cgroup の上限で OOM killer が動いたことを示します。`anon-rss` は止められた時に物理メモリに載っていた、ファイルに結び付かないメモリの量で、約 1 GB です。SIGKILL はプロセスが受け取って処理できないので、Python の例外にはならず、後始末のコードも動きません。Web サービスなら、リクエストを処理していたワーカーごと消えます。

<br>

もう 1 つは、プロセスが確保できるアドレス空間の上限（`RLIMIT_AS`）で、本記事の実験で使ったものです。`prlimit --as` か Python の `resource.setrlimit` で付けます。上限を超える確保は失敗するので、Pillow は MemoryError を出しました。実験のコードは MemoryError を受けていないので、子プロセスは終了コード 1 で終わりましたが、MemoryError は Python の例外なので、except で受けてエラーのレスポンスを返せます。

ただし、確保の失敗が必ず例外になるとは限りません。[getrlimit のマニュアル](https://man7.org/linux/man-pages/man2/getrlimit.2.html)にある通り、スタックを伸ばせなかった時は SIGSEGV でプロセスが止まります。

アドレス空間は、確保しただけでまだ使っていないメモリもカウントします。libvips は多くのスレッドを使い、RSS が 100 MB ほどの処理でも、上限を 3 GB にすると「Cannot allocate memory」（メモリを確保できない）で失敗するケースがありました。確保したメモリの内訳は確かめていません。

---

### 受け取った画像を処理する前に確かめること

ユーザーから受け取った画像を処理するなら、画素のデータをデコードする前に、ヘッダの幅と高さで画素数を確かめます。Pillow も libvips もヘッダだけを取り出せます。

```mermaid
flowchart LR
  S["サービスの<br>メインプロセス"] -- ファイル --> B
  subgraph W["別の cgroup で上限を付けた画像処理のプロセス"]
    B["ヘッダから<br>幅と高さを取り出す"] --> C{"画素数が<br>上限以下か"}
    C -- はい --> D["縮小しながら<br>デコードする"]
  end
  C -- いいえ --> R["拒否する"]
  D -- 縮小した画像 --> S2["サービスの<br>メインプロセス"]
  W -. 例外・異常な終了・時間切れ .-> S2
```

libvips なら、ヘッダだけを取り出す `new_from_file` で幅と高さを取り出し、掛けた画素数が上限以下かを確かめてから `thumbnail` を呼びます。切れたデータで止まるように `fail_on` も指定します。

```python
import pyvips

LIMIT = 50_000_000

head = pyvips.Image.new_from_file(path)  # ヘッダだけを取り出す
if head.width * head.height > LIMIT:
    raise ValueError(f"{head.width}x{head.height} exceeds {LIMIT} pixels")
thumb = pyvips.Image.thumbnail(path, 256, fail_on="truncated")
pixels = thumb.write_to_memory()
```

作った画像を全て、Pillow と libvips のこの設定で 1 つのプロセスから順に開くと、上限を超える画像は全てデコードの前に止まり、RSS のピークは 37 MB でした。上限は受け付ける画像の用途から決めます。ライブラリのデフォルト値は、個々のサービスが受け付ける画像の大きさに合わせて決めた値ではありません。SVG を受け付けないなら、libvips では `VIPS_BLOCK_UNTRUSTED` を設定し、ImageMagick では policy.xml で読み込める形式を絞ります。

<br>

ライブラリの上限をすり抜けた画像に備えて、画像の処理はメインプロセスと別のプロセスに分け、メインプロセスとは別の cgroup に入れてメモリの上限を付けます。同じ cgroup に入れると、OOM killer がメインプロセスを選ぶこともあります。

処理するプロセスが例外で終わった時も、SIGKILL や SIGSEGV で止まった時も、親のプロセスがエラーとして扱います。アドレス空間の上限を併せて付けるなら、libvips のようにスレッドの多いライブラリでは RSS より余裕を持たせます。

メモリのほかにも、処理の時間・同時に処理する数・一時ファイルの容量に上限を付けます。本記事でも、ヘッダだけの PNG の縮小に 27 秒かかり、libvips が全体を一時ファイルに展開する設定では、一時ファイルが 30 GB を超えました。最後に、受け付けた画像の大きさと、処理した時に計測した RSS のピークを記録しておくと、上限が用途に合っているかを後から確かめられます。
