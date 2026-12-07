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
