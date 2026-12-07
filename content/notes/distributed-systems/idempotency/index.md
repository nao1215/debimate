---
title: "Idempotency - 同じリクエストを何度受け取っても結果を 1 回分に保つ"
date: 2026-08-18
draft: false
series: ["技術ノート", "Distributed Systems"]
tags: ["distributed-systems", "reliability"]
weight: 7
topics: ["Reliability"]
---

冪等（べきとう、idempotent）は、同じ操作を 1 回実行した時と、繰り返し実行した時とで、要求した側が意図した結果が同じになる性質です。

決済 API に課金の POST を送り、間で中継するゲートウェイから 504 Gateway Timeout が返ってきたとします。課金が成立したのか、リクエストが届かないまま終わったのかは、このレスポンスからは分かりません。この POST が冪等なら、もう一度送っても課金は 1 回分に留まります。

以下は、リクエストが届かなかった場合と、課金を記録した後でレスポンスだけが失われた場合を並べた図です。

{{< figure src="images/idempotency_concept.svg" alt="左のクライアントには、リクエストが届かなかった場合もレスポンスだけが失われた場合も、間のゲートウェイから同じ 504 が返る。右の決済 API では、前者は課金なし、後者は課金が 1 件残っている" caption="クライアントから見分けられない 2 つの失敗と、サーバーに残る結果" align="center" >}}

クライアントに見える範囲だけでは、2 つの場合を区別できません。レスポンスが途絶えても相手の状態は分からない構図は、[Heartbeat](../heartbeat/) が扱う「遅いノードと落ちたノードを見分けられない」問題と同じです。

<br>

本記事では、次の疑問に沿って、リクエストの再送で生じる重複と、その防ぎ方を説明します。

- 再送すると、なぜ同じ処理が重複する場合があるのか。
- 繰り返しても結果が変わらない操作とは、どんな書き方なのか。
- リクエストに添える一意な値で、重複したリクエストをどう見分けるのか。
- 1 通目の処理が終わる前に再送が届いたら、何を返せるのか。
- キーの記録をいつ消し、使い回されたキーをどう扱うのか。

誤った値を返す故障（[ビザンチン障害](../byzantine-fault-tolerance/)）と、複数のリクエストを跨いだ順序の保証は、本記事では扱いません。

---

### 再送だけで足りない理由

区別が付かない以上、送信側が選べるのは再送するか諦めるかの 2 つで、どちらを選んでも結果がおかしくなる場合が残ります。複数のノードに値を持たせる DB（データベース）でも同じで、過半数の応答が揃わずに失敗と返った書き込みが、後から全てのノードで読めるようになる様子は [Quorum](/notes/distributed-systems/quorum/) で実験しています。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart LR
    T["課金の成否が分からない"] --> R["再送する"]
    T --> G["諦める"]
    R --> R1["未着だった場合<br/>課金が 1 回成立する"]
    R --> R2["処理済みだった場合<br/>課金が 2 回成立する"]
    G --> G1["未着だった場合<br/>課金は成立しない"]
    G --> G2["処理済みだった場合<br/>成立した課金を<br/>未処理として扱う"]
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

上記の図で再送を選び、成功を確認できるまで[再試行](../retry-backoff/)すると、同じリクエストが複数回届く可能性があります。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant C as クライアント
    participant A as 決済 API
    participant D as DB
    C->>A: POST /charges
    A->>D: 1,000 円の課金を記録
    A--xC: レスポンスが失われる
    C->>A: POST /charges（再送）
    A->>D: 1,000 円の課金を記録
    A-->>C: 201 Created
    Note over D: 課金が 2 件<br/>残っている
