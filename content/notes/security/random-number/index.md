---
title: "Random Number - 暗号の乱数は OS から取り一度だけ使う"
date: 2026-09-02
draft: false
series: ["技術ノート", "Security"]
tags: ["security", "cryptography"]
weight: 6
topics: ["Cryptography"]
---

暗号の安全性は、攻撃者が鍵などの値を当てられないことに支えられていて、当てられない値を作るのが乱数の役目です。鍵の長さを 256 bit にしても、その鍵を作った seed（種。生成器に最初に与える値）の取り得る値が 15 bit 分しかないなら、攻撃者が試す鍵は最大 32768 通りです。

乱数を必要とするのは、TLS サーバーの鍵を作る処理、ログインでサーバーが challenge（前もって答えを用意できない 1 回限りの値）を出す処理、電子署名を作る処理などです。作られる値は、暗号鍵・IV（initialization vector。暗号化のたびに変える初期値）・[nonce](../nonce/)（1 回しか使わない値）・salt（ハッシュに混ぜる公開の値）・署名ごとの秘密の値 k・session ID などです。

典型的なアプリケーションでは、これらの値の多くを OS や暗号ライブラリが持つ共通の CSPRNG（暗号として安全な擬似乱数生成器）から取得します。

物理現象やシステムの状態から予測できない bit を集める entropy source（エントロピー源）が seed を作り、DRBG（deterministic random bit generator。seed を決まった手順で伸ばし、必要な長さの bit 列を返す関数）がそれを伸ばします。決定的なので、同じ seed を入れれば同じ bit 列が何度でも出ます。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart LR
    P["物理現象<br/>システムの状態"] --> N["entropy source"]
    N -->|"seed"| D["DRBG"]
    D --> K["暗号鍵"]
    D --> I["IV / nonce"]
    D --> S["salt"]
    D --> C["challenge"]
    D --> Q["署名ごとの k"]
    D --> W["session ID"]
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

上記の図で DRBG が予測できる値を返すなら、その生成器に依存する用途は同時に影響を受けます。予測できないことを要求するのは、暗号鍵・challenge・署名の k・session ID です。IV と nonce に必要な性質は暗号方式によって違うので、後の節で扱います。ただし、用途ごとに別の生成器や独立した状態を持つ実装もあります。

