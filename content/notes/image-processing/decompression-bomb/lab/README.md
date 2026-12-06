# Decompression Bomb のノートの実験

Python 3.13 と [uv](https://docs.astral.sh/uv/) で動かす。使うライブラリは pyproject.toml と uv.lock の通り（Pillow 13.0.0、pyvips 3.1.1（libvips 8.18.8 の同梱バイナリ）、numpy 2.2.6、matplotlib 3.10.7）。
ImageMagick は Ubuntu の imagemagick パッケージ（7.1.2-18、Q16）で、/etc/ImageMagick-7/policy.xml はパッケージが入れたまま。
2026-12-06 に Ubuntu 26.04.1（カーネル 7.0.0-44、メモリ 64 GB、32 スレッド）で取った。

作るファイルは全て自分の PC の中で使い、外のサービスには送らない。
どれも数 KB〜数 MB で、デコードした後の画素だけが大きい。

| ファイル | 内容 |
|---|---|
| bombs.py | 実験に使う画像を作る。PNG は行を少しずつ zlib で圧縮しながら書き、画像全体をメモリに置かない。出力は output/bombs.txt（ファイル名とバイト数） |
| measure.py | 画像を 1 つずつ別のプロセスでデコードし、RSS のピーク（wait4 の ru_maxrss）・経過秒・終了状態を出す。series は RSS を 10 ms ごとに取る |
| guard.py | ヘッダの幅と高さで画像を拒否する書き方（Pillow は警告を例外にして上限を下げ、libvips はヘッダの画素数を比べて fail_on を付ける）を、全てのファイルに当てる。出力は output/guard.txt |

| 出力 | 内容 |
|---|---|
| output/pillow.txt | Pillow の open だけ、既定の上限で load、MAX_IMAGE_PIXELS = None で load、JPEG の draft、thumbnail |
| output/vips.txt | libvips のヘッダだけ、thumbnail、access="sequential" と "random" で全体の平均、VIPS_BLOCK_UNTRUSTED=1 |
| output/vips_as3g.txt | vips.txt と同じ測定を、アドレス空間の上限 3 GB で行ったもの。RSS が小さい処理でも Cannot allocate memory で失敗する |
| output/magick.txt | magick identify と magick <ファイル> -resize 256x256 |
| output/series.txt、series_*.tsv | 20000×20000、RGBA の PNG を Pillow の load と libvips の thumbnail で処理した時の RSS の時系列（経過秒、MB） |
| output/extra.txt | 上限 3 GB で止まった WebP を上限 8 GB で測り直したもの、libvips の fail_on の違い |
| output/series_oom_kernel.txt、series_journal.txt | cgroup の上限（systemd-run --user --scope -p MemoryMax=1G -p MemorySwapMax=0）で同じ PNG を Pillow で load し、カーネルの OOM killer に止められた時のログ（journalctl -k と journalctl --user の該当行） |

```sh
uv run python bombs.py work/bombs > output/bombs.txt
uv run python measure.py work/bombs pillow 3G > output/pillow.txt
uv run python measure.py work/bombs vips 8G > output/vips.txt
uv run python measure.py work/bombs magick 3G > output/magick.txt
uv run python measure.py work/bombs series 3G > output/series.txt
uv run python measure.py work/bombs extra 3G > output/extra.txt
prlimit --as=8589934592 -- uv run python guard.py work/bombs > output/guard.txt
```

measure.py は子プロセスに prlimit でアドレス空間の上限（RLIMIT_AS）を付ける。
上限を超える確保は子プロセスの中で失敗するので、PC 全体のメモリもカーネルの OOM killer も巻き込まない。
アドレス空間は確保しただけのメモリも数えるので、スレッドの多い libvips は 8 GB にした（3 GB では vips_as3g.txt の通り失敗が混ざる）。

最初の測定は systemd-run の cgroup の上限（MemoryMax）で行い、上限を超えた子プロセスはカーネルの OOM killer に止められた。
series_oom_kernel.txt と series_journal.txt はその時のログで、今の measure.py では再現しない（cgroup の上限は使わない）。

一時ファイル（TMPDIR と MAGICK_TMPDIR）は work/tmp に置く。
access="random" の libvips は大きな画像をこの一時ファイルへ展開するので、png_header_100000.png では一時ファイルが 30 GB を超えるまで書き出したのを確かめた（その後 232.8 秒で Cannot allocate memory で失敗）。空きの少ないディスクでは、measure.py の該当のループからこのファイルを外す。

RSS と大きさの MB・KB は 2^20・2^10 バイト。
