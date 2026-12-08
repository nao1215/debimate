---
title: "Mempool - 未確認トランザクションの置き場とノードごとの受け入れポリシー"
date: 2026-08-11
draft: false
series: ["技術ノート", "Blockchain Systems"]
tags: ["blockchain-systems", "bitcoin"]
weight: 12
wrapTables: true
topics: ["Node Policy"]
---

mempool（memory pool）は、まだブロックに入っていないトランザクションをノードが一時的に置いておく場所です。ノードは受け取ったトランザクションを検証してから mempool に入れ、中継できる隣のノードに送ります。ブロックを作る参加者（マイナー）は、この置き場から取り込むトランザクションを選びます。

送ったトランザクションがなかなかブロックに入らず、トランザクションの状況を表示する Web サイト（ブロックエクスプローラ）によって「未確認」（まだブロックに入っていない状態）の表示が違うことがあります。しばらく待つとトランザクションの表示が消える場合もあります。こうした違いが起きる主な理由は、各ノードが別々の mempool を持つからです。

以下は、受け入れる最低手数料率が違う 2 台のノードが持つ mempool を重なる集合で描いた例です。手数料率の単位 sat/vB は、仮想サイズ 1 vB あたりの手数料を sat（BTC の最小単位 satoshi）で表します。

{{< figure src="images/mempool_concept.svg" alt="Node A（最低 1 sat/vB）と Node B（最低 10 sat/vB）の mempool が 2 つの円として一部だけ重なっている。トランザクション a は両方に、トランザクション c は B だけにある。c が A にない理由は最低手数料率の差だけでは分からない。2 sat/vB のトランザクション b は赤で示され、B の最低手数料率に届かないため A の円にだけ入っている" caption="最低手数料率の違う 2 台の mempool" align="center" >}}

上記の図で、トランザクション b とトランザクション c は、片方のノードだけが持っています。b は後半の実験で使う手数料率 2 sat/vB のトランザクションで、Node B の最低手数料率を下回るため A だけに入ります。

<br>

本記事では、以下の疑問に沿って、ノードがトランザクションを受け入れるかどうかをどう決めるのかと、入ったトランザクションが消えたり置き換わったりする場面を説明します。

- なぜ有効性の判定だけでは足りないのか。
- consensus rule と policy は、何が違うのか。
- 受け入れと追い出しの材料に、なぜ容量の上限まで入っているのか。
- 競合するトランザクションは、どのような時に置き換わるのか。
- 送ったトランザクションは、なぜ見えなくなることがあるのか。

トランザクションと手数料の表し方は [UTXO](../utxo/)、ブロックへの取り込みと承認数は [Bitcoin Block](../bitcoin-block/)、1 件の送金の流れは [Bitcoin Transaction Lifecycle](../bitcoin-transaction-lifecycle/) で説明しています。

---

### 有効性の判定だけで足りない理由

トランザクションが有効かどうかについては、同じチェーンの状態を前提にする限り、全ノードが同じ結論に至る必要があります。ブロックに入ったトランザクションの採否が参加者ごとに割れると、どのブロックを受け入れるかの判断まで割れ、履歴が 1 本に揃わなくなるからです。

受け入れの判断は事情が違います。ブロックに入る前のトランザクションはまだ履歴のどこにも載っておらず、それを自分の mempool に置くかどうかを他の参加者と揃える必要はありません。ノードは自分のメモリと通信帯域を使ってトランザクションを保持し、中継します。

有効なトランザクションを無制限に受け入れる作りにすると、この資源が使い切られます。手数料をほとんど付けないトランザクションを大量に送り付けられても、有効である限り受け入れて中継する必要があるからです。そこで各ノードは、有効性の確認とは別に、自分が持って中継する価値があるかを判定します。

入力を確認できるトランザクションについて、受け入れに必要な条件を 2 つに分けたのが以下の図です。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart LR
    T["受け取ったトランザクション"] --> V{"このチェーンの状態で有効か"}
    V -->|"満たさない"| D1["無効として退ける"]
    V -->|"満たす"| P{"自分のポリシーを満たすか"}
    P -->|"満たさない"| D2["mempool に入れない"]
    P -->|"満たす"| M["mempool に入れて中継の対象にする"]
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