例えば、[Passkey](../passkey/) の認証でサーバーが出す challenge を予測できると、攻撃者は将来使われる challenge への正規の応答を利用者の端末に先に作らせておき、後でサーバーへ送れます。[WebAuthn の仕様](https://www.w3.org/TR/webauthn-3/#sctn-cryptographic-challenges)は、この種の [replay attack](/notes/blockchain-systems/replay-protection/) を防ぐために、推測できないだけのエントロピーを challenge に求め、長さは 16 byte 以上を推奨しています。

<br>

本記事では、暗号で使う乱数について、予測できない値の作り方と壊れ方を説明します。手掛かりにするのは、次の 5 つの問いです。

- 鍵の長さではなく seed の情報量が、なぜ安全性を決めるのか。
- 予測できなさの量は、どう見積もるのか。
- entropy source と DRBG は、それぞれ何を受け持つのか。
- 起動直後に OS の乱数で作った鍵は、なぜ他の機器と重なるのか。
- 乱数生成器は、どのように壊れるのか。

---

### 予測できない値が必要な理由

探索の量を決めるのは、鍵の長さではなく seed が持つ情報量です。128 bit の鍵でも、8 bit の seed で初期化した擬似乱数生成器で作れば、攻撃者が試すのは最大 256 個です（[RFC 4086](https://www.rfc-editor.org/rfc/rfc4086.txt) §2）。

{{< figure src="images/random_number_seed_space.svg" alt="縦軸を対数にした棒グラフ。到達できる鍵は seed が 8 bit なら最大 256 個、15 bit なら最大 32768 個で、256 bit 鍵の鍵空間 2^256 を示す水平線に届くのは seed が 256 bit の棒だけである" caption="seed の bit 数と、到達できる鍵の最大数" align="center" >}}

8 bit と 15 bit の棒は、256 bit 鍵の水平線から 70 桁以上、下にあります。鍵長を 512 bit へ伸ばしても、seed から到達できる鍵は最大 256 個と 32768 個のままです。

<br>

seed のエントロピーが減る事故は、配布された製品でも起きています。例えば、Debian の OpenSSL では、valgrind（メモリの誤用を検査するツール）の警告を消すためにコメントアウトした `md_rand.c` の 2 行のうち 1 行が、[エントロピー](/ml/math/information-theory/)（entropy。予測できなさを bit で数えた量）をプール（集めたエントロピーをためておく領域）に追加する呼び出しでした（CVE-2008-0166）。

その結果、seed に残ったのはプロセス ID だけで、範囲は 1 から 32767 です。乱数列はアーキテクチャごとに 32767 通りに収まりました（[Debian Wiki SSLkeys](https://wiki.debian.org/SSLkeys)）。影響は SSH・OpenVPN・DNSSEC の鍵、[X.509 証明書](../pki/)で使う鍵材料、SSL/TLS の session key に及んでいます（[DSA-1571-1](https://www.debian.org/security/2008/dsa-1571)）。

攻撃者は、同じ生成器をローカルで再現して seed を総当たりします。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant U as 利用者
    participant G as 生成器
    participant A as 攻撃者
    U->>G: 鍵の生成を要求
    G->>G: seed に残るのは<br/>プロセス ID だけ
    G-->>U: 鍵ペア
    U->>A: 公開鍵と証明書を公開する
    A->>A: 32767 通りの seed で<br/>同じ生成器を回す
    A->>A: 生成した公開鍵と<br/>突き合わせる
    Note over U,A: 一致した seed から<br/>秘密鍵を再現できる
```

この攻撃は、RSA の演算にも SSH のプロトコルにも触れていません。壊れたのは seed を作る部分だけで、鍵の形式は正しく、接続も普段通り成立します。

---

### min-entropy による見積もり

min-entropy は、最も出やすい値の確率を `p_max` とした時の `-log2(p_max)` で、最も出やすい値を 1 回で当てる推測を想定した保守的な見積もりです（NIST の SP（Special Publication）[800-90B](https://csrc.nist.gov/pubs/sp/800/90/b/final) §2.1）。

つまり min-entropy が H bit なら、どの値が観測される確率も `2^-H` 以下で、1 回目で当たる確率も `2^-H` を超えません。k 通りの値を取る変数では min-entropy の上限が `log2 k` で、この上限に届くのは分布が一様な場合だけです。

{{< figure src="images/random_number_min_entropy.svg" alt="縦軸を揃えた 2 枚の棒グラフ。8 通りが全て確率 0.125 の一様な分布は min-entropy 3.0 bit、1 つだけ確率 0.500 で残りが 0.071 の分布は 1.0 bit" caption="一様な分布と偏った分布の min-entropy" align="center" >}}

候補はどちらも 8 通りです。しかし 1 回目で当たる確率は 12.5% と 50% で 4 倍違い、min-entropy では 3.0 bit と 1.0 bit です。

<br>

統計テストを通ることと予測できないことは別です。例えば、数学の公式集 CRC Standard Mathematical Tables には、乱数を印刷した表が載っています。この表に並ぶ値は、分布や離れた位置どうしの相関を見る Knuth 氏の統計テストを全て通ります。

しかし、攻撃者も同じ表を持っていると考えるべきです。出力を数個見れば表のどこから読んでいるかが分かり、その先の値は表から読み取れます（[RFC 4086](https://www.rfc-editor.org/rfc/rfc4086.txt) §6.1.3）。

---

### entropy source と DRBG の分担

NIST の文書では、[SP 800-90A Rev. 1](https://csrc.nist.gov/pubs/sp/800/90/a/r1/final) が DRBG mechanism、90B が entropy source を定め、両者を組み合わせた RBG（random bit generator）の構成は [SP 800-90C](https://csrc.nist.gov/pubs/sp/800/90/c/final) が定めています。

[NIST SP 800-90B](https://csrc.nist.gov/pubs/sp/800/90/b/final) §2.2 が定める entropy source は、3 つの部品でできています。予測できない bit を集める noise source、偏りを減らす決定的な関数の conditioning component（省略可）、壊れていないかを検査する health test です。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart LR
    subgraph E["entropy source"]
        P["物理現象<br/>システムの状態"] --> N["noise source"]
        N --> C["conditioning<br/>component (省略可)"]
        N -.->|"省略した場合"| X(( ))
        C --> X
        H["health test"] -.->|"異常なら止める"| N
    end
    X -->|"seed"| D["DRBG<br/>内部状態"]
    D --> O["出力 bit 列"]
    X -.->|"reseed"| D
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

90B の health test が対象にするのは entropy source で、DRBG 側には 90A が別に self-test を求めています。破線の reseed は、新しいエントロピーを内部状態へ入れ直します。

noise source は、entropy source と乱数生成器全体にとっての root of security（安全性の根）です。ここが予測できる出力しか作らない場合、後ろのどの部品もその不足を補えないので、この生成器を使うアプリケーションの安全性は確保できません（[NIST SP 800-90B](https://csrc.nist.gov/pubs/sp/800/90/b/final) §2.2.1）。

reseed するまでは、出力の予測できなさは seed のエントロピーを超えません。90A は、seed に入れるエントロピーが、名乗る security strength（破るのに必要な計算量を bit で表した値。128 bit なら約 2^128 回の演算）以上であることを求めています。

DRBG は、ハッシュ関数やブロック暗号といった暗号学的プリミティブを使い、出力から内部状態を効率よく復元できないように構成されます（[NIST SP 800-90A Rev. 1](https://csrc.nist.gov/pubs/sp/800/90/a/r1/final)）。ハッシュ関数を使う構成は、出力から入力を復元する計算が困難であることを利用します（[Hash Function](../../blockchain-systems/hash-function/)）。

<br>

backtracking resistance は、ある時点で内部状態を知った攻撃者が、その時点より前の出力と本物の乱数列を並べても、どちらがどちらか判定できない性質です。prediction resistance は、その時点より後の出力について同じことが言える性質です。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant D as DRBG
    participant C as 消費先
    participant A as 攻撃者
    D->>C: 出力 1
    D->>C: 出力 2
    A->>D: 内部状態を読み出す
    Note over D,A: 出力 1 と 2 は<br/>backtracking<br/>resistance の対象
    A->>A: 次の出力を計算する
    D->>D: entropy source から reseed
    Note over D,A: reseed 後の出力は<br/>新しいエントロピーに依存
```

90A の DRBG 機構は、いずれも backtracking resistance を持つように設計されています。prediction resistance の方は、要求のたびに新しいエントロピーで reseed して初めて得られる性質で、reseed しない限り、攻撃者は漏れた内部状態から先の出力を計算できます。

どちらも、実装が名乗る security strength に見合う計算量を攻撃者が実行できない、と仮定した上での話です（[NIST SP 800-90A Rev. 1](https://csrc.nist.gov/pubs/sp/800/90/a/r1/final) §8.8）。

---

### OS から乱数を読み出す

実際の OS がこの構成をそのまま採用しているとは限りません。noise source から bit を自分で集めるアプリケーションはほとんどありません。カーネルが割り込みなどから bit を集めてプールに入れ、その出力を配っているからです。以下では Linux の入口を 2 つ比べます。

[`getrandom(2)`](https://man7.org/linux/man-pages/man2/getrandom.2.html) はカーネルの乱数生成器（urandom source）から読み出した値でバッファを埋めるシステムコールで、乱数生成器の seed としても暗号の用途としても使えます。要求どおりの長さが埋まる保証があるのは、プールが初期化済みで、かつ 256 byte 以下を読む場合だけです。それより大きい要求は途中で返ることがあるので、戻り値を確認して残りを読み出します。

`/dev/urandom` は同じ source から読み出せるデバイスファイルです。違いは、プールが初期化されるまでの振る舞いに出ます。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
stateDiagram-v2
    [*] --> Uninit: 起動
    Uninit: プール未初期化
    Init: プール初期化済み
    Uninit --> Init: 十分なエントロピーを収集
    Uninit --> Uninit: /dev/urandom は値を返す
    Uninit --> Uninit: getrandom() は block する
    Uninit --> Uninit: getrandom() は GRND_NONBLOCK なら EAGAIN
    Init --> Init: どちらも同じ source から読み出す
```

初期化前の `/dev/urandom` はエントロピーの低い値を返す場合があり、`getrandom()` は `GRND_NONBLOCK` 無しならそこで block します。初期化後は、どちらも同じ source から読み出します（[random(7)](https://man7.org/linux/man-pages/man7/random.7.html)）。

組み込み機器や、起動直後に鍵を作る仮想マシンは、プールの初期化に使える材料が集まりきる前に鍵を作ることがあります。

<br>

初期化前のプールから作られた鍵は、実際に出回っていました。2012 年に TLS と SSH の公開鍵をインターネット全体から集めた [Mining Your Ps and Qs](https://factorable.net/) の調査では、TLS ホストの 0.50% が RSA の公開鍵を作るのに使った素数を別の機器と共有していて、公開鍵だけから秘密鍵を計算できました。

SSH ホストの 1.03% では、署名ごとの k が別の署名と重なり、署名方式 DSA の秘密鍵を求められました。弱い鍵を持つホストのほとんどは、キーボードなどの入力装置を持たないことが多いネットワーク機器などの組み込み機器でした。

調査チームが計測した Ubuntu Server 10.04 の起動では、`/dev/urandom` にエントロピーが混ざり始めるのは起動から 66 秒後で、OpenSSH はそれより前に seed を読み出していました。この環境では、初期化前でも値を返す `/dev/urandom` の振る舞いが、そのまま鍵の弱さになりました。

停止時にプールから作った値を seed ファイルに保存し、次の起動で読み込んで起動時の不足を補う OS でも、[同じディスクイメージから複製したホスト](https://systemd.io/RANDOM_SEEDS/)は同じ seed ファイルから始まります。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant I as ディスクイメージ
    participant A as ホスト A
    participant B as ホスト B
    I->>A: seed ファイルごと複製
    I->>B: seed ファイルごと複製
    A->>A: 起動直後に鍵を作る
    B->>B: 起動直後に鍵を作る
    Note over A,B: 他に混ざるエントロピーが<br/>乏しいと同じ鍵が出ることがある
```

複製先が同じ値を出さないように、初回起動で seed ファイルを新しい値で作り直す手当てが必要です。

予測できる生成器と予測できない生成器の区別は、言語のライブラリにも出ます。Go の `math/rand` は、seed の与え方によらず出力を予測される場合があり、シミュレーション向けです（[math/rand](https://pkg.go.dev/math/rand)）。暗号の用途で呼ぶのは `crypto/rand` で、これは OS の乱数源から読み出す層です。

Go 1.24 以降の `Read` はエラーを返さず、渡したスライスを最後まで埋めます（[crypto/rand](https://pkg.go.dev/crypto/rand)）。それより前のバージョンではエラーを返し得るので、戻り値を確認します。

```go
package main

import (
	"crypto/rand"
	"fmt"
)

// newKey は 32 byte の鍵を作る。OS の乱数を読み、渡したスライスを最後まで埋める
func newKey() []byte {
	key := make([]byte, 32)
	rand.Read(key)
	return key
}

func main() {
	fmt.Printf("%x\n", newKey())
}
```

以下は、生成した 32 byte を 16 進数で表示した例です。

```text
448fc21fc9c83d968c1b0607fdff05054c1882e77fa6e297b044ef0ff613c7e3
```

---

### 一様な選択と再利用の禁止

生成器が返すのは bit 列ですが、ある範囲の整数が必要な場合もあります。1 byte を読み出して 200 通りへ落とすために剰余を取ると、値ごとの出現回数が揃いません。

{{< figure src="images/random_number_modulo_bias.svg" alt="横軸が剰余で得た 0 から 199 の値、縦軸がその値を生む byte 値の個数を表す棒グラフ。0 から 55 は 2 個の byte から作られ、56 から 199 は 1 個からしか作られない" caption="1 byte の剰余で 200 通りに落とした時の偏り" align="center" >}}

0 から 55 の値は 56 から 199 に比べて 2 倍出やすく、この偏りは modulo bias と呼ばれます。具体的には、最頻値の確率が 2/256 なので min-entropy は 7 bit になり、一様に選べた場合の 7.64 bit を下回ります。

偏りを消すのは、範囲に収まらない値を捨てて引き直す rejection sampling です。0 から 255 のうち 200 以上の 56 個を捨てれば、残る 200 通りが同じ確率で出ます。Go の `crypto/rand.Int` は、この方法で値を引き直します。以下は、剰余と `Int` で 0 から 199 を 100 万回ずつ選び、0 と 100 が出た回数を比べるコードです。

```go
package main

import (
	"crypto/rand"
	"fmt"
	"math/big"
)

func main() {
	const n = 1_000_000
	var mod, rej [200]int
	b := make([]byte, 1)
	limit := big.NewInt(200)
	for range n {
		rand.Read(b)
		mod[int(b[0])%200]++ // 剰余で 0 から 199 へ落とす

		v, _ := rand.Int(rand.Reader, limit) // 200 以上は捨てて引き直す
		rej[v.Int64()]++
	}
	fmt.Printf("剰余:     0 が %d 回、100 が %d 回\n", mod[0], mod[100])
	fmt.Printf("引き直し: 0 が %d 回、100 が %d 回\n", rej[0], rej[100])
}
```

回数は実行ごとに揺れますが、剰余では 0 が 100 のおよそ 2 倍出ます。期待値は、剰余が約 7813 回と約 3906 回、引き直しがどちらも 5000 回です。

```text
剰余:     0 が 7943 回、100 が 3895 回
引き直し: 0 が 4920 回、100 が 4938 回
```

偏りを残した実装が特に問題になるのは、署名方式で使う場合です。DSA と ECDSA（楕円曲線を使う DSA）は電子署名の方式で、この 2 つは署名ごとに k を選びます。k の選び方にわずかな偏りがあるだけで、それを署名方式への攻撃に使える場合があります（[RFC 6979](https://www.rfc-editor.org/rfc/rfc6979.txt) §1）。

一様に選ぶ要求は署名に限りません。[Shamir's Secret Sharing](../shamir-secret-sharing/) は、多項式の定数項に Secret を入れ、ほかの係数を独立な一様乱数として選びます。そのため閾値未満の Share からは Secret の候補を絞れませんが、係数が偏るとこの性質が崩れます。

<br>

nonce と IV に必要な性質は、暗号方式によって違います。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart LR
    M{"暗号方式"} -->|"CBC / CFB"| U["IV は予測できないこと"]
    M -->|"OFB"| Q["IV は一意であること"]
    M -->|"GCM"| N["IV は一意であること"]
    N --> D1["deterministic<br/>construction<br/>カウンタなどで決める"]
    N --> R1["RBG-based<br/>construction<br/>乱数で作る"]
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

CBC と CFB は予測できない IV を求め、OFB は一意な IV を求めます（[NIST SP 800-38A](https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-38a.pdf) §5.3）。以降は、一意性を求める例として AES-GCM を扱います。IV の作り方は、カウンタなどで決める deterministic construction と、乱数で作る RBG-based construction の 2 通りです。

AES-GCM（認証付き暗号の方式）は、96 bit の IV を deterministic construction だけで生成する実装を除き、同じ鍵で暗号化を呼び出す回数を 2^32 回以下に収めることを求めます（[NIST SP 800-38D](https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-38d.pdf) §8.3）。

RBG-based construction では、96 bit 以上を乱数にした上でこの回数に収めます。衝突の確率がゼロになるわけではなく、NIST は乱数の長さと呼び出し回数の 2 つの条件を満たせば一意性の要求を満たすのに十分だとしています。

{{< figure src="images/random_number_nonce_collision.svg" alt="1 つの鍵で発行した nonce の本数と衝突確率を両対数で描いた 3 本の線。64 bit・96 bit・128 bit を並べ、2^32 本の位置に縦の破線がある" caption="nonce を一様な乱数で選んだ時の、長さごとの発行本数と衝突確率" align="center" >}}

2^32 本を発行した時点の衝突確率は、96 bit なら 2^-33 程度、128 bit ならさらに 9 桁以上小さくなります。64 bit では同じ本数で 4 割近くに達し、発行数が増えるほど長さの差が無視できなくなります。

<br>

ECDSA の署名は `r` と `s` のペアで、`r` は k だけから決まります。同じ秘密鍵と同じ k で別々のメッセージに署名すると、2 つの署名の `r` が一致します。未知数は k と秘密鍵の 2 つ、`s` の式は 2 本あるので、連立させると両方とも解けます。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant S as 署名者
    participant A as 攻撃者
    Note over S,A: 同じ秘密鍵で別々のメッセージに署名し<br/>生成器が同じ k を返した場合
    S->>A: メッセージ 1 と署名 1 を公開する<br/>r と s1
    S->>A: メッセージ 2 と署名 2 を公開する<br/>r と s2
    A->>A: s1 と s2 の 2 本の式を<br/>連立させる
    A->>A: k と秘密鍵を求める
```

攻撃者が使うのは公開された 2 つの署名とメッセージだけで、署名者の端末には近付きません（[Digital Signature](../../blockchain-systems/digital-signature/)）。

この危険を乱数なしで避ける設計もあります。決定的 ECDSA は k を秘密鍵とメッセージから HMAC（鍵付きハッシュ）で導出し、署名の生成時に乱数を使いません。ただし秘密鍵の生成には、min-entropy が鍵長に対して十分な乱数が必要です（[RFC 6979](https://www.rfc-editor.org/rfc/rfc6979.txt) §4）。

---

### 利点

- エントロピーの収集と乱数生成器の管理を OS に任せられる
- security strength に足りる seed があれば、DRBG がそこから必要な長さの bit 列を作れる
- min-entropy で予測できなさを bit で数え、鍵長と seed のエントロピーを比べられる
- backtracking resistance と reseed で、内部状態の漏洩が過去と将来の出力へ及ぶ範囲を抑えられる
- rejection sampling で有限の範囲から一様に選ぶ手順は、用途を問わず同じ形で使える

---

### 乱数生成器の壊れ方

乱数生成器の失敗は、使う側から見えない形で現れます。

- 生成器が壊れても出力は正常な bit 列に見え、出力だけでは異常が分からない場合がある
- DSA / ECDSA の実装では、乱数源の質が足りているかを自動テストで確実には検出できない
- 共通の生成器が壊れると、そこから値を取る用途が同時に影響を受ける
- 内部状態が漏れると、reseed までの出力を攻撃者が計算できる

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart LR
    subgraph B["seed が 15 bit の生成器"]
        B1["DRBG"] --> B2["出力"]
    end
    subgraph G["seed が 256 bit の生成器"]
        G1["DRBG"] --> G2["出力"]
    end
    B2 --> T["統計テスト"]
    G2 --> T
    T --> P["合格しても<br/>候補の数は分からない"]
    B2 --> A["seed を総当たりする攻撃者"]
    A --> R["鍵を再現できる"]
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

統計テストが見ているのは出力の分布で、どれだけの候補から選ばれた値かは見ていません。DSA と ECDSA では、乱数の質が足りないことは、配備後に攻撃されて初めて見付かることが多いです（[RFC 6979](https://www.rfc-editor.org/rfc/rfc6979.txt) §1）。

---

### 乱数の質が問題になりにくいケース

判断の基準は、その値を攻撃者が当てた時に何が起きるかです。ログの相関に使う識別子なら、当てられても得られるものはほとんどありません。しかし、その値だけで資源にアクセスできるなら、予測できない値が必要です。

- 再現性のために seed を固定するシミュレーションや単体テスト
- 決定的 ECDSA の署名時のように、k を秘密鍵とメッセージから導出する処理
- 公開されても損害が出ず、一意性だけが必要な識別子

一方で、公開される乱数でも質が問われる場合があります。[Timelock Encryption](../timelock-encryption/) が使う [drand](https://drand.love/) の乱数ビーコン（一定間隔で誰でも読める乱数を公開する仕組み）は、出力を公開して誰でも検証できることを求めるので、予測できなさに加えて、単独の参加者が値を選べないことが要求されます。
