---
title: "MVCC and VACUUM - 更新で残る古いタプルとその回収"
date: 2026-11-11
draft: false
series: ["技術ノート", "Database Systems"]
tags: ["database-systems", "transaction", "mvcc", "vacuum"]
weight: 20
wrapTables: true
topics: ["Transaction / Concurrency Control"]
---

MVCC（Multiversion Concurrency Control）は、レコードを更新しても古い内容をすぐには消さず、新しい内容と並べて持つことで、読み手と書き手が互いを待たずに済むようにする仕組みです。[PostgreSQL](https://www.postgresql.org/) では、UPDATE は古い内容の隣に新しい内容を足し、DELETE は消す内容に、消したトランザクションの ID を書き込むだけです。誰からも見えなくなった古い内容を後で回収するのが、VACUUM という処理です。

例えば、件数は 10 万件のまま変わらないのに、表のファイルが毎日大きくなっていく DB（データベース）があるとします。調べると VACUUM は動いているのに古い内容が 1 件も消えておらず、原因は誰かが開いたまま放置したトランザクションだった、という場面です。以下は、ローカルの PostgreSQL 17 で、この場面を小さく再現した結果です。10 万件の表の全件を 10 回更新し、表の大きさを記録しました（比べるために、表ごとに自動の VACUUM を止めています）。

{{< figure src="images/mvcc-vacuum_size.webp" alt="横軸は全件を更新した回数で 0 から 10。VACUUM しない表は 1 回ごとに約 13.5 MB ずつ増えて 148 MB になる。毎回 VACUUM する表は 1 回目に 27 MB になった後、増えない。毎回 VACUUM しても、古いスナップショットを持つ接続がある表は、VACUUM しない表と同じ線で 148 MB まで増える" caption="10 万件の全件を 10 回更新した時の表の大きさ" align="center" >}}

スナップショットは、ある時点までにコミット（COMMIT）したデータだけが見える、読み取りの視点です。毎回 VACUUM する表は 27 MB で止まりました。一方、毎回 VACUUM しても、別の接続が古いスナップショットを持ったままの表は、VACUUM しない表と同じ 148 MB まで増えました。件数はどの表も 10 万件です。

<br>

本記事では、PostgreSQL 17 でローカルに作った表を使って、MVCC が古い内容と新しい内容をどう持ち、VACUUM が古い内容をいつ消せるのかを説明します。扱う疑問は次の通りです。

- UPDATE と DELETE は、表のブロックの中で何をしているのか。
- VACUUM は何を消し、なぜ表のファイルは小さくならないのか。
- 開いたままのトランザクションは、なぜ古い内容の回収を妨げるのか。
- 自動の VACUUM（autovacuum）は、いつ動くのか。
- VACUUM が追いつかないと、最後に何が起きるのか。

古い内容と新しい内容のどちらを読み手に見せるかを選ぶ規則（分離レベル）は、[Transaction Isolation](/notes/database-systems/transaction-isolation/#読み取りの可視性) と [Snapshot Isolation](/notes/database-systems/snapshot-isolation/) のノートで扱っているので、本記事では繰り返しません。MySQL（InnoDB）のように、古い内容を表の外（undo log）に置く実装との比較にも深入りしません。

---

### UPDATE はタプルを足す

PostgreSQL の表は、8 KB のブロックを並べたファイルです。1 つのブロックに、レコードの内容を書いたタプル（tuple）がいくつも入ります。各タプルには、そのタプルを作ったトランザクションの ID（`xmin`）と、そのタプルを消したトランザクションの ID（`xmax`、まだ消されていなければ 0）が付いています。トランザクション ID は、書き込みをするトランザクションに 1 つずつ振られる通し番号です。

2 件の口座（id 1 の残高 100、id 2 の残高 500）を入れた表で、id 1 の残高を 200 に更新しました。psql で 1 文ずつ実行すると、文ごとに別のトランザクションとしてコミットされる（自動コミット）ので、INSERT が 741、UPDATE が 742、後の DELETE が 743 になっています。拡張機能 [pageinspect](https://www.postgresql.org/docs/17/pageinspect.html) の `heap_page_items()` は、普通の `SELECT` では返らないタプルも含めて、ブロックに入っているタプルを全て並べます。

```text
SELECT lp, t_xmin, t_xmax, t_ctid FROM heap_page_items(get_raw_page('acct', 0));
 lp | t_xmin | t_xmax | t_ctid 
----+--------+--------+--------
  1 |    741 |    742 | (0,3)
  2 |    741 |      0 | (0,2)
  3 |    742 |      0 | (0,3)
```

`lp` はブロックの中で各タプルに付いた番号、`t_ctid` は UPDATE でできた次のタプルがある位置（ブロック 0 の 3 番、のように読みます）で、自分自身を指していれば最新のタプルです。普通の `SELECT` では id 1 は 1 件しか見えませんが、ブロックの中には 1 番（残高 100）と 3 番（残高 200）の 2 つのタプルがあります。以下は、この 2 つのタプルと、それを読む側の関係を描いた図です。

{{< figure src="images/mvcc-vacuum_versions.webp" alt="表のブロック 0 に、1 番のタプル（id 1、残高 100、xmin 741、xmax 742）と、3 番のタプル（id 1、残高 200、xmin 742、xmax 0）が並び、1 番から 3 番へ矢印が向く。741 のコミット後、742 のコミット前に取ったスナップショットは 1 番を読み、742 のコミット後に取ったスナップショットは 3 番を読む" caption="UPDATE の後のブロックの中（id 2 のタプルは省略）" align="center" >}}

UPDATE を実行したトランザクション 742 は、1 番の中身を書き換えず、`xmax` に自分の ID を書いて、3 番を足しました。741 がコミットしてから 742 がコミットするまでに取ったスナップショットで読むトランザクションは 1 番を読み、742 がコミットした後に取ったスナップショットで読むトランザクションは 3 番を読みます。書き手が古いタプルを残しておくので、読み手は書き手を待たずに読めます。

続けて id 1 を DELETE すると、3 番の `xmax` に 743 が入るだけで、タプルはブロックに残りました。

```text
 lp | t_xmin | t_xmax | t_ctid 
----+--------+--------+--------
  1 |    741 |    742 | (0,3)
  2 |    741 |      0 | (0,2)
  3 |    742 |    743 | (0,3)
```

---

### VACUUM が消すもの

この実験で dead tuple とカウントされるのは、`xmax` が付いて、その更新や削除がコミットされた古いタプルです。PostgreSQL の[ドキュメント](https://www.postgresql.org/docs/17/routine-vacuuming.html#VACUUM-FOR-SPACE-RECOVERY)にある通り、VACUUM が回収できるのは、どのスナップショットからも見えなくなったタプルだけです。上の DELETE の後で `VACUUM acct` を実行すると、ブロックの中は次のようになりました。

```text
SELECT lp, lp_flags, t_xmin, t_xmax, t_ctid FROM heap_page_items(get_raw_page('acct', 0));
 lp | lp_flags | t_xmin | t_xmax | t_ctid 
----+----------+--------+--------+--------
  1 |        0 |        |        | 
  2 |        1 |    741 |      0 | (0,2)
```

1 番は中身が消えて空き（`lp_flags` が 0。1 は使用中）になり、末尾の 3 番は番号ごと無くなりました（末尾に並んだ空きの番号は詰められます）。生きている id 2 のタプルだけが残っています。VACUUM は、dead tuple を消し、そのタプルを指すインデックスの項目も消して、空いた場所を次の INSERT や UPDATE で使えるようにします。

#### 空いた場所は使い回すが、ファイルは縮まない

最初のグラフで、毎回 VACUUM した表が 1 回目に 13.5 MB から 27 MB に増え、そこで止まったのは、このためです。1 回目の UPDATE で、10 万件の新しいタプルが足されて、表は 2 倍になります。その後の VACUUM で古いタプルの場所が空き、2 回目の UPDATE はその空きに新しいタプルを書きます。表の中に、10 万件の古いタプルと新しいタプルを両方置ける場所があれば、表はそれ以上大きくなりません。

VACUUM は空いた場所を使い回せるようにするだけで、ファイルを小さくはしません（末尾のブロックが丸ごと空き、表のロックがすぐ取れる時は、その分を切り詰めます）。VACUUM しなかった 148 MB の表で確認すると、次の通りでした。

```text
VACUUM しなかった表        148 MB
VACUUM の後               148 MB
もう 1 回、全件を UPDATE    148 MB（空いた場所を使ったので増えない）
VACUUM FULL の後           13 MB
```

[VACUUM FULL](https://www.postgresql.org/docs/17/sql-vacuum.html) は、生きているタプルだけを新しいファイルにコピーして表を作り直すので、ファイルが元の大きさに戻ります。その代わり、作り直す間は表に最も強いロック（ACCESS EXCLUSIVE）を取り、読み出しも止めます。動いているサービスの表に気軽には使えません。

---

### 古いスナップショットがタプルの回収を妨げる {#古いスナップショットが-vacuum-を止める}

VACUUM が消せるのは、どのトランザクションからも見えなくなったタプルだけです。最初のグラフで赤の破線に当たる実験では、別の接続で次のトランザクションを開き、表を 1 回読んでロックの解放を待つ間に、元の接続で UPDATE と VACUUM を繰り返しました。

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT count(*) FROM items_hold;
-- ここで止まったまま
```

REPEATABLE READ では、トランザクションが最初のクエリで取ったスナップショットを最後まで使います。このトランザクションは、いつ同じ表をもう一度読むか分かりません。読んだ時には、スナップショットを取った時点のタプルを返す必要があります。VACUUM は、更新や削除をしたトランザクションの ID が回収の境目より古いタプルだけを消します。

この接続がスナップショットを持つ間、トランザクション ID 797 以降に更新・削除されたタプルは回収できませんでした。接続ごとのこの境目は、`pg_stat_activity` の `backend_xmin` で見られ、ここでは 797 でした。以下は、トランザクション ID の軸の上で、どこまでのタプルを消せるかを描いた図です。

{{< figure src="images/mvcc-vacuum_horizon.webp" alt="横軸はトランザクション ID。接続が保持した境目（backend_xmin）と VACUUM が回収に使った境目（removable cutoff）は、この実験ではどちらも 797。現在の ID は 817 前後。797 より前に消されたタプルは VACUUM で回収できる。797 以降に並ぶ 10 回の UPDATE で古くなった、合わせて 100 万のタプルは回収できない" caption="回収の境目となる ID 以降に更新・削除されたタプルは回収できない" align="center" >}}

10 回の UPDATE はどれも 797 以降なので、10 回分の古いタプルは全て消せません。この状態で `VACUUM (VERBOSE)` を実行すると、次の出力になりました。

```text
VACUUM (VERBOSE) items_hold;
INFO:  finished vacuuming "postgres.public.items_hold": index scans: 0
pages: 0 removed, 18966 remain, 18966 scanned (100.00% of total)
tuples: 0 removed, 1100000 remain, 1000000 are dead but not yet removable
removable cutoff: 797, which was 20 XIDs old when operation ended
```

`tuples:` の行は、110 万のタプル（生きている 10 万と dead tuple の 100 万）のうち、dead tuple の 100 万を 1 件も消していない（`0 removed`、`dead but not yet removable`）ことを示します。`removable cutoff: 797` が、消せるタプルの境目で、`backend_xmin` と同じ値です。VACUUM は表の全 18,966 ブロック（`pages:` の行）を読んだうえで、何も消さずに終わりました。

<br>

待たせていたトランザクションをコミットしてから、もう一度 VACUUM を実行すると、次の通りでした。

```text
tuples: 1000000 removed, 100000 remain, 0 are dead but not yet removable
removable cutoff: 828, which was 0 XIDs old when operation ended
```

100 万の dead tuple が消え、生きている 10 万件だけが残りました。同じ DB にある別の表でも、古いスナップショットが保持する境目以降に更新・削除されたタプルは回収できません。実験でも、待たせるトランザクションを開く前に、毎回 VACUUM する表の計測を済ませる必要がありました。

#### READ COMMITTED の場合

実験は REPEATABLE READ でしたが、PostgreSQL でデフォルトの分離レベルは READ COMMITTED で、文ごとにスナップショットを取り直し、文が終わると手放します。そのため、読むだけで、カーソルも開いていないトランザクションは、`BEGIN` したまま止まっていても、文を実行していない間は境目を止めません。ただし、1 つの文が何時間も掛かれば、その間は止めます。また、書き込みをしたトランザクションは、自分のトランザクション ID をコミットまで持ち続けるので、止まっている間も境目を止めます。

#### 古いスナップショットを作るもの

実際のサービスで古いスナップショットを作りやすいのは、次のようなものです。

- `BEGIN` したまま、アプリの処理や外部 API の呼び出しを待つトランザクション（`idle in transaction` の状態）のうち、書き込みをした後のもの、カーソルを開いたままのもの、REPEATABLE READ 以上のもの
- 何時間も掛かる集計や、バックアップのための長い読み出し
- 読み取り用の複製（レプリカ）で長いクエリを流し、その境目を書き込みを受ける側（プライマリ）に伝える設定（[hot_standby_feedback](https://www.postgresql.org/docs/17/runtime-config-replication.html#GUC-HOT-STANDBY-FEEDBACK)）。プライマリが古いタプルを消すと、レプリカのクエリが読むタプルが無くなるので、この設定ではプライマリが消すのを待つ
- hot_standby_feedback を使っていたレプリカが止まったまま残った、物理レプリケーションのスロット（複製先がどこまで受け取ったかをプライマリが覚えておく仕組みで、受け取った境目も覚え続ける）。論理レプリケーションのスロットが止めるのは、システムカタログの回収だけ

1 つ目は、[トランザクションの範囲](/notes/database-systems/transaction-scope/)を広げすぎた時に起きます。PostgreSQL には、`idle in transaction` のまま一定の時間が経った接続を切る [idle_in_transaction_session_timeout](https://www.postgresql.org/docs/17/runtime-config-client.html#GUC-IDLE-IN-TRANSACTION-SESSION-TIMEOUT) がありますが、デフォルトは 0（切らない）です。書き込みをしたまま開いたトランザクションは、[Transactional Outbox](/notes/distributed-systems/transactional-outbox/) の行をトランザクション ID で読む relay の送信も止めます。接続の一覧に現れないまま回収の境目を止めるものに、[2PC](/notes/distributed-systems/two-phase-commit/) で準備したまま残ったトランザクションもあります。

---

### autovacuum が動く時

VACUUM を人が実行することはほとんどありません。PostgreSQL には、表ごとに dead tuple の数をカウントし、一定を超えると VACUUM を実行する [autovacuum](https://www.postgresql.org/docs/17/routine-vacuuming.html#AUTOVACUUM) がデフォルトで動いています（最初で触れた通り、本記事の実験では表ごとに止めています）。

デフォルトでは、dead tuple の数が「50 ＋ 表の件数の 20%」を超えた表が対象になります（`autovacuum_vacuum_threshold` と `autovacuum_vacuum_scale_factor`）。10 万件の表なら 20,050 件です。1 億件の表では 2,000 万件になるので、大きな表ほど、dead tuple が大量に溜まってから動きます。大きな表だけ、この割合を表ごとに小さくする設定がよく使われます。

autovacuum が動いていても、上の節の古いスナップショットがあれば消せません。dead tuple の数が減らないので、autovacuum は同じ表を何度も読み直し、何も消せずに終わります。

---

### トランザクション ID の周回

VACUUM には、もう 1 つ大事な仕事があります。トランザクション ID は 32 ビットの数で、約 40 億で一周します。PostgreSQL は、ある ID から見て約 20 億個前までを過去、20 億個先までを未来として比べます。そのため、タプルの `xmin` がそのまま残っていると、約 20 億のトランザクションの後、そのタプルは突然「未来に作られたタプル」になり、見えなくなります。

これを防ぐため、VACUUM は十分に古いタプルを凍結（freeze）し、どのトランザクションからも過去として見えるようにします（[ドキュメント](https://www.postgresql.org/docs/17/routine-vacuuming.html#VACUUM-FOR-WRAPAROUND)）。表の中で最も古い凍結していない ID が 2 億トランザクション分（`autovacuum_freeze_max_age` のデフォルト）古くなると、autovacuum を止めていても、凍結のための VACUUM が強制的に走ります。

以下は、32 ビットの ID を円で描き、凍結していない古いタプルが見えなくなる仕組みを示した図です。

{{< figure src="images/mvcc-vacuum_wrap.webp" alt="トランザクション ID を約 40 億で一周する円で描く。現在の ID から見て、反時計回りの半周（約 20 億）が過去、時計回りの半周が未来。過去の端の近くにある古いタプルの xmin は、現在の ID がさらに進むと未来の範囲に入り、そのタプルは見えなくなる。凍結したタプルは xmin を比べずに常に過去のものとして扱われる" caption="32 ビットのトランザクション ID の円" align="center" >}}

周回の手前で、PostgreSQL は段階を踏んで知らせます。残りが 4,000 万トランザクションを切るとログに警告を出し、それでも凍結が追いつかず、残り 300 万トランザクションを切ると、PostgreSQL は新しいトランザクション ID の割り当てを拒否します。書き込みが全て止まり、次のエラーになります。

```text
ERROR:  database is not accepting commands that assign new transaction IDs to avoid wraparound data loss in database "mydb"
```

#### 実際に止まった例

エラー監視のサービス [Sentry](https://blog.sentry.io/transaction-id-wraparound-in-postgres/) は、2015 年 7 月 20 日、米国の業務時間のほとんどの間止まりました。原因は、この周回を防ぐための VACUUM が追いつかず、書き込みが止まったことでした。

メール配信の Mandrill（Mailchimp のサービス）も、[2019 年 2 月 4 日から 5 日にかけて](https://mailchimp.com/what-we-learned-from-the-recent-mandrill-outage/)、同じ周回の問題で送信が滞りました。Mailchimp の報告によると、ピーク時の負荷でトランザクション ID が上限の半分ほどまで上がることには 2018 年 11 月の時点で気づいていたものの、差し迫った問題ではないと判断していました。

どちらも、普段は見えない VACUUM の遅れが、ある日まとめて書き込みの停止として表に出た例です。ローカルの DB では、`SELECT datname, age(datfrozenxid) FROM pg_database` で、各 DB の最も古い凍結していない ID がどれだけ古いかを確認できます。

---

### 利点

- 読み手は書き手を待たず、書き手は読み手を待たない
- 長い読み出しの途中でも、始めた時点の一貫した内容を読める
- PostgreSQL では古いタプルを表の中に残しておくので、更新を取り消す（ROLLBACK）時に元の内容を書き戻す必要が無い

### 欠点

PostgreSQL の MVCC は、古いタプルを表の中に残すことで、読み手と書き手が互いを待たない仕組みにしています。その代わりに、次の制約があります。

- 更新と削除のたびに dead tuple が残り、VACUUM で回収するまで表とインデックスが膨らむ
- VACUUM は空いた場所を使い回すだけで、ファイルを小さくするには VACUUM FULL などで表を作り直す必要がある
- 書き込みをしたまま、または古いスナップショットを持ったまま開いているトランザクションが 1 つあるだけで、同じ DB の各表で、境目以降に更新・削除されたタプルを回収できない
- トランザクション ID が 32 ビットなので、凍結の VACUUM が追いつかないと書き込みが止まる

### VACUUM の問題が小さくなりやすいケース

- 追記だけで、更新と削除がほとんど無い表（ログや履歴）
- 古いデータを `DELETE` ではなく、[パーティション](/notes/database-systems/partitioning/)ごと捨てる表
- トランザクションが全て短く、`idle in transaction` の接続を監視・切断している DB

実験の SQL・実行用のスクリプト・出力の全体は [lab/](https://github.com/nao1215/debimate/tree/main/content/notes/database-systems/mvcc-vacuum/lab) にあります。
