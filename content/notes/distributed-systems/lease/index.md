---
title: "Lease - 期限付きで権利を貸して止まった相手から取り戻す"
date: 2026-08-05
draft: false
series: ["技術ノート", "Distributed Systems"]
tags: ["distributed-systems", "coordination"]
weight: 2
wrapTables: true
topics: ["Replication / Coordination"]
---

Lease（リース）は、ある権利を期限付きで貸し出し、期限が過ぎたら自動的に失効させる仕組みです。貸す側は「これから 10 秒間、あなたがリーダーです」と伝え、借りた側は期限が来る前に更新を続けます。更新が途切れれば、誰の操作も無しに権利は消えます。Gray 氏と Cheriton 氏が [1989 年の論文](https://doi.org/10.1145/74850.74870)で、分散ファイルシステムでキャッシュの一貫性を保つ方法として提案しました。

権利を取得したノードが停止すると、そのノードから権利を返却できません。停止とネットワークの遅延を外から区別できないため、Lease では期限が切れた時点で権利を失効させます。ここでは、[書き込みを 1 台に集約する構成](../leader-and-followers/)でリーダーの座を貸す用途や、1 台だけが触って良い資源の使用権（ロック）を貸す用途を扱います。

以下は、Node A と Node B が順に権利を借りてストレージに書き込む様子を時間に沿って並べた図です。帯が権利を持つ期間で、番号は権利を貸すたびに大きくなる fencing token（後述）です。

{{< figure src="images/lease_concept.svg" alt="Node A の lease（token 33）が切れた後に Node B が lease（token 34）を借りて書き込む。メモリの回収で止まっていた Node A は期限切れに気付かず token 33 で書き込み、token 34 を受け取っていたストレージに拒否される" caption="token 34 を受理したストレージが、失効に気付かない Node A の書き込み（token 33）を拒否する流れ" align="center" >}}

権利を貸す側（Grantor）は権利の管理だけを担当し、ストレージのような保護対象を操作するのは借りる側（Holder）です。権利の貸し借りと実際の操作が別の経路を通るため、保護対象は「操作してきた相手が今も権利を持っているか」を知りません。上記の図で、ストレージは番号の大小だけで、token 34 を受け取った後に届いた token 33 の書き込みを拒否しています。

<br>

本記事では、Lease で権利を期限付きで貸す方法について、以下の問いに沿って説明します。

- なぜ管理側がロックを強制的に解放する方法は、誤検知に耐えられないのか。
- 取得・更新・返却・失効の 4 つの操作で、状態はどう動くのか。
- 貸す側と借りる側の時計について、何を前提にしているのか。
- Lease を使っていても、止まっていたサーバーが古い権利のまま応えてしまうのはなぜか。fencing token は古い権利での書き込みをどう拒否するのか。
- etcd や Chubby は、Lease の考え方をどう実装しているのか。

---

### Lease が必要な理由

通常は保持者からの返却で解放する、期限のないロックを考えます。保持者が停止するとロックが返却されず、後続の処理は管理者が手で解放するまで待ち続けます。

[ハートビート](../heartbeat/)で保持者の生死を見張り、停止したと判断した時点で管理側がロックを強制的に解放する方法は、誤検知に耐えられません。停止したノードと、応答が遅いだけのノードを確実に区別する手段がないからです。

例えば、保持者の同意なしにロックを強制解放し、次のノードが取得すると、以下のようになります。図中の GC（Garbage Collection）は、使われなくなったメモリを回収する処理で、実行中はプロセスが数秒から数十秒止まることがあります。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant A as Node A（旧保持者）
    participant M as 管理側
    participant B as Node B（新保持者）
    participant S as ストレージ
    A->>M: ロックを取得
    Note over A: GC で 30 秒停止
    M->>M: 応答がないので故障とみなし、ロックを強制解放
    B->>M: ロックを取得
    B->>S: 書き込み
    Note over A: 停止から復帰<br/>自分はまだ保持者のつもり
    A->>S: 書き込み
    Note over S: B の後に A の書き込みも受け付ける
```

上記の図で問題なのは、管理側がロックを解放して Node B が取得しても、Node A 側の認識が変わらない点です。停止していた間に何が起きたかを知る手段がないため、復帰した瞬間から保持者として動作します。

Lease では権利に期限があるので、Node A は復帰後に期限を確かめれば、自分が権利を使える時間を過ぎたかどうかを判断できます。判断の材料は自分の時計でカウントした経過時間だけなので、管理側と連絡が取れない状態でも成立します。

ただし、保持者が期限を確認した直後に停止すると、復帰後に期限切れのまま書き込む場合があります。保存先は fencing token を使い、より大きな番号を受け取った後はこの書き込みを拒否します。

---

### 4 つの操作と状態遷移

操作は、取得・更新・返却・失効の 4 つです。権利を貸す長さを生存時間（TTL、Time To Live）と呼びます。4 つの操作が状態をどう動かすかは、以下の通りです。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
stateDiagram-v2
    [*] --> Granted: 取得（Grantor の期限 = レスポンス送信時刻 + 生存時間）
    Granted --> Granted: 期限内に更新（期限を延長）
    Granted --> Released: 明示的な返却
    Granted --> Expired: 更新が届かないまま期限を経過
    Released --> [*]
    Expired --> [*]: 権利は誰のものでもない状態に戻る
```

上記の図で `Released` に進むのは、仕事が終わった Holder が期限を待たずに自分から返した場合です。一方で、返却も更新も届かないまま期限を過ぎると、誰の操作も無しに `Expired` に進みます。Lease の特徴はこの経路にあります。

Holder と Grantor がカウントするのは経過時間だけで、絶対時刻は見ません。Holder はリクエストを送った時刻からカウントし、Grantor はレスポンスを返した時刻からカウントします。両者の時計が同じ速さで進むなら、リクエスト送信からレスポンス送信までの分だけ Holder の期限が先に来るため、Holder が権利を手放してから Grantor が次の相手に貸すまでに空白ができます。

---

### 時計に置く前提

Lease の安全性（同じ時点に権利を持つ者が 2 人にならないこと）は、貸す側と借りる側の時計が同じ時刻を指していることには依存しません。依存するのは、両者の時計が進む速さのずれに上限があることです。

ずれはゼロではないので、実装では起点をずらすだけでなく、上限までのずれをマージンとして見込みます。例えば、Holder は自分の求めた期限よりさらに早く権利を手放し、Grantor はさらに遅く次の相手に貸します。空白の時間を広く取るほど安全側に倒れ、その分だけ切り替えが遅くなります。

以下は、前節の起点のずれとこのマージンを 1 回の貸し出しの時間軸に並べた図です。

{{< figure src="images/lease_margin.svg" alt="上段の Grantor は、Holder のリクエストを受けてレスポンスを返した時点から黄土色の帯で貸し、期限の後に点線のマージンを置いてから次に貸す。下段の Holder は、リクエストを送った時点から期限をカウントし、取得成功のレスポンスを受け取ってから青い帯の間だけ権利を使い、期限より点線のマージンの分だけ早く手放す。手放してから次に貸すまでの灰色の区間が空白" caption="起点のずれとマージンで生まれる、次に貸すまでの空白（時間の幅は説明用）" align="center" >}}

---

### fencing token

Lease は時計の仮定に加えて、Holder が保護対象を操作する時点で Lease がまだ有効であることにも頼っています。Holder が期限を確認した直後に GC で止まると、復帰後には期限を過ぎていても操作を続ける場合があります。

分散 DB（データベース）の [HBase](https://hbase.apache.org/) では、各サーバーが [ZooKeeper](https://zookeeper.apache.org/doc/current/developer/programmers-guide/sessions)（Grantor に当たる協調サービス）とセッションという Lease を結び、管理役の master はセッションが切れたサーバーを故障とみなして担当を別のサーバーへ移します。

[HBASE-7504](https://issues.apache.org/jira/browse/HBASE-7504) では、どのサーバーがどのデータを持つかを調べる時の起点になる [-ROOT- テーブル](https://svn.apache.org/repos/asf/hbase/hbase.apache.org/trunk/0.94/book/arch.catalog.html)の担当サーバーが GC で約 229 秒止まり、その間にセッションが失効しました。

ところが、移す前に master が確認すると、GC から戻ったこのサーバーは「まだ担当している」と応えたので、master は移すのをやめました。直後にこのサーバーは故障扱いを知って自ら停止し、-ROOT- は master を再起動するまで誰も担当しない状態になりました。

止まっていたサーバーは、Lease が切れたことを知らないまま古い権利で応えていたわけです。時計の進む速さがずれていなくても起きるため、時計の仮定を強めても防げません。[修正](https://github.com/apache/hbase/commit/f26e14a1b1e2ef51e8bca9132d98ccd29270ec19)後の master は、故障扱いにしたサーバーからのこのレスポンスを採用しません。

<br>

古い権利からのレスポンスを受け手が捨てる、という同じ考え方を番号で実現するのが [fencing token](https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html) です。fencing token は権利を貸すたびに大きくなる番号で、Grantor が権利と一緒に渡します。番号は減らないため、保護対象は比較だけで、受け取り済みの番号より小さい番号が付いた操作を拒否できます。以下は、失効に気付かない Holder の書き込みを拒否する流れです。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant A as Node A（token 33）
    participant G as Grantor
    participant B as Node B（token 34）
    participant S as ストレージ
    A->>S: 書き込み（token 33）
    Note over S: 受け付け（33 は最新）
    Note over A: 長時間停止し、権利が失効
    G->>B: 新しい権利（token 34）
    B->>S: 書き込み（token 34）
    Note over S: 受け付け、最新を 34 に更新
    A->>S: 書き込み（token 33）
    Note over S: 33 は 34 より小さいので拒否
```

上記の図で、ストレージは権利の期限を知らず、番号の大小だけで判断しています。Lease は権利を次の保持者へ渡す時期を決め、fencing token は、保存先がより大きな番号を受け取った後に古い保持者から届いた操作を拒否します。

---

### 古い書き込みの再現

停止していた A が復帰した時、保存先が token を調べなければ何が起きるでしょうか。[再現コード](lab/run.py)では、先ほどの図と同じ順序で SQLite に書き込みます。A の token は 33、次の保持者 B は 34 とし、B の書き込み後に A の遅れたリクエストを届けます。時計や GC の待ち時間は再現せず、問題になる到着順を固定します。

以下が `run.py` の全体です。

```python
"""Replay delayed writes; this is not a lease grantor implementation."""

import sqlite3


def replay(fenced):
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE resource (id INTEGER PRIMARY KEY, value TEXT, token INTEGER)")
        db.execute("INSERT INTO resource VALUES (1, 'initial', 0)")
        for token, value in [(33, "A:first"), (34, "B:new"), (33, "A:delayed")]:
            sql = "UPDATE resource SET value = ?, token = ? WHERE id = 1"
            if fenced:
                sql += " AND token <= ?"
            args = (value, token, token) if fenced else (value, token)
            accepted = db.execute(sql, args).rowcount == 1
            print(f"token={token} value={value} {'ACCEPT' if accepted else 'REJECT'}")
        value, token = db.execute("SELECT value, token FROM resource").fetchone()
        print(f"final={value} token={token}")
        assert value == ("B:new" if fenced else "A:delayed")


for fenced in (False, True):
    print(f"[fencing={'on' if fenced else 'off'}]")
    replay(fenced)
```

```sh
python3 lab/run.py
```

[実行結果](lab/output.txt)は次の通りです。

```text
[fencing=off]
token=33 value=A:first ACCEPT
token=34 value=B:new ACCEPT
token=33 value=A:delayed ACCEPT
final=A:delayed token=33
[fencing=on]
token=33 value=A:first ACCEPT
token=34 value=B:new ACCEPT
token=33 value=A:delayed REJECT
final=B:new token=34
```

| 保存先の処理 | 最後に残った値 |
|---|---|
| token を比較しない | 古い A の `A:delayed` |
| token を比較する | 新しい B の `B:new` |

違いを生むのは保存先の更新条件 `token <= ?` で、左辺は保存済みの token、右辺はリクエストの token です。同じ保持者による複数回の書き込みを許しつつ、保存済みの番号より小さいリクエストを拒否します。

```sql
UPDATE resource SET value = ?, token = ?
WHERE id = 1 AND token <= ?;
```

番号の比較と値の更新は、1 つの SQL 文で実行します。アプリで番号を読んでから無条件で更新すると、間に別の書き込みが入り得ます。この保存先の検査が、[fencing token で遅れたリクエストを拒否する仕組み](https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html)に相当します。

ここで拒否できるのは、保存先がすでに 34 を受け取った後の 33 です。Lease の期限が切れただけでは、保存先の番号は変わりません。実際のシステムでは、Grantor が再起動しても番号を巻き戻さず発行する仕組みと、すべての書き込みがこの検査を通る設計も必要です。

---

### 実装の例

分散 KVS（Key-Value Store、キーと値を複数ノードで保持する DB）の [etcd](https://etcd.io/docs/v3.5/learning/api/) が lease を API として持っています。生存時間を指定して lease を作り（実際の長さはサーバーが決める）、キーをその lease に紐付けると、更新が途絶えた後にそれらのキーがまとめて削除されます。更新は `LeaseKeepAlive`、明示的な返却は `LeaseRevoke` です。

リーダーの座を表すキーを lease に紐付けておけば、保持者が停止した後にキーが消え、次の候補が取得できるようになります。

Google の分散ロックサービス [Chubby](https://research.google/pubs/pub27897/) も同じ考え方を実装しています。Chubby はクライアントとの間でセッションを維持し、期限が切れたセッションのロックを解放します。fencing token に当たるものとして、ロックの世代番号を含む sequencer も渡し、受け取ったサーバーが検査します。

検査できないサーバー向けには、障害で空いたロックを一定時間ほかに渡さない lock-delay で、遅れた書き込みが次の保持者が行う処理と重なる可能性を下げます。

---

### 利点

- 保持者が停止しても、時間の経過だけで権利が戻る
- 管理者の介入も、他ノードによる強制解除も必要ない
- Grantor と連絡が取れなくても、借りた側が自分で権利の使用をやめる時点を判断できる
- Grantor は取得・更新時に記録した期限を過ぎれば、保持者に問い合わせずに権利を回収できる

---

### 欠点

Lease は、権利の回収を相手の返却ではなく時間の経過に任せます。そのため、待ち時間と時計に関わる次の制約を抱えます。

- 保持者が明らかに停止していても、期限が来るまで次の担当者は権利を取得できない
- 時計の進む速さのずれに上限があることと、操作の時点で Lease が有効であることの 2 つの仮定に頼る
- 期限を長くすると復旧が遅れ、短くすると更新の通信が増える
- 更新の通信と実際の仕事は別なので、仕事が止まっている Holder でも、更新さえ続けば権利を持ち続ける
- Grantor 自身が停止すると権利の記録ごと失われるため、実装では Grantor を複数ノードで複製する（etcd は Raft で記録を揃える）。複製しても、交代した Grantor は前の Grantor が貸した期限を正確に知らず、長めに推定し直す必要がある

---

### 適さないケース

- 障害から数十ミリ秒で切り替えたい場面。期限を詰めると一時的な遅延で失効する
- 保護対象が番号を検査できず、時計の仮定も置けない場合。二重書き込みを防げない
- 権利の受け渡しが稀で、人手による切り替えで足りるシステム