```

API 側に重複を防ぐ処理がないと、再送されたリクエストも新しい課金として実行してしまいます。そのため、この処理を用意するのは、API を提供する側です。

---

### 繰り返しても結果が変わらない操作

一番単純な方法は、繰り返しても結果が変わらない書き方を選ぶことです。残高 500 の口座に「残高を 100 減らす」と「残高を 400 にする」を 3 回ずつ適用すると、以下の通りに分かれます。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart TB
    subgraph REL["差分の指定: 残高を 100 減らす"]
        direction LR
        R0["500"] --> R1["400"] --> R2["300"] --> R3["200"]
    end
    subgraph ABS["最終状態の指定: 残高を 400 にする"]
        direction LR
        A0["500"] --> A1["400"] --> A2["400"] --> A3["400"]
    end
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

ただし、「残高を 400 にする」の結果が変わらないのは、間に別の更新が入らず、同じリクエストだけを繰り返す限りです。

<br>

HTTP のメソッドにも同じ区別が入っています。例えば、PUT はリクエストの本文が表す状態で、指定した URL のリソースを作成または置き換えるよう求めるメソッドです。同じ本文で何度送っても、意図している状態は 1 通だけ送った時と変わりません。

HTTP の意味論を定める [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html) は、PUT・DELETE と safe なメソッド（GET、HEAD、OPTIONS、TRACE。クライアントが状態変更を要求しない操作）を冪等なメソッドとして挙げています。

定義は、「[the intended effect on the server of multiple identical requests with that method is the same as the effect for a single such request](https://www.rfc-editor.org/rfc/rfc9110.html#name-idempotent-methods)」（同じリクエストを複数回送った時にサーバー上で意図される結果が、1 回の時と同じ）です。

揃うのは意図された結果だけなので、リクエストごとにログを残すといった副作用は、回数に応じて増えても構いません。レスポンスの中身も同じである必要はありません。例えば、DELETE の 2 回目が 404 を返しても、削除済みという意図された結果は同じなので、冪等性の定義を満たします。

冪等と safe は別の性質で、冪等なメソッドはサーバーの状態を変えて構いません。なお RFC 9110 は、非冪等なメソッドをクライアントが原則として自動で再試行しないよう求めています。

冒頭で挙げた課金の POST は、この書き換えができません。最終状態を指定できるのは、書き込む先がリクエストの中で決まっている操作です。新規の課金や伝票番号の採番は、実行するたびに別の対象ができるので、上書きすべき先がありません。

---

### 冪等キーで重複を見分ける仕組み

最終状態を指定する形に書き直せない場合は、リクエストに一意な値を付けて見分けます。この値を冪等キー（idempotency key）と呼び、クライアントが新しい課金ごとに 1 回生成し、その課金のリクエストを再送する時も同じキーを添えます。

サーバーはキーのカラムに[一意制約](/notes/database-systems/unique-constraint/)（同じ値のレコードを 2 つ作れない制約）を付けてキーを登録してから、業務処理（ここでは課金を記録する処理）に進みます。1 通目の処理が完了した後に同じキーが届いた場合は、業務処理を再実行せず、記録済みのレスポンスを返します。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant C as クライアント
    participant A as 決済 API
    participant D as DB
    Note over C,D: 1 通目が完了した後に<br/>再送が届いた場合
    C->>A: POST /charges<br/>Idempotency-Key: "k-8f3a"
    A->>D: k-8f3a を登録
    A->>D: 1,000 円の課金を記録
    A->>D: レスポンス（201 Created）を保存
    A--xC: レスポンスが失われる
    C->>A: POST /charges（再送）<br/>Idempotency-Key: "k-8f3a"
    A->>D: k-8f3a を登録
    D-->>A: 一意制約に弾かれる
    A->>D: 保存済みのレスポンスを読む
    A-->>C: 保存済みのレスポンス（201 Created）
```

レスポンスまで保存するのは、冪等の要件ではありません。クライアントは自分のリクエストがサーバーにとって初回か再送かを区別できないので、同じレスポンスを返しておくと呼び出し側の分岐が不要になります。

DB の一意制約は、同じキーのリクエストが同時に届いても、初回として扱われるのを 1 通だけにします。存在を確認してから記録する順序だと、2 通が両方とも「まだ無い」を読む余地が残ります。

この排他が働くのは登録の瞬間で、業務処理との整合は別に設計する必要があります。キーの記録と課金の記録は、同じトランザクションに入れるのが素直です。分けると、キーは登録済みなのに課金が無い（あるいはその逆の）食い違いが残り得ます。どこまでを 1 つのトランザクションに入れるかは [Transaction Scope](../../database-systems/transaction-scope/) の題材です。

