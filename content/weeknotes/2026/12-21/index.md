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
