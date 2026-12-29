---
title: "Retry and Backoff - 失敗したリクエストを時間をずらして送り直す"
date: 2026-11-11
draft: false
series: ["技術ノート", "Distributed Systems"]
tags: ["distributed-systems", "reliability", "retry"]
weight: 14
wrapTables: true
topics: ["Reliability"]
crossTopics:
  software-architecture: ["Resilience Patterns"]
---

再試行（retry）は、失敗したリクエストを同じ内容でもう一度送る処理です。HTTP や gRPC のクライアント、クラウドの SDK、メッセージの配送は、一時的な失敗を再試行で隠しています。バックオフ（backoff）は再試行の前に待つ時間のことで、失敗のたびに待ち時間を一定の倍率で伸ばしていく形を指数バックオフ（exponential backoff）、その待ち時間を乱数でばらつかせることをジッター（jitter）と呼びます。

再試行は、サーバーの調子が悪い時ほど回数が増えます。同じ時刻に失敗した大勢のクライアントが同じ間隔で送り直すと、起動し直したばかりのサーバーにリクエストの山が繰り返し届き、そのたびにサーバーが再び落ちます。

以下は、1,000 のクライアントが同時に失敗した後に、サーバーへ届いたリクエストの数をシミュレーションでカウントした結果です。サーバーは最初の 1 s は起動中で全て失敗し、その後は毎秒 500 件、100 ms あたりでは 50 件まで処理でき、直近 100 ms の到着が 100 件を超えると落ちて 1 s 止まると仮定しています（縦軸は 100 ms ごとの集計）。

{{< figure src="images/retry-backoff_herd.webp" alt="上段の指数バックオフ（ジッターなし）は、1,000 件の到着が 1 本の棒に揃ったまま 1.4 秒、3.0 秒、6.3 秒、12.7 秒、22.7 秒に届き、そのたびにサーバーが過負荷で落ちて 120 秒までに終わらない。下段の full jitter は、最初の 1 秒に到着が集まった後は容量の線の近くまで均され、10.5 秒で全員が成功する" caption="同時に失敗した 1,000 件の到着数（seed 0）。上はジッターなし、下は full jitter" align="center" >}}

上段は待ち時間を倍にしているだけなので、1,000 件が 1 本の棒に揃ったまま戻ってきます。下段は、待ち時間を 0 から指数バックオフの値までの乱数で選ぶ full jitter で、最初の 1 秒に到着が集まった後は、容量の線に近い高さまで均されました。

<br>

本記事では、再試行で障害が長引く理由と、待ち時間・回数・予算の 3 つで再試行を抑える方法について、Python でシミュレーションした結果とともに説明します。扱う疑問は次の通りです。

- 再試行は、なぜ回復しかけたサーバーを再び落とすのか。
- 指数バックオフとジッターの式は、それぞれ何を変えるのか。
- どの失敗なら再試行して良いのか。
- 回数の上限と再試行の予算（retry budget）は、何を守るのか。
- Circuit Breaker と再試行は、どう組み合わせるのか。

同じリクエストを 2 回処理しても結果を 1 回分に保つ仕組みは [Idempotency](/notes/distributed-systems/idempotency/) で説明しており、本記事では送る側の時間と量の話をします。

---

### 再試行で障害が長引く理由

再試行は、失敗が一時的なものなら、利用者に失敗を見せずに済む安価な方法です。ネットワークの瞬断や、サーバーの入れ替えの間に届いたリクエストは、少し待てば成功します。

