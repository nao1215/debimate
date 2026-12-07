---
title: "Snapshot Isolation - 固定したスナップショットによる読み取りと書き込みの衝突検出"
date: 2026-08-11
draft: false
series: ["技術ノート", "Database Systems"]
tags: ["database-systems", "transaction"]
weight: 7
wrapTables: true
topics: ["Transaction / Concurrency Control"]
---

Snapshot Isolation は、トランザクションごとに 1 つのスナップショットを固定して読み、同じデータへの書き込みが重なった時に片方を中止する分離の方式です。分離とは、同時に走るトランザクションどうしが、互いが途中で加えた変更をどこまで見るかを決めることを指します。スナップショットは、ある時点までにコミット（commit）した変更だけを含むデータの見え方です。

DB（データベース）はレコードの古いバージョンを残しておき、読む側が基準の時点に合うバージョンを選びます。

締め日の売上を集計する処理が数分走っている間も、注文の登録は止めたくないとします。読み取りをロックで守る作りでは、集計が読んだレコードは集計が終わるまで更新できません。スナップショットから読めば、集計は最後まで同じ時点の値を読み続けられ、注文の登録も止めずに済みます。

2 本のトランザクションが、口座 x と y の残高（どちらも 50）を読み、合計が 100 以上なら T1 は x から、T2 は y から 100 を引く場合を以下に示します。

{{< figure src="images/snapshot-isolation_concept.svg" alt="横軸は時間。T1 と T2 はそれぞれの開始時点（縦線）で x と y を読み、どちらも 50 を見る。T1 は x、T2 は y に書いてコミットし、書いたレコードが重ならないので両方ともコミットして合計は -100 になる。" caption="それぞれの開始時点で同じ残高を読んだ 2 本が、別の口座を書いて両方コミットする" align="center" >}}

上記の図では、縦線が Start-Timestamp（読み取りの基準になる時点）を表し、最初の読み取りより前に決まります。以降の読み取りには、この時点までに他のトランザクションがコミットした変更だけが見えます。DB が中止を判定するのは同じデータへの書き込みが重なった時だけです。書いたレコードが違う 2 本は両方ともコミットし、2 口座の合計は -100 になります。この異常を write skew と呼びます。

<br>

本記事では、Snapshot Isolation が何を防いで何を防がないのか、その境目が他の実現方式とどう違うのかを説明します。次の疑問を取り上げます。

- スナップショットから読むと、なぜ読み手が書き手を待たずに済むのか。
- 同じデータへの書き込みが重なった時、どちらが中止されるのか。
- 別々のレコードを書く 2 本は、なぜ両方ともコミットして合計を負にできるのか（write skew）。
- locking REPEATABLE READ や PostgreSQL の REPEATABLE READ とは、何が違うのか。
- write skew は、Serializable Snapshot Isolation や明示的なロックでどこまで止められるのか。

分離レベルの意味と、dirty read・nonrepeatable read・phantom read・lost update という異常の名前は [Transaction Isolation](../transaction-isolation/) で扱っているので、本記事では繰り返しません。レコードのバージョンを併存させる MVCC（Multi-Version Concurrency Control）の仕組みも同じノートにあります。

---

### スナップショットを固定した読み取り

Snapshot Isolation は、Berenson 氏らが 1995 年に発表した論文「[A Critique of ANSI SQL Isolation Levels](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/tr-95-51.pdf)」が定義した方式です。SQL 標準が名前を付けた 4 つの分離レベルとは別の方式です。

論文には、各トランザクションが Start-Timestamp でコミット済みだったデータのスナップショットから読む方式だと説明されています。

スナップショットが固定されるといっても、固定されるのは、他のトランザクションが加えた変更の見え方です。自分がそのトランザクションの中で書いた変更は、後の読み取りから見えます。

Snapshot Isolation では、Start-Timestamp のスナップショットに必要な古いバージョンを保持できる限り、読み取りが書き込みの完了を待つことはありません。

---

### 書き込みの重なりを止める first-committer-wins

