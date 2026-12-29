---
title: "B-Tree - ページ単位の入出力に合わせたインデックスの木"
date: 2026-08-10
draft: false
series: ["技術ノート", "Database Systems"]
tags: ["database-systems", "index"]
weight: 1
topics: ["Storage Engine"]
---

B-Tree は、1 つのノードに数百件のキーを並べることで、木の段数を数段に抑えた探索木です。ノードとは木を構成する 1 つの箱を指します。この構造が最もよく使われるのは、RDB（リレーショナルデータベース）のインデックスの実装です。`CREATE INDEX` で作る一般的なインデックスも、主キーや[一意制約](../unique-constraint/)を支えるインデックスも、多くは B-Tree 系の構造です。

1 つのノードから伸びる枝の本数を分岐数（fanout）と呼びます。分岐数を増やすと、キーが 1 億件あっても根から葉まで数段しか降りずに済みます。

{{< figure src="images/b-tree_levels_by_fanout.svg" alt="インデックスのキー件数と、根から葉までの段数の関係。キー 1 億件を収める最小段数は、分岐数 2 の二分探索木で 27 段。葉 1 枚に分岐数と同じ件数を入れられる場合、分岐数 100 なら 4 段、分岐数 500 なら 3 段以内" caption="分岐数ごとの、キー件数と根から葉までの段数（概算）" align="center" >}}

上記の図の縦軸（Levels from root to leaf）は、根から葉まで通過するノードの個数です。凡例の Fanout は分岐数です。

段数が少ないことに加えて、キーが大小の順に並んでいるため、`WHERE user_id = 42` のような等値の絞り込み、`WHERE created_at BETWEEN ... AND ...` のような範囲の絞り込み、`ORDER BY created_at` のような並べ替えの多くは、この構造の上で効率よく処理されます。

ただし、全ての DB の全てのインデックスが B-Tree だという意味ではありません。ハッシュインデックスや全文検索用のインデックスなど別系統の構造を持つ DBMS（Database Management System）もあり、同じ DBMS の中でも用途で使い分けられます。

<br>

本記事では、1 台の DB が 1 本のインデックスを引く場合を例に、B-Tree 系のインデックスがなぜ DB にとって都合の良い構造なのかを説明します。扱う疑問は次の通りです。

- インデックスはなぜ必要で、なぜ二分探索木では足りないのか。
- 数百件のキーを詰めたノードから、どうやって目的のキーに辿り着くのか。
- キーを挿入し続けても、なぜ全ての葉が同じ深さに揃うのか。
- 同じ 100 万件でも、挿入する順序でインデックスの大きさが変わるのはなぜか。
- B-Tree と、DB が実際に使う B+tree は何が違うのか。
- B-Tree インデックスの効果が小さくなるのは、どんな場合なのか。

複数の処理が同時に木を書き換える時の排他制御と、削除で空いたページの回収は、本記事では扱いません。

---

### 前提

DB は表やインデックスをページという固定長の単位で管理し、ストレージとバッファキャッシュ（メモリ上に置くページの控え）の間でもページ単位で扱います。DB の B-Tree 系インデックスでは、このページ 1 枚をそのまま 1 ノードとして構成する実装が一般的です。ノードをページに合わせるのは B-Tree というデータ構造そのものの定義ではなく、ページ単位の入出力に構造を寄せるための実装上の選択です。

以下は、1 つのノードとその下の段を示した図です。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart TB
    N["ノード 1 つ<br/>キー：30 ｜ 60 ｜ 90 ｜ … ｜ 4820"]
    C1["30 未満を<br/>受け持つノード"]
    C2["30 以上 60 未満を<br/>受け持つノード"]
    C3["…（枝は数百本）"]
    C4["4820 以上を<br/>受け持つノード"]
    N --> C1
    N --> C2
    N --> C3
    N --> C4
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

上記の図の一番上にある箱 1 個がノードです。中にはキーが小さい順に数百件並び、それぞれが区間の境目になります。この境目のキーを区切りキーと呼び、区切られた区間ごとに 1 つ下のノードへの枝が伸びます。

以降の図と説明は、値を葉に集めた B+tree という形で描きます。ここで言う値は、キーからレコードを見つけるための情報（レコードデータそのもの、またはレコードへの参照）です。B-Tree と B+tree の違いは「葉に値を集める B+tree」の節で扱います。

