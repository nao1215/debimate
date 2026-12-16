---
title: 2026年の振り返り & 2027年の抱負
type: post
date: 2026-12-31
draft: false
description: 毎年恒例、1年の振り返りと来年の抱負をまとめます。
categories:
- プログラミング
aliases:
- /post/2026-12-31-2026年の振り返り/
cover:
  image: images/pooh.webp
  alt: ディズニーランドにあるプーのアトラクション
  hidden: false
---

Gopher は Renée French 氏によってデザインされ、[CC BY 4.0 ライセンス](https://creativecommons.org/licenses/by/4.0/)が適用されています。トップ画像のプーさんの権利表記は「© Disney. Based on the "Winnie the Pooh" works by A.A. Milne and E.H. Shepard.」です。

---

### 前書き

毎年恒例、1年の振り返りと来年の抱負をまとめます。光陰矢のごとしの意味が分かる年齢になりました。

トップ画像は、[ディズニーランドとシーへ家族旅行](/weeknotes/2026-09-07/294dc4be4d7d/)のひとコマです。「子供が幼稚園に通っている間に遠出しよう」と以前から計画しており、ようやく実現できました。大型連休を避けたため、快適でした。帰宅後に家族全員が体調不良でしたが。

「モノより思い出」というキャッチコピーがありますが、今年は自分用のモノを購入するよりも息子に思い出を残そうと考えました。正直、自分用に何かを買っても感動が然程ありません。その一方で、息子はサーティワンアイスクリームやディズニーランドをハイテンションで楽しめます。同じ金額であっても、息子（と妻）に使った方が価値があるかなと。

来年も家族旅行を考えています。息子の恐竜好きが終わる前に、[福井県立恐竜博物館](https://www.dinosaur.pref.fukui.jp/)でも行こうかなとボンヤリと考えています。子供の好みは移り変わりが早いです。恐竜ブームは、そろそろ終わるでしょう。ブームの終焉と言えば、去年は[ピノキオ](https://www.disney.co.jp/fc/pinocchio)をエンドレスリピートしていましたが、今年は[メリー・ポピンズ](https://www.disney.co.jp/studio/liveaction/1249)に変わりました。名曲揃いだけど、15回ぐらい見て飽きました。

<iframe width="560" height="315" src="https://www.youtube.com/embed/mBqZT35qDic?si=hRGJdlP5BqqMxtbp" title="YouTube video player" frameborder="0" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>

---

### 転職

「去年も転職したのに、また転職したの？」

申し訳ございません。ジョブホッパーでございます。返す言葉もございません。[株式会社カンム](https://kanmu.co.jp/)から[株式会社 Datachain](https://www.datachain.jp/ja/company) へ転職しました。[転職理由は、別途 weeknotes に書いてあります](/weeknotes/2026-08-31/95edf54fadfd/)。最終出社日に「また金融に行くんですか。マゾですね」と言われたのが忘れられません。金融は悪くないと思いますよ！

一応ジョブホッパーを気にしていたので在籍1年を迎える2026年3月に転職を本格的に検討し始め、[履歴書・職務経歴書を YAML から生成するツール](/post/ja/2026-06-14-履歴書職務経歴書cvをyamlから生成するcareerを作った話/)を6月に作り、7月に内定をいただく流れでした。

大ベテランの方に転職相談をした時に「ミドルウェアが合うかもしれない」とアドバイスを頂いたので、Datachain が有力候補でした。入社した感想としては、今までどおりのプレイングマネージャーであり、違いはセキュリティ比重が高いぐらいです。何かを成し遂げるまでは在籍し続ける予定です。

---

### Debimate（サイト）が開発記録置き場に

2025年の年末に、[Debimate をお引越し](/post/ja/2025-11-05-技術ブログdebimateのお引越しx-server-to-github-pages/)していました。そこから、機械学習を学ぶために[技術ノートセクション](/notes/)を作り、weeknotes を書くエンジニアの真似を始めた辺りから、大きなサイト改善が始まりました。

![2026年12月時点の Debimate のトップページ](images/2026-debimate.webp)

サイトの見た目が様変わりしただけではなく、一つのフィードバックループが完成しました。OSS 開発をし、その経過を [weeknotes](/weeknotes) に書き、開発中に得た知見を[技術ノート](/notes)にまとめ、最後に[記事](/post/ja/)で宣伝。エゴサで意見を集めたり開発中の不満をもとに新しい開発対象を見つけ、また [OSS 開発](/oss)に戻る......そんなループが今年の後半には完成していました。

![OSS 開発、weeknotes、技術ノート、記事、エゴサ・不満の 5 段のループ。周を重ねるごとに外へ広がる形で描いている。rosier を作り、weeknotes に公開を書き、シークの仕組みを Keyframe のノートにまとめ、紹介記事と AlternativeTo で宣伝し、GUI のテストができない不満から次の周で kago を作り、その先も続いていく](images/2026-dev-loop.webp)

当初は、SNS の利用を止めたので weeknotes に個人的な話を溜めたり、LLM トークンが余った時に技術ノートを書いたりしていただけでした。段々と、お互いを関連付けてアウトプットを作れるようになりました。LLM を用いたソフトウェアファクトリーの話題から影響を受けており、プライベートでの開発プロセスが最適化された結果だと捉えています。

2026年は、記事 18 本、技術ノート 243 本（LLM 利用）、weeknotes 23週（トピック 133 個）と、活発に更新していました。技術ノートを一定の品質で生成するための試みを[「より良い文章をLLMで書く方法を模索中」](/weeknotes/2026-11-09/368c5ba85943/)に残しています。矛盾しますが、自分で構成を考えたり図の分かりやすさを考えるプロセスは依然として重要と考えています。LLM に全てを任せると、何も頭に残らず、説明責任を果たせません。技術ノートは、自分用のメモなので品質が 80 点程度でも良いと割り切っています。

---

### OSS開発量の圧倒的な増加

サイト更新だけではなく、2026年は大量の OSS を公開しました。ほぼ同一品質基準で作り込み、定期メンテナンスを続けました。1 年で 573 個のスターを獲得しました。メンテコストが非常に高いので、リポジトリの統廃合や断捨離を進め、保守フェーズに入った OSS（[sqly](/post/ja/2026-08-09-golangcsvjsonexcelparquetにsqlを実行するsqlyをv1.0.0にする話/)、[markdown](/post/ja/2026-08-13-golangmarkdownとmermaidを生成するmarkdownパッケージをv1.0.0にした話/)）の機能整理をした上で v1.0.0 にアップグレードしました。

| 項目 | 2026年 |
|---|---|
| 新規に公開したリポジトリ | 51 個（うち 42 個をメンテ中） |
| アーカイブしたリポジトリ | 24 個 |
| 全メンテ対象リポジトリ | 54 個 |
| 獲得したスター | 573 個 |
| 総スター数 | 2,053 個 |

![2022年からの GitHub Star の推移（全公開リポジトリと主な OSS）](images/2026-github-stars.webp)

<br>

LLM を自律的に開発させることを一つのテーマとして、1年通して改善を続けていました。その開発スタイルを初めて導入した [Gleam 言語のパッケージ](https://hex.pm/users/nao1215)が問題児揃いで、デッドコード・重複コード、ドキュメントと実装が乖離、無駄なパブリック API、低速など、複数の課題がありました。Go より優先度が低いので、一つずつ解消しています。

後述しますが、[ゲーム開発](/games/)を今年始めており、その流れで [AI 生成画像の品質を制御するワークフローの構築](/weeknotes/2026-11-02/e2cecb994e2c/)を試みました（非公開）。ここでの活動を通して、Linter や機械学習的ニュアンス（例：ドリフト）の重要性を体感し、LLM を用いた OSS の開発手法・品質基準が確立しました。AI に丸投げでワークフローを改善させても、過学習したり、品質基準が厳しすぎてパスしなくなる現象に気づけたのは、大きな収穫でした。

<br>

リリースした OSS に対する感想を少しだけ述べます。2026年に技術的な到達点へ達した OSS は、[CLI 向け E2E ツールの atago（Awesome Go に掲載済み）](/post/ja/2026-07-04-cliにブラックボックステストe2eを行うatagoを作った話/) だと考えていました。過去形の理由は、同等水準の OSS を複数リリースできたからです。以下に一例をピックアップします。

{{< post-cards >}}
/post/ja/2026-11-17-golangアプリ層のログマスキングライブラリembargo/ | マスキングライブラリのデファクトを目指した embargo（Awesome Go に掲載済み）
/post/ja/2026-12-04-golang高速なmutation-testingツールgomagi/ | 2026年中は Go 界隈で最速であろう Mutation Testing Tool の gomagi
/post/ja/2026-12-04-rust大量の画像動画を高速に閲覧するビューアーrosier/ | 大量の画像・動画・漫画を高速に閲覧するビューアー rosier
{{< /post-cards >}}

上記のように個人的なベスト OSS を量産できていても、LLM に「OSS リリース数に比べて、ユーザーに届いていない。君は宣伝も頑張れ（意訳）」と諭されています。素直に意見を聞き入れ、[画像 Viewer に関しては地道な宣伝活動](/weeknotes/2026-12-07/e0c2d0382c30/)をしています。

今年に残された課題は、[PC が頻繁に落ちる](/weeknotes/2026-12-07/8d15467cbe49/)ことです。開発を並列で 24 時間実行し続けたり、Mutation Testing を代表とする複数のテスト技法を導入、競合との速度比較、負荷耐久試験、画像生成ワークフローによる画像検証などを続け、PC リソースが枯渇して落ちているようです。サブ機として高性能な NAS（例：[MINISFORUM N5 MAX AI NAS](https://www.minisforum.jp/products/n5-max-ai-nas-ryzen-ai-max-395)）を将来的に導入したいですが、60 万超えで迂闊に手を出せない状況です。

最後になりますが、GitHub スター、GitHub Sponsors が励みになります。私のスポンサーが増えると、私も OSS 開発者のスポンサーを増やします。OSS 開発者が気持ちよく開発を継続できることを願っています。

{{< sponsor-button >}}

---

### エゴサ、始めました

2026年に始めた試みの一つに、エゴサがあります。私の OSS が私の知らないところでパッケージマネージャに登録されていたのがキッカケです。

{{< post-cards columns="2" >}}
/weeknotes/2026-08-24/c1d7140aef5d/ | gup が topgrade のバックエンドに
/weeknotes/2026-09-14/ad67de25f3f0/ | gup が Meta Package Manager に組み込まれた
{{< /post-cards >}}

README に反映できる内容にもかかわらず、作者の知らない場所で話が進んでいました。コントリビューターリストにも追記したいので、このような活動は積極的に教えていただきたい。とは言え、コミュニケーションコストを避ける人は多いと思われるので、LLM によるエゴサで情報を集めています。エゴサしやすいように [Bluesky、Misskey、Mastodon、Nostr の TUI・CLI を開発](https://github.com/nao1215/social-terminal-clients)しました。

エゴサを始めると、意外な OSS が利用されていたり、報告されていないバグが見つかったり、私の OSS を壊さないようにワークアラウンドで対応されていたりと、今まで見えていなかった事実に気づきました。Issue 起票に至らない内容を定期的に拾い集めて、私の OSS に反映しています。

---

### 出版

技術評論社から「[Software Design for Beginners④ UNIXシェルスクリプト入門](https://gihyo.jp/book/2026/978-4-297-15764-7)」が出版されました。過去記事の再掲です。今読み返すと構成に反省点はありますが、是非ご一読いただき、ツッコミをいただけると嬉しいです。

{{< figure src="images/2026-shellscript-book.webp" link="https://gihyo.jp/book/2026/978-4-297-15764-7" alt="Software Design for Beginners④ UNIXシェルスクリプト入門の書影" caption="Software Design for Beginners④ UNIXシェルスクリプト入門の書影<br>出典：[公式サイト](https://gihyo.jp/book/2026/978-4-297-15764-7)（2026年10月31日取得）" width="320" align="center" >}}

---

### 2026年度の収穫

2025年と比較して、多品種を植えていません。多品種を植えるほど庭のスペースがないので、土壌を品種に合わせられません。あと、率直に言えば手軽さを取りました。スイカやトウモロコシ、メロンは夏っぽくて好きですが、動物に食べられるか味が悪い傾向がありました。

<br>

イチゴを地植えすると、雑草レベルで増え続けることを学びました。そこら中に伸びていきました。しかし、収穫後に病気にかかって全滅しました。単一品種で全滅するあたり、ヨーロッパの[ジャガイモ飢饉](https://ja.wikipedia.org/wiki/%E3%82%B8%E3%83%A3%E3%82%AC%E3%82%A4%E3%83%A2%E9%A3%A2%E9%A5%89)みたいだなと。

{{< figures height="13rem" >}}
{{< figure src="images/2026-ichigo-flower.webp" alt="イチゴの花" >}}
{{< figure src="images/2026-ichigo-pot.webp" alt="鍋に入れた収穫したイチゴ" >}}
{{< figure src="images/2026-ichigo-bowl.webp" alt="器に盛ったイチゴ" >}}
{{< /figures >}}


カーラントを地植えする予定でしたが、転職を挟んで元気がなかったので鉢植えのままです。なお、赤・黒・白があります。赤以外はあまり実りませんでした。ブルーベリーも息子か鳥が収穫（盗み食い）したので、写真がありません。

{{< figures >}}
{{< figure src="images/2026-suguri-tree.webp" alt="カーラントの木" >}}
{{< figure src="images/2026-suguri-closeup.webp" alt="カーラントの実" >}}
{{< figure src="images/2026-suguri-glass.webp" alt="グラスに入れた収穫したカーラント" >}}
{{< /figures >}}

トマトは育てやすい野菜であり、今年も 3 本ほど植えました。最近はトマトの値段が高いため、ペイできている気がします。家庭菜園に関する気付きとしては、高い苗は病気に強いので、オススメです。特に、果樹は長期間育てるため、高い苗を選ぶべきです。

{{< figures >}}
{{< figure src="images/2026-tomato-vine.webp" alt="ミニトマトの実" >}}
{{< figure src="images/2026-tomato-bowl.webp" alt="収穫したミニトマト" >}}
{{< /figures >}}

今年初めて実ったブドウ。今年は剪定、房切りをしていません。特に理由もなく、自然のままに育てました。房切りをしないとブドウ全体が熟すのに時間がかかり、カラスに狙われます。来年は房切りしつつ、ネットなどで対策する予定です。他にも、実が付き始めたタイミングから病気っぽい雰囲気があったので、その対策もします。

{{< figures height="13rem" >}}
{{< figure src="images/2026-budou-vine.webp" alt="棚に実ったブドウ" >}}
{{< figure src="images/2026-budou-washed.webp" alt="収穫して洗ったブドウ" >}}
{{< figure src="images/2026-budou.webp" alt="器に入れた収穫したブドウ" >}}
{{< /figures >}}

---

### 音楽

今年は、YouTube で AI アレンジの音楽を頻繁に聴いていました。V 系が好きなだけかもしれないですね。Spotify の記録では、今年最初に聴いた曲は Asrun Dream（GACKT）だったらしい。

{{< youtube-grid >}}
<iframe width="560" height="315" src="https://www.youtube.com/embed/kGqjzcigv2M?si=HWf5QM3dP931c7I9" title="YouTube video player" frameborder="0" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>
<iframe width="560" height="315" src="https://www.youtube.com/embed/Nq-KgtOQ3NM?si=nWhKxcYpTlmTySXW" title="YouTube video player" frameborder="0" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>
<iframe width="560" height="315" src="https://www.youtube.com/embed/mzxvo9ivja0?si=i2lDVetn0zJ93-sD" title="YouTube video player" frameborder="0" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>
<iframe width="560" height="315" src="https://www.youtube.com/embed/DW_CM7qrg_c?si=i4rF1L-zQPvITqSV" title="YouTube video player" frameborder="0" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>
<iframe width="560" height="315" src="https://www.youtube.com/embed/p1Q8Bh1MXaU?si=Z8OeUlAxTxDwYjvf" title="YouTube video player" frameborder="0" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>
<iframe width="560" height="315" src="https://www.youtube.com/embed/Gf1aa_Oll94?si=5XMQTqlqjRELhq4n" title="YouTube video player" frameborder="0" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>
<iframe width="560" height="315" src="https://www.youtube.com/embed/kW1N76D5ogU?si=bz8uO32eoNFn3vBY" title="YouTube video player" frameborder="0" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>
<iframe width="560" height="315" src="https://www.youtube.com/embed/BCBS3Smyv-Q?si=xfZfw6m7jttTfvjM" title="YouTube video player" frameborder="0" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>
<iframe width="560" height="315" src="https://www.youtube.com/embed/91Zi2Fa-fsU?si=2OgL3UMyQvo52WVo" title="YouTube video player" frameborder="0" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>
{{< /youtube-grid >}}

<br>

AI 製ではない曲の中では、メリー・ポピンズは名曲が多い......というより、ディズニーはクラシック音楽の要素が入るため、楽曲が古びないのかもしれません。他にリピートした曲は、Riders in the Sky と 快盗Vを見逃すな（シャニソン）。[久しぶりに見たアイマスの進化に驚きました](/weeknotes/2026-07-27/7bf961ae9546/)。

{{< youtube-grid >}}
<iframe width="560" height="315" src="https://www.youtube.com/embed/kG6O4N3wxf8?si=tDoX-GtxQ4IP7Hb5" title="YouTube video player" frameborder="0" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>
<iframe width="560" height="315" src="https://www.youtube.com/embed/rceNojtIPN0?si=PwmbCgpizbEGhQ3W" title="YouTube video player" frameborder="0" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>
<iframe width="560" height="315" src="https://www.youtube.com/embed/5jnVYppFt48?si=GUAtxA7BEsuXppBK" title="YouTube video player" frameborder="0" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>
{{< /youtube-grid >}}

---

### 今年購入したもの

今年購入した中で目立ったものは、以下の weeknotes に記載してあります。技術書を 30 冊ほど購入しましたが、詳細は割愛します。機械学習、ブロックチェーン、金融系の書籍がメインでした。

{{< post-cards columns="4" >}}
/weeknotes/2026-08-10/40c97b229b10/ | 2026年のベストバイ：コラージュフルフル（ボディーソープ）
/weeknotes/2026-09-21/f3b652fa18ef/ | 新しい机が届いて、開発環境が整った
/weeknotes/2026-11-02/5c5dfb0cb1ca/ | Nintendo Switch 2 ゼルダの伝説 40周年 アニバーサリーエディションが届いた
/weeknotes/2026-12-07/0cbc7367a12d/ | ゼルダのはずるとゲーム＆ウオッチを購入
{{< /post-cards >}}

コラージュフルフルは、身体が汚くて加齢臭がするオッサンにオススメです。癜風（でんぷう）に効いて、感動しました。カテゴリはアンチエイジングらしく、「ついにアンチエイジング製品に手を出す年齢になったか」と感慨深くなりました。もうオッサンだからな、ガハハ。

作業机は 20 万予算で、約 10 万のダイニングテーブルを購入しました。フルリモートで働いていると転職しても同じ環境（自室）で作業するため、気持ちを切り替えるために作業環境を一新しました。机の横幅が広いため、息子と一緒に公文をする時に便利です。椅子も新調する想定でしたが、壊れるまで使い潰すかと考え直して見送りました。

![新しい机に PC を設置した仕事環境](images/2026-desk.webp)

---

### ゲームプレイ&ゲーム開発

今年は、ゲームに復帰できた年でした。息子の寝る時間が安定し、夜は余暇を楽しめるようになりました。さらに、Steam を使えば Linux 環境で Windows ゲームが快適に動くことに気づきました。そこに追い打ちをかけてきた時のオカリナリメイク。

以下の weeknotes でそれぞれの感想を書いています。任天堂さん、ムジュラの仮面、1年でリメイクできますよね？昔できたからできますよね!?!本命は、2028年と予想。

{{< post-cards >}}
/weeknotes/2026-09-28/93784ae25f4c/ | Ubuntu で DARK SOULS REMASTERED が快適に動く
/weeknotes/2026-11-16/866e3e56e16e/ | ゾルトラークとなった時のオカリナ
/weeknotes/2026-11-30/5f884080f086/ | 時のオカリナ（リメイク）でガノンを倒した
{{< /post-cards >}}

<br>

ゲーム開発も始めました。LLM の開発力が高くなったタイミングで、「[ebitengine](https://ebitengine.org/ja/)を使えば、2D ゲームを作れる」という確信があり、今年の初めに初期調査を始めていました。そこから「[ComfyUI](https://docs.comfy.org/ja) を使えば、素材となる画像を生成できる」と検証完了したタイミングで、一気に開発を続けました。

結論としては、LLM は作業を早くする一方で、ゲームの面白さを上げてくれません。ゲーム性や報酬体系は人間が適切にデザインしなければいけません。生成 AI で作られた可愛いキャラを見ても、プレイヤーは嬉しくありません。なぜ嬉しくないのか、どのようにすれば生成画像が受け入れられるのか、生成画像のキャラがいなくても面白いゲーム性か、など本質的な理解を放棄してはいけません（と、2ヶ月近い開発で悟りました）。LLM を使うと、無駄に物量を増やせますが、残念ながら物量は面白さに直結しません。

今年の後半は、仕事のようにゲーム開発に打ち込み、画像を 10 万枚生成して燃え尽きました。対外的な成果物は、[画像生成に関する技術ノート（まるで研究のようでした）](/notes/#generative-ai/image-generation)、[ゲームフレームワークの gozen](https://github.com/nao1215/gozen) です。

<br>

下表が開発のタイムラインです。来年はオッサンが出るゲームを作りたい。

| 時期 | 開発方法の変化 | 説明 |
|---|---|---|
| 9月末 | LLMによる試作 | [テトリスを試作](/weeknotes/2026-09-28/e6edf19b0b67/)。ゲーム開発と画像生成を検証。 |
| 10月初旬 | ゲームの完成・公開 | [Rabbit Run](https://github.com/nao1215/rabbitrun)を公開。小規模ゲームを完成。 |
| 10月中旬 | データ駆動開発 | YAMLによるゲーム定義とLLMの並列開発を導入。 |
| 10月中旬 | デバッグの仕組み化 | [任天堂の手法を模倣](/weeknotes/2026-10-12/8d64beaa4754/)。プレイ中の指摘をLLMが修正。 |
| 10月下旬 | ゲームエンジンの共通化 | [gozen](https://github.com/nao1215/gozen)を公開。自動プレイ・勝率分析・ホットリロードを実装。 |
| 10月下旬 | ゲームの小規模化 | 中規模SLGの開発を断念。完成可能な小規模ゲームへ転換。 |
| 10月下旬 | 放置ゲームの公開 | [Succubus Live](https://github.com/nao1215/succubus-live)を公開。音声付き仮想配信ゲームを制作。 |
| 10月末 | 画像生成のワークフロー化 | [ComfyUIによる生成・検品・再生成](/weeknotes/2026-10-26/8575939c5076/)を自動化。 |
| 11月上旬 | 独自ゲームエンジン利用 | [デスマーチプロジェクトゲーム](/weeknotes/2026-11-02/11c741861bb0/)で迷走 |
| 11月上旬 | スターシステム導入 | 画像生成の負荷に耐えかね、[キャラの流用を決断](/weeknotes/2026-11-09/370101da2eb1/) |
| 11月下旬 | 既存資産の流用 | [ロト6の確率を体感する lottery6](/weeknotes/2026-11-23/6e5f4d8ba021/)を公開 |

{{< game-cards names="Rabbit Run,Gozen,Succubus Live,lottery6" columns="4" >}}

---

### 2026年の抱負は達成できたのか

**抱負**

1. React Native、機械学習で一定の成果を出す（例：アプリリリースなど）
2. 事業となるソフトに関する成果を出す（例：設計やリリース）


1 に関しては、達成していません。前職の開発環境に関わるため、達成していなくても問題ないと割り切ります。しかし、2026年の前半に機械学習を勉強したおかげで、LLM を自律的に動かす方法論への理解度が上がりました。キチンと勉強した成果がでていました（会社で目標未達の時に誤魔化して書く自己評価感）。

2 に関しては、半分程度達成したと考えています。前提として、LLM が発達した世界線では、何らかの課題を解決する SaaS で稼ぐことは難しいと予想しています。LLM が単独で課題を解決、もしくは LLM に課題解決させるソフトを作らせればいいだけです。その一方で、エンタメ領域は稼げる可能性があります。人間の感情は入出力が曖昧なので、LLM がその曖昧さを制御できる時代は直ぐに訪れないハズです（訪れたら、人間はアンドロイドと生活しそう。人間と過ごすよりストレスないから）。

ゲーム開発は、エンタメ領域への挑戦です。現状のスタイル（女の子で誤魔化すスタイル）では事業になりませんが、キチンと設計すれば年間 50〜100 万円程度の収益を目指せるのではないかと試算しています。当てるまでが大変ですが、1年以内に1本ぐらい Steam 販売をしたいと考えています。

なお、デスマーチゲームは現実に寄せすぎて気持ちがウッとなったので、別の形で公開します。

{{< figure src="images/2026-death-march-demo.webp" alt="開発中のデスマーチ（プロジェクト管理）ゲーム。オンライン朝会の会話から、工程表・カレンダー・チケット一覧と詳細へ画面が移っていく" caption="開発中のデスマーチ（プロジェクト管理）ゲーム。オンライン朝会から工程表・カレンダー・チケットへ" width="720" align="center" >}}

---

### 2027年の抱負

1. ゲーム販売（not OSS）
2. 代表作となる OSS を増やす（not 開発、yes 宣伝）

最近は、会社の要求には応えつつ、独力でどこまでやりきれるのかに興味がでています。私は、マネージメント経験もあり、OSS で一定の開発力を示せています。しかし、会社以外の収入源を安定的に作れた経験がありません。広く認知されている OSS もないため、私個人の存在感は殆ど無いでしょう。

お金を稼ぎたい・有名になりたい欲求とは、少し違います。ブランディングやマーケティング、市場分析などの上流活動を実践したい気持ちが強くなりました。今年の8月ぐらいには[自己ブランディングに思いを馳せており](/weeknotes/2026-08-03/5a63ebc33a9a/)、LLM が職を奪う未来に対策すべきと考え始めました。そんな状況なので、下図のようにアプリの宣伝をし始め、今まで利用してこなかった [Microsoft Store でのアプリ公開](https://apps.microsoft.com/detail/9mzhbm21ch39)にもトライしました。

{{< figure src="images/2026-alternativeto-rosier.webp" link="https://alternativeto.net/software/rosier/about/" alt="AlternativeTo に掲載された rosier の About ページ。アイコン、説明文、Free と Open Source (MIT) の表示、出身国 Japan、対応プラットフォーム Windows・Mac・Linux、スクリーンショットのサムネイルが並んでいる" caption="AlternativeTo に掲載された rosier のページ。出典：[AlternativeTo](https://alternativeto.net/software/rosier/about/)" width="700" align="center" >}}

小銭を稼いで生活を楽にしたい気持ちも嘘ではありませんが、そこに至るまでのプロセスで成長したいですね。いい感じに書いてますが、最近は[毎週1口のロト6を買い、1回当選する（金額は問わない）まで続ける遊び](/weeknotes/2026-11-23/c8d6aafd89da/)もしてて、欲にまみれている私も嘘ではありません。[ロト6もどきゲーム](https://github.com/nao1215/lottery6)で1000万使って、200万程度しか当選しなくて震えましたが。

---

### 過去の振り返り

毎年振り返っていて、偉い。

{{< post-cards columns="4" >}}
/post/ja/2025-12-31-2025年の振り返り/ | 2025年の振り返り & 2026年の抱負
/post/ja/2024-12-27-2024年の振り返り-2025年の抱負/ | 2024年の振り返り & 2025年の抱負
/post/ja/2023-12-27-2023年の振り返り-2024年の抱負/ | 2023年の振り返り & 2024年の抱負
/post/ja/2022-12-24-2022年の振り返り-2023年の抱負/ | 2022年の振り返り & 2023年の抱負
{{< /post-cards >}}

---

### 最後に

良いお年をお迎えください。

脈絡のないトンカツの写真を置いておきますね（本文中に使おうと思ったら、出番がありませんでした）。

![新潟のとんかつ屋「かつ一」の定食](images/2026-katsuichi.webp)