[PostgreSQL](https://www.postgresql.org/) は、[`ON CONFLICT` 句](https://www.postgresql.org/docs/current/sql-insert.html#SQL-ON-CONFLICT)で一意制約の衝突を扱えます。以下が、冪等キーのテーブルと登録の一例です。

```sql
CREATE TABLE idempotency_keys (
    id          bigserial   PRIMARY KEY,
    key         text        NOT NULL UNIQUE,
    fingerprint text        NOT NULL,
    status      text        NOT NULL DEFAULT 'in_progress',
    response    jsonb,
    expires_at  timestamptz NOT NULL
);

-- 行が返れば初回の要求、0 行なら同じキーの要求が既にある
INSERT INTO idempotency_keys (key, fingerprint, expires_at)
VALUES ('k-8f3a', 'sha256:3f6c9d2a', now() + interval '24 hours')
ON CONFLICT (key) DO NOTHING
RETURNING id;
```

`fingerprint` はリクエスト本文のハッシュで、同じキーが別の本文で使われたことを見分けるために残します（後述）。業務処理の確定と同時に `status` を完了に書き換え、`response` にレスポンスを保存します。

処理中と完了を `status` で分けることも、保持期間を 24 時間にすることも、このコードが選んだ設計で、仕様が定めた形ではありません。受信済みのイベント ID を一意制約付きで記録する形も同じ作りで、[Domain Event](../../software-architecture/domain-event/) で扱っています。

<br>

このキーを運ぶ Idempotency-Key リクエストヘッダは、IETF（インターネットの技術仕様を定める団体）の HTTPAPI ワーキンググループの Internet-Draft（RFC になる前の草案）[The Idempotency-Key HTTP Header Field](https://datatracker.ietf.org/doc/html/draft-ietf-httpapi-idempotency-key-header-08) が定義しています。

2026 年 11 月時点の最新は 2026 年 10 月 22 日提出の draft-08 で、RFC にはなっていません。以降の 409・422・有効期限の扱いは、draft-08 の記述に従います。

完了後に届いた再送へのレスポンスは、draft-07 の「前回の結果を返す」から、draft-08 で「リクエストが意図通りに完了したことと矛盾しないレスポンスを返す」に改められました。保存したレスポンスをそのまま返すのは、この条件を満たす素直な実装の 1 つです。なお draft-08 の改訂履歴では、この文言はまだ議論中とされています。

---

### 処理中に届いた再送の扱い

1 通目の処理が終わる前に 2 通目が届く場合、2 通目に何を返せるかは、キーの記録をどのトランザクションに置いたかで変わります。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant C as クライアント（2 通目）
    participant A as 決済 API
    participant D as DB
    Note over A,D: 1 通目は処理中
    C->>A: POST /charges（同じ key）
    A->>D: key を登録
    alt キーと課金を<br/>同じトランザクションに置く
        Note over D: 1 通目の COMMIT か<br/>ROLLBACK まで待たされる
        alt 1 通目が COMMIT
            D-->>A: 0 行
            A->>D: 保存済みのレスポンスを読む
            A-->>C: 保存済みのレスポンス
        else 1 通目が ROLLBACK
            D-->>A: 1 行
            Note over A: 初回として業務処理に進む
        end
    else キーの登録を<br/>先に確定する
        D-->>A: 0 行
        A->>D: キーの記録の status を読む
        D-->>A: 処理中
        A-->>C: 409
    end
```

同じトランザクションに置くと、処理中の記録は確定前なので、他のリクエストから見えません。ただし、一意制約の検査は未確定のレコードも対象にするため、2 通目の登録は 1 通目が確定するか中止されるまで待たされます。

PostgreSQL 17 で、1 通目が前述の INSERT でキーを登録して 5 秒後に COMMIT し、2 通目がその登録の 1 秒後に同じ INSERT を送ると、2 通目を送った psql の出力は以下の通りです。

```text
 id
----
(0 rows)

Time: 3999.811 ms (00:04.000)
```

2 通目は 1 通目の COMMIT まで約 4 秒待たされ、0 行を受け取りました。1 通目を ROLLBACK に変えると、同じく約 4 秒待った後に 1 行が返り、2 通目が初回として業務処理に進みます。

キーの登録を先に確定させると、処理中であることが他のリクエストから見えます。処理中のリクエストと同じキーが届いた場合のレスポンスには、この草案で 409 が推奨されています。409 は、対象リソースの現在の状態と衝突していて、解消すれば送り直せる場合に使うレスポンスです。処理中であることをどう検出するかは、草案では定めていません。

代償として、キーだけが登録されて業務処理がまだ終わっていない期間ができます。この間にプロセスが落ちると記録が処理中のまま残るので、一定時間後に未登録へ戻すなどの回収手段が必要です。ただし、課金の成否を確かめずに戻すと、同じキーの再送が初回として扱われ、課金が 2 回成立するおそれがあります。

409 を受け取ったクライアントや、待たされる途中で諦めたクライアントは、課金が成立したかどうかを知らないままです。冪等キーが保証するのは結果を 1 回分に保つ所までです。草案も、1 通目の完了を待って同じレスポンスを返すことまでは求めていません。

ただし、キーと業務処理を同じトランザクションに置く場合は、実装の副作用として完了後に同じレスポンスを返せます。キーの記録が残っている間に、同じキーと同じ本文のまま間隔を空けて送り直せば、完了後は保存済みのレスポンスが返ります。

---

### キーの寿命と使い回し

キーの記録は、いつか消さなければ増え続けます。草案は、有効期限の方針を API の提供側が決めて文書化するよう求めていますが、具体的な期間は示していません。以下は、他のリクエストから見たキーの状態遷移です。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
stateDiagram-v2
    direction LR
    [*] --> None
    None: 未登録
    InProgress: 処理中
    Done: 完了
    None --> Done: 同じトランザクションなら<br/>キーと業務処理を一緒に確定
    None --> InProgress: キーの登録を<br/>先に確定する場合
    InProgress --> Done: 業務処理とレスポンスの保存が確定
    InProgress --> None: 回収で未登録へ戻す
    Done --> None: 保持期限を過ぎて記録を削除
```

記録が消えた後の再送は、初回のリクエストとして処理されます。そのため、送信側が再試行を続ける期間より期限が短いと、最後の方に送った再試行は重複として弾かれません。逆に期限を延ばすほど、記録は増えます。

同じキーが違う本文で使い回されたリクエストは、再送として扱えません。草案は、この場合のレスポンスに 422 を推奨しています。422 は、本文の構文は正しいのに、その内容の指示を処理できない場合に使うレスポンスです。前述の `fingerprint` カラムが、この判定に使う本文の指紋（idempotency fingerprint）です。草案は、指紋をキーと併用する判定も認めています。

キーを生成するのはクライアントで、草案は UUID のようなランダムな識別子を推奨しています。再送のたびに新しいキーを作る実装では、サーバーの記録と結び付かず、重複を排除できません。

---

### 利点

- レスポンスが失われたリクエストについて、結果を 1 回分に保ったまま再試行できる
- 再試行の判断をクライアントに任せ、重複かどうかはサーバーが判定できる
- 一意制約という DB に既にある仕組みで、同時に届いた 2 通も同じ経路で扱える
- 1 通目が完了した後なら、2 度目のリクエストにも同じレスポンスを返せる

---

### 欠点

冪等キーでは、重複の判定を送信側ではなくサーバーが引き受けます。そのため、サーバー側に次の負担が残ります。

- キーの記録と業務処理をどのトランザクションに入れるか、対象の API ごとに決める必要がある
- キーの記録が課金のテーブルとは別に増え、削除の運用を決める必要がある
- 重複排除が働く範囲が保持期限に縛られ、記録を削除した後に届いた再送は初回として処理される
- 処理中の再送を待たせるか 409 で返すかが、トランザクションの置き方で変わる

---

### 冪等キーが適さないケース

- 差分の指定を最終状態の指定に書き換えられ、キーを持たずに繰り返しに耐えられる操作
- 同じリクエストが複数回届いても業務上の結果が変わらない、読み取りだけの操作
- リクエストごとに新しい対象を作ることが目的で、重複したリクエストも別々に扱いたい操作
