---
title: "Cross-Chain Bridge - 別のチェーンの預け入れを確かめて資産を発行する"
date: 2026-11-10
draft: false
series: ["技術ノート", "Blockchain Systems"]
tags: ["blockchain-systems", "ethereum", "bridge", "interoperability"]
weight: 26
wrapTables: true
topics: ["Interoperability"]
---

[Cross-chain bridge](https://ethereum.org/en/developers/docs/bridges/)（以下、bridge）は、あるブロックチェーンで起きた預け入れの事実を別のブロックチェーンに伝えて、資産を移す仕組みです。

ブロックチェーン（以下、チェーン）は、参加するコンピュータが同じトランザクションの記録を共有する台帳で、[Ethereum](https://ethereum.org/) や [Bitcoin](https://bitcoin.org/) がその例です。チェーンごとに台帳は別々なので、Ethereum の通貨である ETH は Ethereum の台帳にしか存在しません。

例えば、Alice が手持ちの 100 ETH を別のチェーンで動くアプリケーションで使いたいとします。bridge を使う場合、Alice は Ethereum 上にある bridge の金庫に 100 ETH を預けてロックし、相手のチェーンで 100 wrapped ETH を受け取ります。

wrapped ETH は、金庫に入った ETH と引き換えられるトークン（チェーン上で残高を管理される資産）です。以下では、預ける側を source chain、受け取る側を destination chain と呼び、ETH を戻す時もこの呼び名を使います。

{{< figure src="images/bridge_concept.webp" alt="左の預ける側（source chain）の金庫に青い丸で描いたコインがロックされ、右の受け取る側（destination chain）には同じ数の点線の丸で描いた引換券（wrapped token）が発行されている。間に黄土色の「証拠を運ぶ役」の箱があり、右側で預け入れの証拠を確認してから発行する" caption="受け取る側で預け入れを確認し、ロックした分だけ引換券を発行する" align="center" >}}

上記の図で受け取る側が預け入れをどう確かめるかが、本記事の主題です。destination chain は source chain の台帳を直接読めないため、誰かが「100 ETH の預け入れがあった」と伝え、destination chain はその主張を何らかの方法で確認してから引換券を発行します。偽の預け入れの主張がこの確認を通れば、金庫に何も入れずに引換券を作れます。

<br>

本記事では、bridge は何を信頼して、別のチェーンで起きた出来事を受け入れるのかを説明します。

source chain のトランザクションをどの時点で確定と見なすかは [Finality](../finality/) で、事故の詳しい経緯は [Bridge の事故](../bridge-incidents/) で扱います。

---

### チェーン同士が互いを読めない理由

ブロックチェーンのノード（台帳を保持してトランザクションを検証するコンピュータ）は、自分のチェーンに届いたトランザクションを検証し、自分のチェーンが持つ状態を保持します。チェーン上で動くプログラムを [Smart Contract](../smart-contract/)（以下、コントラクト）と呼びます。コントラクトの実行結果は全てのノードで一致する必要があるため、コントラクトは外部の API を呼んだり、別のチェーンで動くノードに問い合わせたりできません。

そのため、destination chain のコントラクトが source chain の出来事を知るには、誰かがトランザクションとしてその情報を持ち込む必要があります。この構造は、価格などのチェーンの外にある情報を渡す [Oracle](../oracle/) と同じです。違いは、持ち込む情報が別のチェーンが持つ状態であり、その状態には署名やハッシュといった検証できる材料が付いている点です。

<br>

ただし、材料があることと、destination chain がそれを安く検証できることは別です。source chain のトランザクションが正しく確定したかを自分で確認するには、source chain が使う合意の規則（どのブロックを正しいと認めるか。承認者が付けた署名や、計算量の大きさで決まる）をコントラクトとして実装する必要があります。相手が [Proof of Work](../proof-of-work/) なのか [CometBFT](../cometbft/) なのかで、必要な処理も変わります。この負担を避けるために、多くの bridge は確認を外部の署名者に任せてきました。

---

### 資産を移すタイプ

bridge で「資産を移す」と言っても、同じ[トークン](../erc-20/)がチェーンの間を移動するわけではありません。ethereum.org にある [bridge の解説](https://ethereum.org/en/developers/docs/bridges/)では、lock and mint、burn and mint、atomic swap の 3 つのタイプが挙げられています。

このうち atomic swap は、交換相手と直接資産を交換するタイプで、[Lightning Network](../lightning-network/) と同じ仕組みで条件を付けた支払いを両方のチェーンに置きます。間で預け入れを確認する役がないため、本記事では残りの 2 つを扱います。

#### lock and mint

lock and mint は、冒頭で挙げた Alice の例と同じタイプです。source chain の金庫にロックした資産を裏付けとして destination chain で wrapped token を発行し、戻す時は wrapped token を焼却（残高から消して二度と使えなくすること）して金庫から払い出します。証拠を受け取った側が確かめるのは、行きは預け入れ、帰りは焼却です。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32"}}}%%
sequenceDiagram
    participant A as Alice
    participant S as source chain の金庫
    participant V as 証拠を運ぶ役（relayer）
    participant D as destination chain
    A->>S: 100 ETH をロック
    S-->>V: 預け入れの記録
    V->>D: 預け入れの証拠を提出
    D->>A: 証拠を確認して 100 wrapped ETH を発行
    A->>D: 40 wrapped ETH を焼却
    D-->>V: 焼却の記録
    V->>S: 焼却の証拠を提出
    S->>A: 証拠を確認して 40 ETH を払い出す
```

上記の流れでは、wrapped token の価値は金庫の中身に依存します。発行済みの wrapped token の総量が金庫の残高を超えると、金庫を使い切った後に払い出しを求めた人は受け取れなくなります。後の節で取り上げる事故では、偽の預け入れや焼却が本物として扱われ、この 2 つの量の対応が崩れました。

#### burn and mint

burn and mint は、同じ発行者が複数のチェーンでトークンを発行している場合に使えます。例えば、[Circle](https://www.circle.com/) は米ドルと 1 対 1 で交換できるトークン [USDC](https://www.circle.com/usdc) を多くのチェーンで発行しており、[CCTP（Cross-Chain Transfer Protocol）](https://developers.circle.com/cctp)で移せます。

source chain で USDC を焼却し、Circle が焼却を確認して attestation（焼却があったことを示す署名付きの証明）を出し、destination chain がそれを確認して USDC を発行します。

金庫に資産が残らないため、wrapped token のような引換券は生まれません。確かめ方は、次節で挙げる中では外部の署名者を使うタイプで、署名するのは Circle です。USDC の利用者は既に発行者として Circle を信頼しているため、新しく加わる信頼の相手はいません。

---

### 預け入れを確かめる方法

lock and mint と burn and mint のどちらでも、destination chain は「source chain でロックや焼却があった」という主張を確認する必要があります。

主張を destination chain へトランザクションとして送る役を relayer と呼びます。relayer は誰でもなれる場合が多く、relayer を信頼しなくて済むように、主張には確認できる材料を付けます。その材料と確かめ方によって、利用者が何を信頼するかが変わります。

#### 外部の署名者

bridge の運営者が選んだ署名者（bridge によって validator や guardian などと呼ばれます）が source chain を監視し、預け入れを見つけたらメッセージに署名します。destination chain のコントラクトは、[Multisig](../multisig/) と同じく、決められた数以上の有効な署名があるかだけを確認します。

この方法は、新しいチェーンに対応する時も署名者が監視するノードを足すだけで済むため、多くのチェーンをつなぐ bridge で使われてきました。しかし、destination chain は署名者が正しい預け入れを見たかを確認できません。決められた数（閾値）以上の署名鍵を持つ者は、存在しない預け入れや焼却に署名して資産を発行・払い出しできます。利用者が信頼するのは、source chain ではなく署名者の集団です。

#### ライト・クライアント

Bitcoin のライト・クライアントは、チェーンの全トランザクションを持たずにブロックヘッダ（ブロックの要約。ブロック内のトランザクションをまとめたハッシュを含む）だけを追い、トランザクションがブロックに入っていることを短い証明で確認するクライアントです（[Bitcoin Merkle Tree](../bitcoin-merkle-tree/)）。この証明は、[Merkle Tree](../merkle-tree/) の葉から根までの経路の各段で兄弟となるハッシュを並べたもので、Merkle proof と呼びます。

bridge では、source chain のライト・クライアントを destination chain のコントラクトとして実装し、ヘッダと Merkle proof から source chain に預け入れが記録されたことを確認します。[Cosmos](https://cosmos.network/) のチェーン間で使われる [IBC（Inter-Blockchain Communication）](https://github.com/lfdt-ibc/ibc) は、相手のチェーンを追うライト・クライアントを各チェーンに置き、相手のヘッダに付いた承認者（相手のチェーンでブロックを承認する参加者）の署名と、メッセージの存在を示す Merkle proof を検証します。

この承認者は bridge の署名者ではなく、source chain 自体の参加者で、validator とも呼ばれます。

{{< figure src="images/bridge_light_client.webp" alt="左の source chain では、承認者の署名付きのヘッダが並び、最後のヘッダの下に Merkle Tree がある。葉の 1 つが預け入れの記録で、黄土の丸は Merkle proof に使う兄弟のハッシュを表す。relayer が右の destination chain へ運び、ライト・クライアントのコントラクトが、1. 新しいヘッダに署名した承認者の票の重みが足りるか、2. 預け入れの記録と proof から計算した値がヘッダの root と一致するかを確認する" caption="ライト・クライアントが確認する 2 つのこと（承認者がヘッダに署名するチェーンの例）" align="center" >}}

上記の図では、ライト・クライアントはまず比較に使うヘッダを承認者の署名で確かめ、次に預け入れの記録と Merkle proof から根のハッシュ（root）を計算し直して、ヘッダの root と比べます。

<br>

この方法で信頼するのは、source chain 自体の合意です。source chain の承認者が[結託して](/notes/distributed-systems/byzantine-fault-tolerance/)不正な状態に署名し、その票の重みが承認に必要な値に達すれば、ライト・クライアントも騙されます。しかし、その場合は source chain 自体が不正な状態を承認しており、bridge のために新しい信頼の相手は増えません。

その代わりに、相手のチェーンごとに合意の規則を検証するコードが必要です。Bitcoin のように、後からブロックが差し替わる可能性が残るチェーンでは、何ブロック待つかも決める必要があります。検証コードや証明の形式に欠陥があれば、偽の Merkle proof が通ります。Bitcoin の Merkle Tree には、64 バイトのトランザクションを使って偽の包含証明を通す[弱点](../bitcoin-merkle-tree-attacks/)が知られています。

#### 異議の受付期間

optimistic な bridge は、relayer が提出したメッセージをすぐには受け入れず、決められた期間に誰も異議を出さなければ受け入れます。不正なメッセージを見つけた監視者（watcher）は、期間内に異議を出してメッセージを止めます。[Rollup](../rollup/) の Optimistic Rollup と同じ考え方です。

安全の条件は、監視者のうち 1 人が正直で、期間内に動けることです。外部の署名者を使う例では署名の数が条件でしたが、この方式では異議を受け付けるため、期間の分だけ資産の到着が遅れます。

#### 有効性の証明

[Zero-Knowledge Proof](../zero-knowledge-proof/) の技術を使い、source chain のヘッダに付いた署名の検証や、合意の規則に沿うかの確認を回路（証明を作れる形の計算）として書きます。

destination chain は、その計算を正しく実行したことを示す短い証明を検証します。ライト・クライアントが行う検証を destination chain が安く確認できるようにしたもの、と考えると分かりやすいです。信頼の相手は source chain の合意に加えて、証明を作り検証する仕組み（証明系）と回路の実装です。

<br>

4 つの確かめ方を並べると、次のようになります。

{{< figure src="images/bridge_trust.webp" alt="4 段の図。外部の署名者を使う例では 9 人中 5 人の署名を確認し、不正な署名が閾値に達しないことが前提になる。ライト・クライアントは source chain のヘッダと Merkle の経路を確認し、source chain の合意と検証コードの実装を信頼する。異議の受付期間は期間中に異議が出ずに経過したことを確認し、正直な監視者が 1 人いて期間内に動けることを信頼する。有効性の証明はヘッダを検証したことを示す証明を確かめ、source chain の合意と証明系・回路の実装を信頼する" caption="destination chain が確認するものと、安全に受け入れるための条件" align="center" >}}

外部の署名者だけは、CCTP のように発行者が署名する場合を除き、bridge のために新しく加わる相手を信頼します。ライト・クライアントと有効性の証明が信頼するのは、source chain の合意と検証のコードです。異議を受け付ける方式では、期間内に異議を出せる正直な監視者が 1 人いることが前提です。

---

### 署名鍵を奪われた bridge の実験

外部の署名者を使う bridge で、署名鍵の過半を奪われると何が起きるかを Python で確認しました。1 つの `Bridge` で、source chain にある金庫の残高を `locked`、destination chain の利用者ごとの残高を辞書 `wrapped` で表し、9 人の署名者のうち 5 人の署名があればメッセージを受け入れます。メッセージには通し番号 `nonce` を含め、処理済みの番号を `used` に記録して同じメッセージの二重処理を防ぎます。

標準ライブラリだけで動かすため、署名は [HMAC](https://docs.python.org/3/library/hmac.html) で代用しています。実際の bridge は [Digital Signature](../digital-signature/) で扱った公開鍵の署名を使いますが、有効な署名の数を閾値と比べて受け入れる処理は同じです。

```python
import hashlib
import hmac

KEYS = [f"validator-{i}".encode() for i in range(9)]
THRESHOLD = 5


def message(kind, nonce, to, amount):
    return f"{kind}|{nonce}|{to}|{amount}".encode()


def sign(key, msg):
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def enough_signatures(msg, sigs):
    valid = {i for i, s in sigs.items() if hmac.compare_digest(s, sign(KEYS[i], msg))}
    return len(valid) >= THRESHOLD


class Bridge:
    def __init__(self):
        self.locked = 0  # coins held by the vault on the source chain
        self.wrapped = {}  # wrapped coins on the destination chain
        self.used = set()  # nonces already processed

    def supply(self):
        return sum(self.wrapped.values())

    def mint(self, nonce, to, amount, sigs):
        """Destination chain: mint after a signed deposit message."""
        msg = message("deposit", nonce, to, amount)
        if nonce in self.used or not enough_signatures(msg, sigs):
            return False
        self.used.add(nonce)
        self.wrapped[to] = self.wrapped.get(to, 0) + amount
        return True

    def release(self, nonce, to, amount, sigs):
        """Source chain: pay out of the vault after a signed burn message."""
        msg = message("burn", nonce, to, amount)
        if nonce in self.used or not enough_signatures(msg, sigs):
            return False
        self.used.add(nonce)
        self.locked -= amount
        return True


def all_sign(msg, signers):
    return {i: sign(KEYS[i], msg) for i in signers}


def report(label, b):
    print(f"{label:<36} locked={b.locked:>4} wrapped={b.supply():>4}")


b = Bridge()
honest = range(9)

# 1. Alice and Carol lock coins on the source chain; validators sign the deposits.
for nonce, (who, amount) in enumerate([("alice", 100), ("carol", 300)]):
    b.locked += amount
    b.mint(nonce, who, amount, all_sign(message("deposit", nonce, who, amount), honest))
report("after deposits", b)

# Alice burns 40 wrapped coins and gets 40 coins back from the vault.
b.wrapped["alice"] -= 40
b.release(2, "alice", 40, all_sign(message("burn", 2, "alice", 40), honest))
report("after alice withdraws 40", b)

# Four keys are not enough.
stolen4 = range(4)
ok = b.release(3, "mallory", 360, all_sign(message("burn", 3, "mallory", 360), stolen4))
print(f"release with 4 stolen keys accepted: {ok}")

# 2. With 5 stolen keys, a release without any burn passes the check.
stolen5 = range(5)
ok = b.release(3, "mallory", 360, all_sign(message("burn", 3, "mallory", 360), stolen5))
print(f"release with 5 stolen keys accepted: {ok}")
report("after forged release", b)
print(f"wrapped coins without backing: {b.supply() - b.locked}")
```

上記は、冒頭の説明文を除いた [lab/bridge_sim.py](https://github.com/nao1215/debimate/blob/main/content/notes/blockchain-systems/cross-chain-bridge/lab/bridge_sim.py) の全体です。出力は以下です。

```text
after deposits                       locked= 400 wrapped= 400
after alice withdraws 40             locked= 360 wrapped= 360
release with 4 stolen keys accepted: False
release with 5 stolen keys accepted: True
after forged release                 locked=   0 wrapped= 360
wrapped coins without backing: 360
```

{{< figure src="images/bridge_backing.webp" alt="棒グラフ。預け入れの後は金庫の残高 400・wrapped token の総量 400、Alice の払い出しの後は 360・360 で揃っている。9 本中 5 本の鍵を奪われて偽の払い出しが通った後は、金庫の残高が 0 になり、wrapped token だけが 360 残る" caption="偽の払い出しの前後での、金庫の残高と wrapped token の総量" align="center" >}}

`release` は 4 本の鍵で署名した払い出しを拒否し、5 本では受け入れました。確認するのは処理済みの番号と署名の数だけで、destination chain で焼却があったかを確認する手段を持たないからです。なお、拒否された時は `used` に記録しないため、同じ番号 3 で送り直せます。

偽の払い出し（forged release）の後も destination chain の 360 wrapped はそのまま残り、Alice と Carol の残高表示は変わりません。しかし、金庫（locked）は 0 なので、2 人の 360 wrapped に対して払い出せる資産は金庫に残っていません。この実験で置いた「不正な署名は 5 人分そろわない」という前提が崩れると、destination chain からは何も異常が見えないまま裏付けが消えます。

---

### 事故で破られた箇所

2022 年には、bridge の大きな事故が続きました。以下の表は、そのうち 4 件について、前節までのどの確かめ方のどこが破られたかを並べたものです。

| 事故 | 時期 | 確かめ方 | 破られた場所 |
| --- | --- | --- | --- |
| [Wormhole](../bridge-incidents/#wormhole) | 2022 年 2 月 | 外部の署名者 | 署名を確認するコード |
| [Ronin](../bridge-incidents/#ronin) | 2022 年 3 月 | 外部の署名者 | 署名者の鍵 4 本と、署名を代行する許可が残っていたこと（計 9 人中 5 人分） |
| [Nomad](../bridge-incidents/#nomad) | 2022 年 8 月 | 異議の受付期間 | 確認済みの扱いにする初期値 |
| [BSC Token Hub](../bridge-incidents/#bsc-token-hub) | 2022 年 10 月 | ライト・クライアント | Merkle proof を確認するコード |

Ronin は、前節の実験と同じく 5 人分の署名がそろって偽の払い出しが通ったケースで、署名は運営する会社の鍵 4 本による 4 人分と、残っていた代行の許可で得た 1 人分でした。残りの 3 件では鍵は奪われておらず、表に挙げた欠陥で、偽の預け入れや焼却が本物として扱われました。

4 件とも、金庫やトークンのコントラクト自体ではなく、相手のチェーンで起きた預け入れや焼却を確認する部分が破られています。どの確かめ方でも、信頼の前提には「確認するコードが正しい」ことが含まれます。2021 年の Poly Network では、確認を通ったメッセージが、送り手の決めた名前から作る 4 バイトのセレクターで、特権を持つコントラクトの関数を呼べました。この仕組みは [Hash Function](../hash-function/) のノートで扱っています。各事故の経緯と再現は [Bridge の事故](../bridge-incidents/) で扱います。

---

### 利用者が確かめること

bridge の wrapped token は、名前に元の資産名が入っていても、金庫への引換券です。同じ ETH を元にした wrapped token でも、どの bridge が発行したかで裏付けと信頼の相手が異なります。

以下は、bridge を使う前に確認する点です。

- 預け入れを誰が、どの方法で確認しているか。外部の署名者なら、署名者の人数と閾値、鍵を誰が持っているか。
- コントラクトを更新できる管理者がいるか。更新の権限を持つ鍵は、検証の方法を丸ごと差し替えられます（[Upgradeable Proxy](../upgradeable-proxy/)）。
- source chain のトランザクションをどの時点で確定と見なしているか。[Finality](../finality/) より前に発行する bridge は、source chain のブロックが差し替わって預け入れが消えると裏付けを失います。
- 受け取るトークンが発行者自身の発行したものか、bridge の wrapped token か。

確定と見なす時点は、速さとの引き換えです。2026 年 11 月時点で CCTP の[公式ドキュメント](https://developers.circle.com/cctp/concepts/finality-and-block-confirmations)では、Ethereum からの標準の転送は確定を待つため約 65 ブロック・15〜19 分かかり、確定前に attestation を出す Fast Transfer は 2 ブロック・約 20 秒です。

確定前の発行は、Circle が確保した USDC の枠（[Fast Transfer Allowance](https://developers.circle.com/cctp/concepts/fast-transfer-allowance)）の範囲に限られます。source chain の焼却が確定するとその額が枠に戻り、枠を使い切ると Fast Transfer は一時的に使えません。枠は、確定前の焼却を信じて発行して良い総額の上限です。どの bridge でも、速さと引き換えに何を信頼しているかを分けて確認する必要があります。