---

### インデックスが必要な理由

例えば、1,000 万件の注文が入った表から `user_id = 42` の注文だけを取り出すとします。ほかに使える手段が無ければ、DB は表の全てのレコードを読み、条件に合うかを 1 件ずつ確認します。読む量が表の大きさに比例するため、注文が積み上がるほど同じクエリの応答時間が伸びます。

インデックスは、この読み取りを必要なページだけに絞ります。ただし、インデックスもディスク上のデータ構造なので、インデックスを引くこと自体にも読み出しが発生します。条件に一致したレコードを表から集める場合は、そのレコードがあるページを読みます。B-Tree を使うと、一致するレコードがない表ページをスキップできます。

---

### 二分探索木で足りない理由

キーの順に並んだ探索木という点では、二分探索木も同じです。しかし、二分探索木をディスク上のインデックスに使うと、最悪の場合は木の段数と同じ回数だけページの読み出しが発生します。

DB がストレージとやり取りする単位はページなので、1 バイトだけ必要な場合もページ 1 枚をまるごと読み込みます。ページの大きさは DBMS で違い、MySQL の標準のストレージエンジンである InnoDB では[インデックスページの大きさがデフォルトで 16KB](https://dev.mysql.com/doc/refman/8.4/en/innodb-physical-structure.html) です。

二分探索木のノードはキー 1 個とポインタ 2 本しか持ちません。ポインタとは、別のページの位置を指す数バイトの値です。ノードをページに 1 個ずつ置くと、16KB を読んでも、比較できるキーは 1 個です。

そこで、1 ページに入るだけキーを詰め、1 回の読み出しで、数百本の枝から進む先を 1 本に絞ります。分岐数を `f`、インデックスに入っているキーの件数を `n` とすると、根から葉まで通過するノードの個数はおよそ `log(n) / log(f)` になります。この個数が、ここで言う段数です。最初の図で 27 段と 3 段を分けていたのは、この式の `f` です。

以下は、最初の図と同じ条件で、キー 1 億件のインデックスを根から最も深い葉までたどる時に通るページの枚数を分岐数 2 と 500 で比べた図です。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart LR
    subgraph BST["二分探索木：1 ページにキー 1 個"]
        direction TB
        B1["ページ 1<br/>比較 1 回"] --> B2["ページ 2<br/>比較 1 回"] --> B3["…"] --> B4["ページ 27<br/>比較 1 回"]
    end
    subgraph BT["B-Tree：1 ページにキー数百件"]
        direction TB
        T1["ページ 1<br/>数百本から 1 本を選ぶ"] --> T2["ページ 2<br/>数百本から 1 本を選ぶ"] --> T3["ページ 3<br/>葉"]
    end
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

`log(n) / log(f)` は、全てのノードが十分に埋まっていて、内部ノードの分岐数がどこでも一定だとみなした概算です。実際の段数は、キーの長さやページヘッダの大きさ、ページがどこまで埋まっているか、葉と内部ノードで 1 ページに入る件数が違うことなどで変わります。

比較の総回数で見れば、平衡な二分探索木も B-Tree もどちらも `log(n)` に比例します。差が付くのは、その比較がページをまたぐかどうかで、B-Tree では、ノード内で比較する間はページをまたぎません。

ここまでの段数は、木を降りる時に通るページの枚数です。毎回その枚数だけディスクから読むわけではありません。根は全ての探索が通り、上位の内部ページも多くの探索が通るため、アクセス頻度が高くバッファキャッシュに残りやすいからです。ストレージから実際に読む回数（物理 I/O）は、インデックスの大きさや割り当てられたメモリ量、アクセスの偏り方で変わります。

---

### ノードに詰め込むキーとポインタ

B-Tree の一番上にあるノードを根ノードと呼びます。子を持つのが内部ノード、子を持たないのが葉ノードです。実装の一例として、[PostgreSQL のドキュメント](https://www.postgresql.org/docs/current/btree.html)には、葉が表のレコードを指す項目を持ち、内部ノードが 1 つ下の段を指す項目を持つと説明されています。

同じ箇所には「Typically, over 99% of all pages are leaf pages.」（通常、全ページの 99% 超が葉ページになる）とあります。

前提の節の図に並んでいた 30 や 60 が区切りキーで、内部ノードに並び、下の段のどのページに進むかを分けます。例えば、区切りキーが 30 と 60 の 2 個なら、30 未満・30 以上 60 未満・60 以上の 3 つの区間に分かれ、ポインタが 3 本伸びます。探しているキーがどの区間に入るかを決めれば、次に読むページが 1 枚に定まります。

以下は、内部ノードと葉ノードが持つものを示した図です。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart TB
    subgraph UP["上の段：区切りキーとポインタ（道案内）"]
        R["根"]
        I1["内部"]
        I2["内部"]
    end
    subgraph LEAF["葉の段：キーと、レコードを見つけるための情報"]
        L1["葉"]
        L2["葉"]
        L3["葉"]
        L4["葉"]
    end
    R --> I1
    R --> I2
    I1 --> L1
    I1 --> L2
    I2 --> L3
    I2 --> L4
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

上記の図の葉に置く、レコードを見つけるための情報は実装で分かれます。例えば PostgreSQL の通常の B-tree インデックスは、表の本体（ヒープ）に置かれたレコードへの参照を葉に持ちます。InnoDB では、主キーの順にレコードを並べたクラスタ化インデックスの葉にレコードデータが入り、それ以外のカラムに張るセカンダリインデックスの葉には主キーの値が入ります。どの形でも、葉まで降りれば目的のレコードか、それを見つけるための情報が得られます。

1 ノードに何件入るかは、ページの大きさとキーの長さで決まります。例えば、ページを 8KB、1 件あたりキー 8 バイトとポインタ 8 バイトの合計 16 バイトとして単純に割ると、1 ノードにおよそ 500 件が入ります。実際にはページのヘッダや 1 件ごとの管理用の領域も必要になるため、入る件数はこれより少なくなります。

キーが長い文字列であれば件数はさらに減り、段数が増えやすくなります。カラムの型は、この件数と段数を通して探索の速さを左右します。

---

### 根から葉に降りる探索

探索は根から始まり、探すキーがどの区間に入るかを段ごとに 1 回ずつ判定しながら葉まで降ります。降りている間に木が書き換わらない限り、経路は 1 本に定まります。

例えば、キー 42 を探す経路は次の図のようになります。区切りキーが 150, 220 の内部ノードより下は省いています。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart TD
    R["根：100"]
    I1["内部ノード：30, 60"]
    I2["内部ノード：150, 220"]
    L1["葉：1〜29 を担当"]
    L2["葉：30, 42, 55<br/>レコードが葉にあればここで取得"]
    L3["葉：60〜99 を担当"]
    T[("表のレコード")]
    R -->|"42 は 100 未満"| I1
    R --> I2
    I1 --> L1
    I1 -->|"42 は 30 以上 60 未満"| L2
    I1 --> L3
    L2 -->|"葉の参照や主キーを使う場合"| T
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

上記の図では、インデックスのページを 3 枚たどって目的のキーに辿り着いています。葉から先で追加のページを読むかどうかは実装とクエリで変わり、葉にレコードデータがある場合はそこで読み取りが終わり、必要なカラムがインデックスだけで揃う場合も表を読まずに済むことがあります。

同じ形の探索は、範囲を指定したクエリにも使えます。`user_id` が 42 以上 90 以下という条件なら、42 以上で最初のキーがある葉まで 1 度降りて、そこから条件を外れるまでキーを順に読み進めます。次の葉への移り方は B+tree の節で扱います。

最初で触れたハッシュインデックスは、キーから計算した[ハッシュ値](/notes/blockchain-systems/hash-function/)で置き場所を決めます。木を降りずに置き場所が分かる代わりに、ハッシュ値はキーの大小関係を保たないので、42 以上 90 以下のような範囲の検索には使えません。

---

### 満杯のノードを分割しても葉の深さは揃う

キーを挿入していくと、いずれかの葉が満杯になります。B-Tree は、満杯になったノードを 2 つに分割して空きを作ります。

以下は、葉が 1 枚割れた時に親が何を受け取るのかを示した図です。分割に関係する枝だけを抜き出した図で、親はほかにも枝を持ちます。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart TB
    subgraph BEFORE["分割前：葉が満杯の状態でキー 48 が来る"]
        PB["親：60"]
        LB["葉：30, 42, 55"]
        LB2["葉：60〜99 を担当"]
        PB --> LB
        PB --> LB2
    end
    subgraph AFTER["分割後：満杯だった葉が 2 枚に分かれ、親に区切りキーが増える"]
        PA["親：48, 60"]
        LA1["葉：30, 42"]
        LA2["葉：48, 55"]
        LA3["葉：60〜99 を担当"]
        PA --> LA1
        PA --> LA2
        PA --> LA3
    end
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

上記の図では、元の葉にあった 30, 42, 55 と挿入する 48 を前半と後半に分けています。後半の 48 と 55 が新しい葉に入り、その新しい葉の先頭になる 48 が、親の区切りキーとしてコピーされます。60 以上の範囲を受け持つ隣の葉は、入っているキーがこの分割で変わりません。

境目の 48 が右側の葉にも残るのは、値を葉に集めた形だからです。値を内部ノードにも置く古典的な B-Tree では、境目のキーは上の段に移り、下からは取り除かれます。

親も満杯だった場合は、親も 2 枚に割り、2 枚の境目になるキーをさらに上の段に渡します。連鎖が根まで届いた時は、以下のように根も割れます。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart TB
    subgraph BEFORE["分割前：連鎖が満杯の根まで届く"]
        R0["根（満杯）：30, 60"] --> A0["葉：1〜29 を担当"]
        R0 --> B0["葉：30, 42, 55<br/>ここに 48 を挿入"]
        R0 --> C0["葉：60〜99 を担当"]
    end
    subgraph AFTER["分割後：新しい根が 1 つ上に作られる"]
        NR["新しい根：48"] --> RA["割れた根の前半：30"]
        NR --> RB["割れた根の後半：60"]
        RA --> A1["葉：1〜29 を担当"]
        RA --> B1["葉：30, 42"]
        RB --> C1["葉：48, 55"]
        RB --> D1["葉：60〜99 を担当"]
    end
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

段数が増えるのは、上記の図の新しい根が作られる時だけです。どの葉への経路も新しい根を通るので、全ての葉が同時に 1 段深くなります。平衡を取らない二分探索木は、昇順にキーを入れると片側にだけ枝が伸びて深くなります。B-Tree では、どの順でキーを入れてもこの状態は生まれません。

1 回の分割では、割れた 2 枚と区切りキーを受け取る親をはじめ、複数のページが書き換わります。そのため実際の DB では、分割の途中でクラッシュしてもインデックスを復旧できる仕組みが別に必要です。その仕組みには、[WAL](/notes/distributed-systems/write-ahead-log/) や、実装ごとに定められたページ分割の手順があります。

---

### 挿入の順序とページの埋まり方

分割した 2 枚がどこまで埋まるかは、挿入の順序で変わります。InnoDB では、キーを昇順か降順に挿入するとページが[およそ 15/16 まで、ランダムな順なら 1/2 から 15/16 まで](https://dev.mysql.com/doc/refman/8.4/en/innodb-physical-structure.html)埋まります。

連番のように末尾に追加していく場合は、右端のページの分割だけ別の扱いになります。通常の分割はキーをおおむね半分ずつに分けますが、末尾にしかキーが来ないなら、左のページを詰めたまま残しても、そこに後からキーは挿入されません。

PostgreSQL が葉ページを fillfactor という割合まで詰めるのは、インデックスを作る時・作り直す時と[インデックスを右端に伸ばす時](https://www.postgresql.org/docs/current/sql-createindex.html)です。B-tree では fillfactor のデフォルト値は 90 で、右端を割る時は左のページを 90% まで埋めて残すので、インデックスは小さくなります。

PostgreSQL 17.11 で、同じ 100 万件の整数を昇順とランダムな順で、インデックスを先に作った表に挿入して比べました。葉ページの枚数と平均の充填率は、拡張機能 [pgstattuple](https://www.postgresql.org/docs/17/pgstattuple.html) の `pgstatindex()` で計測しています。ランダムな順は `setseed()` でシードを固定しています。

```sql
CREATE EXTENSION pgstattuple;

-- 昇順: 1, 2, 3, ... の順に入れる
CREATE TABLE seq_ins (k integer);
CREATE INDEX seq_ins_k ON seq_ins (k);
INSERT INTO seq_ins SELECT g FROM generate_series(1, 1000000) AS g;

-- ランダムな順: 同じ 100 万件を並べ替えてから入れる
CREATE TABLE rnd_ins (k integer);
CREATE INDEX rnd_ins_k ON rnd_ins (k);
SELECT setseed(0.5);
INSERT INTO rnd_ins SELECT g FROM generate_series(1, 1000000) AS g ORDER BY random();

SELECT i AS index,
       pg_size_pretty(pg_relation_size(i)) AS size,
       (pgstatindex(i)).leaf_pages,
       (pgstatindex(i)).avg_leaf_density
FROM unnest(ARRAY['seq_ins_k', 'rnd_ins_k']::regclass[]) AS i;
```

最後の `SELECT` の出力は以下の通りです。`seq_ins_k` が昇順、`rnd_ins_k` がランダムな順で入れたインデックスで、`avg_leaf_density` は葉ページの平均の充填率（%）です。

```text
   index   | size  | leaf_pages | avg_leaf_density
-----------+-------+------------+------------------
 seq_ins_k | 21 MB |       2733 |            90.06
 rnd_ins_k | 29 MB |       3701 |            66.58
```

以下は、2 つのインデックスにある葉ページの枚数と充填率を並べた図です。

{{< figure src="images/b-tree_insert_order_fill.svg" alt="昇順で入れたインデックスは葉ページが 2,733 枚で充填率 90.1%、ランダムな順で入れたインデックスは 3,701 枚で 66.6%。昇順の充填率は fillfactor の 90 とほぼ同じ" caption="挿入の順序ごとの葉ページの枚数と充填率（PostgreSQL 17.11）" align="center" >}}

昇順（ascending）のインデックスは葉が fillfactor どおり 90% まで埋まり、ランダムな順（random）のインデックスは 3 分の 2 ほどしか埋まらずに、葉ページ（Leaf pages）が 1.35 倍に増えました。シードを固定せずに 3 回入れ直した時も、ランダムな順の充填率は 65〜67% の範囲内でした。

入っているキーは同じなので、差を生んだのは、右端だけが割れるか、途中のページが半分ずつに割れるかの違いです。主キーに乱数の UUID（UUIDv4）を使うと、同じ理由で主キーのインデックスが膨らみます（[UUIDv7](/notes/database-systems/uuidv7-primary-key/) のノート）。

---

### 葉に値を集める B+tree

DB が実際に使うインデックスの多くは、B-Tree そのものではなく B+tree と呼ばれる変種です。2 つの違いは、葉より上のノードに何を置くかにあります。2 つを並べると、以下の通りです。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart TB
    subgraph BT["B-Tree：内部ノードにも値を置く"]
        BR["根：30 + 30 の値"]
        BL1["葉：10, 20 + 値"]
        BL2["葉：40, 55 + 値"]
        BR --> BL1
        BR --> BL2
    end
    subgraph BP["B+tree：上の段は区切りキーと子へのポインタ"]
        PR["根：30"]
        PL1["葉：10, 20 + 値"]
        PL2["葉：30, 40, 55 + 値"]
        PR --> PL1
        PR --> PL2
    end
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

上記の図の B-Tree では根にキー 30 の値が載るので、探索が途中で終わる場合があります。B+tree の図では根に区切りキーと子へのポインタがあり、30 の値は葉に置かれます。

値を葉にだけ格納すると、内部ページに多くの区切りキーを格納できるため、分岐数を増やしやすくなります。加えて、どのキーの探索も葉で終わり、全ての葉は同じ深さにあるので、木を降りる回数はどのキーでも同じです。

値の置き方は、同じ DBMS の中でも用途で分かれます。SQLite のファイルフォーマットの説明には、表を格納する木が「[store all data in the leaves](https://sqlite.org/fileformat2.html)」（全てのデータを葉に格納する）、インデックスの木が「[store no data at all](https://sqlite.org/fileformat2.html)」（データを一切格納しない）だと書かれています。表を格納する木は値を葉に集めた B+tree の形です。インデックスの木は内部ノードにもキーを置く古典的な B-Tree の形で、キーと別に持つ値はありません。

<br>

もう 1 つ、DB の B+tree 実装でよく見られる工夫として、範囲の走査を速くするために同じ段のページを横に繋ぐ形があります。例えば [PostgreSQL](https://www.postgresql.org/docs/current/btree.html) では、葉に限らず各段のページが、前後に辿れる双方向のリストとして繋がっています。

範囲を取り出す時に、この横の繋がりがどう働くかを以下の図に示します。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart LR
    R["根から 42 の葉に降りる"] --> A
    subgraph LEAVES["葉の連結"]
        A["30, 42, 55"] -->|"次の葉に"| B["60, 71, 88"] -->|"次の葉に"| C["100, 118"]
    end
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

上記の図で根から降りているのは 1 度だけです。42 以上 90 以下を取り出す条件なら、最初の葉に着いた後は横の繋がりを辿るだけで済み、上の段に戻る動きは必要ありません。`ORDER BY` の並べ方がインデックスの並び順と一致していれば、整列の処理も省けます。

一方で、SQLite の b-tree ページの[ページヘッダ](https://sqlite.org/fileformat2.html)には、親から子へのポインタはあっても同じ段の隣のページを指す欄がありません。そのため、隣の葉へ移る時は親のページに戻ってから次の子に降ります。

DBMS のドキュメントに出てくる「B-tree」は、[MySQL の用語集](https://dev.mysql.com/doc/refman/8.4/en/glossary.html)のように、多くの場合この系統の総称です。

名前だけで判断せず、値の配置と同じ段のページ間のリンクを確認します。

---

### 利点

- 分岐数を上げることで段数が縮み、1 件の探索で辿るインデックスページを数枚に抑えられる
- キーをどの順で挿入しても全ての葉が同じ深さに並び、B+tree ではどのキーでもインデックスを降りる回数が揃う
- キーが順序で並ぶので、等値の検索と範囲の検索を同じインデックスで処理できる
- インデックスの並び順と一致する並べ替えなら、整列の処理を省ける

---

### 欠点

B-Tree は、キーの順序を保ったまま、ページ単位で木を書き換えます。そのため、次の制約があります。

- 挿入のたびに木を降りる必要があり、書き込みが読み出しを伴う
- ランダムな順の挿入では途中のページが割れ、同じ件数でもインデックスが大きくなる（実測で葉ページが 1.35 倍）
- 表の更新に加えてインデックスの更新も必要なため、インデックスを増やすほど書き込みが遅くなる
- 削除で空いたページを詰め直す仕組みは実装ごとに違い、インデックスが膨らんだままになることがある

書き込みを先にメモリへ溜め、並べたファイルとしてまとめて書き出す構造は [LSM-Tree](../lsm-tree/) で説明しています。

---

### B-Tree インデックスの効果が小さくなりやすいケース

- 書き込みが非常に多く、インデックスを維持するコストが読み取りの短縮で得られる利益を上回る場合
- 条件に合うレコードが表の大部分を占める、選択性の低い条件で絞り込む場合
- 大量のレコードを読むクエリが処理の中心で、表を順に走査する方法の方が有利になる場合

2 つ目の選択性は、条件がどれだけレコードを絞り込めるかを指し、条件に合うレコードの割合が小さいほど高いと言います。ただし、値の種類が数種類しかないからインデックスが役に立たない、とは限りません。例えば、値が 2 種類でも、一方が全体の 0.01% しか無ければ、その値で絞り込むクエリではインデックスで読む量を減らせる場合があります。

3 つ目も同様で、大量のレコードを読むからといってインデックスが常に無駄になるわけではありません。必要なカラムがインデックスだけで揃えば、レコードの本体を読まずにインデックスの走査だけで答えを返せる場合もあります。どちらが速いかは、クエリの実行方法を選ぶ DB の部品（プランナ）が、カラムの値の分布などを集めた統計情報から推定します。

インデックスから表のレコードを取り出す手順と、インデックスだけで読み取りが済む条件は [Index Scan](/notes/database-systems/index-scan/) で説明しています。プランナが複数の実行方法を比較する流れは [Query Processing](/notes/database-systems/query-processing/) で扱っています。