読み取りが待たないだけでは、[Transaction Isolation](../transaction-isolation/) の冒頭で見た在庫の取り合いは止まりません。2 本とも同じ残数 1 を読み、両方が 0 を書けてしまいます。Snapshot Isolation は、書き込みを検査してこれを止めます。

論文が定めた条件では、T1 の実行区間 [Start-Timestamp, Commit-Timestamp] の間に、T1 と同じデータを書いた別のトランザクションがコミットしていれば、T1 は中止されます。そのようなトランザクションが無ければ、T1 はコミットできます。

この規律は論文で first-committer-wins と呼ばれ、lost update を防ぐと説明されています。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant A as 注文 A
    participant D as 在庫のレコード
    participant B as 注文 B
    A->>D: スナップショットから残数 1 を読む
    B->>D: スナップショットから残数 1 を読む
    A->>D: 0 を書いてコミット
    B->>D: 0 を書いてコミットしようとする
    D-->>B: 同じレコードを A が先にコミット済み
    Note over B: B は中止される
```

コミットの時点で検査するこの形は論文の概念モデルで、実装が同じ形を取るとは限りません。[PostgreSQL の REPEATABLE READ](https://www.postgresql.org/docs/current/transaction-iso.html#XACT-REPEATABLE-READ) は書き込みの時点で検査し、同じ行を先に更新した相手が実行中ならその終了を待ちます。相手がコミットしていれば、スナップショットを取った後に更新された行は書き換えられないとして中止します（直列化の失敗）。待ちが入る点が違い、片方が中止される結果は同じです。

---

### 別々のレコードを書く write skew {#別々の行を書く-write-skew}

first-committer-wins が見ているのは、同じデータへの書き込みが重なったかどうかです。2 本が別々のレコードを書けば、この検査には掛かりません。論文が write skew と名付けた異常で、読んだ結果に基づいて別々のレコードを書き、その組み合わせで初めて破れる制約がある場合に現れます。

引き出しには「2 口座の合計が 100 以上なら指定口座から 100 を引き、それ未満なら更新しない」という規則を設けます。個別口座が負になることは許し、2 口座の合計を 0 以上に保つ例です。この条件なら、直列に処理した時は 2 本目が残高不足に気付き、合計が負になる引き出しを止められます。

この規則を並行して実行すると、次のように制約が破れます。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant T1 as T1
    participant D as DB
    participant T2 as T2
    Note over T1,T2: 残高は x も y も 50<br/>合計は 0 以上という制約
    T1->>D: x と y を読む。合計は 100
    T2->>D: x と y を読む。合計は 100
    T1->>D: 合計が100以上なので<br/>xから100引いてコミット
    T2->>D: 合計が100以上なので<br/>yから100引いてコミット
    Note over T1,T2: 書いたレコードが違うので両方コミットし<br/>合計は -100 になる
```

上記の図では 2 本の書き込みが重なっていないので、first-committer-wins の検査に掛かりません。

次の疑似コードは、x と y それぞれの口座に対して実行します。読み取り、条件判断、更新を同じトランザクションに含めます。

```text
BEGIN ISOLATION LEVEL REPEATABLE READ
合計 = SELECT sum(balance) FROM accounts
if 合計 >= 100:
    UPDATE accounts SET balance = balance - 100 WHERE id = 対象口座
    COMMIT
else:
    ROLLBACK  # 残高不足。更新しない
```

[実験コード](./lab/run.py)では、初期値を x=50、y=50 に揃え、同じ条件付き処理を 3 通りの順序・分離レベルで実行します。並行のケースは 2 接続の読み取りを先に終え、T1 をコミットしてから T2 を更新します。直列のケースは T1 のコミット後に T2 を開始します。

`Session` は接続を開いたまま SQL を実行し、`scenario` は読み取りと更新の順序を変えて比較します。

<br>

<details>
<summary>run.py の全体（Docker で PostgreSQL 17 を起動し、3 通りを実行して停止する）</summary>

