---
title: "2026/12/14週"
date: 2026-12-14T00:00:00+09:00
---

#### rosierをMicrosoft Storeに申請...したら直ぐに公開された

[画像・動画・漫画 Viewer の rosier](https://github.com/nao1215/rosier) を Microsoft Store に申請した。自分の人生で Microsoft 関係のリリースを行うことになるとは思いもしなかった。リリースを自動化するには EntraID が必要であり、そこは今回（正確には今日）諦めた。申請が通ったら、自動化する。

何だかんだで、AWS、Azure、Google Cloud の全てに関わる人生になってしまった。最初の頃は、AWS 一つでも嫌がっていたというのに。

{{< figure src="microsoft-store-release.webp" alt="Microsoft Store の Rosier 認定状況。申請は完了し、前処理中と表示されている" caption="申請後の Rosier。認定に合格すると公開が始まる" width="770" align="center" >}}

追記：
申請報告の weeknotes を書いて布団に潜り込んだら、公開連絡が来た。数日かかるイメージがあったが、一瞬だった。この手の Store で 5 段階評価されたことがないので、ボロカスに言われたら凹むかもしれない。
- Store リンク：[https://apps.microsoft.com/detail/9mzhbm21ch39](https://apps.microsoft.com/detail/9mzhbm21ch39)

----

#### 自分も二匹目のドジョウを狙うことにした

OSS 開発で一定の認知を得るために市場調査を進めた結果、成功したアプリと同じジャンル（別の言い方ではパクリ）を狙うと、一定のダウンロード数を稼げる可能性があることに気づいた。ニッチ界隈に刺さるアプリより、市場が大きいアプリや流行りのアプリを真似した方がダウンロードされる可能性がある。

下図のように、市場が大きければ二番手でもそれなりの月間ダウンロード数がある。市場市場と連呼しているが、下図はあくまでもダウンロード数であり、マネタイズに成功しているかは別問題である。

{{< figure src="oss-downloads-by-genre.webp" alt="ジャンルごとの月間ダウンロード数の横棒グラフ。ノートは商用の Obsidian 269 万、Logseq 152 万、Joplin 24 万、SiYuan 17 万。API クライアントは Bruno 89 万、Insomnia 60 万（商用の Postman は不明）。漫画リーダーは Mihon 86 万、同人誌の Ehviewer 43 万、Komikku 10 万（商用なし）。パスワード管理は Bitwarden 58 万、KeePassXC 33 万（商用の 1Password は不明）。画面録画は ShareX 48 万、OBS Studio 35 万、Recordly 3.6 万（商用の Screen Studio は不明）。画像ビューアは ImageGlass 18 万、PicView 3.3 万（商用なし）。音声入力は Handy 17 万、VoiceStudio 13 万、Buzz 6 万、OpenWhispr 5.7 万（商用の Wispr Flow は不明）。電子書籍リーダーは Readest 9.3 万、KOReader 6.2 万、calibre 2 万（商用の Kindle は不明）" caption="ジャンルごとの月間ダウンロード数（抜粋）。数字は GitHub Releases にある過去 365 日のインストーラーのダウンロード数を 12 で割ったもの（2026-12-16 時点）。ストア経由は含まず、自動更新による入れ直しは含む" width="770" align="center" >}}

<details><summary>図と同じ数字の表</summary>

| ジャンル | アプリ | 種別 | 月間ダウンロード数 | 備考 |
|:--|:--|:--|--:|:--|
| ノート | Obsidian | 商用 | 2,693,986 |  |
| ノート | Logseq | OSS | 1,515,911 |  |
| ノート | Joplin | OSS | 240,247 |  |
| ノート | SiYuan | OSS | 171,296 |  |
| API クライアント | Postman | 商用 | 不明 | 月間ダウンロード数の公表なし |
| API クライアント | Bruno | OSS | 893,143 |  |
| API クライアント | Insomnia | OSS | 604,687 |  |
| 漫画リーダー | Mihon | OSS | 860,372 | Android |
| 漫画リーダー | Ehviewer | OSS | 433,754 | E-Hentai の同人誌ギャラリー、Android |
| 漫画リーダー | Komikku | OSS | 102,242 | Android |
| パスワード管理 | 1Password | 商用 | 不明 | 月間ダウンロード数の公表なし |
| パスワード管理 | Bitwarden | OSS | 579,009 |  |
| パスワード管理 | KeePassXC | OSS | 332,310 |  |
| 画面録画 | Screen Studio | 商用 | 不明 | 月間ダウンロード数の公表なし |
| 画面録画 | ShareX | OSS | 476,376 |  |
| 画面録画 | OBS Studio | OSS | 349,328 |  |
| 画面録画 | Recordly | OSS | 35,986 | Screen Studio の代替として話題 |
| 画像ビューア | ImageGlass | OSS | 176,809 | 商用の対抗なし |
| 画像ビューア | PicView | OSS | 33,316 |  |
| 音声入力 | Wispr Flow | 商用 | 不明 | 月間ダウンロード数の公表なし |
| 音声入力 | Handy | OSS | 169,471 |  |
| 音声入力 | VoiceStudio | OSS | 126,224 | 音声合成・吹き替えなども持つ多機能アプリ |
| 音声入力 | Buzz | OSS | 60,146 | 音声ファイルの文字起こし |
| 音声入力 | OpenWhispr | OSS | 56,698 |  |
| 電子書籍リーダー | Kindle | 商用 | 不明 | 月間ダウンロード数の公表なし |
| 電子書籍リーダー | Readest | OSS | 92,742 |  |
| 電子書籍リーダー | KOReader | OSS | 61,709 |  |
| 電子書籍リーダー | calibre | OSS | 20,218 | GitHub 配布分のみ。大半は公式サイトから配布 |

</details>

<br>

5 年近く OSS 開発を続けてきて、ユーザーが多いジャンルを狙うという発想が今まで無かった。正確には狙った経験はあるが、「Go 言語専用ツールよりも、言語を問わず使える CLI ならユーザー増えるでしょ！」というレベル感だ。狙い方が甘い。開発者だけをターゲットにしていた。狙うべきは、一般ユーザーだった。

前提条件を以下とした場合、狙えるジャンルは多いし、割と小規模ヒットでも十分である。
- 最も成功している [gup](https://github.com/nao1215/gup) を超えたい（約 630 スター）
- マネタイズは不要（マネタイズはゲーム開発で狙う）
- ジャンルにこだわりはない
- 自分が日常使いすることで、問題点に気づきやすくする

[画像・動画・漫画 Viewer の rosier](https://github.com/nao1215/rosier) は、ユーザー数が多いジャンルに属している。このジャンルは、二番手でも月間 3 万ダウンロード近くある。gup と 1 桁違う。rosier を暫く育てるつもりだ。開発戦略も割と酷く、「需要がハッキリしている他アプリの有料機能を実装する（rosier では無償で提供する）」である。個人用途としては「高速であること」が至上命題だが、訴求という意味では猿真似をする。

LLM 時代かつマネタイズに興味がないからこそ、猿真似戦略が取れる。正攻法で数年ほど芽が出なかったため、たまにはダーティに攻める。ダーティとはいえ、この業界では昔から機能の真似が繰り返されてきた。単純に LLM のおかげで（せいで？）スピード感が変わっただけだ。この立ち回りは、まるで年金生活の老夫婦が営む町の食堂だ。稼ぐ気がないから、周辺の店と比べて価格崩壊を起こしている。

LLM の影響は、OSS だけではない。仕事でも同じことが起こる。他者・他社と機能差で勝負する方針は、今後取れないだろう。実績や信頼、ドメイン知識に基づく圧倒的な生産性改善など、真似しづらい領域を見つけて磨き上げるしかない。OSS は猿真似でもいいが、仕事では開発のあるべき姿を見つめ直さないと、職を奪われるかもしれない。自分が既存画像 Viewer のポストを奪いに行っているように。

----

#### ぜんざいがある小嶋屋

[小嶋屋](https://kojimaya.co.jp/)は、へぎそばの店だ。へぎそばは布乃利（ふのり）をつなぎに用いたそばで、へぎとはそばを盛り付ける木製の四角い器のことだ。スーパーのチルドそばとは違い、喉越しが良い。私は喉越しが絶対という立場ではなく、コロッケそばみたいな頼りない食感も好き。愛すべきボソボソ感。

{{< figure src="soba.webp" alt="へぎそばとつゆ、タレカツ丼、握り寿司、サラダ、唐揚げが並ぶ食卓" width="770" align="center" >}}

小嶋屋は、県外の人にオススメ。理由は、新潟の名物が一つの店で複数楽しめるからだ。へぎそば、タレカツ丼、笹団子、寿司が揃っている。単価は高めだが、東京の夕食代と比較すると安い。それでも、我が家の外食の中では小嶋屋は贅沢に位置する。贅沢ポジションなので、変にケチらないチョイスをして、さらに単価が上がる。私は和菓子が好きなので、デザートはぜんざいだった。ぜんざいはチェーン店にないので、見つけただけでテンションが上がる。年末らしい浮かれた食事だった。デブ活が捗る。

{{< figure src="zenzai.webp" alt="ぜんざいとお茶が赤い盆に載っている" width="770" align="center" >}}

完全に余談だが、15 年以上前に小嶋屋で食べた時は「1,300 円もするのか、高いな」と感じたことを覚えている。当時は、700 円のチャーハン代すら捻出できなかった。今となっては、家族全員分で 9,000 円程度支払っても心が動じなくなってきた。一馬力の ATM として板についてきた。共働き家庭は、家族カードを使うのだろうか。それとも、外食支払い担当がいるのだろうか。

----

#### Mutation Testingツール開発による安眠妨害

就寝時間中に PC ファンが唸り続けており、眠れないので空き部屋の床で寝始めた。息子が 0〜2 歳半まで床で寝ていたので、床で寝ることにあまり抵抗感がない。PC を稼働させ続けている理由は、Mutation Testing ツールの速度計測や実行速度改善を深夜に実施しているからだ。

事の発端はこうだ。つい先日、[イッチーさん（shogo82148）](https://shogo82148.com/)が [Mutation Testing ツールである gomagi](https://github.com/nao1215/gomagi) を試してくれた。その際に、競合である [sivchari/gomu](https://github.com/sivchari/gomu) の存在を教えてもらった。gomu は、仕様を見る限り gomagi より遅いのは明らかであった。gomu も速度を売りにしていたので、念のために速度比較表を作成した。以下に示すように、gomagi が現状最速であった。

{{< figure src="gomagi-speed-first.webp" alt="キャッシュなしの 1 回目の実行時間を比べる横棒グラフ。spf13/cobra、spf13/pflag、sirupsen/logrus、gorilla/mux、BurntSushi/toml、google/uuid の 6 パッケージで、gomagi（11 種類と 42 種類）、gomu、gremlins、go-mutesting を比べている。gomagi の棒が最も短い" caption="1 回目（キャッシュなし）の実行時間。棒が短いほど速い" width="770" align="center" >}}

{{< figure src="gomagi-speed-cached.webp" alt="キャッシュがある 2 回目の実行時間を比べる横棒グラフ。1 回目と同じ 6 パッケージで、gomagi、gomu、gremlins、go-mutesting を比べている" caption="キャッシュがある 2 回目の実行時間。棒が短いほど速い" width="770" align="center" >}}

比較表の作成には、丸二日かかった。48 時間以上、PC を稼働させ続けた。理由は、gomagi 以外のツールの中で 1 計測に 1 時間かかるパターンがあったからだ。しかも、メモリ制限がなかったりゾンビプロセスを残すケースが存在したため、計測が安定しなかった。あまりに遅いので、比較表に載せる検証対象パッケージを半分に減らした。

最初はイキって X で比較表を公開したが、人間性の未熟さを感じたので削除した。また、gomagi も遅いケースが見つかっており、最速アピールするには時期尚早と判断した。遅いケースの代表例は、サブプロセスでコマンドを実行しているテストであり、有り体に言ってしまうと、もともと実行速度が遅いテストだ。遅いテストに対して変異の種類を 40 ほど用意して回せば、対策なしでは遅くなるのは自明である。

gomagi で高速に実行できないテスト形式を Issue にまとめ、一つずつ潰している。この高速化作業でもまた、安眠妨害されている。「現実的に、高速化が無理では？」と感じ始めたので「もともとのテストが遅いですよ？（意訳）」と Warning を出力する逃げの対応も導入している。

{{< figure src="gomagi-perf-issues.webp" alt="gomagi の GitHub の Issue 一覧。perf: で始まる速度改善の Issue が 7 件開いている。gin でワーカーが 70% の時間遊んでいる、chi のミドルウェアのテストが実時間で待つ、gjson のランダムなテストとタイムアウトに時間を取られる、など" caption="速度改善の Issue。遅い原因の多くは、対象のテスト自体が時間を使っていることだった" width="770" align="center" >}}

正直な心持ちを明かすと、gomagi は Mutation Testing ツール界隈の速度改善に一定の貢献ができたら、パブリックアーカイブしたい。開発のキッカケは、他のツールが遅かったからだ。つまり、高速なツールが登場すれば、自作である必要はない。

速度、セキュリティ、クロスプラットフォーム対応、リソース管理まで私と同じ水準で揃い、しかもメンテナンスが続いているツールがあれば、そのツールにコントリビュートしたい。今のところ見当たらないので、アーカイブの日は遠そう。私は、もう暫く床で寝ることになりそうだ。いやじゃー！

----

#### ビッグマック指数、のり弁指数

[ビッグマック指数](https://www.economist.com/big-mac-index)は、各国のビッグマック価格をもとに通貨の購買力平価や物価水準を簡易的に比べるために用いられる。消費者として物価を意識する時、私はのり弁を無意識に指標にしている。[ウオロク（新潟のスーパー）](https://www.uoroku.co.jp/)、[ローソン](https://www.lawson.co.jp/)、[ほっともっと](https://www.hottomotto.com/)でのり弁を見て、「うわっ、たっか！」と驚いて物価上昇を実感する。

のり弁はビッグマックと比較して、ステルス値上げがしやすい。例えば、のりの下からおかかが消えたりする。指標としては適切ではないが、私にとってはビッグマックより身近だ。

以下の 3 つの指数で、ローソンとほっともっとを比べた。ウオロクは、新潟ローカルで過去の価格の公式情報がないので外した。
- 名目のり弁指数：販売価格の推移
- 実質のり弁指数：重量・栄養成分・具材構成を補正した価格の推移（図は 100 kcal 当たりの価格で代用）
- のり弁購買力指数：最低賃金で1時間働いて買えるのり弁の個数

{{< figure src="noriben-nominal.webp" alt="名目のり弁指数。2017〜2026 年の税込価格は、ほっともっとが 330 円から 470 円、ローソンが 360 円から 697 円" caption="名目のり弁指数（各年 1 時点の税込価格）" width="770" align="center" >}}

{{< figure src="noriben-real.webp" alt="実質のり弁指数の参考値。100 kcal 当たりの税込価格は、ほっともっとが 48.5 円から 68.4 円、ローソンが 61.9 円から 88.8 円" caption="実質のり弁指数の参考値（重量・具材の量が非公開のため、100 kcal 当たりの税込価格で代用）" width="770" align="center" >}}

{{< figure src="noriben-purchasing-power.webp" alt="のり弁購買力指数。新潟県の最低賃金 1 時間分で買える個数は、ほっともっとが 2.28 個から 2.36 個、ローソンが 2.09 個から 1.59 個" caption="のり弁購買力指数（調査月の新潟県最低賃金で 1 時間働いて買える個数）" width="770" align="center" >}}

最低賃金で割ると、ほっともっとは 2017 年とほぼ変わらず、買える個数が減ったのはローソンだけだ。ローソンだけ値上がりしている印象と合う。ただし、ローソンは内容物がコロコロ変わるので、指数だけで判断してはいけない点に注意してほしい。のり弁 1 個を買うための労働時間が伸びたが、カロリーは上がっている。

<details><summary>ほっともっとの計算に使った数字と出典</summary>

| 年月 | 税込（円） | 熱量（kcal） | 時給（円） | 出典 |
|:--|--:|--:|--:|:--|
| 2017/03 | 330 | 681 | 753 | [地域別価格](https://netatopi.jp/article/1000104.html)・[改定前の価格](https://netatopi.jp/article/1117093.html)・[普通盛の熱量](https://ysb-freeman.com/hotto-motto-290yen-bento-sale-start/) |
| 2018/05 | 300 | 681 | 778 | [価格改定](https://kyodonewsprwire.jp/release/201804132916)・[熱量の記録](https://neage.jp/gaisyoku/takeout/hottomotto.html) |
| 2019/12 | 300 | 673 | 830 | [価格と熱量の記録](https://neage.jp/gaisyoku/takeout/hottomotto.html) |
| 2020/06 | 330 | 675 | 830 | [リニューアル](https://prtimes.jp/main/html/rd/p/000000027.000054093.html)・[熱量の記録](https://neage.jp/gaisyoku/takeout/hottomotto.html) |
| 2021/05 | 330 | 675 | 831 | [当時のメニュー](https://menucoupon.net/hottomotto-menu) |
| 2022/07 | 360 | 731 | 859 | [リニューアル](https://prtimes.jp/main/html/rd/p/000000280.000054093.html)・[熱量の記録](https://neage.jp/gaisyoku/takeout/hottomotto.html) |
| 2023/09 | 390 | 706 | 890 | [価格と熱量の記録](https://neage.jp/gaisyoku/takeout/hottomotto.html) |
| 2024/09 | 400 | 706 | 931 | [価格と熱量の記録](https://neage.jp/gaisyoku/takeout/hottomotto.html) |
| 2025/04 | 460 | 741 | 985 | [リニューアル](https://www.hottomotto.com/contents/news/20250325_new.html)・[普通盛の熱量](https://foodfighter.jp/hottomotto-noriben-2025) |
| 2026/12 | 470 | 687 | 1,108 | [新潟県のメニュー（並盛）](https://www.hottomotto.com/menu_list/view/15/2661) |

</details>

<details><summary>ローソンの計算に使った数字と出典</summary>

| 年月 | 税込（円） | 熱量（kcal） | 時給（円） | 商品・出典 |
|:--|--:|--:|--:|:--|
| 2017/03 | 360 | 582 | 753 | [白身フライのり弁当](https://mognavi.jp/food/1441238) |
| 2018/09 | 420 | 712 | 778 | [これが のり弁当](https://fuutarou-blog.com/gourmet/convenience-store/lawson-koreganoriben-180918/) |
| 2019/04 | 420 | 722 | 803 | [これが のり弁当](https://s.mognavi.jp/food/1910905) |
| 2020/12 | 450 | 818 | 831 | [白身フライのり弁当](https://mognavi.jp/food/2307780) |
| 2021/03 | 450 | 802 | 831 | [白身フライのり弁当](https://doramaga.jp/lawson-bento-august2021/) |
| 2022/12 | 549 | 807 | 890 | [これがのり弁当](https://www.lawson.co.jp/lab/tsuushin/art/1462041_4659.html)・[熱量](https://s.mognavi.jp/food/2794516) |
| 2023/11 | 549 | 895 | 931 | [これがのり弁当](https://www.lawson.co.jp/lab/tsuushin/art/1476821_4659.html)・[熱量](https://netatopi.jp/article/1550398.html) |
| 2024/04 | 549 | 918 | 931 | [これがのり弁当](https://netatopi.jp/article/1585559.html) |
| 2025/12 | 599 | 836 | 1,050 | [だしご飯の海苔弁当](https://www.lawson.co.jp/company/news/detail/1513884_2504.html)・[熱量](https://konbinidb.com/ja/product/rice-bento-sushi/35557/) |
| 2026/12 | 697 | 785 | 1,108 | [オールスター海苔弁当](https://www.lawson.co.jp/sp/recommend/original/detail/1533370_2168.html) |

</details>

最低賃金の出典：[新潟労働局の最低賃金額の推移](https://jsite.mhlw.go.jp/niigata-roudoukyoku/content/contents/E08_R070805_5_.pdf)・[新潟県の改定のお知らせ](https://www.pref.niigata.lg.jp/sec/shigototeijyu/1317606873248.html)

<br>

真面目な話をすると、最近は仕事で「データ分析から事実を認識し、着想を得る」ことが大事だと再認識したので、普段の生活でもデータを集める癖をつけようとしている。
