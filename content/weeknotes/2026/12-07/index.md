---
title: "2026/12/07週"
date: 2026-12-07T00:00:00+09:00
---

#### ブラックフライデーにモニタの買い替えを検討。検討だけ

ブラックフライデーでモニタの新調を検討したが、手が出なかった。私が利用しているウルトラワイドモニタは、2021年に購入した LG の 34WL500-B である。34インチ、2560×1080、リフレッシュレート 75Hz で、昨今のモニタと比べるとスペックが古めかしい。USB 給電もない。

{{< figure src="lg-34wl500-b.webp" link="https://www.amazon.co.jp/dp/B07XVR3XN2?tag=debimate07-22" alt="LG 34WL500-B 34インチ ウルトラワイドモニタ" caption="LG の34インチウルトラワイドモニタ 34WL500-B。画像出典：[Amazonの商品ページ](https://www.amazon.co.jp/dp/B07XVR3XN2?tag=debimate07-22)" width="600" align="center" >}}

古めかしいとはいえ、現役で問題なく使えている。JTC で資産管理をしていた経験から、「モニタを10年ほど使い潰せ」ぐらいのノリで考えているため、積極的に買い替える理由がなかった。古いモニタを有効活用しようにも、ウルトラワイドモニタは横に 2 台並べるには長すぎ、画面を縦にすると縦方向に存在感が出てしまう。

現実的に考えると、グレードアップを体感するには 40インチウルトラワイド 1 枚だけあればいい。しかし、下図が示すように、40インチはまだお高めだ。新規参入メーカーの製品なら手が出る価格帯だが、LG と Dell 以外は品質面で不安が残る。年を取っていくらでも待てるようになったので、価格が下がるのを待ちたい。現行モニタを壊れるまで使い倒すぞ。

{{< figure src="ultrawide-40-price.webp" alt="40インチ 5K2K ウルトラワイドモニタ5機種の価格。Dell U4025QW 25.1万円、LG 40U990A-W 19.0万円、LG 40WP95C-W 16.8万円、4AM 4Z40QW 12.0万円、INNOCN 40C1U 9.0万円" caption="40インチ 5K2K ウルトラワイドモニタの価格。2026年12月6日時点で、4AM 4Z40QW は Amazon の販売価格、それ以外の4機種は価格.com の最安価格を取得した" width="700" align="center" >}}

結論としては、ブラックフライデーに面白いものは何も買わなかった。サンタ業を果たすため、オモチャを買っただけだ。私がサンタだ。

----

#### GUIアプリをE2Eするためのkago（加護）を公開

