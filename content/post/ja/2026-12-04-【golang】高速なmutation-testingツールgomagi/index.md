---
title: 【Golang】高速なMutation Testingツールgomagi
type: post
date: 2026-12-04
draft: false
categories:
- プログラミング
- OSS
tags:
- golang
- oss
- mutation-testing
cover:
  image: images/logo.webp
  alt: Gopher が護摩木を持って gomagi の看板から顔を出し、下のカードにミュータントの KILLED と LIVED が並んでいる
  hidden: false
---

Gopher は Renée French 氏によってデザインされ、[CC BY 4.0 ライセンス](https://creativecommons.org/licenses/by/4.0/)が適用されています。

---

### 前書き

Go 向けの Mutation Testing ツール [nao1215/gomagi](https://github.com/nao1215/gomagi) をリリースしました。v0.1.0 は 2026 年 12 月 1 日に公開し、本記事の時点の最新は v0.4.1 です（2026 年 12 月 5 日に速度の節を更新）。自称高速です。手元の 3 パッケージでは、[gremlins](https://github.com/go-gremlins/gremlins) より 18〜46 倍、[go-mutesting](https://github.com/jonbaldie/go-mutesting) より 84〜151 倍速く終わりました（[競合との速度比較](#競合との速度比較)）。

![gomagi を nao1215/jose に実行した様子](./images/demo.gif)

---

### Mutation Testing とは

Mutation Testing は、テスト対象のコードを 1 か所だけ書き換え、テストがその変化を検知できるかで、テストの良し悪しを測る手法です。たとえば `a < b` を `a <= b` に、`x + y` を `x - y` に書き換えます。書き換えたコードをミュータント（mutant）と呼びます。

gomagi では、ミュータントごとに次のいずれかの結果を出します。結果の名前は、Go で人気がある [go-gremlins/gremlins](https://github.com/go-gremlins/gremlins) に合わせました。

| 結果 | 意味 |
|---|---|
| KILLED | ミュータントを有効にすると、テストが FAIL した（検知できた） |
| LIVED | ミュータントを有効にしても、全てのテストが PASS した（生き残った） |
| NOT COVERED | 書き換えた行を通るテストが無い |
| TIMED OUT | 時間の上限までに終わらなかった、または元のコードよりはるかに多くループした |
| NOT VIABLE | 書き換えたコードがコンパイルできない |

<br>

gomagi では、KILLED を `.`、LIVED を `L`、TIMED OUT を `T` で表示します。LIVED が多い結果になると、テスト不足か、テストケースが結果（例：関数のアウトプット）をキチンとチェックしていないとみなせます。詳しくは技術ノート「[Mutation Testing](/notes/software-testing/mutation-testing/)」で説明しています。

テストがミュータントを発見した割合をミューテーションスコアと呼び、KILLED ÷（KILLED + LIVED）で表します。スコアが低いと、結果を確かめていないテストが多い可能性があります。しかし、ミュータントには等価ミュータント（呼び出し元視点で、コード変更前と違いがないケース）が存在し、確定で LIVED になります。つまり、ミューテーションスコア 100% にはほぼ届きません。

---

### embargo で Mutation Testing を初導入

ログマスキングライブラリ [embargo](/post/ja/2026-11-17-【golang】アプリ層のログマスキングライブラリembargo/) で、Mutation Testing を導入しました。embargo の開発では、シークレットを正しく検出し、誤検出を減らさなければいけないという課題が頭の中にありました。そこで、導入できるテスト手法は全て試そうと考えたのがキッカケです。

あと、Mutation Testing や形式手法でエンジニア界隈が騒がしかったので、お試しして一家言を持ちたかったという背景があります。

---

### 他の Mutation Testing は遅かった

Go の Mutation Testing ツールでは、[go-gremlins/gremlins](https://github.com/go-gremlins/gremlins) の人気が高かったので、深く考えずに使いました。GitHub のスター数は gremlins が 495、[avito-tech/go-mutesting](https://github.com/avito-tech/go-mutesting) が 290 です（2026 年 12 月 4 日時点）。

gremlins の利用で、テスト品質は上がったかもしれません。しかし、実行時間が長すぎました。embargo の開発では全パッケージの Mutation Testing が 81 分かかり、重い検査をまとめた CI ワークフローでは Mutation Testing のジョブが 2 時間、長い回で 2 時間 45 分かかりました。CI は10 分を超えると、開発者体験が悪いです（個人の感想です）。

この他に、私が使っていた頃の gremlins は [Windows 対応が不十分](https://github.com/go-gremlins/gremlins/issues/222)で、[E2E テストがありませんでした](https://github.com/go-gremlins/gremlins/issues/28)。私は OSS 開発でクロスプラットフォーム対応、ガチガチの E2E テストを前提としているため、音楽性の違いを感じました。開発も止まっており、v0.6.0（2025 年 12 月）の後は約 1 年リリースが無く、2026 年 4 月から 11 月下旬まではコミットもありませんでした。

---

### 高速化を試みた

gremlins が遅い原因を調査した結果、根本的な作り替えが必要でした。コントリビューションは諦め、私が作り直したほうが速いと判断しました。下表は、gremlins と gomagi の代表的な設計差異です。

| 工夫 | gremlins | gomagi |
|---|---|---|
| コンパイル | ミュータントごとにソースを書き換え、go test し直す | パッケージごとに、全ミュータント入りのテストバイナリを 1 回だけビルドし、有効にするミュータントを切替 |
| 流すテスト | パッケージの全テスト | 書き換えた箇所を通るテストだけ |
| テスト順番 | ― | 速いテストから流し、最初の FAIL で止める |
| 無限ループ | 全テスト時間 × 係数のタイムアウトまで待つ | その行が元のコードの 100 倍以上走ったら打ち切る |
| 作業場所 | 作業ごとにモジュールを丸ごとコピー | 書き換えたファイルを `-overlay` でコンパイラに渡す |
| テストのプロセス | ミュータントごとに go test を起動 | テストが短いパッケージでは、プロセスを使い回して起動の時間を省く |

---

### 競合との速度比較

gremlins、go-mutesting と比較した結果を下表に示します。どのツールも 4 並列で、1 つのパッケージに対して 1 回ずつ実行しました。実行環境は、AMD RYZEN AI MAX+ 395（32 スレッド）と go1.26.4 です。ツールごとに作るミュータント数が違うため、合計時間に加えて 1 ミュータントあたりの時間も載せています。

| 対象 | gomagi v0.4.1 | gremlins 0.7.0 | go-mutesting 2.10.46 |
|---|---:|---:|---:|
| [imaging](https://github.com/nao1215/imaging/tree/ef8bef5f1a49010be465d109964dbef5de37fc68) | 11.3 秒<br>（1,493 個、8 ms/個） | 5 分 38 秒<br>（1,680 個、201 ms/個） | 15 分 53 秒<br>（4,844 個、197 ms/個） |
| [jose/internal/cmd](https://github.com/nao1215/jose/tree/3cc5388acfa992235102c282af1498c00fd9a22d/internal/cmd) | 5.6 秒<br>（301 個、19 ms/個） | 1 分 40 秒<br>（359 個、278 ms/個） | 9 分 20 秒<br>（1,248 個、449 ms/個） |
| [sqly/shell](https://github.com/nao1215/sqly/tree/ff4b9622dd4e9c84f0e2c0df37ac35cbff916981/shell) | 20.2 秒<br>（1,245 個、16 ms/個） | 15 分 31 秒<br>（1,543 個、603 ms/個） | 50 分 47 秒<br>（3,847 個、792 ms/個） |

<br>

合計時間で比べると、gomagi は gremlins より約 18〜46 倍、go-mutesting より約 84〜151 倍速いです。KILLED・LIVED・スコアを含む全ての数値と計測条件は、[Compare](https://nao1215.github.io/gomagi/compare/) をご確認ください。

※追記：gremlins は約 1 年リリースが止まっていましたが、2026 年 12 月に [v0.7.0](https://github.com/go-gremlins/gremlins/releases/tag/v0.7.0) が出て、開発が急に動き出し、高速化が始まりました。この展開は予想していなかった......。負けないように大幅にチューニングしました。上表は gremlins v0.7.0 と gomagi v0.4.1 で 2026 年 12 月 5 日に測り直した結果です。

---

### 高速化ポイント：ビルドは 1 回だけ

gomagi は、書き換えられる演算子を小さな関数の呼び出しに置き換えます。たとえば `a < b` からは、`a <= b` と `a >= b` の 2 つのミュータントを作ります。それぞれに番号（下の例では 12 と 13）を振り、`a < b` を次の関数の呼び出しに置き換えます。

```go
// a < b は _gomagiLss(12, 13, a, b) になる（簡単にした例）
func _gomagiLss(boundary, negation int, x, y int) bool {
	switch active { // active は環境変数 GOMAGI_ACTIVE の値
	case boundary:
		return x <= y // ミュータント 12 を試す時
	case negation:
		return x >= y // ミュータント 13 を試す時
	}
	return x < y // 普段は元の演算のまま
}
```

テストバイナリを `GOMAGI_ACTIVE=12` で起動すれば `<=` に、`GOMAGI_ACTIVE=13` なら `>=` になり、何も指定しなければ元の `<` のまま動きます。全てのミュータントが 1 つのバイナリに入っているので、環境変数を変えて起動し直すだけで、別のミュータントを試せます。この手法は [mutant schemata](https://doi.org/10.1145/154183.154265) と呼ばれ、ミュータントの数だけビルドする必要がなくなります。

書き換えたソースは `-overlay` でコンパイラに渡すので、利用者のモジュールのファイルは変わりません。定数の宣言や配列の長さなど、実行時に切り替えられない箇所だけは、gremlins と同じくミュータントごとにビルドします。

---

### 高速化ポイント：速いテストから流す

最初にミュータントなしで各テストを 1 本ずつカバレッジ付きで流し、テストごとに通った行と所要時間を記録します。各ミュータントでは、書き換えた行を通るテストだけを速い順に流し、最初の FAIL で KILLED として打ち切ります。余計なテストを実行しません。

それらのテストを全て PASS したミュータントを LIVED と判定する前に、パッケージの全テストを流して再チェックします。書き換えた行を通らないテストでも、ミュータントを検出する場合があるからです。参考例として、グローバル変数を用いたケースで説明します。

```go
var total int // パッケージ全体で共有する変数

func Add(x int) { total = total + x } // total - x に書き換えたとする

func TestAdd(t *testing.T) { // Add の行を通るが、値は確かめない
	Add(3)
}

func TestTotal(t *testing.T) { // Add の行は通らないが、total の値を確かめる
	if total != 3 {
		t.Fatal(total)
	}
}
```

Add の行を通るのは TestAdd だけなので、最初に流すのは TestAdd だけです。TestAdd は PASS します。しかし、TestAdd が残した total（-3）を TestTotal が読むと FAIL するので、このミュータントは全テストを流せば KILLED になります。

---

### 高速化ポイント：時間ではなく回数で無限ループを止める

例えば、`i++` を `i--` に書き換えると、ループが終わらなくなることがあります。gremlins はテスト時間に係数を掛けたタイムアウトまで待ちますが、gomagi はテストバイナリの中で行ごとの実行回数を数え、元のコードの 100 倍以上（かつ 100 万回以上）走ったら、そのプロセスが無限ループ中と判断してテストを止めます。

---

### 実行方法

`go install` して、パッケージを渡すだけです。設定ファイルは要りません。

```sh
go install github.com/nao1215/gomagi/cmd/gomagi@latest
gomagi run ./...
```

GitHub Actions では、[nao1215/setup-gomagi](https://github.com/nao1215/setup-gomagi) からビルド済みの gomagi をインストールできます。以下は Pull Request で変更した行にだけミュータントを作成して、スコアが 80% を下回ったら失敗させる例です。

```yaml
- uses: actions/checkout@v7
  with:
    fetch-depth: 0
- uses: actions/setup-go@v7
  with:
    go-version-file: go.mod
- uses: nao1215/setup-gomagi@v0
- run: gomagi run --diff "origin/${{ github.base_ref }}" --min-score 80 ./...
```

---

### 高速化しても遅い

gomagi の仕組み上、次の傾向があるパッケージは遅くなります。

| 傾向 | 遅くなる理由 |
|---|---|
| テスト 1 本が遅い | テストの中でビルドする、外部コマンドを起動する、sleep する |
| 1 本のテストが多くの行を通過 | そのテストが、多くのミュータントで流れる |
| LIVED が多い | 生き残ったミュータントは、テストを流し直して、本当に生き残ったかを確かめる |
| 並列に流せないテストがある | 固定のポートを使うテストなどは、他のテストを止めて単独で流す |
| 結果が安定しないテストがある | FAIL が繰り返し起きるかを確かめるため、流し直す |
| TIMED OUT が多い | 制限時間を延ばして、もう一度流す |

遅いテストを持つパッケージは Pull Request の対象から外し、定期実行で回す運用になります。テストを削減する判断も要るかもしれません。

コードとテストが前回から変わっていないパッケージは、`--cache` を付けると[前回の結果を再利用](https://nao1215.github.io/gomagi/github-actions/#reusing-results-between-runs)します。例えば、jose/internal/cmd に対する実行では、1 回目が 26.9 秒、2 回目が 4.5 秒でした。

---

### Rust 対応は諦めた

私は、Gleam、Rust でも OSS を書いています。Gleam の Mutation Testing は、[nao1215/metamon](https://github.com/nao1215/metamon) で提供してあり、一定の高速化をしてあります。Rust には [cargo-mutants](https://github.com/sourcefrog/cargo-mutants) があり、gremlins と同じく、ミュータントごとにビルドし、全テストを流す作りです。

gomagi を Rust 対応できないかと調査しましたが、結論としては見送りました。見送った理由は、安定版の Rust では型を知らずにミュータントを切り替える形へ書き換えると、コンパイルが通らない場合があるからです。ジェネリック関数の `+` を `-` に切り替えると E0369、`const fn` の中で切り替えると E0015、`impl Trait` を返す関数の本体を切り替えると E0308 でビルドが失敗しました。Go 版は型検査をしてから書き換えるので、この問題が起きません。

型を正しく扱うには rustc の内部 API を使う必要があり、nightly 専用になります。この方式は [mutest-rs](https://github.com/zalanlevai/mutest-rs) が既に採用していました。小さい crate では、cargo-mutants も 1 ミュータントあたり 0.2 秒台で動いており、作る手間に対して得られる差が小さいと判断しました。メンテナンスが大変なので......

---

### 名前の由来

gomagi の語源は護摩木です。護摩木は護摩祈祷で炎にくべて焚き上げる木片です。ミュータントを護摩木に見立て、お焚き上げするイメージから採用しました。

私はテスティングツールの名前を火で揃えています。炎上案件のイメージから、火を連想しました。CLI 向け E2E テストの [atago（防火の神様を祀る愛宕神社）](https://github.com/nao1215/atago) と、性能計測の [himorime（火防女）](https://github.com/nao1215/himorime) があります。具体的な命名の経緯は [weeknotes](/weeknotes/2026-11-30/33bf57496633/) に書きました。

---

### 最後に：Mutation Testing は万能ではない

Mutation Testing は、ミューテーションスコアが高くても、仕様が正しいことは保証しません。具体的には、テスト観点の不足（そもそも考えていない入力や状況）や、セキュリティの考慮漏れ（存在しない入力検証や不正対策）には効果がありません。後者は、書き換える対象のコード自体が存在しないからです。

LLM のおかげで Mutation Testing を実施するコストが安価になりました。その一方で、長い実行時間は CI コストに影響します。私は、Public リポジトリで Mutation Testing しているため無料ですが、Private リポジトリの場合は無料枠を超えると金銭コストがかかります。ミューテーションスコアを見ながら、テストを減らす活動も必要になってくるでしょう。

費用対効果を一度考える必要があり、何でもかんでも Mutation Testing する必要はありません。流行りに乗ってメンテ中 OSS に Mutation Testing を導入しまくりましたが、手間の割に効果が薄かったな、という感想です。gomagi を開発する羽目にもなりましたし。
