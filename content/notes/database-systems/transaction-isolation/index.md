---
title: "Transaction Isolation - 同時実行で現れる異常と分離レベル"
date: 2026-08-11
draft: false
series: ["技術ノート", "Database Systems"]
tags: ["database-systems", "transaction"]
weight: 6
wrapTables: true
topics: ["Transaction / Concurrency Control"]
---

Transaction Isolation（分離）は、複数のトランザクションを同時に実行した時に、互いの読み書きがどのように観測され、どのような結果まで許されるかを定める規則です。[ACID](https://doi.org/10.1145/289.291)（Atomicity、Consistency、Isolation、Durability。原子性・一貫性・分離・耐久性）の I です。

トランザクションは複数の読み書きを 1 つのまとまりとして扱う単位で、まとまりを全部反映して終えることをコミット（commit）、全部なかったことにして終えることを中止（abort）と言います。

例えば、在庫を引き当てる処理を考えます。残り 1 個の商品に 2 件の注文がほぼ同時に届くと、どちらの処理も残数として 1 を読み、そこから 1 を引いた 0 を書きます。読んだ値をアプリケーション側で計算して書き戻す形なので、DB（データベース）が受け取るのは、どちらも残数を 0 にする更新です。

同じレコードを読んでから書く 2 本のトランザクションを以下に示します。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant A as 注文 A
    participant D as 在庫のレコード
    participant B as 注文 B
    A->>D: 残数を読む
    D-->>A: 1
    B->>D: 残数を読む
    D-->>B: 1
    A->>D: 0 を書いてコミット
    B->>D: 0 を書いてコミット
    Note over A,B: 2 件売れたのに<br/>減ったのは 1 個
```

上記の図で注文 B が読んだ 1 は、注文 A が書き込む前の値です。この異常は lost update と呼ばれます。2 件目が中止されなければ、エラーは出ないまま在庫が 0 になり、注文の数と在庫が減った数を比べるまで気付けません。

DBMS（Database Management System）は、こうした異常をどこまで許すかを段階で選ばせており、この段階を分離レベルと呼びます。SQL 標準は 4 段階を定めています。どのレベルで動かすかは、接続ライブラリの設定や `SET TRANSACTION ISOLATION LEVEL` でトランザクションごとに指定します。

SQL 標準の 4 段階と、それぞれで起き得る 3 つの異常を以下に示します。最初の lost update は、この 3 つに入りません。

{{< figure src="images/transaction-isolation_concept.svg" alt="SQL 標準の 4 つの分離レベルを行、dirty read・nonrepeatable read・phantom read を列にした格子。起き得る組み合わせを黄土色で塗っており、READ UNCOMMITTED の 3 つから SERIALIZABLE の 0 個まで、段階が上がるほど塗った範囲が階段状に減る。" caption="SQL 標準の分離レベルごとに、起き得る現象" align="center" >}}

上記の図では、段階を上げるほど起き得る異常が減ります。各異常は後の節で説明します。

<br>

本記事では、1 台の DBMS で複数のトランザクションが同時に走る場合を例に、こうした異常の型と、分離レベルがそれをどこまで防ぐのかを説明します。次の疑問に答えます。

- なぜ分離レベルという段階があるのか。
- 同時実行では、どんな異常が現れるのか。
- SQL 標準の分離レベルは、それぞれどの異常を防ぐのか。
- 最初に挙げた在庫の取り合いは、REPEATABLE READ にすれば止まるのか。
- 読み取りの可視性と書き込みの競合は、どんな仕組みで制御されるのか。
- 分離レベルを上げても解けないのは、どんな場合なのか。

複数の DB にまたがる更新は [2PC](../../distributed-systems/two-phase-commit/) の題材とします。ACID のうち原子性と耐久性を支える仕組みは [WAL](../../distributed-systems/write-ahead-log/) で扱っているので、ここでは分離だけを見ます。

---

### 分離レベルという段階がある理由

正しさだけを求めるなら、トランザクションを 1 本ずつ順に実行すれば済みます。同時に 1 本しか走っていなければ、互いの途中経過を読むことも、自分が読んだ値を横から書き換えられることもありません。

ただし、この方式では接続を増やしても処理量が伸びず、1 本の長いトランザクションが後続を全部待たせます。そこで DBMS は、複数のトランザクションを重ねて実行しつつ、1 本ずつ実行した場合と同じ結果に近づけます。SQL 標準の最も強いレベルは、この一致を要求しています。

残りの 3 レベルは、同時実行で起きる異常（標準の言葉では現象、phenomena）のうち、各レベルで起きてはならないものによって定義されています。全部を直列実行と一致させる代わりに許す現象を増やし、DBMS が並行して処理しやすいようにしています。減るコストが待ちなのか、中止と再試行なのか、検査なのかは実現方式で変わるので、レベルを下げれば必ず速くなるとは限りません。

2 本のトランザクションが重なった時、分離レベルが何を定めるのかを以下の図に示します。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart TB
    Q["同時に走る 2 本のトランザクション"] --> C{"それぞれの操作は同じレコードや<br/>範囲にどう触れるか"}
    C -->|"重ならない、または両方が読む"| N["互いに影響しない"]
    C -->|"片方だけが書く"| R["読み手に何が見えて良いか"]
    C -->|"両方が書く"| W["2 本の書き込みが<br/>どう決着して良いか"]
    R --> S["全体として、直列実行と<br/>同じ結果になる順序が存在するか"]
    W --> S
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

上記の図に並べた 3 つの問いが、分離レベルが定める中身です。

どう実現するかは、分離レベルが決めていません。DBMS はこの保証を満たすために、読み取りの可視性を制御したり、競合する処理を待たせたり、中止したりします。

---

### 同時実行で現れる異常

標準が名前を付けた異常は 3 つで、どれも別のトランザクションが書いた内容が、読み取りの結果に現れる形をしています。

| 異常 | 何が起きるか |
| --- | --- |
| dirty read | 別のトランザクションが書いた、まだコミットしていない値を読む |
| nonrepeatable read | 一度読んだレコードを読み直すと、値が変わっているかレコードが消えている |
| phantom read | 同じ検索条件で読み直すと、前回の結果になかったレコードが見つかる |

標準の文言では、phantom read は別のトランザクションが条件に合うレコードを新たに生成する場合を指します。削除や更新で集合が変わる場合まで phantom read に含めるのは広い解釈で、後で取り上げる [1995 年の論文](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/tr-95-51.pdf)がこの立場を取っています。

以下は、T1 が同じトランザクションで 2 種類の読み直しをする流れです。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant T1 as T1
    participant D as DB
    participant T2 as 書き手の接続
    T1->>D: id = 7 の在庫を読む。5 が返る
    T2->>D: id = 7 の在庫を 3 にしてコミット
    T1->>D: 同じレコードを読み直す。3 が返る
    Note over T1,T2: レコードの値が変わる<br/>nonrepeatable read
    T1->>D: price < 1000 を読む。4 件返る
    T2->>D: 条件に合うレコードを挿入してコミット
    T1->>D: 同じ条件で読み直す。5 件返る
    Note over T1,T2: 集合の要素が増える<br/>phantom read
```

上記の図では、後半で条件に合うレコードが新しく挿入されます。この場合、読んだレコードを 1 つずつロック（印を付けて、他のトランザクションが書き込むのを待たせること）しても防げません。この点が、phantom read を分けて扱う理由になります。

<br>

標準の 3 つの現象だけでは、商用の DBMS が実装している分離レベルを区別できません。Berenson 氏らが 1995 年に発表した論文「[A Critique of ANSI SQL Isolation Levels](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/tr-95-51.pdf)」はこの点を指摘し、異常を足しました。

足した異常には、コミットしていない書き込みを別のトランザクションが上書きする dirty write と、最初に在庫の例に挙げた lost update が入ります。

論文には、nonrepeatable read の意味を広げ、読んだレコードを他のトランザクションが書き換えること自体まで含めて禁止すれば、lost update も併せて防げると書かれています。これは論文が採る広い解釈での話であって、標準の表で REPEATABLE READ を選べばどの DBMS でも lost update が防がれる、という意味にはなりません。

もう 1 つが write skew です。2 本のトランザクションがそれぞれ別のレコードを書いた結果、両方が前提にしていた制約が破れる異常で、[Snapshot Isolation](../snapshot-isolation/) で扱います。

---

### SQL 標準が定めた 4 つの分離レベル

4 つのレベルと、そこで起きてはならない現象の対応を整理すると、以下の通りです。

| 分離レベル | dirty read | nonrepeatable read | phantom read |
| --- | --- | --- | --- |
| READ UNCOMMITTED | 起き得る | 起き得る | 起き得る |
| READ COMMITTED | 起きない | 起き得る | 起き得る |
| REPEATABLE READ | 起きない | 起きない | 起き得る |
| SERIALIZABLE | 起きない | 起きない | 起きない |

上記の表の「起き得る」は、その現象を標準が禁止していないという意味で、実装がそれより強く保証しても標準には反しません。[PostgreSQL](https://www.postgresql.org/) のドキュメントでは、PostgreSQL 自身の REPEATABLE READ が phantom read を許さないことに触れた上で、「[higher guarantees are acceptable](https://www.postgresql.org/docs/current/transaction-iso.html)」（より強い保証は許容される）とされています。

最終行の SERIALIZABLE だけは、この 3 列だけでは定義し切れません。各レベルが 1 つ手前に何を足すのかを以下の図に示します。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart LR
    RU["READ UNCOMMITTED"] --> RC["READ COMMITTED<br/>他のトランザクションが書いた<br/>コミット前の値を読まない"]
    RC --> RR["REPEATABLE READ<br/>同じレコードを読み直しても<br/>他のトランザクションによる更新・削除は見えない"]
    RR --> SE["SERIALIZABLE<br/>直列実行との一致を求めるため<br/>3 つの異常も起きない"]
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

SERIALIZABLE が要求しているのは、並行実行の結果が何らかの直列実行と同じ効果になることです。3 つの現象は、そこから外れる形のうち名前が付いた一部にすぎず、ほかに直列実行では起きない結果が残っていれば、SERIALIZABLE の保証は満たしません。

<br>

同じレベル名でも、DBMS による差があります。

PostgreSQL は 4 つ全部を指定として受け付けるものの、内部では 3 つしか実装しておらず、ドキュメントには「[PostgreSQL's Read Uncommitted mode behaves like Read Committed](https://www.postgresql.org/docs/current/transaction-iso.html)」（PostgreSQL の Read Uncommitted モードは Read Committed と同じように動く）と書かれています。

[Oracle Database のドキュメント](https://docs.oracle.com/en/database/oracle/oracle-database/23/cncpt/data-concurrency-and-consistency.html)では、提供する分離レベルとして read committed（デフォルト）と serializable、および読み取り専用のモードが挙げられており、read uncommitted と repeatable read はありません。

[MySQL](https://www.mysql.com/) でデフォルトのストレージエンジンである [InnoDB](https://dev.mysql.com/doc/refman/8.4/en/innodb-transaction-isolation-levels.html) は、4 つ全部に対応した上でデフォルトを REPEATABLE READ としています。設定するレベル名を揃えても、実際に防がれる現象は揃いません。

例えば、最初に挙げた在庫の取り合いを PostgreSQL 17.11 と MySQL 8.4.11 の InnoDB で再現します。在庫のテーブルに残数 1 のレコードを置き、2 本の接続（注文 A・注文 B）を開いて、以下の SQL を上から順に打ちます。注文 B は、注文 A がコミットする前に残数を読みます。

```sql
-- 準備（PostgreSQL・MySQL 共通）
CREATE TABLE stock (id INT PRIMARY KEY, qty INT NOT NULL);
CREATE TABLE orders (id INT PRIMARY KEY, item_id INT NOT NULL);
INSERT INTO stock VALUES (1, 1);

-- 手順 1：注文 A
-- MySQL では BEGIN の行を次の 2 文にする
-- SET TRANSACTION ISOLATION LEVEL REPEATABLE READ; START TRANSACTION;
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT qty FROM stock WHERE id = 1;   -- 1 が返る

-- 手順 2：注文 B（手順 1 と同じ BEGIN の後）
SELECT qty FROM stock WHERE id = 1;   -- 1 が返る

-- 手順 3：注文 A
INSERT INTO orders VALUES (1, 1);
UPDATE stock SET qty = 0 WHERE id = 1;
COMMIT;

-- 手順 4：注文 B
INSERT INTO orders VALUES (2, 1);
UPDATE stock SET qty = 0 WHERE id = 1;
COMMIT;

-- 手順 5：どちらかの接続で結果を見る
SELECT qty, (SELECT count(*) FROM orders) AS orders FROM stock WHERE id = 1;
```

手順 4 の `UPDATE` と手順 5 の結果は以下の通りです（出力は抜粋）。

```text
-- PostgreSQL
ERROR:  could not serialize access due to concurrent update
 qty | orders
-----+--------
   0 |      1

-- MySQL
Query OK, 0 rows affected (0.00 sec)
+-----+--------+
| qty | orders |
+-----+--------+
|   0 |      2 |
+-----+--------+
```

PostgreSQL では注文 B が中止され、B が足した注文のレコードも取り消されました（B の `COMMIT` は `ROLLBACK` として扱われます）。MySQL では 2 本ともエラー無しでコミットし、最初の図のとおり 2 件売れて減ったのは 1 個になりました。この差がどこから来るかは、書き込みが競合した時の扱いを説明する節で見ます。

---

### 読み取りの可視性

DBMS は、読み取りに使う値の選択と、競合する書き込みの制御を組み合わせます。何を可視にするかを制御する代表的な方法として、スナップショットとロックがあります。

スナップショットとは、レコードに複数のバージョンがある時に、その読み取りにどれを見せるかを決める基準です。ここでのバージョンは、レコードを更新しても古い内容を消さずに残した、時点ごとの内容を指します。ある論理的な時点を決め、他のトランザクションが書いたバージョンは、その時点でコミットしていたものだけを見せます。DB 全体を複製するわけではありません。

レコードごとに複数のバージョンを保持し、スナップショットに従って可視なバージョンを選ぶ方式が [MVCC](https://doi.org/10.1145/319996.319998)（Multiversion Concurrency Control）です。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant T1 as T1（読み手）
    participant D as レコードの複数バージョン
    participant T2 as T2（書き手）
    T1->>D: スナップショットの時点を決める
    T2->>D: 新しいバージョンを書く
    T1->>D: 同じレコードを読む
    D-->>T1: スナップショット時点のバージョン
    Note over T1,T2: 読み手は書き手のコミットを<br/>待たずに読める
    T2->>D: コミット
```

上記の図の T1 が待たされないのは、新しいバージョンと古いバージョンが同時に存在するからです。代わりに、古いバージョンを保持する領域と、不要になったバージョンを回収する処理が必要です。PostgreSQL での回収は [MVCC と VACUUM](/notes/database-systems/mvcc-vacuum/) のノートで扱っています。

時点をいつ決め直すかは、分離レベルと DBMS で変わります。例えば、同じ 2 回の読み取りは、2 つの方式で次のように分かれます。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant A as T1（文ごとに取り直す）
    participant D as DB
    participant B as T2（トランザクション中は固定する）
    A->>D: 1 回目の読み取り
    D-->>A: 100
    B->>D: 1 回目の読み取り
    D-->>B: 100
    Note over D: 別のトランザクションが<br/>200 にしてコミット
    A->>D: 2 回目の読み取り
    D-->>A: 200
    B->>D: 2 回目の読み取り
    D-->>B: 100
```

上記の図の T2 が 2 回目でも 100 を読むのは、スナップショットが動かないからです。

どちらの方式になるかはレベルで決まり、PostgreSQL と InnoDB はどちらも READ COMMITTED が文ごと、REPEATABLE READ が固定です。

同じ REPEATABLE READ でも、固定の基準になるのは PostgreSQL が最初の文、InnoDB がロックを伴わない最初の読み取りです。

InnoDB のドキュメントには、ロックを伴わない通常の `SELECT`（consistent read）が「[the snapshot established by the first such read in that transaction](https://dev.mysql.com/doc/refman/8.4/en/innodb-consistent-read.html)」（そのトランザクションの中で最初のそうした読み取りで確立されたスナップショット）を読み続けるとあります。

PostgreSQL の REPEATABLE READ が基準にするのは、`BEGIN` などのトランザクション制御の文を除いて、トランザクションの中で最初に実行した文の開始時点です。

もう 1 つの方法がロックです。読み取りの前に共有ロック（読み取りどうしは共存でき、書き込みだけを待たせるロック）を取れば、コミットしていない値を読むことはなくなります。いつ手放すかで段階が分かれます。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart LR
    R["読み取りで共有ロックを取る"] --> Q{"いつ手放すか"}
    Q -->|"読み終えた時点"| E["読み直すと値が変わり得る"]
    Q -->|"コミットまで持つ"| K["他は更新できず<br/>読み直しても同じ値"]
    K --> N["条件に合うレコードの新しい挿入は<br/>レコードのロックでは止められない"]
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

ロックだけで SERIALIZABLE を実現する代表が [2 相ロック](https://doi.org/10.1145/360363.360369)（two-phase locking）です。ロックを取り終えてから解放を始め、解放後は新しいロックを取らない規則です。検索条件の範囲まで含めてロックし、この規則を守れば、並行実行の結果が直列実行と一致します。

範囲をロックして phantom read を防ぐ実装では、条件に合うレコードが後から入り得る、インデックスに並んだキーとキーの間（隙間）までロックする必要があります。MySQL の InnoDB は REPEATABLE READ でこの方法を使い、単位になるのは [Index Scan](../index-scan/) で見たインデックスの範囲です。ドキュメントには、一意インデックスを一意な条件で引く場合、見付けたレコードだけをロックして隙間はロックしないと書かれています。

それ以外の検索条件では、ロックを伴う読み取りと `UPDATE`・`DELETE` が、走査したインデックスの範囲を「[using gap locks or next-key locks to block insertions by other sessions into the gaps covered by the range](https://dev.mysql.com/doc/refman/8.4/en/innodb-transaction-isolation-levels.html)」（gap lock か next-key lock で、その範囲に含まれる隙間への他セッションからの挿入を防ぐ）形でロックします。

gap lock は隙間へのロック、next-key lock はレコードとその手前の隙間をまとめたロックです。キーが 10・20・30・40 のインデックスに 15 を挿入する場合は、以下のようになります。

{{< figure src="images/transaction-isolation_gap_lock.svg" alt="インデックスのキー 10・20・30・40 を並べた 3 行。レコードのロックはキー 20 だけを塗り、15 の挿入は通る。gap lock は 10 と 20 の間の隙間だけを塗り、15 の挿入は待つ。next-key lock は隙間とキー 20 をまとめて塗り、15 の挿入は待つ" caption="3 種類のロックが覆う、インデックスの範囲" align="center" >}}

15 は 10 と 20 に挟まれた隙間に入るので、キー 20 のレコードだけをロックしても挿入は止まりません。

<br>

一方で、PostgreSQL の SERIALIZABLE は範囲をロックする代わりに、あるトランザクションが読んだデータを別のトランザクションが書き換えたかを記録し、[直列実行と矛盾するおそれのある組み合わせ](https://www.postgresql.org/docs/current/transaction-iso.html)を見つけたら中止します。

スナップショットとロックの性質を整理すると、以下の通りです。読み取りの可視性だけの比較で、書き込み同士の競合はこの表の外にあります。

| | スナップショットから読む | ロックを取って読む |
| --- | --- | --- |
| 通常の読み取りと書き込みの関係 | 互いをブロックしにくい | 互いに待つ |
| 追加で必要な資源 | 古いバージョンの保持と回収 | ロックの管理 |
| 読み取りの一貫性の決まり方 | スナップショットの時点で決まる | ロックを保持する期間で決まる |

左の列を「しにくい」としたのは、ロックを伴う読み取りや書き込み同士の競合では待ちが起きるからです。

---

### 書き込みの競合の処理

2 本のトランザクションが同じレコードを書こうとした時の扱いは、大きく 3 通りに分かれます。

- ロックで待たせる。先に取った方がコミットか中止で終わるまで、もう一方は止まる
- 競合を検査して片方を中止する。コミットの時点で判定する形が代表になる
- 待たせた上で中止する。相手が実行中なら終わるのを待ち、相手がコミットしていたら自分を中止する

PostgreSQL の REPEATABLE READ は 3 番目です。先ほどの実験では注文 A が既にコミットしていたので、注文 B は待たずに中止されました。

ドキュメントには、先に更新した側がコミットしていれば「[rolled back with the message ERROR: could not serialize access due to concurrent update](https://www.postgresql.org/docs/current/transaction-iso.html)」（このメッセージでロールバックされる）とあります。

Oracle の serializable も同じ形で、トランザクションの開始後にコミットした更新に当たると `ORA-08177` を返します。待たせる方式なら[デッドロック](../deadlock/)への備え、中止させる方式なら[再試行](/notes/distributed-systems/retry-backoff/)の処理が必要です。

読み取りの可視性と書き込みの競合は分けて考えられ、1 つの DBMS が複数の方式を組み合わせます。操作ごとの動作例は以下の通りで、実験で使った REPEATABLE READ では InnoDB と PostgreSQL に共通します。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart LR
    Q["1 つの DBMS への操作"] --> R["ロックを伴わない SELECT"]
    Q --> W["SELECT ... FOR UPDATE<br/>UPDATE・DELETE"]
    R --> S["スナップショットから読む"]
    W --> L["レコードのロックを取る"]
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

MySQL の実験で注文 B の `UPDATE` が通ったのは、B が読んだ値と A がコミットした値が違っていても、B は中止されないからです。InnoDB の[スナップショットから読むのはロックを伴わない `SELECT`](https://dev.mysql.com/doc/refman/8.4/en/innodb-consistent-read.html) で、`UPDATE` や `DELETE` は他のトランザクションがコミットしたばかりのレコードにも及びます。

実験の B はスナップショットから 1 を読みましたが、`UPDATE` は A がコミットした 0 のレコードに当たりました。値が既に 0 なので結果は `0 rows affected` で、B が読んだ 1 と食い違うことは検査されないままコミットしています。

読み取りをトランザクション単位のスナップショットで固定し、書き込みは同じデータへの競合を検出して片方を中止する、という組み合わせが Snapshot Isolation です。最初に挙げた在庫の取り合いで起きた lost update は防げる一方で、別々のレコードを書き換えて制約を壊す write skew は残ります。[Snapshot Isolation](../snapshot-isolation/) で扱います。

---

### 利点

- 同時に走るトランザクションの数を増やしながら、1 本ずつ実行した結果に近づけられる
- 段階を選べる DBMS では、必要な正しさと並行実行のコストの釣り合いをトランザクション単位で決められる
- 異常に名前が付いているため、使っている DBMS のどのレベルならその異常を防げるかを確認できる
- 強い分離を DBMS が引き受ける範囲では、アプリケーションのロック設計を減らせる

---

### 欠点

分離レベルを選ぶ時は、次のコストと実装上の制約も確認します。

- 強い分離では待ち・中止と再試行・競合検査などのコストが増える場合があり、どこに現れるかは実現方式で変わる
- 同じレベル名でも DBMS ごとに保証が違い、移す時に挙動が変わる
- 直列化の失敗などで中止されたトランザクションを再試行する処理が、アプリケーション側に必要
- lost update のように、弱いレベルでエラーにならず結果の値にだけ現れる異常は、テストで気付きにくい

在庫を引き当てる最初の処理で、失われた更新と再試行をカウントしました。PostgreSQL 17.11 で、残数を読んでから自分で計算した値を書き戻すトランザクションを [pgbench](https://www.postgresql.org/docs/current/pgbench.html) から並行に流し、READ COMMITTED と SERIALIZABLE で比べます。

各クライアントが 200 件ずつ注文し、直列化の失敗で中止された時は先頭から再試行します（初回を含め最大 10,000 回試行）。失われた更新は「コミットした注文の数 − 在庫が減った数」です。

```sql
BEGIN;
SELECT qty FROM stock WHERE id = 1 \gset
INSERT INTO orders (item_id) VALUES (1);
UPDATE stock SET qty = :qty - 1 WHERE id = 1;
END;
```

上記は注文 1 件分の処理で、テーブルの準備と分離レベルの指定を含む全体は [lab/lost_update.py](https://github.com/nao1215/debimate/blob/main/content/notes/database-systems/transaction-isolation/lab/lost_update.py) にあります。結果は次の通りです。

{{< figure src="images/transaction-isolation_lost_update.svg" alt="並列度を 1 から 32 に増やした時の、失われた更新の割合（左）と注文 1 件あたりの再試行回数（右）。READ COMMITTED は 2 並列で 48%、32 並列で 97% の更新を失い、再試行は 0。SERIALIZABLE は失われた更新が 0 で、再試行は 32 並列で 1 件あたり 27 回に増える。" caption="並列度ごとに見た、失われた更新の割合と注文 1 件あたりの平均再試行回数" align="center" >}}

<br>

<details>
<summary>測定値（抜粋）</summary>

```text
level           clients  orders  stock_decrease  lost_updates  retried_tx  retries  gave_up
read committed        2     400             207           193           0        0        0
read committed       32    6400             200          6200           0        0        0
serializable          2     400             400             0          72      353        0
serializable         32    6400            6400             0        1556   171923        0
```

</details>

<br>

READ COMMITTED はエラーを 1 件も返さないまま、32 並列では 6,400 件の注文に対して在庫が 200 個しか減りませんでした。SERIALIZABLE では失われた更新（Lost updates）が 0 件になった代わりに、32 並列（Concurrent clients）で注文 1 件あたり平均 27 回の再試行（Retries per order）が起きています。

2 回流すと再試行の回数は少し動き（32 並列で 171,923 回と 163,073 回）、SERIALIZABLE の失われた更新は 2 回とも 0 件でした。同じ 1 件に更新が集中する形なので、次の節で挙げる 4 つ目にも当たります。

---

### 分離レベルの引き上げでは解けないケース

- 画面の表示から更新までの間に人の操作を挟む更新
- [DB の外にある処理](../transaction-scope/)（メールの送信、外部 API の呼び出し）を含む一連の作業
- 複数の DB やサービスにまたがる更新
- 同じレコードへの更新が集中していて、中止と再試行が積み上がる場合

1 つ目が分離レベルで解けないのは、トランザクションを開いたまま人の操作を待つと、その間ロックと接続を握り続けるからです。そのため、読んだ時のバージョン番号を更新条件に入れ、値が変わっていたら弾く方法（楽観ロック）が使われます。

2 つ目と 3 つ目は、DB のロックやスナップショットが及ばない状態を含むためで、複数の DB にまたがるコミットは [2PC](../../distributed-systems/two-phase-commit/) の題材になります。4 つ目は、上記の実験で SERIALIZABLE にした時のように中止と再試行が増える形なので、同じレコードに更新が集中しないよう、更新するレコードの分け方を変える必要があります。
