---
title: "LSM-Tree - 上書きせずに追記するインデックスとコンパクション"
date: 2026-11-10
draft: false
series: ["技術ノート", "Database Systems"]
tags: ["database-systems", "index", "storage-engine"]
weight: 12
wrapTables: true
topics: ["Storage Engine"]
cardImage: "images/lsm-tree_space_timeline.svg"
---

LSM-Tree（Log-Structured Merge-Tree）は、更新をメモリに貯めてから、キーの順に並べたファイルとしてディスクにまとめて書くインデックスです。ディスクに書いたキーを更新すると、新しいバージョンは次に書くファイルに入り、古いバージョンは後から実行するコンパクション（compaction）で捨てます。

キーと値を保存する組み込みの KVS（Key-Value Store）である [RocksDB](https://rocksdb.org/) や [LevelDB](https://github.com/google/leveldb)、分散 DB（データベース）の [Apache Cassandra](https://cassandra.apache.org/) が、この考え方でデータを保存しています。

上書きしない設計なので、直感に反する現象が起きます。例えば、本記事の実験では、1 万件のキーに削除を指示すると、保存している件数が約 1 万件増えました。書き込みが速いはずの DB が、ある時点から書き込みを絞り、最後には止めることもあります。どちらも、コンパクションの作業を後回しにしていることから起きます。

[B-Tree](/notes/database-systems/b-tree/) との違いは、更新したキーをどこに書くかです。以下は、同じキーを更新する時の 2 つの書き方です。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","clusterBkg":"#f7f9fa","clusterBorder":"#9cabb5"}}}%%
flowchart LR
    subgraph LSM["LSM-Tree：新しいバージョンを追記する"]
        direction TB
        L1["key=42 を更新"] --> L2["メモリに貯める"] --> L3["新しいファイルに<br/>まとめて書く<br/>（古いバージョンも残る）"]
    end
    subgraph BT["B-Tree：ページを上書きする"]
        direction TB
        B1["key=42 を更新"] --> B2["key=42 を含む<br/>ページを探す"] --> B3["そのページを<br/>書き換える"]
    end
    LSM ~~~ BT
```

LSM-Tree は更新のたびにディスク上で書く位置を探さず、どのバージョンが新しいかは読む時とコンパクションの時に判断します。

<br>

本記事では、1 台のサーバーで動く LSM-Tree を例に、次の疑問に答えます。

- 更新・削除をどこに書き、読む時に最新の値をどう見つけるのか。
- size-tiered と leveled の 2 つのコンパクションは何が違うのか。
- 書き込み・読み取り・容量の増幅は、コンパクションのやり方でどう変わるのか。
- コンパクションが遅れると、なぜ書き込みが止まるのか。
- B-Tree とどう使い分けるのか。

トランザクションと並行制御、[複数のサーバーへの複製](/notes/distributed-systems/leader-and-followers/)は、本記事では扱いません。

---

### LSM-Tree が必要な理由

B-Tree の更新は、該当するキーを含むページを探し、そのページを書き換える処理です。キーがランダムに届くと、書き換えるページもランダムな位置に散らばります。HDD ではヘッドの移動が、SSD でも小さな書き換えが積み重なります。

LSM-Tree を示した [O'Neil 氏らの論文（1996 年）](https://www.cs.umb.edu/~poneil/lsmtree.pdf)は、取引の履歴表のように挿入が絶えず続く表を題材にしています。論文の推定では、こうした表に B-Tree のインデックスをリアルタイムに保つと、取引 1 件あたりの I/O コストが実質的に 2 倍になります。

なお、論文の LSM-Tree はメモリ上の木 C0 とディスク上の木 C1 を少しずつ併合（rolling merge）する形で、本記事で説明する Memtable・SSTable・flush の形は Bigtable や LevelDB の系統です。

そこで LSM-Tree は、インデックスの変更を後回しにして束ねます。メモリに貯めた変更をキーの順に並べ、大きな塊としてディスクに順に書くので、書く位置を 1 件ごとに探しません。その代わりに、同じキーの新旧のバージョンがディスク上に複数並び、読む処理とコンパクションの処理が増えます。

---

### 書き込みの経路

LSM-Tree の書き込みは、ログへの追記とメモリ上の表への挿入で完了し、メモリ上の表をディスク上のファイルに書き出すのを待ちません。メモリ上で更新を受け取る表を Memtable と呼び、RocksDB では [Memtable でデフォルトの実装はスキップリスト](https://github.com/facebook/rocksdb/wiki/MemTable)です。スキップリストは、キーの順を保ったまま挿入と探索ができるデータ構造です。

メモリの内容は停止で消えます。そこで多くの実装は、Memtable に入れる前に同じ更新を [WAL（Write-Ahead Log、ログ先行書き込み）](/notes/distributed-systems/write-ahead-log/)に追記し、停止後はログから Memtable を作り直します。

ディスクに書き出すファイルは、キーの順に並び、書いた後は変更しない SSTable です。SSTable という名前は Google の分散ストレージである [Bigtable の論文](https://research.google/pubs/pub27898/)で使われ、Sorted String Table の略として広く呼ばれます。更新を受け取ってから SSTable になるまでの流れは以下の通りです。

{{< note-steps border="slate" divider="slate" caption="SSTable は一度書いたら変更しません。更新は flush の時にまとめて新しい SSTable に書きます。" >}}
- title: WAL に追記
  body: 停止後に Memtable を作り直せるよう、更新をログの末尾に足します。
- title: Memtable に挿入
  body: キーの順に並ぶメモリ上の表に入れます。後述の Python 実装では、同じキーは上書きします。
- title: 読み取り専用に切り替え
  body: 満杯になった Memtable を immutable（変更不可）にし、新しい Memtable で受け付けを続けます。
- title: SSTable に flush
  body: immutable Memtable をキーの順に書き出し、この例では最上段のレベル（L0）に置きます。flush が済んだ更新は、復旧時に WAL から読み直す必要がなくなります。
{{< /note-steps >}}

満杯の目安は、LevelDB では[ログが約 4MB に達した時](https://github.com/google/leveldb/blob/main/doc/impl.md)、RocksDB では `write_buffer_size`（[options.h](https://github.com/facebook/rocksdb/blob/main/include/rocksdb/options.h) でデフォルト 64MB）に達した時に切り替えます。flush は裏のスレッドで実行するので、通常は書き込みの応答を待たせません。

---

### 読み取りの経路

LSM-Tree では、同じキーのバージョンがいくつもの場所にあるので、更新中の Memtable、flush 待ちの Memtable、SSTable の順に探します。この例では flush 待ちの Memtable は新しい順に、SSTable は L0 から順に各レベルを調べます。各レベルでも新しいバージョンから先に探すので、最初に見つかった値か削除の印で探索を終えます。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b"}}}%%
flowchart LR
    M["更新中、次に flush 待ちの<br/>Memtable を探す"] -->|"見つからない"| N{"候補の SSTable は<br/>残っているか"}
    N -->|"ある"| F["次の SSTable の<br/>Bloom filter"]
    F -->|"有るかも"| S["SSTable 内を探す<br/>（実験では二分探索）"]
    F -->|"確実にない"| N
    S -->|"見つからない"| N
    M -->|"見つかった"| V{"削除の印か"}
    S -->|"見つかった"| V
    V -->|"いいえ"| R["値を返す"]
    V -->|"はい"| E["ないと返す"]
    N -->|"ない"| E
```

上記の図で、SSTable の中を探す前に確認している Bloom filter は、「このキーは確実にない」か「有るかもしれない」かを答える小さなビット列です。SSTable ごとに 1 つ持たせ、「確実にない」なら、その SSTable は中を読まずにスキップします。

[RocksDB の Bloom filter](https://github.com/facebook/rocksdb/wiki/RocksDB-Bloom-Filter) では、キー 1 件あたり約 10 bit で、SSTable に無いキーを問い合わせた時に誤って「有るかもしれない」と答える割合（偽陽性率）が約 1% です。

しかし、キー全体で作った Bloom filter は、キー 1 つを指定した読み取りでしか SSTable をスキップできません。RocksDB には、キーの先頭部分で作る [prefix Bloom filter](https://github.com/facebook/rocksdb/wiki/Prefix-Seek) もあり、先頭が揃った範囲の検索に限って SSTable をスキップできます。

例えば、`user100` から `user199` までのような範囲を読む時、キー全体で作った Bloom filter では SSTable をスキップできないので、範囲に掛かる全ての SSTable を開き、キーの順に突き合わせながら最新のバージョンを選びます。SSTable の数が増えるほど、範囲の読み取りは重くなります。

---

### 削除と tombstone

LSM-Tree の削除は、「このキーは削除した」という印の追記です。この印を tombstone（墓石）と呼びます。古い SSTable にある値は書き換えられないので、印で隠すしかありません。O'Neil 氏らの論文では delete node entry と呼ばれます。

そのため、削除しても保存している件数は減らず、印の分だけ増えます。古い値は印と同じコンパクションに入った時に捨てられますが、印は残る場合があります。

LevelDB の実装メモには、[コンパクションは上書きされた値を捨て、tombstone は、より古いレベルに同じキーの範囲を持つファイルが無い時だけ捨てる](https://github.com/google/leveldb/blob/main/doc/impl.md)とあります。古い値がどこかに残っているうちに印を捨てると、削除したはずの値が読めるようになるからです。

---

### コンパクションの 2 つのやり方

コンパクションは、複数の SSTable を読んで 1 つの並びに併合し、古いバージョンと不要な tombstone を捨てて書き直す処理です。キーの順に並んだ 1 本の並びを sorted run と呼びます。どの SSTable をいつ併合するかで、大きく 2 つのやり方に分かれます。

- size-tiered: 大きさが近い sorted run が一定数揃ったら、まとめて 1 本にする。[Cassandra の size-tiered（STCS）](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/stcs.html) はデフォルトで 4 本
- leveled: レベルごとに上限の大きさを決め、L1 以降の各レベルを重なりの無い 1 本の sorted run に保つ。上限を超えたら、溢れた分を次のレベルの重なる範囲と併合する

2 つのやり方で、ディスク上の並びは以下のようになります。横軸はキーの範囲で、1 区画が SSTable、1 行が 1 本の sorted run です。

{{< figure src="images/lsm-tree_compaction_shapes.svg" alt="size-tiered と leveled のディスク上の並び。size-tiered は全てのキー範囲に掛かる sorted run が tier ごとに複数本並ぶ。leveled は L0 だけが範囲の重なるファイルを持ち、L1 と L2 はそれぞれ範囲で分割された 1 本の sorted run になる" caption="size-tiered と leveled のディスク上の sorted run" align="center" >}}

size-tiered は、同じキーのバージョンが複数の sorted run に散らばったまま残ります。読む時に確認する本数が多く、容量も多く使います。leveled は L1 以降の各レベルで、1 つのキーを探す SSTable が最大 1 本なので、読む本数と容量は抑えられます。しかし、上のレベルから 1 本降ろすたびに次のレベルの重なる部分を書き直すため、同じデータを何度も書きます。

[LevelDB](https://github.com/google/leveldb/blob/main/doc/impl.md) は leveled で、L1 の上限を 10MB、L2 を 100MB と 10 倍ずつ大きくします。RocksDB は [Compaction の wiki](https://github.com/facebook/rocksdb/wiki/Compaction) で、size-tiered に当たる方式を Universal と呼びます。デフォルトの Level は、小さいレベル（L0）を tiered、大きいレベルを leveled にした混合の方式です。

---

### 3 つの増幅

コンパクションのやり方で変わるコストは、3 種類の増幅で比べます。[RocksDB のチューニングガイド](https://github.com/facebook/rocksdb/wiki/RocksDB-Tuning-Guide)の定義は以下の通りです。

| 増幅 | 定義 | 主に増やす要因 |
|---|---|---|
| Write Amplification | ストレージに書いたバイト数 ÷ DB に書いたバイト数 | コンパクションで同じデータを書き直す回数 |
| Read Amplification | 1 回のクエリで読むディスクの回数 | 確認する sorted run の本数 |
| Space Amplification | ディスク上のファイルの大きさ ÷ データの大きさ | 残っている古いバージョンと tombstone |

前節の通り、leveled は読む本数と容量を抑える代わりに同じデータを何度も書き、size-tiered はその逆です。3 つを同時に小さくすることは難しいと考えられます。

この関係は、[Athanassoulis 氏らの論文（EDBT 2016）](https://openproceedings.org/2016/conf/edbt/paper-12.pdf)でインデックス全般の性質として整理され、RUM 予想と名付けられました。

R・U・M は読み取り（Read）、更新（Update）、メモリ・記憶領域（Memory）の頭文字で、論文は RUM 予想を「Read, Update, Memory – Optimize Two at the Expense of the Third」（2 つを最適化すると、残りの 1 つが犠牲になる）とまとめています。証明された定理ではなく、予想です。

---

### 最小の LSM-Tree で計測する

Python 標準ライブラリだけで書いた[最小の LSM-Tree](lab/lsm.py) で、3 つの増幅がコンパクションのやり方でどう変わるかを計測します。以下は、書き込みとコンパクションを抜き出したコードです。読み取りの経路と同じ順で探す `get`、Bloom filter（キー 1 件あたり 10 bit）、SSTable のクラスは `lab/lsm.py` の全体にあります。

```python
TOMBSTONE = None       # a delete is stored as this marker
MEMTABLE_LIMIT = 1000  # entries per flush
FANIN = 4              # tiered: runs merged at once / leveled: L0 files before compaction
RATIO = 10             # leveled: each level holds 10 times more than the previous one

class LSM:
    def __init__(self, style):
        self.style = style        # "leveled", "tiered" or "none"
        self.memtable = {}
        self.levels = [[]]        # levels[i] = SSTables, newest first
        self.user_writes = 0      # entries written by the user
        self.disk_writes = 0      # entries written by flush and compaction

    def put(self, key, value):
        self.user_writes += 1
        self.memtable[key] = value
        if len(self.memtable) >= MEMTABLE_LIMIT:
            self.flush()

    def delete(self, key):
        self.put(key, TOMBSTONE)  # deleting is appending a marker

    def flush(self):
        self.levels[0].insert(0, self._write(self.memtable.items()))
        self.memtable = {}
        self.compact()

    def _write(self, items):
        self.disk_writes += len(items)
        return SSTable(sorted(items))

    def _merge(self, runs, bottom):
        merged = {}
        for run in reversed(runs):  # oldest first, newer values overwrite
            merged.update(zip(run.keys, run.values))
        if bottom:  # nothing older remains below, so markers can go
            merged = {k: v for k, v in merged.items() if v is not TOMBSTONE}
        return self._write(merged.items())

    def _target(self, level):
        if self.style == "tiered" or level == 0:
            return len(self.levels[level]) >= FANIN
        size = sum(len(r.keys) for r in self.levels[level])
        return size > MEMTABLE_LIMIT * RATIO ** level

    def compact(self):
        if self.style == "none":
            return
        level = 0
        while level < len(self.levels):
            if not self._target(level):
                level += 1
                continue
            if level + 1 == len(self.levels):
                self.levels.append([])
            bottom = not any(self.levels[level + 2:])
            if self.style == "tiered":  # merge runs of one tier, push down
                bottom = bottom and not self.levels[level + 1]
                out = self._merge(self.levels[level], bottom)
                self.levels[level + 1].insert(0, out)
            else:                       # merge into the single run below
                runs = self.levels[level] + self.levels[level + 1]
                self.levels[level + 1] = [self._merge(runs, bottom)]
            self.levels[level] = []
```

`none` はコンパクションを一切実行しない設定で、コンパクションが追い付かない状態の極端な例です。負荷は 3 つとも同じで、2 万種類のキーにランダムに 10 万回 `put` した後、半分の 1 万キーを `delete` します。最後に、ランダムなキーを 2 万回 `get` します。

このコードでは SSTable をメモリ上に置き、量をバイトではなく件数でカウントし、WAL への追記は含めません。各操作の WAL への追記を 1 件とカウントすれば、書き込みの増幅は 1 増えます。また、レベルを丸ごと書き直しており、レベル内から一部のファイルだけを選んで併合する LevelDB や RocksDB より単純です。

```sh
$ python3 lab/lsm.py
style   write visited read space(load) space(end) runs stored  live full
leveled  3.70    4.05 1.00        1.05       3.05    5  30333  9932  9932
tiered   2.64    4.96 1.01        2.15       5.27    8  52387  9932  9932
none     0.97   17.05 1.10        4.88      10.77  107 107000  9932  9932
```

出力の列と 3 つの増幅の対応は以下の通りです。

| 列 | 意味 |
|---|---|
| write | SSTable に書いた件数 ÷ ユーザーが書いた件数（Write Amplification） |
| visited | `get` 1 回で Bloom filter を確認した SSTable の平均本数 |
| read | `get` 1 回で Bloom filter を通過して中を読んだ SSTable の平均本数 |
| space(load) / space(end) | 保存件数 ÷ 生きているキーの数（Space Amplification）。左は `put` の終わり、右は `delete` の終わり |
| full | 残っていた Memtable を flush し、全ての SSTable を 1 本に併合した後の件数 |

以下の図で、容量の増幅は `delete` を終えた時の値です。

{{< figure src="images/lsm-tree_amplification.svg" alt="3 つの横棒グラフ。書き込みの増幅は leveled 3.70、size-tiered 2.64、コンパクションなし 0.97。get 1 回で確認する SSTable は 4.05、4.96、17.05 本。削除後の容量の増幅は 3.05、5.27、10.77" caption="件数で比べた書き込みと容量の増幅、get 1 回で確認した SSTable の本数" align="center" >}}

書き込みの増幅は leveled が最も大きく、容量の増幅は size-tiered が leveled の約 1.7 倍です。[Compaction の wiki](https://github.com/facebook/rocksdb/wiki/Compaction) にも、書き込みの増幅は通常 leveled の方が tiered より悪いとあります。

[チューニングガイド](https://github.com/facebook/rocksdb/wiki/RocksDB-Tuning-Guide)の 500GB・5 レベルの例では、leveled の書き込みの増幅が約 33 です。この実験の leveled は L2 までしか育たず、ガイドの例とは規模が違います。`none` の書き込みが 1 を下回るのは、Memtable 上で上書きされた分と、最後に Memtable に残った分をディスクに書いていないからです。

Bloom filter を通すと、中まで読む SSTable は 3 つとも 1 本前後です。しかし `none` は `get` 1 回ごとに平均 17 本の Bloom filter を確認し、偽陽性の分だけ無駄な読み出しも増えています。

下記の図は、保存している件数（entries in SSTables、実線）と生きているキーの数（Live keys、破線）の推移です。

{{< figure src="images/lsm-tree_space_timeline.svg" alt="操作回数に対する、SSTable に残る件数と生きているキーの数。10 万回の put の後で削除を始めると、生きているキーは 2 万から 1 万に減るが、SSTable に残る件数は leveled で約 2 万から 3 万に、size-tiered で約 4.2 万から 5.2 万に増える" caption="保存している件数と、生きているキーの数の推移" align="center" >}}

上記の図の右端では、生きているキーが 1 万件に減ったのに、leveled の保存件数は約 3 万件まで増えています。最下段に削除前の約 2 万件（うち約 1 万件は削除済みキーの古い値）が残り、その上に約 1 万件の tombstone が積まれたからです。

全てを 1 本に併合すると、`full` の列の通り 9,932 件まで減ります。この実験では削除したキーの古い値が最下段にあるので、それを捨てられるのはコンパクションが最下段まで届いた時です。

---

### コンパクションが遅れた時

コンパクションは flush と同じく裏のスレッドで動きます。書き込みの量がコンパクションの処理能力を上回ると、コンパクションされない SSTable が L0 に溜まっていきます。L0 の SSTable は互いにキーの範囲が重なり得るので、読む時は 1 本ずつ確認するしかありません。下記の図は、コンパクションを止めた `none`（図の No compaction）と、他の 2 つのやり方で SSTable の本数がどう推移したかを示します。

{{< figure src="images/lsm-tree_runs_timeline.svg" alt="put と delete の回数に対する、全レベルを合わせた SSTable の本数。コンパクションを行わないと flush のたびに 1 本ずつ増え、11 万回の操作で 107 本になる。leveled と size-tiered は 10 本未満で上下を繰り返す" caption="コンパクションのやり方ごとの SSTable の本数" align="center" >}}

`none` の本数は flush の回数に比例して増えます。前節の通り、`get` 1 回で確認する SSTable は leveled と size-tiered が 4〜5 本、`none` が 17 本で、容量の増幅は 10 倍を超えました。このまま書き込みを受け付け続けると、読み取りは遅くなり続け、ディスクも溢れます。

そこで RocksDB は、溜まった量に応じて[書き込みの速度を落とし](/notes/distributed-systems/backpressure/)（slowdown）、それでも追い付かなければ止めます（stop）。仕組みは [Write Stalls の wiki](https://github.com/facebook/rocksdb/wiki/Write-Stalls) にあります。発動の条件は以下の通りで、デフォルト値は RocksDB の [advanced_options.h](https://github.com/facebook/rocksdb/blob/main/include/rocksdb/advanced_options.h) にある値です。

| 溜まるもの | 速度を落とす条件 | 書き込みを止める条件 |
|---|---|---|
| L0 の SSTable の本数 | `level0_slowdown_writes_trigger`（デフォルト 20） | `level0_stop_writes_trigger`（デフォルト 36） |
| コンパクション待ちと推定したバイト数 | `soft_pending_compaction_bytes_limit`（デフォルト 64GB） | `hard_pending_compaction_bytes_limit`（デフォルト 256GB） |
| flush 待ちの Memtable | `max_write_buffer_number` が 3 より大きい時、待ちが `max_write_buffer_number - 1` に達した時 | 待ちが `max_write_buffer_number`（デフォルト 2）に達した時 |

速度を落とす間は、書き込みが `delayed_write_rate` の速度に制限されます。[options.h](https://github.com/facebook/rocksdb/blob/main/include/rocksdb/options.h) ではデフォルトが 0 で、レート制限の設定が無ければ毎秒 16MB を使います。L0 のコンパクションを始める本数 `level0_file_num_compaction_trigger` も options.h にあり、デフォルトは 4 本です。

LSM-Tree の書き込みが速いのは、コンパクションの作業を後回しにしているからです。後回しにできる量には上限があり、上限に達すると書き込みがコンパクションを待ちます。

---

### 利点

- ディスク上で書く位置を探さずに Memtable に入れるので、ランダムなキーの書き込みでも応答が速い
- ディスクには大きな塊を順に書くので、小さなランダム書き込みが減る
- SSTable を書き換えないので、ファイルの複製を取りやすい（RocksDB の [Checkpoint](https://github.com/facebook/rocksdb/wiki/Checkpoints) はハードリンクを使える）
- コンパクションのやり方を変えるだけで、書き込み・読み取り・容量のどれを優先するかを選べる

---

### 欠点

LSM-Tree には、次の制約があります。

- 1 つのキーを読む時に、複数の SSTable を確認する場合がある
- 範囲の読み取りではキー全体で作った Bloom filter で SSTable をスキップできず、範囲に掛かる全ての sorted run を突き合わせる
- 削除しても、古い値と tombstone を捨てるコンパクションが済むまで容量が減らない
- コンパクションの I/O が通常の読み書きと競合し、追い付かなければ書き込みが絞られる

---

### LSM-Tree の効果が小さくなりやすいケース

- 書き込みが少なく、1 件を指定する読み取りが大部分を占める場合
- 範囲の読み取りが中心で、応答時間のばらつきを小さく保つ必要がある場合
- 削除と挿入を短い間隔で繰り返し、tombstone が溜まり続ける場合

書き込みが少ないなら、B-Tree の方が素直です。[B-Tree](/notes/database-systems/b-tree/) なら、根から葉まで数ページを降りれば値に届きます。LSM-Tree は Bloom filter で読む SSTable を絞れても、各レベルを確認する処理が残ります。

範囲の読み取りが中心の場合は、平均の速さより、コンパクションの I/O が重なった時の遅れが問題になります。大きなコンパクションの I/O は、範囲の読み取りとディスクを奪い合います。どちらが有利かは、書き込みの比率、キーの分布、ストレージの性能で変わります。なお、大量のレコードを集計する分析が中心なら、列ごとに保存する [Columnar Storage](/notes/database-systems/columnar-storage/) の方が向く場合があります。

削除と挿入の繰り返しで典型的なのは、先頭から順に取り出して消すキューのような使い方です。消したキーの tombstone はコンパクションで捨てられるまで残るので、先頭を範囲で読むたびに、既に消した分の印をスキップすることになります。
