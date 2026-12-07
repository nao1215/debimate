---
title: "Digital Signature - 秘密鍵で作り公開鍵で検証する証明"
date: 2026-08-10
draft: false
series: ["技術ノート", "Blockchain Systems"]
tags: ["blockchain-systems", "cryptography"]
weight: 4
wrapTables: true
topics: ["Cryptography"]
crossTopics:
  security: ["Cryptography"]
---

デジタル署名は、秘密鍵の持ち主だけが作れて、対になる公開鍵を持つ誰もが検証できるデータです。メッセージに署名を添えると、受け取った側は「メッセージが、対応する秘密鍵で署名されたこと」と「メッセージが署名の後に書き換えられていないこと」を確認できます。

[UTXO](../utxo/) で説明したように、Bob が自分宛の出力を使うには、出力に書かれた条件を満たす証明を入力に添えます。その代表がデジタル署名です。[Bitcoin のホワイトペーパーがコインを「電子署名のチェーン」と定義した](https://bitcoin.org/bitcoin.pdf)のも、所有の移転が署名の連なりとして表されるからです。

署名を作る側と検証する側の関係を以下に示します。

{{< figure src="images/digital-signature_concept.svg" alt="署名する側と検証する側の 2 つの枠の図。秘密鍵（黄土色）は署名する側の枠の中にだけあり、署名と公開鍵を作る。メッセージ・署名・公開鍵（青）は両方の枠に跨り、検証する側はこの 3 つだけで合格か不合格かを判定する。下に「検証する側に渡るのは、秘密鍵以外の 3 つだけ」" caption="署名する側と検証する側の間で渡るもの" align="center" >}}

上記の図のとおり、検証する側が使うのはメッセージ・署名・公開鍵の 3 つだけです。秘密鍵は署名の作成にだけ必要で、検証する側には渡りません。この性質が、世界中の参加者がそれぞれ検証する Bitcoin の構成に合っています。

<br>

本記事では、署名の役割と Bitcoin での使われ方を説明します。扱う疑問は次の通りです。

- 持ち主であることの証明に、なぜ署名が必要なのか。
- 公開する鍵と隠す鍵は、どのように作られるのか。
- 署名は、公開情報だけでどのように検証できるのか。
- Bitcoin は、どの方式と曲線で署名を作るのか。
- Android のウォレットで秘密鍵が漏れた時、署名の何が鍵を明かしたのか。

楕円曲線の数学的な計算手順は本記事では扱いません。

---

### 署名が必要な理由

Bitcoin のトランザクションは、誰でも作ってネットワークに流せます。出力に「持ち主だけが使える」という制限を掛けるには、持ち主であることの証明をトランザクションに含める必要があります。単純な案は、出力を作る時に合言葉を決めておき、使う時にその合言葉を添える方式です。

この案は、検証者が世界中に居る環境では成立しません。合言葉を添えたトランザクションはネットワーク全体に転送されるので、検証した参加者の全員が合言葉を知ります。合言葉は使い回せるので、見た人は同じ合言葉で守られた、Alice が持つ別のコインを奪うトランザクションを作れます。以下は、合言葉方式が壊れる流れです。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant A as Alice
    participant N as ネットワークの参加者
    participant E as 攻撃者
    A->>N: 合言葉を添えたトランザクション
    N->>E: トランザクションが転送されて届く
    Note over E: 合言葉を読み取る
    E->>N: 同じ合言葉で<br/>Alice が持つ別のコインを使うトランザクション
    Note over N: 正しい合言葉なので<br/>Alice が出したものか見分けられない
```

上記の図で起きている問題は、証明が再利用できる点にあります。

合言葉のハッシュ値（原文を現実的に求められない要約）を出力に置き、使う時に原文を見せる改良も考えられます。この改良は事前に合言葉を隠せるものの、使う時には原文が公開されます。トランザクションが[ブロックに入るまでには時間が掛かる](../mempool/)ので、その間に公開された原文を流用し、宛先を自分宛に書き換えた別のトランザクションを割り込ませる余地が残ります。

2 つの案に共通する穴は、証明が「誰が・どのトランザクションで使うか」と結び付いていないことです。必要なのは、見せても悪用できない証明です。デジタル署名は、署名をメッセージの中身と結び付けることでこれを実現します。秘密鍵はネットワークに一度も流れません。

---

### 鍵ペア - 公開する鍵と隠す鍵

署名の土台は、対になる 2 つの鍵です。秘密鍵は乱数から作る大きな整数で、持ち主だけが保管します。公開鍵は秘密鍵から一方向の演算で導出した値で、誰に見せても構いません。

Bitcoin の秘密鍵は 256 ビットの整数なので、取り得る値はおよそ 2 の 256 乗通りあります。質の良い乱数で選べば、偶然同じ秘密鍵が生成されることも、総当たりで当てられることも心配しなくて良い数です。ビット数が増えると総当たりの試行回数がどう増えるかは、[Hash Function](../hash-function/) で実測しました。

例えば、Bitcoin の代表的なアドレスでは、次の流れで鍵とアドレスの元になる値を導出します。図の矢印は導出の向きで、秘密鍵から先の 2 本は逆向きの計算が現実的にできません。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart LR
    RND["乱数"] --> SK["秘密鍵<br/>大きな整数"]
    SK -->|"一方向の演算"| PK["公開鍵"]
    PK -->|"ハッシュ関数"| AD["アドレスの元になる値"]
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

秘密鍵から公開鍵を計算するのは一瞬です。一方で、公開鍵から秘密鍵を求める問題は楕円曲線離散対数問題（Elliptic Curve Discrete Logarithm Problem、ECDLP）と呼ばれ、現実的な計算量では解けないと考えられています。逆向きの計算が困難な点は [Hash Function](../hash-function/) の一方向性と似ているものの、根拠になっている問題は別です。

上記の図で最後の段が、[UTXO](../utxo/) で触れた「アドレスは条件を組み立てるための情報を符号化した文字列」の中身です。アドレスの種類によっては、公開鍵をハッシュ関数で短縮した値がアドレスの材料になります。

鍵ペアは誰の許可も無しに自分の端末で作れます。銀行口座の開設のような登録の手続きは無く、乱数から秘密鍵を作った時点で、対応するアドレス宛のコインを受け取る準備が整います。1 人 1 個という決まりも無く、[ウォレット](../wallet/)は多数の鍵ペアを内部で管理します。

---

### 署名と検証 - 公開情報だけによる確認

Bitcoin の署名や後の実験では、署名の対象はメッセージそのものではなくメッセージのハッシュ値です。署名の計算では決まった大きさの数を扱うので、どんな大きさのメッセージも、まず固定長のハッシュ値に要約してから署名します。

署名の作成は「メッセージのハッシュ値と秘密鍵から署名を計算する」処理で、検証は「メッセージのハッシュ値・署名・公開鍵の 3 つが対応しているかを確認する」処理です。流れは以下の通りです。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant S as 署名する側
    participant V as 検証する側
    S->>S: メッセージのハッシュ値を計算
    S->>S: ハッシュ値と秘密鍵から署名を作成
    S->>V: メッセージ・署名・公開鍵を渡す
    V->>V: メッセージのハッシュ値を再計算
    V->>V: ハッシュ値・署名・公開鍵の<br/>対応を確認
    Note over S,V: 合格なら、対応する秘密鍵で署名され<br/>その後に書き換えられていないと分かる
```

上記の図で検証が合格した時に分かるのは、「対応する秘密鍵でこのメッセージに署名された」ことと、「メッセージが署名の後に書き換えられていない」ことの 2 つです。メッセージを 1 バイトでも書き換えると、実用上はハッシュ値が変わり、署名との対応が取れずに不合格になります。トランザクションの文脈では、この 2 つが「出力が求める鍵で、この内容のトランザクションに署名された」ことの検証になります。

冒頭の合言葉は何に添えても同じ文字列なので、見た人が再利用できました。署名はメッセージごとに別の値になり、公開しても、別のメッセージに対する署名を作る材料にはなりません。

ハッシュ値を経由する分だけ、署名の安全性はハッシュ関数の性質にも依存します。同じハッシュ値を持つ別のメッセージを作れるなら、片方への署名がもう片方にも通用してしまいます。あるメッセージと同じハッシュ値を持つ別のメッセージを現実的に作れないこと（第二原像計算困難性）と、同じハッシュ値を持つ 2 つのメッセージをどれでもよいから現実的に作れないこと（衝突耐性）が、署名の流用を防ぐ土台になっています。2 つの性質は [Hash Function](../hash-function/) で説明しています。

署名の検証は、鍵とメッセージの対応を示すだけで、その鍵の持ち主が現実の誰なのかは示しません。鍵と人を結び付ける証明書と信頼の連鎖は [PKI](../../security/pki/) で扱います。Bitcoin はこの結び付けを必要としない設計で、1 つの鍵の署名だけを求める出力では、その鍵を持っていることが、コインを使う資格になります。

---

### メッセージを変えた時の検証結果

署名した後に金額を変えると、検証が失敗するのかを確認します。Python の [cryptography](https://cryptography.io/en/50.0.0/hazmat/primitives/asymmetric/ec/) を使い、`pay Bob 10` という文字列に ECDSA（Elliptic Curve Digital Signature Algorithm、楕円曲線を使うデジタル署名方式。[FIPS 186-5](https://csrc.nist.gov/pubs/fips/186-5/final) で規格化）で署名します。曲線は Bitcoin でも使う secp256k1、メッセージのハッシュ関数は [SHA-256](/notes/security/sha-256/) です。

この実験は、Bitcoin のトランザクション形式や署名対象の組み立てを再現しません。

以下が [verify_changes.py](lab/verify_changes.py) の全体です。`alice` は実行時に作る一時的な秘密鍵で、ファイルには保存せず、画面にも出しません。

```python
"""ECDSA/secp256k1 message experiment, not Bitcoin transaction signing.
Requires cryptography==50.0.0. Keys are ephemeral and never saved or printed.
"""

from pathlib import Path
import cryptography
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

alice = ec.generate_private_key(ec.SECP256K1())
bob = ec.generate_private_key(ec.SECP256K1())
message = b'pay Bob 10'
signature = alice.sign(message, ec.ECDSA(hashes.SHA256()))


def valid(public_key, data):
    try:
        public_key.verify(signature, data, ec.ECDSA(hashes.SHA256()))
        return True
    except InvalidSignature:
        return False


cases = [
    ('original', alice.public_key(), message, True),
    ('amount changed: 10 -> 90', alice.public_key(), b'pay Bob 90', False),
    ('different public key', bob.public_key(), message, False),
    ('same message replayed', alice.public_key(), message, True),
]
lines = []
for label, public_key, data, expected in cases:
    result = valid(public_key, data)
    assert result == expected
    lines.append(f'{label}: {"VALID" if result else "INVALID"}')
lines.append('Assertions: PASS')
output = '\n'.join(lines) + '\n'
Path(__file__).with_name('output.txt').write_text(output)
Path(__file__).with_name('versions.txt').write_text(f'cryptography {cryptography.__version__}\n')
print(output, end='')
```

署名と検証の図にあるハッシュ値の計算は、`ec.ECDSA(hashes.SHA256())` の指定に従って `sign` と `verify` が内部で行います。`verify` は成功すれば通常どおり戻り、署名が一致しなければ `InvalidSignature` という例外になります。公開鍵やメッセージを変え、同じ方法で検証します。実行前に、最後の「同じメッセージをもう一度検証する」ケースがどうなるかも考えてみてください。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart TD
    S["pay Bob 10に署名<br/>以降は同じ署名を使用"] --> A["元のメッセージ<br/>Aliceの公開鍵"]
    S --> B["金額を90に変更<br/>Aliceの公開鍵"]
    S --> C["元のメッセージ<br/>Bobの公開鍵"]
    S --> D["同じメッセージをもう一度<br/>Aliceの公開鍵"]
    A --> V["検証成功"]
    B --> F["検証失敗"]
    C --> F
    D --> V
```

[再現手順](lab/README.txt)に従って依存ライブラリを用意した後、リポジトリのルートから実行します。

```bash
python3 -m venv .venv
.venv/bin/pip install cryptography==50.0.0
.venv/bin/python content/notes/blockchain-systems/digital-signature/lab/verify_changes.py
```

以下は、cryptography 50.0.0 で実行した[結果](lab/output.txt)です。

```text
original: VALID
amount changed: 10 -> 90: INVALID
different public key: INVALID
same message replayed: VALID
Assertions: PASS
```

元の文字列は検証を通り、1 バイトだけ変えた `pay Bob 90` と、別の公開鍵で検証した場合は失敗しました。署名を公開しても、金額を変更したメッセージの署名としては使えません。

一方で、元のメッセージと署名をもう一度渡すと、再び成功します。署名の検証は、そのメッセージを以前に処理したかどうかを記憶しません。[支払いの二重実行を防ぐ](../replay-protection/)には、Bitcoin なら参照先の [UTXO](../utxo/) が未使用かを確認し、[Ethereum](https://ethereum.org/) ならトランザクションに付ける通し番号（[nonce](../ethereum-account-model/)）を確認するなど、状態に基づく検査も必要です。

---

### Bitcoin での署名 - ECDSA と secp256k1

Bitcoin の署名に使われる ECDSA の計算には、楕円曲線を使います。ECDSA は、署名ごとに使う秘密の値（nonce）を混ぜて計算します。[乱数](/notes/security/random-number/)から生成する方法に加え、秘密鍵とメッセージから決定的に導出する方法（[RFC 6979](https://www.rfc-editor.org/rfc/rfc6979)）もあります。この nonce は、Ethereum のトランザクションに付ける通し番号とは別物です。

楕円曲線には複数の規格があり、Bitcoin は [secp256k1](https://www.secg.org/sec2-v2.pdf)（SEC 2 で定義）という曲線を使います。秘密鍵は 256 ビットの整数で、この曲線上の演算で公開鍵を導出します。

<br>

P2PKH（Pay to Public Key Hash）や P2WPKH（Pay to Witness Public Key Hash）などの代表的な形式（出力に掛ける条件の型）では、署名と公開鍵が「使う資格の証明」として入力側に置かれます。

P2PKH では入力の scriptSig という欄に、P2WPKH では [Bitcoin Merkle Tree](../bitcoin-merkle-tree/) で説明した witness 領域に置かれます。witness 領域は署名などの証明をトランザクション本体から切り離して置く欄で、トランザクションの識別子である txid の計算に含まれません。

これらの形式では、出力の条件に公開鍵のハッシュ値が置かれ、使う側は公開鍵と署名の 2 つを出します。証明の出し方は形式ごとに違い、公開鍵を入力側で示さない形式もあります。以下は、出力の条件と入力の証明を照合する流れです。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart LR
    subgraph OUT["過去の出力（条件）"]
        PH["公開鍵のハッシュ値"]
    end
    subgraph IN["使うトランザクションの入力（証明）"]
        PK2["公開鍵"]
        SG["署名"]
    end
    TX["トランザクションの一部と<br/>使う出力の情報から組み立てた<br/>署名対象のハッシュ値"]
    VR["署名の検証<br/>合格 / 不合格"]
    PK2 -->|"ハッシュして一致を確認"| PH
    PK2 --> VR
    SG --> VR
    TX --> VR
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

上記の図で検証者は、入力の公開鍵をハッシュして出力の値と一致することと、署名対象のハッシュ値・署名・公開鍵の 3 つで署名の検証に合格することの 2 つを確認します。条件の書き方の仕組みは [Bitcoin Script](../bitcoin-script/) で扱います。

署名の対象には、署名自身を含められません。署名を計算する時点で、その値はまだ存在しないからです。Bitcoin では、決められた規則に従って、トランザクションの一部と、使用する出力の情報から署名対象のハッシュ値を組み立てます。

どの入力・出力を署名の範囲に含めるかは sighash type という指定で選べます。通常の指定（ALL）ではトランザクションに含まれる全ての入力と出力が範囲に入り、通常の支払いで宛先や金額を書き換えると検証が通らなくなるのはこのためです。範囲を狭める指定もあり、外した部分は後から書き換えても検証は通ります。以下は、ALL と、範囲を狭める ALL | ANYONECANPAY を比べた図です。

{{< figure src="images/digital-signature_sighash.svg" alt="2 つの枠。左の通常の指定（ALL）では、自分の入力・他の 2 つの入力・出力 1・出力 2 の全てが青く、署名の範囲に入る。右の ALL | ANYONECANPAY では、自分の入力と 2 つの出力だけが青く、他の 2 つの入力は灰色の点線の枠で「後から足せる」。下に「入力のうち、署名などの証明の欄は範囲に入らない」" caption="sighash type で変わる署名の範囲" align="center" >}}

右の ALL | ANYONECANPAY では、出力は全て範囲に入り、入力は自分の分だけが入るので、他の人が入力を足して共同で 1 件のトランザクションを作れます。組み立ての規則は形式ごとに違い、本記事では扱いません。

<br>

1 つのメッセージに対する正しい署名は、1 通りではありません。ECDSA の署名は 2 つの数からなり、秘密鍵を知らない第三者でも、片方の数を置き換えて別の有効な署名に作り替えられます。

署名の値だけが変わっても検証は合格し続けるため、署名を含めて txid を計算すると、トランザクションの内容が同じまま識別子だけが変わります。この署名の作り替えが、[Bitcoin Merkle Tree](../bitcoin-merkle-tree/) で説明した transaction malleability の一因で、witness が txid の計算から外されている背景になっています。

なお、2021 年の [Taproot](https://github.com/bitcoin/bips/blob/master/bip-0341.mediawiki) という仕様変更で、ECDSA に加えて [Schnorr 署名](https://github.com/bitcoin/bips/blob/master/bip-0340.mediawiki)という別の署名方式も使えるようになりました。役割は同じ「使う資格の証明」で、方式の違いは本記事では扱いません。Schnorr 署名が秘密鍵を見せずに鍵の持ち主であると示す仕組みは、[Zero-Knowledge Proof](../zero-knowledge-proof/) でローカルの実験とともに説明しています。

---

### 利点

- 検証に秘密鍵を使わないので、世界中の参加者が独立に検証できる
- 署名がメッセージの中身と結び付いており、署名の範囲に入る宛先や金額を変えると検証が通らない
- 秘密鍵を一度も見せずに、持ち主であることを証明できる
- 鍵ペアを自分の端末で作れるので、口座開設のような登録の手続きが必要ない

---

### 欠点

- 秘密鍵を失うと、対応する UTXO を使う手段が失われる
- 秘密鍵が漏れると、漏れた先の誰でも正当な署名を作れる
- 署名は鍵とメッセージの対応しか示さず、鍵の持ち主が誰かは別の問題として残る
- ECDSA では、同じ秘密鍵で別のメッセージに同じ nonce を使うと、2 つの署名から秘密鍵が計算で求まる

秘密鍵の紛失と漏えいは、中央の管理者による鍵の再発行や取り消しができないことに関係します。パスワードの再設定のような救済の窓口が存在しないため、秘密鍵の保管が利用者の責任になります。

署名ごとの秘密の値を再利用して秘密鍵が漏れる事故は、実際に起きています。2013 年 8 月、Android の乱数生成器（SecureRandom）に重大な欠陥があり、その乱数生成器を使うウォレットが作った署名の一部に、乱数から決まる方の数（r）が[重なった](https://mirror.b10c.me/lists/bitcoindev/5207BB9D.3090701@plan99.net/)ものが見つかりました。同じ秘密鍵で別のメッセージに同じ nonce を使うと r が重なり、その 2 つの署名から秘密鍵が解けます（署名ごとの秘密の値に求められる条件は [Nonce](/notes/security/nonce/#署名の-noncek) で扱っています）。

以下は、その計算の流れです。z は各メッセージのハッシュ値、k は署名ごとの nonce、d は秘密鍵、s は署名の 2 つの数のうち r でない方です。

{{< figure src="images/digital-signature_nonce_reuse.svg" alt="上に「同じ秘密鍵・同じ nonce k で、別のメッセージに付けた署名」。左に署名 1 と署名 2 の青い枠。どちらも黄土色の同じ r を持ち、s₁ は z₁ に、s₂ は z₂ に対する値。2 つから右の灰色の枠 k = (z₁ − z₂) / (s₁ − s₂) に矢印があり、その下の赤い枠で秘密鍵 d = (s₁·k − z₁) / r が求まる。下に「r は k だけで決まるので重なる」「計算は全て曲線の位数 n を法とする」" caption="nonce を使い回した 2 つの署名から秘密鍵を求める計算" align="center" >}}

壊れていたのは ECDSA でも Bitcoin でもなく、署名のたびに乱数を渡す Android の部品です。

更新版のウォレットは、乱数を別の経路から取得して新しい鍵を作り、古い鍵の UTXO を新しい鍵宛に自動で送り直す作りでした。Android で作った鍵は全て危険と[告知](https://bitcoin.org/en/alert/2013-08-11-android)され、古いアドレスを知る相手には新しいアドレスを伝え直すよう求められました。
