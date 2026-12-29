---
title: "Parse, Don't Validate - 不正な状態を後段に持ち込まない"
date: 2026-08-17
draft: false
series: ["技術ノート", "Software Architecture"]
tags: ["software-architecture", "design-pattern"]
weight: 13
wrapTables: true
topics: ["Boundaries and Lifecycle"]
---

Parse, don't validate は、「外部から来たデータを検査し、条件を満たす値を専用の型に変換して後続処理に渡す」という設計方針です。Alexis King 氏が 2019 年に公開した「[Parse, don't validate](https://lexi-lambda.github.io/blog/2019/11/05/parse-don-t-validate/)」で示しました。

ここでの parse は、検査に通った入力を `Email` のような別の型に変換し、通らなければ失敗を返す処理です。validate は検査の結果だけを返し、値の型は変えません。

この方針が役に立つのは、外部からの入力を複数の関数に渡しながら処理を進めるコードです。例えば、注文データなら、注文 ID・商品コード・数量・メールアドレスがそのまま後段の関数に流れていき、各関数は同じ検査を繰り返すか、検査済みだと暗黙に信じるかのどちらかになります。以下は、同じ `string` を parse と validate に渡した時、値の型がどう変わるかを比べた図です。

{{< figure src="images/parse-dont-validate_concept.svg" alt="入力の a@b.jp は string。parse に成功すると同じ文字列を持つ Email が後段の処理に渡る。validate が true を返しても入力は string のまま" caption="parse と validate で値の型はどう変わるか" align="center" >}}

上記の図で parse を通った値は `Email` に変わり、後段の処理はその値を受け取ります。validate が true を返しても、値は `string` のままです。ただし Go では、宣言しただけの変数に入る初期値（ゼロ値）として、parse を通っていない `Email` も作れます。

<br>

本記事では、validate で失われる事実と、それを型に載せる方法を説明します。答える疑問は次の 5 つです。

- validate で検査すると、何が失われるのか。
- 検査した値と後段が使う値がずれると、何が起きるのか。
- 外部からの入力は、どこで型に変換するのか。
- 不正な値を作れない型は、Go の型とコンストラクタでどこまで実現できるのか。
- `encoding/json` で読み込む入口でも、同じ検査を通すにはどうするのか。

本記事で扱うのは、入力そのものから判定できる形式・構造・値域などの不変条件です。在庫の有無や権限のように、外部状態に問い合わせなければ決まらない条件は扱いません。

---

### validate で失われる事実

`validate` という名前の関数は多くの場合、`bool` か `error` を返します。`error` なら、失敗の理由や種類も返せます。ただし、検査対象の型は前後で変わりません。`string` は `string` のままなので、検査によって得た「この値は条件を満たしている」という事実は、後段に型として引き継がれません。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart LR
    In["生の注文データ"] --> S1["注文の受付<br/>（ここでも検査）"]
    S1 --> S2["注文の保存<br/>（ここでも検査）"]
    S2 --> S3["確認メールの送信<br/>（ここでも検査）<br/>アドレスは初めて検査"]
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

上記の図では同じ検査が 3 箇所に複製されています。問題は重複そのものより、後段の検査で失敗した時には、前段がその入力で既に処理を進めてしまっている点です。例えば、確認メールの送信で初めてアドレスを検査して不正が分かった時には、注文は既に保存されています。

解析と検査のコードが処理の各所に散らばるこの状態は、Shotgun parsing と呼ばれるアンチパターンです。King 氏は、この語の定義を 2016 年の論文「[The Seven Turrets of Babel](http://langsec.org/papers/langsec-cwes-secdev2016.pdf)」から引いています。

<br>

検査した値と、後段が使う値が別物になることもあります。文書指向の DB（データベース）である [Apache CouchDB](https://couchdb.apache.org/) は、`_users` DB に入るユーザー登録の文書を Erlang で書かれた本体で解析し、重複したキーも両方残したまま JavaScript の検査関数に渡していました。

検査関数のパーサーは後に現れた `roles` だけを残し、本体が権限を判定する時は前に現れた `roles` を使います。この差を突いて、検査を通った文書で管理者の役割を得られたのが [CVE-2017-12635](https://docs.couchdb.org/en/stable/cve/2017-12635.html) です。以下は、1 つの文書にある 2 つの `roles` と、それぞれを読んだ側の図です。

{{< figure src="images/parse-dont-validate_couchdb.svg" alt="左に _users DB に保存する文書の抜粋。'name': 'oper' の下に、黄土色の 'roles': ['_admin'] と、青い 'roles': [] が続く。黄土色の行から右上の本体（Erlang）へ線が伸び「前の roles で権限を判定」。青い行から右の検査関数（JavaScript）へ線が伸び「後の roles だけを見て通す」。下に「検査を通った同じ文書で、管理者の役割を得られる」" caption="CVE-2017-12635 の文書（抜粋）と、2 つの読み方" align="center" >}}

検査を 3 箇所に複製した図とは違い、ここでの検査は 1 回でした。検査関数が返したのは可否だけで、権限の判定では、本体が同じ文書を別の読み方で読みました。問題は権限そのものではなく、同じ JSON の読み方が 2 つあったことです。検査で得た値を後段に渡す形なら、読み方は 1 つで済みます。

---

### 入口での変換

生のデータは、できる限り入口で、後段が必要とする細かさの型に変換します。入口で検査に通った値だけを渡せば、内側の関数はその値を検査済みとして扱えます。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart LR
    subgraph OUT["入口の外<br/>（信用しない領域）"]
        direction LR
        H["HTTP リクエスト"]
        F["ファイル入力"]
    end
    H --> C["アドレスを Email に変換"]
    F --> C
    C -->|成功| U1
    subgraph IN["内側<br/>（検査<br/>済み）"]
        direction LR
        U1["注文の保存"] --> U2["確認メールの送信"]
    end
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

避けるのは、解析を終える前にその入力に基づく処理を始めることです。分岐が決まってから更に条件の多い型が必要なら、その時点で追加の解析をして構いません。例えば、注文を解析した後で支払い方法がカードだと決まったら、その段でカード番号を専用の型に解析します。

---

### 不正な値を作れない型

King 氏が例に使う `NonEmpty` は、先頭の要素を残りの要素とは別のフィールドとして持つ型です。残りの部分が空でも先頭は必ず存在するので、要素 0 個の値を作れません。前述の記事に "really just a tuple"（実質はただのタプル）とある通り、これは直和型（複数の候補のうちどれか 1 つを持つ型）ではなく直積型（複数の値をまとめて持つ型。struct など）です。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart LR
    NE["NonEmpty"] --> H["head<br/>必ず 1 つある"]
    NE --> T["tail<br/>空でもよい"]
    L["ふつうのリスト"] --> Z["要素 0 個の値を<br/>作れてしまう"]
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

Go でも `type NonEmpty[T any] struct { head T; tail []T }` として同じ形を書けます。

一方で、値として取り得る候補を「A か B のどちらか」に限定する直和型（代数的データ型の一種）は、Go にはありません。ジェネリクスの type constraint には、`A | B` のように型の項（type term）を `|` でつなぐ [union](https://go.dev/ref/spec#General_interfaces) があります。これは型引数が満たすべき条件を書くための記法で、値がどちらか一方であることを保持する型ではありません。

直和型の代わりには、interface と型スイッチで近い形を作ります。interface に未公開のマーカーメソッドを置けば、パッケージ外からそのメソッドを直接実装することは防げます。

ただし既存の実装型を埋め込んだ型は、メソッドが外側の型に昇格（promote）して interface を満たすため、排除できません。Go の interface を完全な直和型として閉じることはできず、型スイッチが全ての場合を尽くしているかもコンパイラは保証しません。

---

### コンストラクタで塞げる範囲

メールアドレスのように値の中身へ条件を課す場合は、文字列という型だけでは不正な入力を排除できません。

King 氏は、不正な状態を型の構造だけでは排除できない場合には、内部表現を隠した型とスマートコンストラクタ（検査に通った時だけ成功する公開コンストラクタ）で解析器を模すことを勧めています。Go では型を公開したままフィールドを未公開にし、公開コンストラクタから生成させる形に置き換えられます。別のパッケージからは、未公開フィールドに値を入れた状態で組み立てられません。以下のコードは import を省いた抜粋です。

```go
package email

// Email はメールアドレスとして扱う文字列を表す。
// ゼロ値は無効で、通常は NewEmail から生成する。
type Email struct{ value string }

func NewEmail(s string) (Email, error) {
	if !strings.Contains(s, "@") {
		return Email{}, errors.New("invalid email format")
	}
	return Email{value: s}, nil
}

func (e Email) String() string { return e.value }
```

`NewEmail` が `nil` のエラーと一緒に返した値は、その時点で `NewEmail` の検査条件を満たしています。`Email` という型であること自体が検査を通ったことを示すわけではなく、検査の厳密さも `NewEmail` の実装が決めます。上の実装なら `"@"` という 1 文字も通ります。

ただし、Go ではこのコンストラクタを使わずに値を作る例が 2 つあります。Go の変数は宣言しただけで初期化されるので、`var e Email` はコンパイルを通り、空の `Email` が出来上がります。同じパッケージの中なら `Email{value: "bogus"}` も書けます。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart LR
    A["別のパッケージから<br/>email.NewEmail を呼ぶ"] -->|err == nil| OK["検査を通った Email"]
    A -->|err != nil| E["ゼロ値とエラーを返す"]
    B["別のパッケージで<br/>var e email.Email"] --> NG["検査を経ていない Email"]
    C["同じパッケージで<br/>Email{value: ...}"] --> NG
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

未公開フィールドが塞ぐのは、パッケージの外から任意の内部値を直接注入する経路だけです。

---

### `encoding/json` v1 の入口

デシリアライズも外部入力の入口なので、コンストラクタと同じ検査をそこでも通します。以下は標準ライブラリ `encoding/json`（v1）の挙動で、Go 1.25 で `GOEXPERIMENT` として追加された `encoding/json/v2` は API もデフォルトの挙動も異なります。

v1 の `Unmarshal` は未公開フィールドに書き込みません。そのため `Email` に `UnmarshalJSON` を実装しないと、JSON 側がオブジェクトの場合は `value` が更新されず、文字列の場合は型が合わずエラーになります。`Email` は未公開フィールドしか持たないので、`json.Marshal` も `{}` を返し、そこから元のメールアドレスを読み戻せません。入口と出口の両方を自分で実装します。以下も import を省いた抜粋で、上の `email` パッケージに足す形です。

```go
// UnmarshalJSON は e を書き換えるためポインタレシーバになる。
func (e *Email) UnmarshalJSON(data []byte) error {
	var s string
	if err := json.Unmarshal(data, &s); err != nil {
		return err
	}
	parsed, err := NewEmail(s)
	if err != nil {
		return err
	}
	*e = parsed
	return nil
}

// MarshalJSON は値レシーバにして、値のまま渡した時も扱えるようにする。
// ゼロ値は NewEmail を経ていないので、書き出さずエラーにする。
func (e Email) MarshalJSON() ([]byte, error) {
	if e.value == "" {
		return nil, errors.New("invalid email: zero value")
	}
	return json.Marshal(e.value)
}
```

`UnmarshalJSON` を値レシーバで書いて `e = parsed` と代入すると、書き込み先がコピーになるため、コンパイルは通っても呼び出し元の `Email` は更新されません。

`UnmarshalJSON` を実装しても、親オブジェクトからフィールド自体が省略されれば `UnmarshalJSON` は呼ばれず、そのフィールドは更新されません。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart LR
    J["Email フィールドの<br/>キーがある"] --> UM["UnmarshalJSON"]
    UM -->|文字列への読み込みに成功| N["NewEmail を呼ぶ"]
    N -->|成功| W["フィールドを更新"]
    UM -->|読み込みに失敗| E["エラーを返す"]
    N -->|失敗| E
    M["キーが省略された"] -.呼ばれない.-> UM
    M --> Z["フィールドは<br/>更新されない"]
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

JSON を毎回新しい入力用の変数に読み込み、業務処理用の型へ変換する際に、必須の `Email` が設定されているかを確認します。入力が外部システムから届いたレスポンスなら、この変換を外部システムとの境目にまとめ、相手の語を自分たちの語へ置き換える [Anticorruption Layer](/notes/software-architecture/anti-corruption-layer/) の形になります。

| 保ちたいこと | Go にあるもの | ないもの | 代わりに使う手 |
|---|---|---|---|
| 外部から任意の内部値を直接構築できない | 未公開フィールドとコンストラクタ関数の組み合わせ | ゼロ値の生成を止める仕組み | 入力用の型と後段の型を分け、変換時にゼロ値を弾く（ゼロ値が有効値と重なる型は除く） |
| 「A か B」を型で閉じる | interface と未公開のマーカーメソッド | 値としての直和型、コンパイラによる網羅性の確認 | 静的解析ツールやレビューで補う |
| デシリアライズも入口に含める | `json.Unmarshaler` と `json.Marshaler` | `Unmarshal` がコンストラクタを通る保証 | 入出力を自分で実装し、後段の型に変換する時に必須フィールドの欠落も検出する |

---

### 利点

- コンストラクタで検査した値を専用の型で渡すため、その値が変わらなければ後段の再検査が必要ない
- 不正な `Email` が生じ得る箇所は、外部入力の変換境界・ゼロ値・同一パッケージ内の直接生成に整理できる

---

### 欠点

- 型を増やすたびに、コンストラクタと入出力の実装が定型的に増える
- Go ではゼロ値を止められず、任意の内部値を直接入れる構築もパッケージの外からしか防げない
- 値としての直和型がないため、型で表現しきる設計を保つには静的解析とレビューによる補強が必要

---

### 適さないケース

- 一度しか使わない使い捨てのスクリプトで、型を増やす手間が検査の手間を上回る場合
- 外部ライブラリの型をそのまま経由する箇所が多く、コンストラクタを強制できない場合
- 検査結果を使い回す前に、値がすぐ使い捨てられる処理
