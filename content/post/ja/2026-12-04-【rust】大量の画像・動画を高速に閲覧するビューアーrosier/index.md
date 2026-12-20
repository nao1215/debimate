---
title: 【Rust】大量の画像・動画・漫画を高速に閲覧するビューアーrosier
type: post
date: 2026-12-04
draft: false
categories:
- プログラミング
- OSS
tags:
- rust
- oss
cover:
  image: images/tour-cover.webp
  alt: rosier のライブラリに花・女性・フクロウ・ウミガメの写真が並んでいる画面
  hidden: false
---

2026/12/20追記：v0.13.0 の内容に更新しました。

画面に写っている写真・漫画・動画のライセンスは、記事の末尾に記載しています。

---

### 前書き

画像・動画ビューアー [nao1215/rosier](https://github.com/nao1215/rosier) をリリースしました。

rosier は、数万枚の写真や動画が入ったフォルダーを高速に表示します。最大 4 つの画像・動画を同時に表示でき、漫画も読めます。Linux・Windows・macOS で動作し、11 の言語に対応しています。フォルダーはその場で読み込むだけで、ファイルの移動・名前の変更・アップロードはしません。View 以外の機能をもたせると、機能追加をし続ける羽目になるので、意図的に機能を絞っています。

{{< figure src="images/tour.webp" link="https://github.com/nao1215/rosier" alt="rosier の一通りの操作。ライブラリを見て、フクロウの写真を順に見て拡大し、動画を再生し、漫画を 2 ページずつ読み、4 つのスライドショーを同時に流し、ライブラリの上にピクチャーインピクチャーを出す" caption="rosier の一通りの操作（Linux で録画。実際の速さのまま）" width="700" align="center" >}}

<br>

rosier は Rust 製であり、GUI には Zed エディタの GUI ライブラリ [gpui](https://www.gpui.rs/) を使っています。動画の再生には [libmpv](https://mpv.io/) を使っています。

---

### 開発背景

前提ですが、私は Linux ユーザーです。画像・動画ビューアーは、Linux 向けだけでも多数あります。それでも開発した理由は、私の用途にベストなビューアーを探すのが大変だったからです。運よく見つけても、メンテナンスが続くかという問題が付きまといます。ちなみに、試しに 1 つインストールしたら、ディレクトリの選択方法が分かりませんでした。

もう 1 つの動機は、GitHub Sponsors と Star です。不純な動機。GitHub Sponsors の獲得者（国内上位 100 名）を調べたところ、以下の傾向がありました。

1. GitHub Sponsors の機能が提供された頃から有効にしている
2. 何らかのコミュニティに貢献している
3. フォント、キーボード、クリップボードなど、普段使いするソフトウェアの開発者である

私が短期で狙えるのは 3 です。しかし、私の OSS は開発者向けのものがほとんどです。一般ユーザー（かつ自分）が使うアプリを考えたところ、画像ビューアーが候補に上がりました。競合は多いですが、高速・高解像度・大規模・ユーザーフレンドリーを軸にすれば差を出せると考え、閲覧に特化する方針にしました。

大きく稼ぐために開発するわけではなく、私の OSS の中で最も Star を稼ぎ、ついでに Sponsors が増えれば良いという考え方です。他アプリの有料機能を無料で提供すれば存在感を示せるだろうと、ダーティーな戦略を考えています。その一方で、切り抜き、スクショに書き込みなどの機能が個人的には欲しかったのですが、そこは我慢してビューアー機能だけに絞っています。

---

### 起動の速さ

写真 1 枚を指定して起動し、写真が表示されるまでの秒数を下図に示します。高速なビューアーとして知られる nsxiv・imv・pqiv・feh も比較対象に加えました。rosier は 12 MP の JPEG を 0.10 秒、50 MP の JPEG を 0.13 秒、12 MP の HEIC を 0.20 秒で表示しました。12 MP の JPEG は nsxiv と同じで、50 MP の JPEG と HEIC は比較した中で最速です。

{{< figure src="images/bench-open.webp" link="https://github.com/nao1215/rosier#faster-than-the-viewers-you-know" alt="写真 1 枚を指定して起動してから表示されるまでの秒数（12 MP JPEG、50 MP JPEG、12 MP HEIC の順）。rosier 0.10、0.13、0.20。nsxiv 0.10、0.28、0.62。imv 0.12、0.28、0.66。pqiv 0.25、0.58、0.75。feh 0.12、0.40、0.63。qimgv 0.22、0.34、HEIC は開けない。qView 0.28、0.57、0.79。geeqie 0.42、0.52、0.94。Gwenview 0.49、0.63、1.36。Loupe 0.55、0.71、1.02" caption="写真 1 枚を開くまでの秒数（10 回の中央値、短いほど速い）" width="700" align="center" >}}

<br>

写真 20,000 枚のフォルダーを指定して起動し、最初の画面にサムネイルが並ぶまでの秒数を下図に示します。rosier は初回 0.21 秒、2 回目 0.10 秒でした。初回は nsxiv（0.17 秒）に負けましたが、2 回目は nsxiv の約 1.6 倍の速さです。imv・qView・geeqie・Loupe はサムネイルの一覧を表示する機能がないため、図では「no thumbnail grid」としています。

{{< figure src="images/bench-folder.webp" link="https://github.com/nao1215/rosier#faster-than-the-viewers-you-know" alt="写真 20,000 枚のフォルダーを指定して起動してから、最初の画面のサムネイルが並ぶまでの秒数（初回と 2 回目）。rosier 0.21 と 0.10。nsxiv 0.17 と 0.16。pqiv 11.93 と 11.89。feh は 180 秒以内に表示されない。qimgv 0.86 と 0.54。Gwenview 1.79 と 1.76。imv・qView・geeqie・Loupe はサムネイル一覧の機能がない" caption="写真 20,000 枚のフォルダーを開くまでの秒数" width="700" align="center" >}}

<br>

一方で、メモリは他のビューアーより多く使います。表示している写真の前後をあらかじめデコードしておき、次の写真をすぐに出すためです。メモリと引き換えに、速さを得ています。

{{< figure src="images/bench-memory.webp" link="https://github.com/nao1215/rosier#faster-than-the-viewers-you-know" alt="写真 1 枚を開くときのメモリの最大値（MB、12 MP JPEG、50 MP JPEG、12 MP HEIC の順）。rosier 736、755、790。nsxiv 50、202、119。imv 87、245、138。pqiv 124、500、144。feh 54、201、112。qimgv 120、267、HEIC は開けない。qView 329、505、612。geeqie 263、329、273。Gwenview 199、334、253。Loupe 431、470、373" caption="写真 1 枚を開くときのメモリ（10 回の中央値、小さいほど少ない）" width="700" align="center" >}}

<br>

計測条件は以下の通りです。最初の画面に並ぶサムネイルの数は、rosier が約 30 枚、nsxiv と pqiv が 91 枚、qimgv が 50 枚、Gwenview が 77 枚で、ビューアーごとに違います。

| 項目 | 条件 |
|---|---|
| PC | Ubuntu 26.04、AMD Ryzen AI Max+ 395 |
| ウィンドウ | 各ビューアーを 1920 × 1080 で最大化 |
| 計測方法 | 起動から画面が変わらなくなるまで、10 回の中央値 |
| メモリ | ビューアーと、ビューアーが起動したプロセスの合計（PSS）の最大値、10 回の中央値 |
| バージョン | nsxiv 33、imv 5.0.1、pqiv 2.13.3、feh 3.11.2、qimgv 1.0.2、qView 7.1、geeqie 2.6.1、Gwenview 25.12.3、Loupe 50.0 |
| キャッシュ | 初回はビューアーのキャッシュを空にし、2 回目は前回の起動で作ったキャッシュを使用。GPU ドライバーのシェーダーキャッシュは、デスクトップと同じく残す |
| 計測用の画像 | [scripts/bench/inputs.py](https://github.com/nao1215/rosier/blob/main/scripts/bench/inputs.py) で毎回同じものを生成 |

<br>

上記 PC では、200,000 ファイルのインデックス作成が 0.23 秒（ファイルが OS のキャッシュにある状態）、2 回目の起動が 0.04 秒、21,000 枚のスクロールが 60 fps、4 本の動画（4K と 1080p）の同時再生が CPU 1.3〜1.8 コア分でした。

---

### 高速化を実現したポイント

rosier の主な工夫を下表に示します。基本的には、キャッシュと遅延読み込みが中心です。

| 工夫 | 内容 |
|---|---|
| JPEG を縮小しながらデコード | [libjpeg-turbo](https://libjpeg-turbo.org/) で、元の 1/2〜1/8 の大きさに直接デコード |
| サムネイルのキャッシュ | 1 回だけ作り、ディスクに保存 |
| 表示中のタイルから作成 | 画面に表示されているタイルのサムネイルから作り、スクロールで通り過ぎた箇所はサムネイルを作らない |
| 後続画像を事前に用意 | 表示中に、後続の画像をバックグラウンドでデコード |
| インデックス結果を先行で表示 | SQLite に保存した一覧を先に表示し、フォルダーの再スキャンは後で実施 |
| libmpv を後から読み込む | 動画などを開いた時だけ読み込み<br>（JPEG を開く時間が 0.145 秒から 0.126 秒に） |
| 開いたファイルを先に登録 | 指定されたファイルだけを先にインデックスに入れて表示し、フォルダーの残りは後で読み込む |
| ウィンドウの準備中にデコード | 指定された写真を、GPU とウィンドウの準備と並行してデコード<br>（上の行と合わせて、12 MP の JPEG を開く時間が 0.18 秒から 0.11 秒に） |
| HEIC の縮小を 1 スレッドに | libmpv（zimg）が 1 枚の縮小を全コアに分けており、かえって遅かった<br>（12 MP の HEIC の縮小が 0.37 秒から 0.14 秒に） |
| ファイル情報を全コアで読む | 1 つのフォルダーにある大量のファイルの情報を並列に読み取り<br>（200,000 ファイルのインデックス作成が 0.53 秒から 0.23 秒に） |

---

### ライブラリ機能

フォルダーを登録すると、写真と動画をサムネイルで一覧します。名前・撮影日・更新日・サイズで並べ替えられ、お気に入りと星（1〜5）を付けられます。サムネイルは正方形のほか、写真の縦横比を保ったまま行に詰めて並べることもできます。透過した画像は、背景を市松模様で表示します（標準的な仕組み）。起動中にフォルダーへ追加したファイルも、自動で同期して一覧に表示します。

サイドバーには、フォルダーをツリーで表示します。画面はシステムの設定に合わせてライトとダークが切り替わり、ステータスバーのボタンで固定もできます。

{{< figure src="images/library-light.webp" link="https://github.com/nao1215/rosier#features" alt="上のライブラリ画面を、ライトの配色で表示したもの" caption="ライトの配色" width="700" align="center" >}}

<br>

下図は、23,112 枚の写真をスクロールしている様子です。

{{< figure src="images/library-23k.webp" link="https://github.com/nao1215/rosier#features" alt="23,112 枚の写真をスクロールし、末尾まで飛び、タイルの大きさを変えて、写真を拡大する様子" caption="23,112 枚の写真をスクロールする（実際の速さのまま）" width="700" align="center" >}}

<br>

{{< figure src="images/library.webp" link="https://github.com/nao1215/rosier#features" alt="ライブラリの画面。透過した背景の花が市松模様の上に並び、女性・フクロウ・ウミガメ・海の写真もある" caption="ライブラリ（透過した画像は市松模様の上に表示）" width="700" align="center" >}}

<br>

{{< figure src="images/owls.webp" link="https://github.com/nao1215/rosier#features" alt="フクロウの写真のフォルダーを開いた画面" caption="フォルダー単位の表示" width="700" align="center" >}}

写真の上でポインターを動かすと、下に出る操作バーのすぐ上に、前後の写真がフィルムストリップとして写真に重なって並びます。macOS の Dock のように、ポインターの下のサムネイルほど大きく表示されます。クリックするとその写真に移り、端で止めると帯が流れて次のフォルダーの写真まで進みます。

{{< figure src="images/filmstrip.webp" link="https://github.com/nao1215/rosier#features" alt="写真の上で、ポインターの下のサムネイルほど大きく並び、右端で止めると次のフォルダーまで帯が流れ、クリックでその写真に移る様子" caption="フィルムストリップ" width="700" align="center" >}}

---

### 比較とズーム

画面を 2 つに分けて、写真を並べて比べられます。ズームとスクロールは、両方の画面で同期できます。4K の画像を拡大しても、画素はボケずに表示されます。

{{< figure src="images/compare.webp" link="https://github.com/nao1215/rosier#features" alt="2 つの画面に、フクロウの写真を 1 枚ずつ並べた画面" caption="2 枚の写真を並べて比べる" width="700" align="center" >}}

<br>

| 4K の画像 | 拡大した様子 |
|---|---|
| ![桜の下、古い日本家屋が並ぶ通りに立つ女性の 4K イラスト](images/picture-4k.webp) | ![同じイラストの顔を拡大した画面](images/picture-4k-zoomed.webp) |

---

### 撮影情報（EXIF）とプロンプトの表示

写真の撮影情報（カメラ、レンズ、絞り、シャッター速度、ISO 感度、撮影日）とヒストグラムを表示できます。画像生成 AI で作った画像なら、プロンプト・ネガティブプロンプト・シードなどの設定も表示します（AUTOMATIC1111、Forge、ComfyUI、NovelAI が画像に書き込んだもの）。

{{< figure src="images/info.webp" link="https://github.com/nao1215/rosier#features" alt="砂丘の写真と情報パネル。Canon EOS 5DS R、24-105 mm、f/11、1/50 秒、ISO 100" caption="撮影情報のパネル" width="700" align="center" >}}

---

### 4 画面と、ピクチャーインピクチャー

画面は 1・2・4 つに分けられ、それぞれ別のフォルダー、スライドショー、シャッフル、音量、ミュートを設定できます。下図は、4 つのスライドショーを同時に流す例です。令和の若者が動画を同時視聴すると耳にしたので、この機能を導入しました。嘘です、私が AI 生成した画像のブレを見比べるために実装しました。

{{< figure src="images/split-4-slideshow.webp" link="https://github.com/nao1215/rosier#features" alt="画面を 4 つに分け、それぞれ別のスライドショーを同時に流している画面" caption="4 つのスライドショーを同時に流す" width="700" align="center" >}}

<br>

ピクチャーインピクチャーにすると、画面を小さなウィンドウで再生したまま、ライブラリを見られます。

{{< figure src="images/pip.webp" link="https://github.com/nao1215/rosier#features" alt="画面が小さなウィンドウで再生を続け、その下でライブラリを見ている様子" caption="ピクチャーインピクチャー" width="700" align="center" >}}

---

### 動画再生

MP4、MKV、MOV、WebM など、libmpv で再生できる動画を再生できます。再生速度は 0.25〜4 倍で、コマ送り、音声トラック、字幕、チャプター、A-B リピートに対応しています。音の小さい動画向けに、音量は 150% まで上げられます。シークバーにポインターを置くと、その位置のコマを表示します。

{{< figure src="images/video.webp" link="https://github.com/nao1215/rosier#features" alt="Big Buck Bunny を再生し、操作バーを出して、シークバーに沿ってポインターを動かすと各位置のコマが表示され、クリックでそこへ飛ぶ様子" caption="動画の再生（映像は Big Buck Bunny）" width="700" align="center" >}}

<br>

{{< figure src="images/seek-preview.webp" link="https://github.com/nao1215/rosier#features" alt="シークバーに沿ってポインターを動かすと、各位置のコマと時刻が表示される様子" caption="シークバーのプレビュー" width="700" align="center" >}}

<br>

ライブラリでは、動画のタイルにポインターを置くと、音を消して再生します。途中まで見た動画は「続きを見る」に並び、続きから再生できます。

{{< figure src="images/library-video.webp" link="https://github.com/nao1215/rosier#features" alt="動画のタイルにポインターを置くと音を消して再生し、タイルには長さが表示され、途中で止めた動画が続きを見るに並んでいる様子" caption="ポインターを置いたタイルを再生する" width="700" align="center" >}}

<br>

動く写真（モーションフォト）は、開くと数秒の動きを 1 回再生し、静止画に戻ります。360° と VR180 の写真・動画は、ヘッドセットが無くても、ドラッグで向きを変えて見回せます。

{{< figure src="images/motion-photo.webp" link="https://github.com/nao1215/rosier#features" alt="モーションフォトを開くと、静止画の上で数秒の動きが 1 回再生され、静止画に戻る様子" caption="モーションフォト" width="700" align="center" >}}

---

### 漫画

漫画のアーカイブ（ZIP・CBZ、RAR・CBR、7z・CB7）と、画像の EPUB・PDF を読めます。1 ページずつ、2 ページの見開き、縦に長くつなげたスクロールの 3 通りで表示でき、右開きと左開きを選べます。スキャン画像のフォルダーも読めます。

Kindle のようなしおりを挟め、前回読んだページから再開します。最後のページまで読むと、同じフォルダーにある次の巻を開きます。見開きのスキャン（2 ページで 1 枚の画像）は 1 枚で表示するか 2 つに分けるかを選べ、ページの白い余白を切り落として表示することもできます。

{{< figure src="images/comics.webp" link="https://github.com/nao1215/rosier#features" alt="Pepper&Carrot の各話がページ数付きで本棚に並び、1 話を表紙から開いて、2 ページずつめくる様子" caption="見開きで読む（漫画は Pepper&Carrot）" width="700" align="center" >}}

<br>

{{< figure src="images/comics-vertical.webp" link="https://github.com/nao1215/rosier#features" alt="Pepper&Carrot の 1 話を、縦に長くつなげたページとしてホイールでスクロールする様子" caption="縦に長くつなげて読む" width="700" align="center" >}}

---

### 対応形式など

| 項目 | 内容 |
|---|---|
| 画像 | JPEG、PNG（APNG を含む）、GIF・WebP（アニメーションを含む）、BMP、TIFF、AVIF、HEIC、JPEG XL、SVG、PSD、Netpbm、カメラの RAW（CR2、NEF、ARW、DNG。カメラが埋め込んだプレビューを表示）。埋め込みの色プロファイル（Display P3、Adobe RGB）に従って表示し、HDR の画像はトーンマッピングして表示 |
| 本 | ZIP・CBZ、RAR・CBR、7z・CB7、画像の EPUB・PDF、スキャン画像のフォルダー |
| 動画 | MP4、MKV、MOV、WebM、AVI、MPEG-TS、WMV、FLV など、libmpv で再生できるもの |
| 状態の保存 | 画面の分割、ライブラリの表示、各動画の再生位置、各本の読んだページ |
| プライベートモード | Ctrl + Shift + N。オンの間は、再生位置・続きを見る・前回の表示を記録しない |
| 言語 | 11 言語（システムの設定に従う） |

<br>

キー操作は、rosier の中で `?` を押すと一覧できます。ウィンドウを開かずに、フォルダーをライブラリに追加する `rosier add` や、スキャンする `rosier scan` などのコマンドもあります。

---

### インストール

Windows は Microsoft Store から、macOS は Homebrew からインストールできます。Linux は [Releases](https://github.com/nao1215/rosier/releases) から OS に合うファイルをダウンロードします。

| OS | 形式 |
|---|---|
| Windows | [Microsoft Store](https://apps.microsoft.com/detail/9mzhbm21ch39)（x64）、Scoop、zip（libmpv を同梱） |
| macOS | Homebrew（Apple silicon）、`.dmg`、zip（libmpv を同梱） |
| Linux | `.deb`、`.rpm`、`.apk`（Alpine Linux）、`.AppImage`、`.tar.gz`、crates.io |

<br>

Ubuntu・Debian では、ダウンロードしたファイルを次のようにインストールします。

```sh
sudo apt install ./rosier-*-x86_64-unknown-linux-gnu.deb
```

macOS では Homebrew でもインストールできます。

```sh
brew install --cask nao1215/tap/rosier
```

Windows の zip に入ったプログラムには署名が無く、macOS の `.dmg` と zip のアプリは Apple の公証を受けていないので、初回の起動で警告が出ます。起動の手順は README に書いています。

---

### 名前の由来

rosier の名前は、LUNA SEA の曲「ROSIER」から取りました。特に意図がないです。

高速さを売りにしたかったので、スラッシュメタルの曲名（例：whiplash）から命名するつもりでしたが、いつの間にか ROSIER になっていました。[チーチー ROSIER](https://www.mcdonalds.co.jp/company/news/2026/1102a/) を耳にしたからかもしれません。ROSIER のように人気となったら嬉しいですね。

---

### 画像のライセンス

本記事の画像は rosier の README から引用しています。rosier の画面は MIT ライセンスです。画面に写っている写真・壁紙・動画は、それぞれの作者のライセンスに従います。一覧は [docs/images/CREDITS.md](https://github.com/nao1215/rosier/blob/main/docs/images/CREDITS.md) にあります。CC BY-SA の写真が写っている画面と録画は、CC BY-SA 4.0 です。

- 写真：Wikimedia Commons と Unsplash（作者とライセンスは CREDITS.md）
- 漫画：[Pepper&Carrot](https://www.peppercarrot.com)（David Revoy、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0)）第 21〜28 話
- 動画：Big Buck Bunny、Sintel、Tears of Steel（Blender Foundation、[CC BY 3.0](https://creativecommons.org/licenses/by/3.0)）
- 4K のイラスト：README のために画像生成モデルで作ったもの（rosier と同じ MIT ライセンス）

---

### 最後に：自分向けのツール開発は体験が良い

GitHub Sponsors を狙ったと書きつつ、自分の課題を解決するために rosier を作ったので、使い勝手が完璧です。開発前の個人的な要件である「子供の写真をストレスなく見たい」「画像を並べて、AI 生成した画像の服装ブレを見比べたい」は、実現できました。個人的に、最高のツールになりました。

その一方で、自分向けであっても、導入を躊躇している機能があります。前提として、バッサリと落とした機能は、編集系の機能です。前述したように、編集系は機能追加に終わりがなく、速度が遅くなる可能性があります。導入を躊躇している機能は、セマンティック検索（意味検索。例：「赤い服を着た人」と検索して画像を探す）、人物判定、低解像度のアップスケーリングです。

これらの機能を精度高く実現するには、機械学習モデルが必要です。モデル配布は、煩雑なインストール手順になりがちです。モデルサイズも大きいです。プラグイン方式を採用した場合、必要な人だけが任意のタイミングでモデルをダウンロードする形になりますが、開発者視点ではプラグイン用 API のメンテナンスが必要になります。機械学習モデルを使わない案をアップスケーリングで試しましたが、ノイズが出たので諦めました。

まずは、rosier が広まり、ユーザーから要望が出るまでは様子を見たいと思います（それか、自分が激しく機能を欲した場合に実装します）。