画像・動画・漫画 Viewer の [rosier](https://github.com/nao1215/rosier) を公開した流れで、当然のごとくスクショベースの E2E テスト環境が欲しくなった。最初は、スクリプトで頑張っていた。それでは辛くなり、CLI 向け E2E テストツールの [atago](https://github.com/nao1215/atago) の GUI 版を作ろうと考えた。その名は、[nao1215/kago](https://github.com/nao1215/kago) だ。由来は、[この weeknotes](/weeknotes/2026-11-30/33bf57496633/) を読めば分かる。

棲み分けとしては、Web ブラウザのテストでは [Playwright](https://playwright.dev/)、OS 全体のテストでは [openQA](https://open.qa/)、そしてネイティブ GUI アプリでは kago だ。kago は、YAML ファイルにテスト定義を書き、ヘッドレスコンポジタで実際のアプリケーションを起動し、キー入力、テキスト入力、クリック、ドラッグ、ホイールスクロールなどの操作を送信する。そして、ウィンドウの画面を承認済みのスクリーンショットと比較する。正直、品質面はこれからだ。

下図が実行画面であり、atago と同じようにドットがスコスコする。説明のために GUI を表示しながらテストしているが、画面にウィンドウを表示せずに動かせる。

{{< figure src="kago-demo.webp" link="https://github.com/nao1215/kago" alt="kago が rosier のシナリオ 16 個を 4 並列で実行し、4 つのディスプレイを操作する様子" caption="rosier のシナリオ 16 個を 4 並列で実行。右は kago が操作する 4 つのディスプレイ。出典：[nao1215/kago](https://github.com/nao1215/kago)" width="800" align="center" >}}

kago は、下表に示す GUI ライブラリ・ツールで動作確認済みである。GUI アプリ E2E テスティングツールとしては、かなり限定的な対応と言える。GUI は魔境だった。私の主戦場（？）の Linux 環境ですら、[X Window System](https://www.x.org/guide/concepts/) 上でしか正常に動作しない。[Wayland](https://wayland.freedesktop.org/) 対応はこれからだ。それが終わると、Windows・macOS 向けの GUI 対応が始まる。しかし、私が開発環境を持っていないため、断念するかもしれない。

| ツールキット | アプリ |
|---|---|
| GTK 3 / GTK 4 | gedit、GNOME Calculator、GNOME Text Editor、gtk3-demo、gtk4-demo |
| Qt 6 | FeatherPad、Qt の標準ダイアログ、ウィジェットギャラリー |
| Electron / Chromium | Visual Studio Code、Google Chrome |
| Rust | egui、iced |
| その他 | GIMP、Tk、wxPython、Java Swing、SDL2、xeyes |

<br>

最初は、iOS・Android アプリもテストできるように設計する予定だったが、さっさと機能を落として正解だった。まずは自分が必要な範囲から作り込むべきだ。それは、LLM 時代でも変わらない。

余談だが、rosier は負荷耐久試験でメモリリークを探すなどしていて、「GUI 開発は面倒だな」と思いながら試験している。最近は「そこらの会社より QA しているのでは？」という気持ちになってきた。

----

#### 開発とQAが激しくてPC1台では足りない

最近は、Claude と Codex、ComfyUI（画像生成）を常に動かし続けている。QA 基準が高くなり、Mutation Testing、競合との速度比較、負荷耐久試験、画像生成ワークフローによる画像検証など、「CPU とメモリを浪費しているが、本当に必要なんかコレ？」と疑いの目を向けたくなる奇行を続けている。

同時に動かせない処理があったり、過負荷すぎて PC が落ちたりしている。下図を見ると、まだ余裕は感じられるが、異常終了（主にメモリ不足、ストレージ不足）が断続的に発生している。さらに、クロスプラットフォーム対応をしているため、Linux・Windows・macOS の 3 環境が欲しくなる。

{{< figure src="cpu-time-daily.webp" alt="2026年10月1日から12月7日まで、1日のCPU使用量を1日中フル稼働させたスレッド数に換算した棒グラフ。10月はほぼ1本未満だが、10月末から増え、11月は1〜5本ほど使っている。シャットダウン処理なしで止まった日を三角で示しており、10月から12月1日までに12回ある" caption="1 日の CPU 使用量を、32 スレッドのうち何本を 1 日中フル稼働させたかに換算した値。systemd がプロセスの終了時に記録した CPU 時間から求めており、動き続けているプロセスの分は含まない" width="800" align="center" >}}

<br>

10 月末から CPU の使用量が増えた。確かに、それぐらいの時期から OSS リリースのペースが速まっているから、体感と一致する。直近 1 週間を時刻ごとに見ると、夜中にも山がある。

{{< figure src="cpu-usage.webp" alt="2026年11月29日から12月7日までの CPU 使用率を、横軸を時刻、縦軸を日付にして色の濃さで示した図。昼夜を問わず使用率の高い時間帯が散らばり、11月30日の15時台や12月7日の0時台は100%近い" caption="PC の CPU 使用率（32 スレッド）。sysstat が 10 分ごとに記録した平均値で、灰色は記録なし" width="800" align="center" >}}

昔は「皆さん、検証用 Android・iPhone を沢山持ってたり、ご自宅にサーバーがあったりと、熱心なことだ」と思っていたが、最近は私も片足を突っ込み始めたようだ。いや、私も検証用 Android を買ったり、携帯回線を 4 つ契約してテストしてたから、同じ穴の狢ではあったけど。

次に買う PC は [Googlebook](https://blog.google/products-and-platforms/platforms/android/meet-googlebook/) を想定していたが、今の開発状況が数ヶ月続くのであればハイスペックな PC を 1 台買うかもしれない。Windows OS も購入して、VM で動かしたい。現行 PC も退役せずに併用する。

もう一つ解決したい課題があり、夜間に PC がファン全開で唸っており、睡眠の質がかなり下がっている。自室にはノート PC を置き、ウォークインクローゼットに PC 2 台を押し込むのが理想ではないかと考えている。お金を稼がないと、実現できない。開発を止めるか、稼ぐかの 2 択だ。

----

#### ゼルダのはずるとゲーム＆ウオッチを購入

{{< figure src="zelda-gamewatch.webp" alt="ハナヤマのはずる ゼルダの伝説 マスターソードとハイリアの盾の箱 2 つと、ゲーム＆ウオッチ ゼルダの伝説の箱" width="700" align="center" >}}

<br>

[時のオカリナリメイクをクリア](/weeknotes/2026-11-30/5f884080f086/)した余韻で、ゼルダグッズを大人買いしてしまった。

- [ゲーム＆ウオッチ ゼルダの伝説](https://www.nintendo.co.jp/hardware/gamewatch/zelda/index.html)
- [はずる ゼルダの伝説 マスターソード](https://store-jp.nintendo.com/item/goods/VM_NSJ_8_CCAAA)
- [はずる ゼルダの伝説 ハイリアの盾](https://store-jp.nintendo.com/item/goods/VM_NSJ_8_CCAAD)

はずるは、オブジェ目的で購入した。調べたところ、[ゼルダシリーズのはずるは 6 種類展開](https://store-jp.nintendo.com/feature/feature_zelda_huzzle/)されていた。ゲーム＆ウオッチは、息子がそろそろゲームをする年齢なので、お試しで購入した側面がある。Nintendo Switch のゲームは、幼児には複雑すぎる。なお、私はゲーム＆ウオッチ世代ではないが、タコのゲームを見た記憶がある。予想よりも薄型で、大人の手では小さい。画面も小さい。

不思議なのは、同梱されている[夢をみる島](https://www.nintendo.com/jp/games/zelda-links-awakening/index.html)が DX 版ではないことだ。詳しくない人向けに説明すると、DX 版はカラーだ。今回のゲーム＆ウオッチに入っているのは、白黒だ。無印は 1993 年発売、DX は 1998 年発売なので、ゲーム＆ウオッチ世代（1980 年代）に近い作品を選択したのかもしれない。ゲームとして息子に渡すのであれば、ゲーム性が単純な[マリオのゲーム＆ウオッチがより適切だった](https://www.nintendo.co.jp/hardware/gamewatch/mario/index.html)。とはいえ、時計としてかなり活躍している。デスクシェルフに立てかけて置くと、リンクがちょこちょこ動いて可愛らしい。名前にウオッチが入っているだけはある。

----

#### ゼルダのはずる（パズル）が簡単すぎた

[一つ前のトピック](/weeknotes/2026-12-07/0cbc7367a12d/)で購入を報告したはずる。簡単に解けてしまって拍子抜けだった。ハイリアの盾は一瞬、マスターソードは設計を考えながらクルクルしてたら解けてしまった。難易度は LEVEL 4 と 6 だが、1 ぐらいではないか。息子はゼルダのオモチャ一式に興味津々で、奪い取って走り去っていった。

{{< figures height="24rem" >}}
{{< figure src="hazuru-shield.webp" alt="はずる ゼルダの伝説 ハイリアの盾を分解した様子。金色の盾、HYLIAN SHIELD と刻まれた台座、鍵の形をした棒の 3 つのパーツが机の上に並んでいる" caption="ハイリアの盾を分解した状態" width="300" >}}
{{< figure src="hazuru-sword.webp" alt="はずる ゼルダの伝説 マスターソードを分解した様子。銀色のマスターソード、ハイリアの紋章が刻まれた台座、円筒形のパーツ、凹凸のある板状のパーツの 4 つが机の上に並んでいる" caption="マスターソードを分解した状態" width="300" >}}
{{< /figures >}}

<br>

完全に余談だが、[Xiaomi モニター掛け式ライト](https://www.mi.com/jp/product/mi-computer-monitor-light-bar/)をオモチャと一緒に購入していた。デザインが洗練されていて文句はないのだが、感想としては「モニタのホコリが酷い……」だった。机の掃除用に準備した[激落ちくん高密度ブラシ トレループ](https://www.amazon.co.jp/dp/B0HNNVBMTL?th=1&linkCode=ll2&tag=debimate07-22&linkId=fd487e285ffb09adb00801c8e3d0ebd6&ref_=as_li_ss_tl)が早速役立った。

----

#### RosierをAlternativeToに登録申請（有料）

[画像・動画・漫画 Viewer の rosier](https://github.com/nao1215/rosier) を [AlternativeTo](https://alternativeto.net/) に登録申請した。AlternativeTo は、既存のソフトウェアや Web サービス、アプリの代替品・類似ツールをユーザーの評価や投票をもとに探せる無料の検索サイトである。Rosier は、一般ユーザー向けのアプリであるため、普段とは異なる宣伝媒体にトライした。開発者向けツールであれば、Reddit や Hacker News で宣伝している。

AlternativeTo に申請すれば、必ず掲載されるわけではない。審査キューには、数千件ものアプリが滞留しているらしい。有料の優先審査を申し込まないと、審査の土俵にすら上がれないと書かれていた。何事も経験なので、有料審査（25 USD）をお願いした。ここで勘違いしてはいけないのは、審査してもらえるだけで、掲載は確約されていない点だ。作り込んであるので、掲載されてほしい。

{{< figure src="alternativeto.webp" alt="AlternativeTo の Your app submissions 画面。通常の審査キューは数千件のアプリが滞留していて非常に長いという注意書き、支払い完了と優先審査は通常 1〜2 営業日という案内、rosier が Priority の印付きで優先キューに入っている様子が表示されている" caption="AlternativeTo の申請画面。rosier が優先審査のキューに入った" width="600" align="center" >}}

----

#### Awesome Goにatagoが掲載された

https://github.com/nao1215/atago

[Awesome Go に atago が掲載](https://github.com/avelino/awesome-go/pull/6976)された。しれっと、[Awesome Nostr に social terminal client（nstr）も掲載](https://github.com/aljazceru/awesome-nostr/pull/815) されていた。atago は自分で申請した。その一方で、nstr は他の方がいつの間にか申請を出していたようだった。最近はエゴサしてバグや評判、パッケージマネージャへの登録を追っているため、Awesome 系への登録にも気付けるようになった。

Awesome 系への掲載は合計で8個になった。次回は恐らく、[Mutation Testing ツールの gomagi](https://github.com/nao1215/gomagi) だと想定している。圧倒的な実行速度と導入しやすさで、今のところは競合を凌駕している。競合が追い上げてきているため、半年後は機能差がなくなっているかもしれない。現代は 1 週間もあれば、gomagi の機能を真似できる。優位に立ち続けるのは難しいだろう。

----

#### RosierがAlternativeToに掲載&追加宣伝の作業中

[25 USD 支払って申請](/weeknotes/2026-12-07/c994de3934d3/)を出していたが、[Rosier が AlternativeTo に無事掲載](https://alternativeto.net/software/rosier/about/)された。お金で殴るとはこのことだ。申請を進めるために有料フローを用意するビジネスモデルは、将来真似したい。プラットフォーマーは、事あるごとに金銭を要求するイメージがある。

{{< figure src="alternativeto_approved.webp" link="https://alternativeto.net/software/rosier/about/" alt="AlternativeTo に掲載された rosier の About ページ。アイコン、説明文、Free と Open Source (MIT) の表示、出身国 Japan、対応プラットフォーム Windows・Mac・Linux、スクリーンショットのサムネイルが並んでいる" caption="AlternativeTo に掲載された rosier のページ。出典：[AlternativeTo](https://alternativeto.net/software/rosier/about/)" width="700" align="center" >}}

<br>

LLM に「OSS リリース数に比べて、ユーザーに届いていない。君は宣伝も頑張れ（意訳）」と諭されている。宣伝の手を緩めないために、以下の配布サイト、ソフトウェア紹介サイトにも登録申請中である。
- [公式AppImageHub](https://github.com/AppImage/appimage.github.io)
  - 掲載基準を満たしているかチェックしている最中に、上流のバグ（X11 + CPU 描画では画面が真っ黒になる）を踏んだ。
  - 似た Issue が上流にあったため、解決を待つ判断をした。これ以上フォークを増やしたくなかった。
- [OMG! Ubuntu!](https://www.omgubuntu.co.uk/)
- [It's FOSS](https://itsfoss.com/)
- [FreeMediaHeckYeah](https://fmhy.net/)

上記以外にも候補があり、[Microsoft Store](https://apps.microsoft.com/home) という大物も残っている。一気に申請して NG を喰らうよりも段階的に進めて、フィードバックを受けながら改善していく方針とした。あと、単純に申請を出すのが怠い。Microsoft Store は本人確認が必要だったり、Mac App Store は Apple 様に年に一度のお布施を要求されたりする