一方で、AWS の [Timeouts, retries, and backoff with jitter](https://builder.aws.com/content/3EumjoZascWd1oZiEgL8ORlv3qE/timeouts-retries-and-backoff-with-jitter)（Amazon Builders' Library）では、再試行が「selfish」（利己的）と書かれています。クライアントが再試行すると、そのクライアントのためにサーバーの時間をさらに使うからです。失敗の原因が過負荷なら、再試行は負荷を増やし、過負荷を悪化させます。

<br>

上記に加えて、問題を大きくするのは再試行の時刻が揃うことです。例えば、サーバーが落ちた瞬間に処理中だった 1,000 件は、同じ時刻に失敗を受け取ります。全員が「1 秒後に再試行」と決めていれば、1 秒後に 1,000 件が同時に届きます。サーバーが起動し直した直後で容量が足りなければ、その山で再び落ち、全員がまた同じ時刻に失敗します。

このように、大勢のクライアントが同じ時刻に一斉に押し寄せる現象は thundering herd と呼ばれます。Google の [SRE 本の Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/) でも、再試行の時刻が待ち時間の幅に散っていないと、ネットワークの小さな揺れのような乱れで再試行が同じ時刻に集まり、さらに増幅し合うことがあるとして、乱数を入れた指数バックオフを常に使うことが勧められています。

---

### 待ち時間を伸ばして散らす

指数バックオフは、失敗の回数 n に対して、待ち時間を `base × 2^n` のように倍々で伸ばします。待ち時間が際限なく伸びないように、上限（cap）で頭を打たせる形が一般的です。

ジッターの入れ方は、AWS の Marc Brooker 氏の記事 [Exponential Backoff And Jitter](https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/)（2015 年）が 3 通りを比べています。以下は、本記事の実験用に書いた [lab/herd.py](https://github.com/nao1215/debimate/blob/main/content/notes/distributed-systems/retry-backoff/lab/herd.py) の抜粋です。式は、Brooker 氏の記事で使われたシミュレーターの[公開コード](https://github.com/aws-samples/aws-arch-backoff-simulator/blob/66cb169277051eea207dbef8c7f71767fe6af144/src/backoff_simulator.py)と同じです。`n` は失敗の回数（1 回目に失敗した後は n = 1 なので、ジッターなしの最初の待ちは 0.2 s）、`BASE` は 0.1 s、`CAP` は 10 s です。

```python
def expo(n):                                  # ジッターなしの指数バックオフ
    return min(CAP, BASE * 2 ** n)


class FullJitter:                             # 0 から expo(n) までの一様乱数
    def wait(self, n, rng):
        return rng.uniform(0, expo(n))


class EqualJitter:                            # 半分は必ず待ち、残り半分を乱数にする
    def wait(self, n, rng):
        v = expo(n)
        return v / 2 + rng.uniform(0, v / 2)


class Decorrelated:                           # 前回の待ち時間の 3 倍までの乱数
    def __init__(self):
        self.sleep = BASE

    def wait(self, n, rng):
        self.sleep = min(CAP, rng.uniform(BASE, self.sleep * 3))
        return self.sleep
```

以下は、3 つの式で 40 のクライアントが引いた待ち時間を失敗の回数ごとに並べた図です。破線がジッターなしの値です。

{{< figure src="images/retry-backoff_waits.webp" alt="full jitter は破線の下の 0 から破線までに一様に散る。equal jitter は破線の半分から破線までに散る。decorrelated jitter は回数ごとの上限が前回の値で決まり、0.1 秒近くから 10 秒まで広く散る" caption="失敗の回数ごとの待ち時間（40 クライアント分）" align="center" >}}

full jitter は、待ち時間を 0 から破線（ジッターなしの値）までに散らすので、短い待ちも出ます。equal jitter は、破線の半分は必ず待つので、待ちの最小値が保たれます。decorrelated jitter は、失敗の回数ではなく前回に引いた値から次の範囲を決めるので、同じ回数でもクライアントごとの待ち時間の幅が広くなります。

Brooker 氏は記事で、楽観的な排他制御で 1 つの値を奪い合うクライアントのシミュレーションで、full jitter が仕事量（呼び出しの数）が最も少なく、equal jitter は時間も仕事量も劣ると結論しています。どれも、ジッターなしよりは仕事量と時間の両方が減りました。

<br>

[gRPC](https://grpc.io/) の再試行の仕様（gRPC の設計提案の文書 [gRFC A6](https://github.com/grpc/proposal/blob/504a70cb2244ecb064e3078437e7c4c0df95e42a/A6-client-retries.md)）は、別の形のジッターを使います。gRFC A6 は n を再試行の回数でカウントし、n 回目の再試行は `min(initialBackoff × backoffMultiplier^(n-1), maxBackoff) × random(0.8, 1.2)` の後に送ります。指数バックオフの値の前後 20% に散らす形で、大勢のクライアントが同時にサーバーへリクエストを送らないためと説明されています。

---

### 落ちたサーバーに 1,000 件が戻る実験

ジッターの有無で負荷の山と回復までの時間がどれだけ変わるかは、Python の標準ライブラリだけで書いたシミュレーションでカウントしました（バージョンと機材は [lab/README.md](https://github.com/nao1215/debimate/blob/main/content/notes/distributed-systems/retry-backoff/lab/README.md) に記録）。条件は次の通りです。

| 項目 | 値 |
|---|---|
| クライアント | 1,000。全員が t = 0 に 1 回ずつリクエストを送る |
| サーバーの容量 | 10 ms あたり 5 件（毎秒 500 件）。超えた分は無作為に選んで失敗を返す |
| 最初の停止 | t = 0〜1 s は起動中で、全てのリクエストに失敗を返す |
| 過負荷での停止 | 直近 100 ms の到着が容量の 2 倍（100 件）を超えると落ち、1 s 止まる |
| 再試行 | 回数の上限なし。全員が成功するか 120 s で打ち切る |
| 方式 | 即時（次の 10 ms）、固定 1 s、指数（0.1 s × 2^n、上限 10 s）、指数に 3 種のジッター |

過負荷で落ちる条件は、到着が容量を大きく超えるとサーバーがレスポンスを返せなくなる様子を単純にした仮定です。実際のサーバーでは、落ちる代わりにレスポンスが遅れて timeout が増えるなど、壊れ方はさまざまです。

以下は、10 ms ごとの処理の抜粋です。`CAPACITY` は 10 ms あたりの容量の 5 件、`recent` は直近 100 ms（`WINDOW` = 10 回分）の 10 ms ごとの到着数を並べた配列、`CRASH_LIMIT` は落ちる閾値の 100 件、`RESTART` は止まっている 1 s です。

```python
for t in range(ticks):
    batch = schedule[t]                        # この 10 ms に届く要求
    recent[t % WINDOW] = len(batch)
    if t >= down_until and sum(recent) > CRASH_LIMIT:
        down_until = t + int(RESTART / TICK)   # 過負荷で落ちる
    if t < down_until:
        ok = set()                             # 止まっている間は全て失敗
    else:
        ok = set(rng.sample(batch, min(CAPACITY, len(batch))))
    for c in batch:
        if c in ok:
            done += 1
            continue
        failures[c] += 1
        w = policies[c].wait(failures[c], rng)  # 方式ごとの待ち時間
        schedule[t + 1 + int(round(w / TICK))].append(c)
```

乱数の seed を 0〜19 に固定して 20 回ずつ走らせた結果が、次の出力です（全体は [lab/herd_output.txt](https://github.com/nao1215/debimate/blob/main/content/notes/distributed-systems/retry-backoff/lab/herd_output.txt)）。

```text
$ python3 herd.py herd.json
strategy        finish s (mean, min-max)     requests (mean, min-max)  crashes
immediate        120.00 (120.00-120.00)    12000000 (12000000-12000000)    119.0 (20 unfinished)
fixed 1s         120.00 (120.00-120.00)      119000 (119000-119000)    118.0 (20 unfinished)
exponential      120.00 (120.00-120.00)       17000 ( 17000- 17000)     14.0 (20 unfinished)
full jitter       12.03 (  9.97- 14.10)        6148 (  6046-  6571)      1.1
equal jitter      11.99 ( 11.39- 18.75)        6138 (  6084-  6182)      2.0
decorrelated      12.86 ( 10.41- 15.20)        8151 (  7404-  8500)      2.9
```

{{< figure src="images/retry-backoff_summary.webp" alt="左は全員が成功するまでの時間。即時、固定 1 秒、ジッターなしの指数は 120 秒で打ち切り。full jitter は 12.0 秒、equal jitter は 12.0 秒、decorrelated は 12.9 秒。右はサーバーに届いたリクエストの総数で、即時が 12,000,000、固定 1 秒が 119,000、指数が 17,000、full jitter が 6,148、equal jitter が 6,138、decorrelated が 8,151" caption="方式ごとの、全員が成功するまでの時間とリクエストの総数（seed 0〜19）" align="center" >}}

ジッターの無い 3 つは、20 回のどれも 120 s までに終わりませんでした（打ち切りの時刻を 120 s として平均しています）。即時は 10 ms ごとに 1,000 件が届き続け、固定 1 s は起動し直すたびに 1,000 件が同時に届き、どちらも毎秒落ち続けています。ジッターなしの指数バックオフは、待ち時間が伸びて落ちる間隔は空きましたが、1,000 件は最後まで同じ 10 ms に揃ったままで、上限の 10 s ごとに落ちました。待ち時間に乱数を使わないので、どの seed でも同じ数字でした。

<br>

ジッターを入れた 3 つは、約 10〜19 s で全員が成功しました。落ちた回数は、20 回の平均で full jitter が 1.1 回、equal jitter が 2.0 回、decorrelated jitter が 2.9 回です。どれも起動の直後に 1 回は落ちています。最初の数回は待ち時間が短く、起動時にカウントする直近 100 ms の到着には、1 s の停止中に届いた分も含まれるからです。それ以降は、到着が容量の近くに均されます。

<br>

最初の送信を 0〜0.9 s に散らした条件（[lab/herd_spread_output.txt](https://github.com/nao1215/debimate/blob/main/content/notes/distributed-systems/retry-backoff/lab/herd_spread_output.txt)）でも、ジッターなしの指数バックオフは終わりませんでした。固定 1 s は平均 16.89 s（下の図の seed 0 では 16.2 s）で終わったものの、その間に平均 11.7 回落ちています。最初の時刻が多少ずれていても、送り直す間隔が全員で同じなら、ずれは広がりません。以下は、この条件の seed 0 での到着数です。

{{< figure src="images/retry-backoff_spread.webp" alt="最初の送信を 0〜0.9 秒に散らした時の到着数。上段の固定 1 秒は、最初は幅 0.9 秒ほどだった到着のかたまりが約 1 秒ごとに戻り、サーバーは 13 秒ごろまで繰り返し落ち、16.2 秒で全員が成功する。下段のジッターなしの指数バックオフは、最初の幅以内のかたまりが 3 秒、6.5 秒、13 秒、23 秒に戻ってきて、そのたびに落ちる" caption="最初の送信を 0〜0.9 s に散らした時の到着数（seed 0）" align="center" >}}

どちらも、最初の 0.9 s に送信したクライアントのうち、再試行するクライアント同士では送信時刻の差が保たれます。固定 1 s が最後に終わるのは、毎回少しずつ成功してかたまりが縮み、13 s ごろに落ちる閾値を下回ったからです。ジッターを入れると、再試行のたびにこの時刻の差が変わります。

3 種のジッターで全員が成功するまでの時間の差は、最初に同時送信した実験では小さく出ました。decorrelated jitter だけはリクエストの総数が 3 割ほど多く、短い待ちを引き続けるクライアントが残るためと考えられます。Brooker 氏の記事で equal jitter が最も遅かったのとは違う結果で、仮定（奪い合いか、容量か）が変われば順位も変わります。

---

### 再試行してよい失敗

再試行して良いのは、時間が経てば成功し得る失敗だけです。Amazon Builders' Library の記事では、クライアントのエラーは同じリクエストのままでは後でも成功しないので再試行せず、サーバーのエラーは次の試行で成功し得る、と分けて扱われています。HTTP なら、[400 番台の多く](https://www.rfc-editor.org/rfc/rfc9110#section-15.5)（不正なリクエスト・権限が無い）は再試行しても結果が変わりません。

一方で、サーバーが「後でなら受け付ける」と伝えるレスポンスもあります。[503 Service Unavailable](https://www.rfc-editor.org/rfc/rfc9110#section-15.6.4) と [429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585#section-4)（[レート制限](/notes/distributed-systems/rate-limiting/)で断られた時）は、[Retry-After](https://www.rfc-editor.org/rfc/rfc9110#section-10.2.3) ヘッダーで待つ秒数か日時を返せます。この値があれば、自分のバックオフより優先するのが一般的です。

<br>

gRPC は、再試行して良い状態コードを `retryableStatusCodes` で列挙させます。以下は、gRFC A6 の例です。

```json
"retryPolicy": {
  "maxAttempts": 4,
  "initialBackoff": "0.1s",
  "maxBackoff": "1s",
  "backoffMultiplier": 2,
  "retryableStatusCodes": ["UNAVAILABLE"]
}
```

gRPC の[状態コードの説明](https://github.com/grpc/grpc/blob/d825c2699f541669164c31e606678a7ba451a0fa/doc/statuscodes.md)では、`UNAVAILABLE` は一時的な状態で、バックオフ付きの再試行で直る可能性が高いとされています。一方で、`INVALID_ARGUMENT` のようなリクエスト自体の誤りは、何度送っても失敗します。リクエストそのものがサーバーを落とす場合はもっと悪く、ロードバランサーが再試行するたびに別の台が落ちます。設定を変えていない nginx が 1 回のリクエストを 8 台に順に渡し、8 台が全て落ちた実験は [Cell-based Architecture](/notes/software-architecture/cell-based-architecture/) で扱っています。

<br>

もう 1 つの条件は、リクエストの副作用です。timeout は「処理されなかった」ことを意味しません。サーバーが処理を終えた後にレスポンスだけが失われたリクエストを再試行すると、課金や注文が 2 回作られます。

Amazon Builders' Library の記事では、副作用のある API は冪等性（idempotency、同じリクエストを何度受けても結果が 1 回分になる性質）を備えない限り再試行して安全ではない、とされています。gRFC A6 も、`INTERNAL` で失敗した削除のリクエストは既に削除が済んでいる可能性があり、冪等なメソッドでなければ再試行しないよう求めています。再試行する側は、リクエストごとに一意の値（冪等キー）を付け、再試行でも同じ値を送るなどして、同じリクエストだとサーバーが見分けられる形で送ります。冪等キーの作り方は [Idempotency](/notes/distributed-systems/idempotency/) で扱っています。

---

### 回数の上限と再試行の予算

待ち時間を散らしても、下流が長く止まっていれば、再試行の分だけ負荷は増えます。そのため、再試行は回数でも抑えます。

1 つ目は、1 件のリクエストあたりの回数の上限です。SRE 本の [Handling Overload](https://sre.google/sre-book/handling-overload/) には、1 リクエストあたり最大 3 回の試行を上限にし、3 回とも過負荷で断られたら呼び出し元に失敗を返す例が載っています。gRPC の `maxAttempts` は最初の送信を含む試行の回数で、gRFC A6 では 5 より大きい値は 5 として扱われます。

<br>

1 件ごとの上限は、呼び出しが多段になると掛け算になります。以下は、frontend → backend → db の 3 段の呼び出しで、frontend を呼ぶ側・frontend・backend の 3 か所がそれぞれ合計 3 回まで試し、db が失敗し続けた時に、各段に届いた呼び出しの回数です（[lab/layers.py](https://github.com/nao1215/debimate/blob/main/content/notes/distributed-systems/retry-backoff/lab/layers.py)）。

```text
$ python3 layers.py
{'frontend': 3, 'backend': 9, 'db': 27}
```

ユーザーの 1 回の操作が、db には 27 回届きます。段の数を増やした時の増え方は [Backpressure](/notes/distributed-systems/backpressure/) の「タイムアウトと再試行による増幅」で計算しています。Amazon Builders' Library の記事では、安価な操作ではスタックの 1 か所だけで再試行することが勧められています。

<br>

2 つ目は、再試行の予算です。1 件ごとの上限では、全てのリクエストが失敗している時に、負荷が最大の試行回数と同じ倍率まで増えます（後の実験と同じ gRFC A6 の例の最大 4 回なら 4 倍）。予算は、クライアント全体で再試行の量を正常時に送るリクエスト数に対する一定の割合に抑えます。

SRE 本では、クライアントごとに送ったリクエストのうち再試行の割合が 10% 未満の間だけ再試行する方式が挙げられています。Amazon Builders' Library の記事にも、トークンバケットで再試行をクライアントの中で制限する仕組みを 2016 年に AWS SDK に入れたと書かれています。

gRPC の `retryThrottling` は、この考え方をトークンで実装したものです。サーバー名ごとに `maxTokens`（例では 10）から始め、再試行の対象のコードで失敗するか pushback（サーバーからの再試行の指示）を受けるたびに 1 を引き、成功のたびに `tokenRatio`（例では 0.1）を足します。トークンが `maxTokens / 2` 以下の間は再試行しません。

以下は、10 のクライアントで下流が 5〜15 s 止まる実験での、1 クライアント分のトークンの動きです。

{{< figure src="images/retry-backoff_tokens.webp" alt="1 つのクライアントのトークンの残り。下流が止まる 5 秒の前から 5 前後まで下がり、止まった直後の失敗で 0 になる。下流が止まっている 5〜15 秒は再試行がなく、成功もないのでトークンは 0 まで下がった後は増えない。15 秒以降は成功のたびに 0.1 ずつ戻り、19 秒ごろに 5 を超えて再試行できるようになり、25 秒ごろに 10 に戻る" caption="gRPC の retryThrottling での、1 つのクライアントのトークンの残り（seed 0）" align="center" >}}

トークンが 5 以下の間は再試行を予約しません。下流が止まっている 5〜15 s にこのクライアントが送った再試行は 0 件です。止まる前は、新しいリクエストが瞬間的に集まって容量を超えた分が断られるので、トークンは上下しています。15〜17 s に一度戻りかけて 0 まで下がったのも、同じく容量を超えた分が断られたからです。止まった原因が直った後も、成功で 0.1 ずつしか戻らないので、このクライアントが再試行できるようになるのは 4 秒ほど後です。

<br>

予算で負荷がどれだけ変わるかは、[lab/budget.py](https://github.com/nao1215/debimate/blob/main/content/notes/distributed-systems/retry-backoff/lab/budget.py) でカウントしました。10 のクライアントが合計で毎秒約 300 件の新しいリクエストを送り、サーバー（容量と落ちる条件は前の実験と同じ）が t = 5〜15 s の間止まる条件です。再試行は gRFC A6 の例の `retryPolicy`（最大 4 回の試行、`maxAttempts` 4）に従い、予算の有無だけを変えました。

新しいリクエストは[ポアソン到着](/ml/math/probability-distributions/)で、失敗は全て再試行の対象としてカウントします（gRFC A6 でカウントするのは、再試行の対象のコードか pushback だけです）。トークンと再試行の割合はクライアントのプロセスごとに持ち、10% の方式は直近 1 s の送信で割合をカウントします。元に戻った時刻は、停止の終わり以降で、成功が新しいリクエストの 9 割以上の状態が 3 秒続いた最初の秒です。戻らなければ 40 s で打ち切ります。

```text
$ python3 budget.py
policy                          load during outage  crashes after  back to normal at
no retry                           1.00x (1.00-1.00)        0.0       15.0 s (15-15)
4 attempts                         3.89x (3.87-3.90)       25.0       40.0 s (40-40)
4 attempts + gRPC throttling       1.01x (1.01-1.01)        0.0       15.0 s (15-15)
4 attempts + 10% retry ratio       1.25x (1.23-1.26)        0.0       15.0 s (15-15)
```

{{< figure src="images/retry-backoff_budget.webp" alt="上段の予算なしでは、下流が止まった 5 秒から到着が毎秒 1,200 件前後に増え、15 秒で止まった原因が直った後も過負荷で落ち続けて 40 秒まで高いまま。下段の gRPC の retryThrottling では、止まっている間も到着は新しいリクエストの毎秒 300 件前後のままで、15 秒で元に戻る" caption="下流が 5〜15 s 止まった時の 1 秒ごとの到着数（seed 0）" align="center" >}}

予算なしでは、止まっている間の到着が新しいリクエストの 3.89 倍になりました。毎秒約 1,200 件は 100 ms あたり約 120 件で、落ちる閾値の 100 件を超えるので、15 s に止まった原因が直っても、再試行の山で落ち続け、打ち切りの 40 s まで戻りませんでした。原因が消えた後も、新しいリクエストに再試行が上乗せされた負荷で障害が続く状態です。

gRPC の `retryThrottling` では、クライアントごとに、間に成功がなければ多くても 5 回失敗した時点でトークンが 5 以下になり、再び 5 を超えるまで再試行を予約しません。到着は 1.01 倍以内で、15 s で元に戻りました。

再試行の割合を 10% に抑える方式は 1.25 倍でした。到着に占める再試行は約 20% と、10% の倍になりました。本記事の実装は、失敗した時点で割合を見て再試行を決めます。待ち時間の間はまだ送っていないので割合にカウントされず、その間に別の失敗が再試行を決めるため、割合を超えて送ってしまいます。

---

### Circuit Breaker との組み合わせ

[Circuit Breaker](/notes/software-architecture/circuit-breaker/) は、失敗が続く下流への呼び出しを一定時間止め、すぐに失敗を返す仕組みです。再試行の予算と同じく、下流が止まっている間の負荷を減らします。

Amazon Builders' Library の記事によると、ブレーカーはシステムにテストしにくい動作の切り替え（モード）を持ち込み、回復までの時間を延ばすことがあるので、代わりにトークンバケットで再試行を制限しています。予算が絞るのは再試行だけで、最初の 1 回の送信は通します。ブレーカーは、Open（呼び出しを止めている状態）の間は最初の 1 回も止めます。

組み合わせる時は、再試行をブレーカーの外側に置き（再試行の処理がブレーカーを通して呼び出す形）、ブレーカーに断られた呼び出しは再試行しません。断られた呼び出しをやり直しても、すぐに失敗が返るだけだからです。外側と内側で何が変わるかは、Circuit Breaker のノートの「[Timeout と Retry との組み合わせ](/notes/software-architecture/circuit-breaker/#timeout-と-retry-との組み合わせ)」で実験しています。

---

### 利点

- 瞬断や入れ替えのような一時的な失敗が、利用者に見えずに済む
- 指数バックオフとジッターで、同時に失敗したクライアントの再試行が時間方向に散る
- 回数の上限と予算で、下流が止まった時の負荷の増え方に上限を置ける
- 副作用の無いリクエストなら、クライアントのライブラリや SDK の設定だけで導入でき、サーバーの変更が不要

### 欠点

- 失敗が最終的に返るまでの時間が、待ち時間と、追加した各試行でレスポンスを待つ時間の分だけ延びる
- 副作用のあるリクエストは、冪等性が無いと二重に処理される
- 多段の呼び出しで各段が再試行すると、最下段の負荷が掛け算で増える
- ジッターの式・上限・予算の値は、負荷とサーバーの壊れ方次第で最適な値が変わる
- 障害の最中は、再試行の増加が原因なのか症状なのかを見分けにくい

### 適さないケース

- リクエストの誤りや権限不足のように、何度送っても結果が変わらない失敗
- 冪等キーの無い決済や注文の作成のように、二重に処理すると困るリクエスト
- 利用者が画面の前で待っていて、待ち時間の合計が timeout を超える呼び出し
- 呼び出しの多段の途中にあって、上の段が既に再試行している層

最後の項目は、再試行を 1 か所に寄せるためです。SRE 本の Handling Overload では、深いスタックでは、リクエストを断った層のすぐ上の層だけが再試行するべきだとされています。下の段は失敗をそのまま返し、「過負荷なので再試行しない」と分かるレスポンスを付けると、上の段も再試行を控えられます。同じ節には、バックエンドが受け取った再試行の回数から周りの過負荷を推し量り、「overloaded; don't retry」（過負荷なので再試行しない）のレスポンスを返す例もあります。