```python
"""条件付き引き出しを直列・並行で比較する。Python 3とDocker、postgres:17が必要。
python3 run.py : 外部ポート/永続ボリュームを使わず専用コンテナを最後に停止する。
"""

import subprocess
import time
import uuid

name = 'snapshot-lab-' + uuid.uuid4().hex[:10]


def docker(*args, **kwargs):
    return subprocess.run(['docker', *args], text=True, check=True, **kwargs)


class Session:
    def __init__(self):
        self.p = subprocess.Popen(
            [
                'docker',
                'exec',
                '-i',
                name,
                'psql',
                '-X',
                '-Atq',
                '-v',
                'ON_ERROR_STOP=1',
                '-U',
                'postgres',
                '-h',
                '127.0.0.1',
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

    def sql(self, sql):
        marker = 'end_' + uuid.uuid4().hex
        self.p.stdin.write(sql + "\nSELECT '" + marker + "';\n")
        self.p.stdin.flush()
        lines = []
        while True:
            line = self.p.stdout.readline()
            if not line:
                error = self.p.stderr.read()
                self.p.wait(timeout=10)
                raise RuntimeError(error.strip())
            if line.strip() == marker:
                return lines
            lines.append(line.strip())

    def close(self):
        if self.p.poll() is None:
            self.p.stdin.close()
            self.p.wait(timeout=10)
        self.p.stdout.close()
        self.p.stderr.close()


def scenario(label, isolation, parallel):
    admin = Session()
    a, b = Session(), Session()
    try:
        admin.sql("TRUNCATE accounts; INSERT INTO accounts VALUES ('x', 50), ('y', 50);")
        decisions, seen = [], []
        a.sql('BEGIN ISOLATION LEVEL ' + isolation + ';')
        first = int(a.sql('SELECT sum(balance) FROM accounts;')[0])
        if parallel:
            b.sql('BEGIN ISOLATION LEVEL ' + isolation + ';')
            second = int(b.sql('SELECT sum(balance) FROM accounts;')[0])
        # 同じアプリケーション規則: 合計が100以上なら100を引く。
        for i, (session, account) in enumerate([(a, 'x'), (b, 'y')]):
            if i == 1 and not parallel:
                b.sql('BEGIN ISOLATION LEVEL ' + isolation + ';')
                second = int(b.sql('SELECT sum(balance) FROM accounts;')[0])
            total = first if i == 0 else second
            seen.append(total)
            if total < 100:
                session.sql('ROLLBACK;')
                decisions.append('insufficient')
                continue
            try:
                session.sql(
                    "UPDATE accounts SET balance = balance - 100 WHERE id = '"
                    + account
                    + "'; COMMIT;"
                )
                decisions.append('committed')
            except RuntimeError as error:
                if 'could not serialize access' not in str(error):
                    raise
                decisions.append('serialization_failure')
        final = int(admin.sql('SELECT sum(balance) FROM accounts;')[0])
        print(f'{label}: seen={seen}, decisions={decisions}, total={final}')
        expected = (
            ([100, 0], ['committed', 'insufficient'], 0)
            if not parallel
            else (
                ([100, 100], ['committed', 'committed'], -100)
                if isolation == 'REPEATABLE READ'
                else ([100, 100], ['committed', 'serialization_failure'], 0)
            )
        )
        assert (seen, decisions, final) == expected
    finally:
        a.close()
        b.close()
        admin.close()


try:
    docker(
        'run',
        '-d',
        '--rm',
        '--name',
        name,
        '--network',
        'none',
        '--tmpfs',
        '/var/lib/postgresql/data',
        '-e',
        'POSTGRES_HOST_AUTH_METHOD=trust',
        'postgres:17',
        stdout=subprocess.DEVNULL,
    )
    for _ in range(60):
        ready = subprocess.run(
            ['docker', 'exec', name, 'pg_isready', '-U', 'postgres', '-h', '127.0.0.1'],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if ready.returncode == 0:
            break
        time.sleep(0.5)
    else:
        raise RuntimeError('PostgreSQL did not become ready')
    admin = Session()
    try:
        print('PostgreSQL', admin.sql('SHOW server_version;')[0])
        admin.sql('CREATE TABLE accounts (id text PRIMARY KEY, balance integer NOT NULL);')
    finally:
        admin.close()
    scenario('serial RR', 'REPEATABLE READ', False)
    scenario('parallel RR', 'REPEATABLE READ', True)
    scenario('parallel SERIALIZABLE', 'SERIALIZABLE', True)
finally:
    subprocess.run(['docker', 'stop', name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
```

