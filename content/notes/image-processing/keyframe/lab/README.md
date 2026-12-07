# Keyframe のノートの実験

Python 3.13 と [uv](https://docs.astral.sh/uv/) で動かす。使うライブラリは pyproject.toml と uv.lock の通り（PyAV 16.0.1（libavcodec 62.11.100 を同梱）、numpy 2.2.6、Pillow 13.0.0、matplotlib 3.10.7）。
動画の切り出しとエンコードには FFmpeg 8.0.1（Ubuntu の ffmpeg 8.0.1-3ubuntu2、libx264 を含む）と ffprobe を使う。
2026-12-07 に Ubuntu 26.04.1（カーネル 7.0.0-44、AMD Ryzen AI Max+ 395）で取った。

| ファイル | 内容 |
|---|---|
| make_clips.py | Big Buck Bunny の 60 秒目から 60 秒を切り出し、左上にコマの番号を焼き込んで clips/ にエンコードする。default.mp4 は libx264 の既定のキーフレームの間隔、g<N>.mp4 は N コマごとに固定した間隔 |
| common.py | ffprobe でコマとパケットを読む処理と、PyAV でシークしてデコードしたコマの数と時間を測る処理 |
| measure.py | default.mp4 のコマの種類と容量、ファイルに並ぶ順、6 コマごとのシーク先での正確なシークとキーフレームへのシークの時間。出力は output/measure.txt |
| gop.py | g<N>.mp4 と default.mp4 の容量とシークの時間。出力は output/gop.txt |
| trace.py | コマ 222 へ正確にシークした時、デコードしたコマごとの経過時間。出力は output/trace.txt |
| cut.py | 12 秒目から 4 秒を `-c copy` と再エンコードで切り出し、入ったコマを元の動画のコマの番号で調べる。出力は output/cut.txt |

元の動画は Blender Foundation の [Big Buck Bunny](https://peach.blender.org/)（CC BY 3.0、(c) copyright 2008, Blender Foundation / www.bigbuckbunny.org）の 720p 版で、make_clips.py が source/ に無ければ配布元から取ってくる（リポジトリには入れていない）。
ノートの図のうち動画のコマを使ったもの（cut.webp）は、元の動画のライセンスに従う。

libx264 の設定は crf 23・preset medium で、default.mp4 のキーフレームに関わる値はファイルに書かれた設定の通り keyint=250・keyint_min=24・scenecut=40・bframes=3・b_pyramid=2・open_gop=0（x264 core 165）。b_pyramid=2 なので、連続する B フレームの真ん中も参照に使われ、ファイルの順は I0・P4・B2・B1・B3 になる。
g<N>.mp4 は `-g N -keyint_min N -sc_threshold 0` で、シーンの切り替わりでもキーフレームを足さない。

シークの時間は、PyAV で `container.seek(目的の時刻, backward=True, any_frame=False)` を呼んでから、目的のコマ（キーフレームへのシークでは最初のコマ）がデコードされるまでの時間。
デコードは 1 スレッドで、3 回（gop.py は 2 回）測った最小値を使った。gop.py の default の行は measure.py とは別に測ったので、平均と最大の値が少し違う（79.5 ms と 78.4 ms、216.8 ms と 215.2 ms）。ノートの表の「x264 の既定」の行は measure.py の値を使った。

```sh
uv run python make_clips.py
uv run python measure.py > output/measure.txt
uv run python gop.py > output/gop.txt
uv run python trace.py > output/trace.txt
uv run python cut.py > output/cut.txt
```

default.mp4 にはコマ 16 に I フレームがあるが、キーフレームではない（ffprobe の key_frame が 0）。libx264 が keyint_min より短い間隔でシーンの切り替わりを見つけた時は、IDR ではない I フレームを置く。
`-c copy` で切った cut_copy.mp4 は、ffprobe の nb_frames が 115 で、edit list に従ってデコードすると 98 コマ、無視すると 115 コマが出る。