上記の図で 1 つ目の判定は全ノードで共通の規則、2 つ目はノードごとのポリシーです。1 つ目は、同じチェーンの状態を前提にすれば、どのノードでも同じ結果になります。2 つ目を満たさなかったトランザクションは、別のポリシーを持つノードなら受け入れることがあります。

2 つを分けておくと、資源の使い方をノードごとに調整できます。共通の規則を変えるには参加者の足並みを揃える必要がある一方で、自分が何を持ち、何を中継するかは、他のノードと相談せずに決められるからです。

---

### consensus rule と policy の違い

有効性を決める規則は consensus rule（合意規則）、受け入れと中継のポリシーは policy（ポリシー）と呼ばれます。

[Bitcoin](https://bitcoin.org/) の代表的な実装である [Bitcoin Core](https://github.com/bitcoin/bitcoin) では、policy は consensus rule に加えて未確認のトランザクションに課す検証規則で、ノードごとに設定できます（[policy のドキュメント](https://github.com/bitcoin/bitcoin/blob/master/doc/policy/README.md)）。ブロックに入ったトランザクションの判定に使われるのは、consensus rule だけです。

2 つの違いを整理すると、以下の通りです。

| | consensus rule | policy |
| --- | --- | --- |
| 役割 | トランザクションやブロックの有効性を決める | 未確認のトランザクションを保持し、中継するかを決める |
| mempool に入れる時 | 前提として確認する | 追加で確認する |
| ブロックを検証する時 | 適用する | 適用しない |
| ノードごとの差 | 同じ規則に従う必要がある | ノードごとに違い得る |

形式の面で policy を満たさないトランザクションは「非標準なトランザクション」と呼ばれますが、「無効なトランザクション」とは別物です。

policy を満たさないトランザクションでも、ブロックに入った時点のチェーンの状態に照らして consensus rule を満たしていれば、有効なトランザクションとして受け入れられます。中継されにくいだけで、マイナーに直接届いて取り込まれる経路は残っています。

ポリシーが緩いノードだけが持っているトランザクションも、ブロックに取り込まれると共有された履歴の一部になり、そこから先は policy の違いで持つ・持たないが分かれることはありません。

---

### 拒否したトランザクションを含むブロックの受け入れ

mempool に入れる前の検査で拒否したトランザクションをブロックに入ってからは受け入れることを 2 台のローカルノードで確認します。使うのは Bitcoin Core 30.4 の [regtest](../testnet-history/#bitcoin-のテストネット) です。regtest は、開発者がローカルでブロックを生成できる専用のテスト環境で、実際の BTC は使いません。

2 台には、同じ 101 ブロックを読み込ませます。違いは、単独の未確認トランザクションを受け入れる最低手数料率（`minrelaytxfee`）だけです。トランザクションは 2 sat/vB の手数料率で作成します。

| 対象 | 最低手数料率または設定した手数料率 |
| --- | --- |
| Node A | 最低 1 sat/vB |
| Node B | 最低 10 sat/vB |
| 今回のトランザクション | 2 sat/vB |

まず、[`testmempoolaccept`](https://bitcoincore.org/en/doc/30.0.0/rpc/rawtransactions/testmempoolaccept/) という RPC（ノードの機能を呼び出す API）で、同じ署名済みトランザクションを試します。この API は受け入れられるかを調べるだけで、mempool には追加しません。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant R as 実験スクリプト
    participant A as Node A：最低1 sat/vB
    participant B as Node B：最低10 sat/vB
    R->>A: 同じトランザクションをtestmempoolaccept
    A-->>R: allowed=true
    R->>B: 同じトランザクションをtestmempoolaccept
    B-->>R: allowed=false<br/>min relay fee not met
    Note over A,B: P2P 接続は無効
    R->>A: トランザクションを送信してブロックを生成
    A-->>R: ブロックハッシュ
    R->>A: getblock でブロックを取得
    A-->>R: トランザクションを含むブロック
    R->>B: そのブロックをsubmitblock
    B-->>R: 受け入れ成功
```

[compare_policy.py](lab/compare_policy.py) は、2 台の起動、テスト用資金の準備、トランザクションの署名、各結果の検査までします。公開ネットワークと P2P 接続は無効にし、同じブロックを RPC で渡して状態を揃えます。秘密鍵を含む一時的なウォレットは終了時に削除し、結果だけを保存します。[README](lab/README.txt) に実行条件をまとめています。

以下は、同じトランザクションを 2 台で検査し、ブロックとして受け入れるところまでの抜粋です。`a` と `b` は起動済みのノード、`rpc` は各ノードの RPC を呼ぶメソッドです。先に A でテスト用の資金を用意し、B に同じブロックを渡しています。`address` は採掘報酬の受取先、`out` は検査結果の保存ディレクトリです。

```python
recipient = a.rpc('getnewaddress', wallet=True)
raw = a.rpc('createrawtransaction', [], {recipient: 1})
funded = a.rpc('fundrawtransaction', raw, {'fee_rate': 2}, wallet=True)
signed = a.rpc('signrawtransactionwithwallet', funded['hex'], wallet=True)
assert signed['complete']
checks = {}
for name, node in [('A', a), ('B', b)]:
    checks[name] = node.rpc('testmempoolaccept', [signed['hex']])[0]
    (out / f'accept-{name}.json').write_text(json.dumps(checks[name], indent=2) + '\n')
assert checks['A']['allowed'] and not checks['B']['allowed']
assert checks['B']['reject-reason'] == 'min relay fee not met'
assert a.rpc('getrawmempool') == [] and b.rpc('getrawmempool') == []
txid = a.rpc('sendrawtransaction', signed['hex'])
assert a.rpc('getrawmempool') == [txid] and b.rpc('getrawmempool') == []
new_block = a.rpc('generatetoaddress', 1, address)[0]
decoded = a.rpc('getblock', new_block)
assert txid in decoded['tx']
assert b.rpc('submitblock', a.rpc('getblock', new_block, 0)) is None
assert a.rpc('getbestblockhash') == b.rpc('getbestblockhash') == new_block
assert txid in b.rpc('getblock', new_block)['tx']
```

`bitcoind` を PATH に置いた環境で、リポジトリのルートから実行します。

```bash
python3 content/notes/blockchain-systems/mempool/lab/compare_policy.py
```

以下は、実際の[出力](lab/output/summary.txt)です。

```text
A minrelaytxfee: 1 sat/vB
B minrelaytxfee: 10 sat/vB
transaction fee_rate: 2 sat/vB
testmempoolaccept A: allowed=true
testmempoolaccept B: allowed=false; min relay fee not met
after preflight: mempool A=0 B=0
after send to A: mempool A=1 B=0
after mining on A and submitting block to B: same_tip=true
B block contains transaction: true
Assertions: PASS
```

Node B が返した `min relay fee not met` は、自分の最低手数料率を満たさないという意味です。トランザクションの署名が不正だったわけではありません。事前確認では両方の mempool が空のままで、その後 Node A だけに送信すると、P2P 接続が無効なので B には中継されず、A に 1 件、B に 0 件となりました。

Node A がこのトランザクションをブロックに取り込み、そのブロックを Node B に渡すと、B も同じ末尾のブロックを採用しました。スクリプトでは、B が採用したブロックの中に対象のトランザクション ID（txid）があることも検査しています。手数料率のポリシーは未確認トランザクションの保持・中継に対する条件で、ブロックの有効性の条件ではないことが分かります。

この実験は、同じ状態の 2 台で手数料のポリシーだけを変えた例です。実ネットワークでの伝播速度や、どのマイナーがトランザクションを採るかを測ったものではありません。

---

### 受け入れと追い出しを決める材料

判定の材料は実装と設定で決まります。Bitcoin Core が持つ代表的なものは次の 4 つです。

- 仮想サイズあたりの手数料が、そのノードの決めた最低の手数料率を下回らないか
- トランザクションの形式が、標準とみなす形の範囲に収まっているか
- mempool に保持している量が上限を超えた時に、どのトランザクションを取り除くか
- 未確認のトランザクションどうしが依存関係で繋がった集合が、ノードの定めた範囲に収まっているか

1 つ目の手数料率は、手数料を仮想サイズで割った値です。仮想サイズは、witness 部分を割り引いて数えた大きさです。ブロックに入る量には上限があるため、トランザクションは大きさあたりの手数料で比べられます。

最低の手数料率は、手数料の極端に低いトランザクションを mempool と中継の対象から外す基準です。2 つ目は、Bitcoin Core が標準とみなす形式だけを通常の中継の対象とするための判定です。

<br>

3 つ目の上限は、最初の節で挙げた資源の使い切りへの備えです。2016 年 2 月の [Bitcoin Core 0.12](https://github.com/bitcoin/bitcoin/blob/master/doc/release-notes/release-notes-0.12.0.md) より前は mempool の大きさに上限が無く、最低の手数料率をわずかに上回るトランザクションを大量に送り付ければ、メモリの少ないノードを止められました。

0.12 は上限（既定 300 MB）を設け、溢れそうになると、各トランザクションに依存する後続も含めて手数料率を比べ、最も低い組をまとめて取り除くようにしました。同時に、そのノードが受け入れる最低の手数料率も、取り除いたトランザクション全体の手数料率を基準に上がります。

現在の[設計のドキュメント](https://github.com/bitcoin/bitcoin/blob/master/doc/policy/mempool-design.md)では、mempool のトランザクションを依存関係に応じてまとめ、そのまとまりを手数料率の高い順に並べ、溢れた時はその末尾から取り除きます。判定を通ったトランザクションも追い出しの対象です。以下は、上限に達した mempool に手数料率の高いトランザクションが来た時です。

{{< figure src="images/mempool_eviction.svg" alt="上限に達した mempool で、同じサイズで依存関係のないトランザクションが手数料率の高い順に左から棒で並ぶ。左から 3 本目に青い新しいトランザクションが入り、上限の点線の外にはみ出した右端の黄土色のトランザクションが取り除かれる。下に、取り除いたトランザクションの手数料率に 0.1 sat/vB（v30.0 の既定値）を足し、それまでの下限を上回れば更新するとある" caption="上限に達した mempool での入れ替わり" align="center" >}}

上記の図で取り除かれたトランザクションは、そのノードの mempool から消えます。トランザクションそのものが無効になったわけではなく、別のノードがまだ持っていれば、後から中継されて戻ってくることもあります。容量とは別に、受け入れてから一定の時間が経ったトランザクションも取り除かれ、Bitcoin Core の既定ではこの期限が 2 週間です。

<br>

Bitcoin Core v30.0 の [txmempool.cpp](https://github.com/bitcoin/bitcoin/blob/v30.0/src/txmempool.cpp) の規則を写したシミュレーションで、追い出しによって最低の手数料率がどう上がり、どう戻るのかを確認します。

取り除いたトランザクションの手数料率に incremental relay fee（既定 0.1 sat/vB）を足した値まで最低値を上げ、その後に新しいブロックが来てからは、12 時間の半減期で下げていく規則です。mempool が上限の 4 分の 1 未満なら半減期は 3 時間、2 分の 1 未満なら 6 時間に縮みます。

このシミュレーションでは、設定した下限（0.1 sat/vB）と追い出しで変動する下限のうち、高い方を受け入れの最低手数料率とします。前提は以下の通りで、どれも実測ではありません。上限はメモリ使用量ではなく仮想サイズで数え、300 万 vB に縮めています。

- トランザクションは全て 250 vB で依存関係を持たず、手数料率は中央値 3 sat/vB の対数正規分布（seed 固定）
- ブロックは 600 秒ちょうどに来て、手数料率の高い順に 100 万 vB を取り込む
- 10 分あたり平均で、最初の 6 時間はブロック 1.5 個分、以降は 0.6 個分のトランザクションが届く

```python
# lab/rolling_min_fee.py の Mempool から抜粋（46〜71 行目）
    def min_fee(self, now):
        if not self.block_since_bump or self.rolling == 0:
            return self.rolling
        if now > self.last_update + 10:
            half = HALFLIFE
            if self.size() < LIMIT / 4:
                half /= 4
            elif self.size() < LIMIT / 2:
                half /= 2
            self.rolling /= 2 ** ((now - self.last_update) / half)
            self.last_update = now
            if self.rolling < INCREMENTAL / 2:
                self.rolling = 0.0
                return 0.0
        return max(self.rolling, INCREMENTAL)

    def accept(self, rate, now):
        if rate < MIN_RELAY or rate < self.min_fee(now):
            return False
        bisect.insort(self.rates, rate)
        while self.size() > LIMIT:
            removed = self.rates.pop(0) + INCREMENTAL
            if removed > self.rolling:
                self.rolling = removed
                self.block_since_bump = False
        return True
```

コード全体は [lab/rolling_min_fee.py](https://github.com/nao1215/debimate/blob/main/content/notes/blockchain-systems/mempool/lab/rolling_min_fee.py) にあります。`python3 rolling_min_fee.py` の[出力](https://github.com/nao1215/debimate/blob/main/content/notes/blockchain-systems/mempool/lab/rolling_min_fee_output.txt)の末尾は以下の通りです。

```text
peak min fee 1.85 sat/vB at hour 6.00
rejected arrivals below the minimum: 64,102
```

<br>

<details>
<summary>3 時間ごとの値（ブロック生成直前、グラフの元）</summary>

```text
hour  mempool_vB  min_fee_sat/vB
   3   3,000,000            1.70
   6   3,000,000            1.85
   9     525,000            1.00
  12     576,750            0.51
  15     600,250            0.25
  18     621,000            0.13
  21     609,750            0.10
  24     612,500            0.10
  27     586,750            0.10
  30     591,750            0.10
  33     608,750            0.10
  36     581,750            0.10
peak min fee 1.85 sat/vB at hour 6.00
rejected arrivals below the minimum: 64,102
```

</details>

<br>

{{< figure src="images/mempool_rolling_min_fee.svg" alt="各ブロックの生成直前に記録した mempool の量（上段）と最低の手数料率（下段）。混雑した最初の 6 時間で mempool の量は上限に達し、最低の手数料率は 0.1 から 1.85 sat/vB まで上がる。到着が減ると mempool の量は上限の 2 割ほどまで減るが、最低の手数料率は曲線を描いてゆっくり下がり、0.1 に戻るのは約 19 時間目" caption="シミュレーションでの mempool の量と最低の手数料率" align="center" >}}

混雑した 6 時間で、最低の手数料率（minimum fee rate）は 0.1 から 1.85 sat/vB まで上がりました。到着が落ち着いて mempool の量が上限の 2 割ほどまで減った後も、最低値は半減期に沿って下がるだけで、1 sat/vB を下回るまでに約 3 時間かかっています。その間は、空きがあっても 1 sat/vB 未満のトランザクションを受け入れません。

4 つ目の依存関係は、未確認のトランザクションが作った出力を次のトランザクションが入力で参照すると生まれます。取り除くトランザクションに依存する後続が多いほど、一緒に mempool から取り除くトランザクションも増えます。

---

### 競合するトランザクションと置き換え

同じ入力を使う 2 つのトランザクションは、1 本の有効な履歴の中で両方とも成立することはありません（[UTXO](../utxo/)）。ノードは、片方を mempool に入れた後にもう片方を受け取っても、そのまま両方を保持することはしません。どちらを持つのかの判定が、ブロックに入る前の段階でも必要です。

後から来たトランザクションが既存のトランザクションを置き換える場合があり、この置き換えは replace-by-fee（RBF）と呼ばれます。[Bitcoin Core](https://github.com/bitcoin/bitcoin/blob/master/doc/policy/mempool-replacements.md) v31.0 以降は、mempool から同じ仮想サイズまで取り込んだ時に、手数料の合計が置き換え前と比べてどのサイズでも減らず、一部のサイズでは増えることや、追加の中継コストに見合う手数料を払うことなどを確認します。条件はバージョンによって変わるため、詳細は上記のドキュメントで確認してください。

以下は、置き換えが起きる流れです。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant W as 送金する人のウォレット
    participant N as Node
    W->>N: トランザクション t（手数料の総額が少ない）
    Note over N: mempool に入れる
    W->>N: トランザクション t'<br/>同じ入力・手数料の総額が多い
    N->>N: 置き換えの条件を確認
    Note over N: 条件を満たせば t を取り除き<br/>t' を mempool に入れる
```

上記の図で、トランザクション t は、置き換えが成立した時点でそのノードの mempool から消えます。手数料を低く付けすぎた送金は、この置き換えでやり直せます。

一方で、受け取る側から見れば、見ていたトランザクション t が、同じ入力を使う別のトランザクション t' に置き換わることがあります。Bitcoin の仕様提案である [BIP（Bitcoin Improvement Proposal）125](https://github.com/bitcoin/bips/blob/master/bip-0125.mediawiki) でも、置き換えられるトランザクションの受取人は、確認されるまで支払いとして扱わないことを選べるとされています。

置き換えの条件で手数料の総額を増やすよう求めるのは、置き換えを繰り返す送り付けを防ぐためです。手数料率だけを条件にすると、トランザクションを少しずつ小さくして率だけを上げ、総額を増やさないまま何度も中継させられます（Bitcoin Core の置き換えのドキュメント）。置き換えのたびに帯域ぶんの手数料を上乗せするよう求めておけば、置き換えを繰り返すほど、新しいトランザクションに付ける手数料の総額が上がります。

置き換えを認めるかどうかと、どのトランザクションを対象にするかはポリシーの一部です。[BIP 125](https://github.com/bitcoin/bips/blob/master/bip-0125.mediawiki) は、置き換えを許す意思をトランザクションの中で示す方法と、当時の実装が使っていた条件を定めました。現在の Bitcoin Core のポリシーはそこから変わっており、意思表示の有無によらず置き換えを認める設定が [v28.0](https://github.com/bitcoin/bitcoin/blob/master/doc/release-notes/release-notes-28.0.md) で既定になりました。

---

### 送ったトランザクションが見えなくなる場面

トランザクションの表示が変わる主な原因は、以下の通りです。

| 見えていること | 起きていること |
| --- | --- |
| エクスプローラによって未確認と表示されたり、見つからなかったりする | 観測しているノードの mempool の中身が違う |
| しばらく待つとトランザクションが消えた | 手数料の面での優先度が低く容量の制限で取り除かれたか、期限切れで削除された可能性がある |
| 同じ資金を使う別のトランザクションが見えている | 競合するトランザクションが受け入れられ、既存のトランザクションが置き換えられた可能性がある |

表の 1 行目と 2 行目の場合でも、元のトランザクションが未確認で手数料を上げたい時は、元と同じ入力を使い、手数料を上げたトランザクションを作り直して送ることもできます。置き換えられたトランザクションは、置き換えた側がブロックに入った時点で入力が使われ、成立しなくなります。ブロックに取り込まれた後は[承認数](../finality/)の話になり、トランザクションを含むブロック自身を 1 つ目として、その後ろに積まれたブロックまで数えます（[Bitcoin Block](../bitcoin-block/)）。

---

### mempool の利点

- ブロックが作られる前にトランザクションがネットワークに広まり、マイナーは自分の mempool から選ぶだけで済む
- 手数料の面での優先順位が付き、混雑時にどれから取り込まれるかの目安になる
- ブロックに入る前の段階で、同じ入力を使うトランザクションの競合を見つけられる

3 番目は、支払いを受け取る側にも役立ちます。ブロックを待たずに、自分が観測できる範囲で競合するトランザクションが流れていることを知る手掛かりになるからです。競合するトランザクションが別の経路だけを通っている場合は、自分のノードから見えないこともあります。

---

### mempool の制約

mempool は各ノードが自分の資源で持つ置き場なので、次の制約があります。

- 観測するノードによって中身が違い、入ったトランザクションも追い出しや置き換えで消えることがある
- 未確認の段階では取り込まれる保証が無く、支払いの成立も保証されない
- 巻き戻りでブロックから外れたトランザクションが、条件を満たせば mempool に戻り、改めて取り込みを待つことがある

最後の巻き戻りは、[Bitcoin Block](../bitcoin-block/) で説明したチェーンの末尾の分岐で起き、選ばれなかった列にだけ入っていたトランザクションがブロックから外れます。そのため、承認数を待たずに支払い完了と判断すると、トランザクションがブロックに入らなかったり、後からブロックから外れたりして、支払いが成立しない可能性があります。