</details>

<br>

Python 3 と [Docker](https://docs.docker.com/) が使える環境で `python3 run.py` を実行できます。以下は PostgreSQL 17.11 で実行した出力の抜粋です。

```text
serial RR: seen=[100, 0], decisions=['committed', 'insufficient'], total=0
parallel RR: seen=[100, 100], decisions=['committed', 'committed'], total=-100
parallel SERIALIZABLE: seen=[100, 100], decisions=['committed', 'serialization_failure'], total=0
```

`seen` は各接続が読んだ合計、`decisions` はコミット・残高不足・直列化の失敗、`total` は実行後の合計です。直列実行では 2 本目が 0 を読み、引き出しを止めます。

一方で、並行の REPEATABLE READ では両方が 100 を読むため、条件を満たしたと判断して別々のレコードを更新し、合計が -100 になりました。

既にあるレコードを書き換える場合だけでなく、条件に合うレコード数を制約にした処理でも、各接続が別のレコードを追加することで制約を破る場合があります。

---

### locking REPEATABLE READ との違い

論文で比較する Snapshot Isolation と REPEATABLE READ は、それぞれ防止できる異常が異なり、包含関係にはありません。ここで論文が指す REPEATABLE READ は、読み取りのロックをコミットまで持つ形で実現したものです。比べているのは 2 つの実現方式であって、標準のレベル名ではありません。

2 つの性質を整理すると、以下の通りです。

| | locking REPEATABLE READ | Snapshot Isolation |
| --- | --- | --- |
| 読み取りの作り | 読んだレコードのロックをコミットまで持つ | 固定したスナップショットから読む |
| 片方が読んだレコードを相手が更新する時 | 読んだレコードへの書き込みが待たされる | 読み取りと書き込みは待ち合わせない |
| write skew（口座の例） | 読んだレコードを相手が書けないので起きない | 起きる |
| 同じ条件で読み直した時 | 条件に合うレコードが新しく挿入されると結果が変わる | 相手が挿入してもスナップショットが動かないので結果は変わらない |

上記の表では、下 2 行で防ぐ異常が逆になっています。

---

### PostgreSQL の REPEATABLE READ との関係

PostgreSQL の REPEATABLE READ は、学術文献や他の DB で「[Snapshot Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)」として知られる技術で実装されています。先ほどの実験で 2 本ともコミットしたのは、この実装だからです。

REPEATABLE READ という名前が Snapshot Isolation を意味するわけではありません。標準が定めているのは、そのレベルで起きてはならない現象までで、実現方式は DB が決めます。同じ名前で読み取りのロックを使う実装なら、口座の例のように既にあるレコードを読んで書く write skew は起きません。

---

### Serializable Snapshot Isolation による直列化異常の検査

トランザクションを 1 本ずつ順に実行した場合（直列）のどの順序とも一致しない結果を直列化異常と呼びます。口座の例は、T1→T2 でも T2→T1 でも 2 本目が残高不足に気付くので、合計 -100 は直列では起きません。

Snapshot Isolation は、別々のレコードを更新して全体の制約を壊す write skew を防げません。Serializable Snapshot Isolation（SSI）は、トランザクション間の読み書きの依存関係を監視し、直列化異常につながり得る組み合わせを検出すると、トランザクションを中止する方式です。

SSI は、Cahill 氏らが 2008 年の論文「[Serializable Isolation for Snapshot Databases](https://doi.org/10.1145/1376616.1376690)」で示しました。PostgreSQL の SERIALIZABLE は、この [SSI](https://www.postgresql.org/docs/current/transaction-iso.html) で実装されています。

依存関係を調べるために、PostgreSQL は、読み取りが実際に触れたデータや範囲を述語ロック（predicate lock）として記録します。この記録は、ある書き込みが、並行して走る別のトランザクションが読んだデータや範囲に当たるかどうかの判定に使われます。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart TB
    S["Snapshot Isolation<br/>スナップショットの固定と<br/>書き込みの重なりの検査"] --> A["読み取りが触れたデータや範囲を<br/>述語ロックとして記録する"]
    A --> C["記録を使って、並行する書き込みとの<br/>読み書きの依存関係を検出する"]
    C --> B{"直列化異常につながり得る<br/>依存関係の組み合わせか"}
    B -->|"はい"| X["直列化の失敗として中止する"]
    B -->|"いいえ"| O["SSI の検査では中止しない"]
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

口座の例なら、T1 と T2 が x と y を読んだことを記録しておきます。T1 が x を書くと、T2 が読んだものを T1 が書き換えたという依存が見付かり、T2 が y を書くと逆向きの依存が見付かります。PostgreSQL は依存が 1 つあるだけでは中止せず、この例のように依存が 2 つ連続してつながる形を見付けた時に中止の対象にします。この形は、PostgreSQL 17 の [README-SSI](https://github.com/postgres/postgres/blob/REL_17_STABLE/src/backend/storage/lmgr/README-SSI) で dangerous structure と呼ばれています。

先ほどの実験を SERIALIZABLE で動かすと、T2 は更新・コミットの途中で `could not serialize access` を含むエラーを受け、T1 だけがコミットしました。合計は 0 です。

一般には失敗が更新時に起きるかコミット時に起きるかまで決め打ちせず、トランザクション全体を[再試行](/notes/distributed-systems/retry-backoff/)できるようにします。実験は T2 の中止を記録した所で終わりますが、T2 を再試行すれば合計 0 を読み直すため、残高不足で引き出しを止めます。

述語ロックは読み取りを記録する仕組みで、他のトランザクションを待たせるロックではありません。そのため、述語ロック自体は[デッドロック](/notes/database-systems/deadlock/)を起こしません。SSI による直列化の保証を得るには、制約に関わる各トランザクションを SERIALIZABLE で実行します。

---

### 明示的なロックで押さえられる範囲

アプリケーション側で write skew を止める手もあります。`SELECT ... FOR UPDATE` のように、読む時点でレコードにロックを取る書き方です。ロックを取れば、そのレコードは自分のトランザクションが終わるまで他から更新されません。

口座の例なら、T1 と T2 の両方が x と y の 2 件を同じ規則でロックして読む必要があり、T1 か T2 の片方だけがロックしても防げません。この方法で制約を守れるのは、制約に関わるレコードを全部ロックできる場合です。まだ存在しないレコードの追加が制約を壊す場合は、行ロックだけでは防げません。

加えて、`LOCK TABLE` のような明示的なロックで書き込みを止めて最新のコミット済みデータを検査する場合は、スナップショットが固定される前にロックを取る必要があります。アプリケーション側で整合性を検査する方法を扱う[ページ](https://www.postgresql.org/docs/current/applevel-consistency.html)にも、REPEATABLE READ では問い合わせより先にロックを取るようにとあります。

順序が逆でスナップショットが先に固定されていると、ロックを取って以降の書き込みを止めても、スナップショットの固定からロックを取るまでの間に別のトランザクションがコミットした変更は見えないままです。

[Soft Delete](../soft-delete/) のノートでも、状態の遷移を 1 本ずつ順に処理させる手当てとして `SELECT ... FOR UPDATE` を挙げています。

---

### 利点

- 読み取りが書き込みを待たないので、長い集計と更新を同時に走らせられる
- 他のトランザクションが途中でコミットした変更で、複数の問い合わせの基準時点がずれない
- lost update が DB の検査で止まり、アプリケーション側で読み直しを書く手間が減る
- 書き込みをしないトランザクションは、first-committer-wins では中止されない

---

### 欠点

Snapshot Isolation が検査するのは書き込みの重なりだけなので、次の制約があります。

- 別々のレコードを書く write skew が残り、制約が破れたことは結果の値にしか現れない
- 書き込みが重なったトランザクションは中止されるので、再試行の処理が必要
- 古いバージョンを保持する領域が必要で、古いスナップショットを読む間に更新が続くほど溜まる
