---
title: "Byzantine Fault Tolerance - 嘘をつくノードがいても合意する"
date: 2026-11-10
draft: false
series: ["技術ノート", "Distributed Systems"]
tags: ["distributed-systems", "consensus", "fault-tolerance"]
weight: 10
wrapTables: true
topics: ["Consensus"]
crossTopics:
  blockchain-systems: ["Consensus / Finality"]
---

ビザンチン障害耐性（Byzantine Fault Tolerance、BFT）は、一部のノードが嘘をついても、正直なノード同士の決定を揃える性質です。ここで言う嘘は、誤った値を返すことに加えて、相手ごとに違う値を言うこと（equivocation、二枚舌）も含みます。止まったノードだけを想定する合意の仕組みは、この種の故障に耐えられません。

以下は、止まる故障と嘘をつく故障の違いです。

{{< figure src="images/bft_crash_vs_byzantine.svg" alt="左は停止したノード A が何も送らず、B にも C にも値が届かない。右はノード A が異なる値を送り、B は commit、C は abort を受け取る" caption="止まる故障（左）と嘘をつく故障（右）" align="center" >}}

上記の図で右側にいる B と C は、自分の手元にある情報だけでは、A がもう一方に違う値を送ったかを判定できません。このような故障を前提にしなければならないのは、運営者の違うノードが同じ台帳を持つ[ブロックチェーン](/notes/blockchain-systems/blockchain-basics/)や、攻撃者に乗っ取られる可能性を想定する複製です。嘘をつくノードがいても合意できる代表的なアルゴリズムである PBFT（Practical Byzantine Fault Tolerance）の[論文](https://www.usenix.org/conference/osdi-99/practical-byzantine-fault-tolerance)では、攻撃に加えてソフトウェアのバグも、このような故障の原因に挙げられています。

<br>

本記事では、嘘をつくノードがいる前提で合意を成立させる方法について、PBFT を例に説明します。扱う疑問は次の通りです。

- 止まる故障と嘘をつく故障では、何が違うのか。署名で防げるのはどこまでか。
- f 台の嘘つきに耐えるには、なぜ 3f+1 台が必要なのか。
- PBFT の prepare と commit は、それぞれ何を守っているのか。
- 順序を決めるノードが止まったり嘘をついたりした時、どう交代するのか。
- 誰でも参加できるネットワークでは、なぜ同じ方法が使えないのか。

---

### 停止する故障と嘘をつく故障

停止故障（crash fault）は、ノードが動作を止め、以後は何も送らない故障です。[Raft](https://raft.github.io/raft.pdf) のような合意アルゴリズムや、[Quorum](../quorum/) で説明した過半数の考え方は、この故障とネットワークの分断を前提にしています。止まったノードは誤った値を送らないので、届いた値は本物として扱えます。

ビザンチン障害（Byzantine fault）は、ノードが規則に従わず、任意の挙動をする故障です。名前は、[Lamport 氏らの 1982 年の論文](https://lamport.azurewebsites.net/pubs/byz.pdf)が、敵に通じた者が混じる将軍たちが攻撃か撤退かを揃える問題として定式化したことに由来します。

黙り続けるのも挙動の 1 つなので、停止故障はビザンチン障害の特別な場合です。ビザンチン障害に耐える仕組みは停止故障にも耐えますが、逆は成り立ちません。

<br>

嘘の一部は、[デジタル署名](/notes/blockchain-systems/digital-signature/)で防げます。例えば、C が「A は abort と言っていた」と B に伝えても、A の署名がなければ B は信じません。しかし、署名が保証するのは送り主と内容の一致で、送り主が正直であることではありません。

{{< note-panels caption="署名は、他人の発言を偽ることを防ぎますが、自分の二枚舌は防ぎません。" >}}
- title: 署名で防げること
  items:
  - 他のノードになりすます
  - 他のノードが送った内容を書き換える
- title: 署名で防げないこと
  items:
  - A が自分の鍵で commit と abort の両方に署名する
  - 署名した 2 つを B と C に別々に送る
{{< /note-panels >}}

ちなみに、相反する 2 つの署名は誰でも検証できる二枚舌の証拠になり、[Proof of Stake](/notes/blockchain-systems/proof-of-stake/) には、これを根拠に罰則を科す方式があります。ただし、罰則は事後の処罰で、嘘が届くことは止めません。

---

### 3f+1 台が必要な理由

ノードの総数を n、嘘つきの台数の上限を f とします。f 台のノードは黙ったまま応答しない可能性があるので、各ノードは n 台のうち n−f 台の応答が揃った時点で判断を進める必要があります。全員の応答を待つと、嘘つきが黙るだけで合意が止まります。

本記事では、判断に使う n−f 台の集まりを quorum と呼びます。停止故障だけを考えるなら、2f+1 台のうち過半数の f+1 台で判断すれば足ります。2 つの quorum は必ず 1 台以上重なり、重なったノードは正直に「先に別の決定を見た」と伝えるからです。

ビザンチン障害では、重なりに嘘つきが入ると、そのノードは 2 つの quorum に別々の話をします。そのため、2 つの quorum の重なりに、正直なノードが少なくとも 1 台残る必要があります。n−f 台の quorum が 2 つあると、重なりは少なくとも n−2f 台です。そこから嘘つき f 台を除いても 1 台以上残る条件は n−3f ≥ 1、つまり n ≥ 3f+1 です。

以下は、f=1 で 3 台と 4 台を比べた図です。赤い A が嘘つきで、実線と破線の括弧が 2 つの quorum を表します。

{{< figure src="images/bft_quorum_overlap.svg" alt="3 台で quorum が 2 台の場合、Q1 と Q2 の重なりは嘘つきの A だけになる。4 台で quorum が 3 台の場合、重なりは A と C の 2 台で、A が嘘をついても C が残る" caption="f=1 のとき、3 台と 4 台で quorum がどう重なるか" align="center" >}}

左図では、Q1 で B と A が commit に、Q2 で A と C が abort に票を入れると、2 つの quorum が別の決定に同意します。右では、重なりにいる正直な C が両方に同じ値を言うので、2 つの決定は同時に成立しません。

署名を使えば台数を減らせるかは、条件によります。Lamport 氏らは論文で、署名付きのメッセージなら 3 台でも 1 台の嘘つきに耐えるアルゴリズムを示しています。ただし、メッセージは必ず届き、届かなければ受け手がそれを検知できる、という前提を置いています。

PBFT はこの前提を置きません。遅延に上限がなくても決定が割れない安全性を保ち、f 台が黙っても判断を進める設計で、その条件では 3f+1 台が最小（論文の言う optimal）です。

---

### 全数列挙での確認

3 台では足りないことは、全ての組み合わせを列挙すると確認できます。[ローカルで実行するコード](lab/bft_quorum.py)は Python の標準ライブラリだけで動きます。

前半の `quorum_intersection` は、2 つの quorum と嘘つきの選び方を全て試し、重なりに残る正直なノードの最小数を求めます。

後半の `one_round` は、PBFT で最初の 2 段階だけを模した 1 ラウンドです。ノード 0 が値を提案する primary で、残りの backup は受け取った値を全員に伝え直します。各ノードは提案と伝え直された値を 1 票ずつカウントし、quorum の台数分だけ同じ値が揃ったら、その値で prepared になるものとします。

単純化として commit の段階と View Change は含めず、メッセージは全て届くものとします。嘘つき 1 台が送り先ごとに、値の commit・abort か沈黙を選ぶ全通りを試します。

<br>

<details><summary>bft_quorum.py の全体</summary>

```python
"""Check quorum intersection and an equivocating primary by exhaustive search."""

from itertools import combinations, product

VALUES = ("commit", "abort", None)  # None means the faulty node stays silent


def quorum_intersection(n, f):
    """Return the worst case of honest nodes shared by two quorums of size n - f."""
    q = n - f
    nodes = range(n)
    worst = None
    for q1, q2 in combinations(combinations(nodes, q), 2):
        shared = set(q1) & set(q2)
        for faulty in combinations(nodes, f):
            honest = shared - set(faulty)
            if worst is None or len(honest) < len(worst[0]):
                worst = (honest, q1, q2, faulty)
    return q, worst


def one_round(n, q, faulty, proposal="commit"):
    """Simplified pre-prepare + prepare round. Node 0 is the primary."""
    backups = range(1, n)
    others = lambda i: [j for j in range(n) if j != i]
    results = []
    # Faulty node: picks a value (or silence) for every receiver independently.
    for lie in product(VALUES, repeat=n - 1):
        lie = dict(zip(others(faulty), lie))
        if faulty == 0:
            pre_prepare = {i: lie[i] for i in backups}
        else:
            pre_prepare = {i: proposal for i in backups}
        votes = {i: {} for i in range(n)}  # votes[receiver][sender] = value
        for i in range(n):
            if i != faulty:
                own = proposal if i == 0 else pre_prepare[i]
                for j in range(n):
                    if own is not None:
                        votes[j][i] = own
            else:
                for j, value in lie.items():
                    if value is not None:
                        votes[j][i] = value
        prepared = {}
        for i in range(n):
            if i == faulty:
                continue
            for value in ("commit", "abort"):
                if sum(v == value for v in votes[i].values()) >= q:
                    prepared[i] = value
        results.append(prepared)
    split = [p for p in results if len(set(p.values())) > 1]
    stuck = [p for p in results if not p]
    return len(results), split, stuck


def main():
    print("== quorum intersection (quorum = n - f)")
    for n, f in [(3, 1), (4, 1), (5, 1), (6, 2), (7, 2)]:
        q, (honest, q1, q2, faulty) = quorum_intersection(n, f)
        verdict = "ok" if honest else f"counterexample Q1={q1} Q2={q2} faulty={faulty}"
        print(f"n={n} f={f} quorum={q} min honest in overlap={len(honest)} {verdict}")

    print("== one round, equivocating or silent node")
    for n, q in [(3, 2), (3, 3), (4, 3)]:
        for faulty, role in [(0, "primary"), (n - 1, "backup")]:
            total, split, stuck = one_round(n, q, faulty)
            example = f" e.g. {split[0]}" if split else ""
            print(f"n={n} quorum={q} faulty={role:7} cases={total:2} "
                  f"split={len(split):2} nobody_prepared={len(stuck):2}{example}")


if __name__ == "__main__":
    main()
```

</details>

<br>

`python3 lab/bft_quorum.py` の[実行結果](lab/output.txt)は以下の通りです（Python 3.14 で実行）。

```text
== quorum intersection (quorum = n - f)
n=3 f=1 quorum=2 min honest in overlap=0 counterexample Q1=(0, 1) Q2=(0, 2) faulty=(0,)
n=4 f=1 quorum=3 min honest in overlap=1 ok
n=5 f=1 quorum=4 min honest in overlap=2 ok
n=6 f=2 quorum=4 min honest in overlap=0 counterexample Q1=(0, 1, 2, 3) Q2=(0, 1, 4, 5) faulty=(0, 1)
n=7 f=2 quorum=5 min honest in overlap=1 ok
== one round, equivocating or silent node
n=3 quorum=2 faulty=primary cases= 9 split= 2 nobody_prepared= 1 e.g. {1: 'commit', 2: 'abort'}
n=3 quorum=2 faulty=backup  cases= 9 split= 0 nobody_prepared= 0
n=3 quorum=3 faulty=primary cases= 9 split= 0 nobody_prepared= 7
n=3 quorum=3 faulty=backup  cases= 9 split= 0 nobody_prepared= 4
n=4 quorum=3 faulty=primary cases=27 split= 0 nobody_prepared=13
n=4 quorum=3 faulty=backup  cases=27 split= 0 nobody_prepared= 0
```

`split` は正直なノード同士が別の値で prepared になった件数、`nobody_prepared` は 1 台も prepared にならなかった件数です。前半では、quorum を n−f 台とした場合に、試した 5 組で反例が出るのは n=3f の 3 台と 6 台だけで、3f+1 の 4 台と 7 台では重なりに正直なノードが必ず残ります。後半では、3 台のまま quorum を 3 台に上げた場合も試しています。結果を整理すると、以下の通りです。

{{< figure src="images/bft_one_round.svg" alt="判断が割れたのは、3 台・2 票で primary が故障した 9 通りのうち 2 通りだけ。誰も prepared にならなかったのは、3 台・2 票では primary の故障時に 9 通り中 1 通り。3 台・3 票では primary の故障時に 9 通り中 7 通り、backup の故障時に 9 通り中 4 通り。4 台・3 票では primary の故障時に 27 通り中 13 通り。3 台・2 票と 4 台・3 票では、backup が故障しても全通りで少なくとも 1 台が prepared になった" caption="構成と嘘つきの位置ごとに、1 ラウンドの全通りをまとめた結果" align="center" >}}

つまり 3 台では、2 票で判断すると割れる場合があり、quorum を 3 票に上げると割れない代わりに嘘つきが黙るだけで止まります。4 台で primary が故障した実験では、13 通りで誰も prepared になりませんでした。PBFT では、この場合も、prepared が一部のノードに留まって確定まで進まない場合も、後述の View Change で primary を交代させます。

---

### PBFT の通常動作

[PBFT（Practical Byzantine Fault Tolerance）](https://www.usenix.org/conference/osdi-99/practical-byzantine-fault-tolerance)は、Castro 氏と Liskov 氏が 1999 年に OS の学会 OSDI で発表した、状態機械の複製（正直な全ノードが同じリクエストを同じ順序で実行する構成）のアルゴリズムです。

3f+1 台のうち 1 台が primary としてリクエストに通し番号を振り、残りの backup が番号を検証します。primary を務める期間を view と呼び、view の番号ごとに primary が替わります。

以下は、4 台（f=1）で 1 つのリクエストを処理する流れです。R0 が primary で、R3 は故障して何も送らない場合を描いています。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant C as Client
    participant R0 as R0 primary
    participant R1 as R1
    participant R2 as R2
    participant R3 as R3 故障
    C->>R0: request
    R0->>R1: pre-prepare 番号 s
    R0->>R2: pre-prepare 番号 s
    R0->>R3: pre-prepare 番号 s
    R1->>R0: prepare
    R1->>R2: prepare
    R2->>R0: prepare
    R2->>R1: prepare
    Note over R0,R2: pre-prepare と 2f 個の prepare で prepared<br/>R1 が数える prepare は自分と R2 の分
    R0->>R1: commit
    R0->>R2: commit
    R1->>R0: commit
    R1->>R2: commit
    R2->>R0: commit
    R2->>R1: commit
    Note over R0,R2: prepared かつ異なる 2f+1 台の commit が一致すると確定<br/>R1 では自分と R0、R2 の分<br/>リクエストは番号順に実行
    R0-->>C: reply
    R1-->>C: reply
    Note over C,R0: 異なる f+1 台の<br/>結果が同じなら受け入れる
    R2-->>C: reply
    Note over R0,R3: R3 宛ての prepare と<br/>commit は省略
```

pre-prepare は、primary が「view v で、このリクエストに通し番号 s を振る」と宣言するメッセージです。backup はそれを受け入れると、同じ内容の prepare を全員に送ります。各段階で揃える票と、その段階が防ぐことは以下の通りです。

| 段階 | 次に進む条件 | 防ぐこと |
|---|---|---|
| prepare | pre-prepare と、異なる backup からの一致した 2f 個の prepare（prepared） | 同じ view で 1 つの番号に 2 つのリクエストが入ること |
| commit | prepared に加えて、異なるノードからの一致した 2f+1 個の commit（自分の分を含む） | primary の交代後に、確定したリクエストが消えること |
| reply | Client が異なるノードから f+1 個の同じ結果を受け取る | 嘘つきの返した結果だけで Client が受け入れること |

各ノードは、番号の小さいリクエストを実行し終えてから、確定したリクエストを実行します。

prepare で揃える票は合わせて 2f+1 票で、n=3f+1 での quorum の n−f 台と同じです。2 つの 2f+1 票は f+1 台以上で重なり、その中の正直なノードは、同じ view で同じ番号に 2 つの pre-prepare や prepare を送りません。そのため、primary が二枚舌を使っても、prepared まで進めるのは片方のリクエストだけです。

<br>

しかし、prepared は自分のローカルで順序が揃ったことを示すだけで、他のノードが同じ状態にあるかは分かりません。commit の段階で 2f+1 個の一致した commit が揃えば、少なくとも f+1 台の正直なノードがそのリクエストを prepared にしています。この f+1 台が持つ証明は、次に説明する View Change で引き継がれます。

---

### View Change

View Change は、primary が止まった時や、順序を進めない時に、次の primary に交代する手続きです。backup は、受け取ったリクエストを一定時間内に実行できないとタイマーを切らし、交代を求める VIEW-CHANGE を全員に送ります。

[Leader and Followers](../leader-and-followers/) の Raft では、Follower は[ハートビート](../heartbeat/)が一定時間届かないと Leader を疑います。PBFT の backup がリクエストの実行を見張るのは、嘘をつく primary はハートビートを送り続けたまま順序だけを止められるからです。新しい primary は、投票ではなく view の番号をノード数で割った余りで決まります。

VIEW-CHANGE には、送り主が prepared にしたリクエストの証明を入れます。証明は、pre-prepare と 2f 個の一致した prepare をまとめたものです。署名付きのメッセージを束ねているので、嘘つきは存在しない prepared をでっち上げられません。VIEW-CHANGE には古い記録を捨てるためのチェックポイントの情報も入りますが、本記事では省略します。

ここまでの説明は、全てのメッセージに署名する前提で書かれた論文の 4 節の手順です。論文の実装は通常の往復を MAC（Message Authentication Code、共有鍵で作る認証符号）で認証します。MAC では第三者に真正性を示せないので、[5 節](https://www.usenix.org/legacy/events/osdi99/full_papers/castro/castro_html/node5.html)の設計では VIEW-CHANGE と NEW-VIEW にだけ署名を使います。View Change も MAC だけで認証する手順は、[同じ著者の技術メモ](https://dspace.mit.edu/handle/1721.1/149288)で説明されています。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant R0 as R0 旧 primary
    participant R1 as R1 新 primary
    participant R2 as R2
    participant R3 as R3
    Note over R0: 停止中
    Note over R1,R3: タイマー切れ
    R2->>R1: VIEW-CHANGE view 1<br/>prepared の証明があれば添付
    R3->>R1: VIEW-CHANGE view 1<br/>prepared の証明があれば添付
    Note over R1: 自分の分と合わせて<br/>2f+1 = 3 通
    R1->>R2: NEW-VIEW<br/>集めた VIEW-CHANGE + pre-prepare
    R1->>R3: NEW-VIEW<br/>集めた VIEW-CHANGE + pre-prepare
    Note over R1,R3: 引き継いだ番号から<br/>prepare を再開
    Note over R0,R3: VIEW-CHANGE は実際には<br/>全員に送る（図では省略）
```

新しい primary は、自分を含む異なる 2f+1 台から VIEW-CHANGE を集めると、新しい view の開始を告げる NEW-VIEW を送ります。NEW-VIEW には、集めた VIEW-CHANGE と番号ごとの pre-prepare を入れます。

prepared の証明がある番号では最も新しい view の証明にあるリクエストを出し直し、引き継ぐ範囲で証明がない番号には何もしないリクエスト（null request）を割り当てます。

証明を引き継ぐ理由は、前の view で確定したリクエストを消さないためです。あるリクエストが正直なノードの 1 台でも確定していれば、少なくとも f+1 台の正直なノードが prepared の証明を持っています。2f+1 通の VIEW-CHANGE には、その中の少なくとも 1 台が必ず含まれます。

NEW-VIEW の中身は添えられた VIEW-CHANGE から計算し直せるので、新しい primary が嘘つきでも、計算と合わない NEW-VIEW は backup に拒否されます。

<br>

View Change を始めるきっかけは、タイマーという時間の仮定です。PBFT は「時刻 t に初めて送ったメッセージが届くまでの時間 delay(t) が、2 の t 乗より速く際限なく伸び続けはしない」という弱い仮定に、処理を進め続ける性質（liveness）でだけ頼ります。タイマーが早く切れすぎても、確定したリクエストは覆りません。

遅延に上限がないネットワークでは、1 台が止まり得るだけで、必ず終わる決定的な合意アルゴリズムを作れないことが [FLP Impossibility](/notes/distributed-systems/flp-impossibility/) として示されています。

---

### 参加者の決め方と票の重み

PBFT は、参加するノードが n 台に決まっていて、互いを認証する鍵を持っていることを前提にしています。f を台数の 1/3 未満とする条件は、1 台が 1 票を持つカウント方法の上に成り立っています。

誰でも参加できるネットワークでは、このカウント方法が崩れます。1 人の攻撃者が多数のノードを立ち上げて、1/3 以上の票を握れるからです。1 人が多数の参加者を装う攻撃は[シビル攻撃（Sybil attack）](https://www.microsoft.com/en-us/research/publication/the-sybil-attack/)と呼ばれます。対策の 1 つは、量産できない資源に票の重みを結び付けることです。

| 参加の形 | 票のカウント方法 | 例 |
|---|---|---|
| 参加者が決まっている | 1 台 1 票。嘘つきは台数の 1/3 未満 | PBFT |
| 参加者に票の重みを与える | ステークなどの重みの合計でカウントする。嘘つきの重みが合計の 1/3 未満 | [Tendermint](/notes/blockchain-systems/cometbft/)、Ethereum の Casper FFG |
| 誰でも参加でき、計算量で重みを付ける | 計算量に比例した重み。嘘つきの計算量が過半に届かないこと | [Proof of Work](/notes/blockchain-systems/proof-of-work/) |

[Tendermint の論文](https://arxiv.org/abs/1807.04938)（実装は [CometBFT のノート](/notes/blockchain-systems/cometbft/)で扱っています）は、ノードごとに voting power（票の重み）を持たせ、嘘つきの重みが全体の 1/3 未満であることを前提に、全体の 2/3 を超える重みを閾値にします。

Ethereum の [Finality](/notes/blockchain-systems/finality/) を決める [Casper FFG](https://arxiv.org/abs/1710.09437) も、[合意層の仕様](https://github.com/ethereum/consensus-specs/blob/master/specs/phase0/beacon-chain.md)では、バリデータの有効残高（effective balance）の合計の 2/3 以上が投票した checkpoint を justified にします。Proof of Work は投票の代わりに、最も多くの計算を積んだ列を選ぶ規則で順序を揃え、確定は覆る確率が下がっていく形で表されます。

<br>

メッセージの数も、参加者を絞る理由になります。PBFT の prepare では各 backup が、commit では各ノードが他の全員に送るので、リクエスト 1 つあたりのメッセージ数はノード数の 2 乗（O(n²)）で増えます。100 台なら、1 段階で約 1 万通です。

Tendermint は全員に直接送るのではなくゴシップ（隣接するノード同士でメッセージを中継する方式）で配りますが、全員の票を全員に届け、2/3 を超える重みの票を集める点は変わりません。全員の票を集めずに、無作為に選んだ少数へのクエリを繰り返して通信量を抑える方式は [Snowman](/notes/blockchain-systems/snowman/) のノートで説明しています。

---

### 利点

- 嘘をつくノードや、相手ごとに違う値を送るノードが f 台いても、正直なノードの決定が割れない
- 安全性を遅延の仮定に頼らないので、ネットワークが遅れても確定済みのリクエストは覆らない
- 全てのメッセージに署名する構成なら、相反する署名から二枚舌をしたノードを後から特定できる

---

### 欠点

本記事で説明した PBFT には、次の制約があります。

- 同じ f 台に耐えるのに、停止故障だけを想定する場合の 2f+1 台より多い 3f+1 台が必要になる
- prepare と commit を全員に送るので、メッセージ数がノード数の 2 乗で増え、参加者の数を大きくしにくい
- 参加者を事前に決める必要があり、誰でも参加できるネットワークでは票の重みを別に用意する必要がある
- 同じソフトウェアのバグが全ノードで同時に起きると、嘘つきが f 台を超え、保証が成り立たない

---

### 適さないケース

- 1 つの組織が全ノードを管理し、停止と分断だけを想定すれば足りる場合。Raft の方が台数もメッセージも少ない
- 参加者の入れ替わりが激しく、誰が投票できるかを決められない場合
- リクエストごとに、非常に多くのノードから票を短い待ち時間で集める必要がある場合

欠点の最後に挙げた共通のバグは、台数を増やしても防げません。PBFT の論文でもこれを認めたうえで、ノードが独立に故障する前提を置き、その手段として、ノードごとに実装・OS・管理者を変えることや、N-version programming（別々のチームによる実装）を挙げています。
