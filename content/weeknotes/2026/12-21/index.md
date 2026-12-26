---
title: "2026/12/21週"
date: 2026-12-21T00:00:00+09:00
---

#### Windowsユーザーを狙った画像ビューワーでmacOSユーザーを獲得した

{{< figure src="rosier-sidebar-issue.webp" alt="rosier の Issue #239「Change the width of the sidebar」。s10 さんが、幅 240 px 固定のサイドバーでは長いフォルダ名が切れるため、境目をドラッグして 200〜520 px の間で幅を変えられるようにする提案を書き、PR #240 を添えている" caption="macOS ユーザーからの Issue #239" width="770" align="center" >}}

[画像・動画・漫画ビューワーの rosier](https://github.com/nao1215/rosier) は、Windows 市場を初期ターゲットにしていた。単純にユーザー数が多く、デフォルトのビューワーの評判が良くないからだ。そんな中で、ある macOS ユーザーから多数の PR や Issue が届き、機能追加や macOS 固有のバグが改善され始めた。

特に、OS 固有のバグ報告がありがたい。私は Linux ユーザーなので、Dock でアイコンが増殖するバグや Windows でアプリと一緒にターミナルが立ち上がるバグには気づいていなかった。

<br>

12 月にリリースしたばかりなのに、GitHub Star が既に 10 個付いており、Issue や PR が活発なので良い調子だぞと感じている。コントリビュートしてくださっている方はコアな漫画ユーザーであり、次々と改善提案が届き、具体的なユースケースを知る機会となっている。開発が勢いづき始めた。励みになるコメントもいただいた。

> [Thank you! This would be great. And thank you again for the app, it's an application that what I wanted for years, with slow apps like EdgeView being suffice that only partially.](https://github.com/nao1215/rosier/issues/250#issuecomment-7868398972)
>
> 和訳：ありがとうございます！これは素晴らしいです。そして改めて、アプリをありがとうございます。何年も欲しかったアプリです。EdgeView のような遅いアプリでは、部分的にしか満たせていませんでした。

----

#### 丸亀製麺のオペレーションが気になる年頃

丸亀製麺は、注文を受け付けるとすぐにうどんを提供する。客は、天ぷらやおにぎりを選び、最後に会計をする。注文から会計までの間は、数メートルほどの距離しかない。親子丼や肉うどん、焼き鴨ねぎうどん辺りを注文すると、会計と同じタイミングぐらいで調理が始まり、肉に火が通るまで数分待つことになる。

混雑時は、店員さんが急いで調理する。火の通りがまちまちだったり、ネギが焦げていたりする。私は、そのギャンブル性込みで注文している。特に不満はない。しかし、後から増えた（と思われる）肉メニューのせいで店員さんが運用でカバーする羽目になり、ワタワタしている姿は、技術的負債を彷彿とさせる。破綻はしていないが、地味に問題が発生しているあの感じ。

{{< figure src="marugame-yakikamonegi.webp" link="https://www.marugame.com/menu/udon/yakikamonegi/" alt="丸亀製麺の焼き鴨ねぎうどん。焼いた合鴨肉と焼き目の付いた白ねぎがだしに浮かぶ" caption="焼き鴨ねぎうどん<br>出典：[丸亀製麺公式サイト](https://www.marugame.com/menu/udon/yakikamonegi/)（2026年12月22日取得）" width="600" align="center" >}}

----

#### GitHub WrappedでTop 0.5%

{{< figure src="git-wrapped-2026.webp" link="https://git-wrapped.com/" alt="git-wrapped.com で作った nao1215 の 2026 年のまとめ。Top 0.5%、コミット 31,868、連続 73 日、最も多い月は November、曜日は Mon、スター 2,358、言語は Go 60%・Gleam 18%・Shell 8%・Python 8%・Rust 6%、Power Level は God Mode" caption="git-wrapped.com で作った 2026 年のまとめ" width="600" align="center" >}}

[GitHub Wrapped](https://git-wrapped.com/profiles/nao1215) で今年の GitHub アクティビティを画像にしてもらった。ここでの Top 0.5% は、LLM にお金を払った証でしかなく、技術スキルの証明にはならない。

面白いのは、9 月と 11 月のコミット数。そこでサチっている。段々とコミット数が伸び、生産性の限界にぶち当たっている。9 月と 11 月には一応違いがあり、11 月は品質にかける時間が増えている。CI にかける時間が長くなった。個人的には、量を作る時代は 2026 年で終わった。来年は、開発内容を選別することになる。

----

#### 熱意に負けて画像・動画・漫画ビューワーに色タグ機能を入れた話
 
[画像・動画・漫画ビューワーの Rosier](https://github.com/nao1215/rosier) には、熱心な漫画ユーザーの方がいて、その方から機能追加要望を複数受けた。基本的には OK を出して機能追加したが、macOS の Finder タグ（丸い色タグ）だけは NG を出した。

- 関連 Issue: [macOS: show and set Finder color tags on sidebar folders](https://github.com/nao1215/rosier/issues/233)

理由は、OS 固有の機能だったからだ。私はクロスプラットフォーム戦略を取る一方で、OS 固有機能を避ける。全てのユーザーに同じ機能を提供したい。色タグを基本機能として導入するには、OS 毎の仕様差を許容するかどうかという判断が必要だ。つまり、色タグを DB で管理するのか、Finder（macOS）から取得するのかを選ばなければならない。しかも、Rosier は編集機能を持たない前提だったので、Finder 側に色タグを書き戻す・同期する仕様を導入したくなかった。速攻で、Issue（ついでに PR）を閉じた。自分がメディアを整頓しない側の人間だった、という理由も大きい。

しかし、約 15 年前から漫画のコレクションを持ち、Finder の色タグで管理していると提案者から熱弁された。熱意に負け、クロスプラットフォームの仕様を考え、macOS のみ手動で Finder から色タグを同期する仕様を提案した。データ不整合を嫌って、DB を正義とする仕様だ。何となく、Finder と同期するのは遅そうなイメージもあった。

<br>

面白いことに、提案者がその仕様に反論し、「2,174 個のフォルダ（うち 448 個が色タグ付き）に対して、合計で約 13〜25 ms しかかからない」という実測値を持ち出してきた。ここまで来ると「あっ、本気でこの機能を欲しているんだな」と感じ、macOS のみ Finder 側のデータを正義とする仕様に変えた。他の OS は DB で色タグを管理する。私はこの時点で提案者を気に入っていたので、仕様差を許容した。

仕事でもここまで真剣に迫ってくる人はなかなかいない。OSS 活動の楽しい一面だった。

{{< figure src="folders.webp" alt="Rosier の画面。左のサイドバーに Pictures 配下のフォルダ（alpha、animals、books、comics、flowers など）が件数付きで並び、右に花・ラズベリー・動物の画像がサムネイルで並ぶ。flowers に青、owls に紫の丸い色タグがフォルダ名の横に付く" caption="フォルダ名の横に付いた色タグ" width="480" align="center" >}}

#### 画像・動画・漫画ビューワーRosierを宣伝したらStarが付き始めた

[画像・動画・漫画ビューワー Rosier](https://github.com/nao1215/rosier) を以下で宣伝したら、今年開発した OSS の中で一番 Star が付いた。[awesome-rust-apps](https://github.com/jaywcjlove/awesome-rust-apps) に掲載された後に[リストの管理者に X で紹介してもらい](https://x.com/jaywcjlove/status/2136089803729039378)、流入があった。

- [Microsoft Store](https://apps.microsoft.com/detail/9mzhbm21ch39)（公開済み）
- [AlternativeTo](https://alternativeto.net/software/rosier/about/)（掲載済み）
- [FMHY](https://github.com/fmhy/edit/issues/7798)（Discord で審査中）
- [zed-industries/awesome-gpui](https://github.com/zed-industries/awesome-gpui/pull/588)（掲載済み）
- [jaywcjlove/awesome-rust-apps](https://github.com/jaywcjlove/awesome-rust-apps/pull/92)（掲載済み）
- [jaywcjlove/awesome-mac](https://github.com/jaywcjlove/awesome-mac/pull/6606)（PR 審査中）
- [serhii-londar/open-source-mac-os-apps](https://github.com/serhii-londar/open-source-mac-os-apps/pull/3235)（PR 審査中）
- [Axorax/awesome-free-apps](https://github.com/Axorax/awesome-free-apps/pull/819)（PR 審査中）
- [shrink-glitch/Awesome-Rust-Apps-for-Windows](https://github.com/shrink-glitch/Awesome-Rust-Apps-for-Windows/pull/21)（PR 審査中）
- [rustyardorg/rustyard](https://github.com/rustyardorg/rustyard/pull/537)（PR 審査中）

{{< figure src="rosier-star-history.webp" link="https://star-history.com/#nao1215/rosier&Date" alt="rosier の GitHub Star の推移。12 月初めに公開してから Dec 20 ごろまでに 10 個まで増え、しばらく横ばいの後、終盤に急増して 26 個近くに達している" caption="rosier の GitHub Star の推移<br>出典：[Star History](https://star-history.com/#nao1215/rosier&Date)" width="600" align="center" >}}

機能開発も続けている。漫画を読みやすくしたり、プライバシー機能（ロックやぼかし）や細かい設定を足したりした。速度やメモリ使用量も定期的に改善しており、速度は上位（ほぼトップ）だ。外付け HDD 利用者の環境もチェックしている（NAS は環境がないので試せていない。作れるけど）。メモリ使用量は 300 MB 程度だが、もう削れなさそう。軽量なアプリは 50 MB 程度で、流石に勝てない。

<br>

個人的に工夫したのは、設定画面。最初は Linux でありがちなトグルを多用していたが、分かりやすさを重視して絵で表現した。AI っぽいカラフルさがある。しかし、macOS の設定画面も似た感じなので大丈夫だろう。昔、イケているデザイナー兼社長の方が「良いデザインは設定画面に表れる」的な内容を説明していたけど、残念なことに話をキチンと聞いていなかった。今回、良い設定画面デザインから逸脱した可能性がある。

以下、設定画面。
{{< figure src="rosier-settings-1-general.webp" alt="設定の一般ページ。言語の選択、外観（システム・ライト・ダーク）、起動時の画面（前回の画面・ライブラリ）を、それぞれ画面の絵で選ぶ" caption="一般：言語、外観、起動時の画面" width="770" align="center" >}}

{{< figure src="rosier-settings-2-viewer-move.webp" alt="設定のビューアページの動画。ホイールと Ctrl+ホイールの動きを、横に流れる絵（前後の画像へ移動）と寄って戻る絵（拡大・縮小）から選ぶ。フィルムストリップと拡大鏡の大きさをスライダーで変えると絵も大きさが変わり、フィルムストリップを消して戻す。下に拡大時にシャープのスイッチがある" caption="ビューア：ホイールの動き、フィルムストリップと拡大鏡の大きさ（拡大時にシャープは次のバージョンで入る予定）" width="770" align="center" >}}

{{< figure src="rosier-settings-3-books.webp" alt="設定の漫画・本ページ。初めて開く本の読む方向（右開き・左開き）、ページ表示（1 ページ・見開き・縦スクロール）、余白をカットと横長ページを分割のスイッチ" caption="漫画・本：読む方向、ページ表示、余白のカット、横長ページの分割" width="770" align="center" >}}

{{< figure src="rosier-settings-4-library-move.webp" alt="設定のライブラリページの動画。動画と漫画・本のサムネイルを動かすかを 3 つの絵から選ぶ。動かさないの絵は止まったまま、カーソルを合わせたときの絵はカーソルが載った 1 枚だけ、すべて動かすの絵は 6 枚とも動く。下に RAW と JPEG・連写を 1 枚にまとめるスイッチがある" caption="ライブラリ：サムネイルを動かすか、写真をまとめるか（写真をまとめる機能は次のバージョンで入る予定）" width="770" align="center" >}}

{{< figure src="rosier-settings-5-search.webp" alt="設定の検索ページ。AI 画像のプロンプトも検索するスイッチ" caption="検索：AI 画像のプロンプトも検索" width="770" align="center" >}}

{{< figure src="rosier-settings-6-privacy-blur.webp" alt="設定のプライバシーページの動画。ロック画面の絵、ロック、パスワード、プライベートモードが並ぶ。サムネイルをぼかすをオンにして強さを変えると、背景のライブラリのサムネイルもぼける" caption="プライバシー：ロック画面の絵、ロック、パスワード、サムネイルのぼかし、プライベートモード" width="770" align="center" >}}

{{< figure src="rosier-settings-7-support.webp" alt="設定の支援ページ。GitHub Sponsors で支援するボタンと GitHub で Star を付けるボタン" caption="支援" width="770" align="center" >}}

{{< figure src="rosier-settings-8-about.webp" alt="設定の Rosier についてページ。バージョン 0.21.0、ソースコード、プライバシーポリシー、オープンソースライセンスへの入口" caption="Rosier について" width="770" align="center" >}}


背景の写真は Wikimedia Commons の素材で、作者とライセンスは [rosier の docs/images/CREDITS.md](https://github.com/nao1215/rosier/blob/main/docs/images/CREDITS.md) にまとめてある。

----

#### 画像・動画・漫画ビューワーRosier用のドメインを取得

画像・動画・漫画ビューワー Rosier は一般ユーザー向けを目指している。そこで、GitHub Pages で公開している Rosier の紹介サイトを、カスタムドメインで運用することにした。ドメインは AWS Route 53 で購入し、年 16 USD だ。

{{< figure src="rosierviewer-card.webp" link="https://rosierviewer.com/" alt="rosierviewer.com の OGP 画像。Rosier のアイコンと「A fast viewer for pictures, videos and comics.」「Free on Windows, macOS and Linux」の文字の下に、ウミガメ・海の鳥居・砂丘・山の写真がサムネイルで並ぶ Rosier の画面がある" caption="rosierviewer.com の OGP 画像<br>出典：[Rosier 公式サイト](https://rosierviewer.com/)" width="600" align="center" >}}

[スペックを記載したページ](https://rosierviewer.com/specs/)を見ると分かるが、基本機能はもう十分な水準に達した。現在の想定ユーザー層は、一眼ユーザー、海外の漫画ユーザー、お絵描きユーザー、AI 画像生成ユーザー、やたらコレクションを持っている男性だ。次は、電子書籍や日本の同人誌ユーザー向けの機能、各種パッケージマネージャへの登録あたりを狙っている。
