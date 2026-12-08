---
title: "Backpressure - 下流の詰まりを上流に伝えて流量を合わせる"
date: 2026-11-10
draft: false
series: ["技術ノート", "Distributed Systems"]
tags: ["distributed-systems", "reliability", "flow-control"]
weight: 11
wrapTables: true
topics: ["Reliability"]
crossTopics:
  software-architecture: ["Resilience Patterns"]
---

バックプレッシャー（backpressure）は、下流の処理が追い付かない時に、その事実を上流に伝えて送る量を減らさせる仕組みです。データを作って送る側を Producer、受け取って処理する側を Consumer と呼ぶと、リクエストやデータは Producer から Consumer に流れ、「待って」の信号は逆向きに流れます。

例えば、アクセスログを集めて検索用の DB（データベース）に入れる処理を考えます。普段は 1 秒に 100 件を処理できていても、セール開始の瞬間にログが 1 秒 200 件に増えると、差の 100 件は毎秒どこかに溜まります。溜まる場所がメモリ上のキューなら、キューは増え続け、ログが DB に入るまでの遅れも伸び続けます。

しかも、上限の無いキューなら、追加は[メモリが尽きる](/notes/computer-systems/oom-killer/)まで成功を返し続けるので、送る側からは異常が見えません。

以下は、この例の速度差をキューの水位で表した図です。上は上限のないキュー、下は満杯を知らされた Producer が空きを待ち、Consumer が取り出した分だけ送る場合です。

{{< figure src="images/backpressure_concept.svg" alt="上の上限なしでは、200 件/秒の流入と 100 件/秒の流出の差でキューの水位が上がり続ける。下の上限ありでは、水位が上限で止まり、「待って」の信号を Producer に返して流入を 100 件/秒に下げる" caption="上限なしのキューとバックプレッシャーの水位" align="center" >}}

<br>

本記事では、Python のローカル実験と RFC の仕組みから、Producer と Consumer の速度差がどこに溜まり、どう上流に伝わるのかを説明します。次の疑問に順に答えます。

- 処理が追い付かない時、キューと待ち時間はどう伸びるのか。
- キューに上限を付けると、何が守られ、何を諦めるのか。
- 送る量は、送る側と受ける側のどちらが決めるのか。
- タイムアウトと再試行は、どんな条件で負荷を何倍にするのか。
- HTTP の API では、下流の詰まりをどうやって上流に伝えるのか。

ネットワーク経路の混雑に合わせて送信量を絞る TCP の[輻輳制御（congestion control）](https://www.rfc-editor.org/rfc/rfc5681)は、受け手の余裕に合わせる本記事の流量制御とは別の仕組みなので、詳しくは説明しません。

---

### 速度差が生むキュー

Producer の到着率（1 秒あたりに届く件数）を λ、Consumer の処理率（1 秒あたりに処理できる件数）を μ とします。λ が μ より小さければ、到着が一時的に偏ってもキューはいずれ空に戻ります。しかし λ が μ を上回る状態が続くと、キュー長は 1 秒ごとに λ − μ 件ずつ増えます。

待ち時間もキュー長に比例して伸びます。キューが先入れ先出し（FIFO）なら、新しく並んだリクエストは、前にいる n 件が処理率 μ で処理し終わるまで待つので、待ち時間はおよそ n ÷ μ 秒です。例えば μ = 100 件/秒で 400 件が並んでいれば、最後尾のリクエストは約 4 秒待ちます。

キュー長が一定に落ち着いている状態では、平均キュー長 L、キューに入る率 λ、平均待ち時間 W の間に [Little の法則](https://doi.org/10.1287/opre.9.3.383) L = λW が成り立ちます。上限のあるキューが満杯で張り付いている時は、キューに入れる率が μ まで下がるので、W = L ÷ μ として待ち時間を見積もれます。λ が μ を上回り続ける間、上限の無いキューは落ち着く点を持たないので、L と W は時間に比例して伸び続けます。

---

### 上限なしと上限ありのキューの実験

Python 標準ライブラリの [asyncio.Queue](https://docs.python.org/3/library/asyncio-queue.html) で、速度差が溜まる様子を確認します。`asyncio.Queue` は `maxsize=0` で上限なし、正の値で上限ありのキューになり、満杯の時に `await put()` は空きが出るまで待ち、`put_nowait()` は `QueueFull` を送出します。

実験の条件は次の通りです。到着は 5 ms ごと（200 件/秒）、処理は 1 件 10 ms（100 件/秒）で、4 秒間だけリクエストを作ります。1 件には 10 KB のデータを持たせ、`tracemalloc` で Python が確保したメモリの最大値を測ります。

比べるのは、上限なし（unbounded）、上限 50 件で満杯なら Producer を待たせる（block）、上限 50 件で満杯なら断る（reject）の 3 つです。

以下は [queue_experiment.py](https://github.com/nao1215/debimate/blob/main/content/notes/distributed-systems/backpressure/lab/queue_experiment.py) の、Producer がキューに入れる部分の抜粋です。block だけは、待たされた分だけ次のリクエストを作る時刻も後ろへずれます。

```python
if mode == "reject":
    try:
        queue.put_nowait(item)
    except asyncio.QueueFull:
        stats["rejected"] += 1
else:
    await queue.put(item)  # unbounded は即座に返る。block は空くまで待つ
```

<br>

<details>
<summary>queue_experiment.py の全体</summary>

```python
"""到着率 200 件/秒、処理率 100 件/秒で 3 種類のキューを 4 秒間動かす実験。"""
import asyncio
import json
import sys
import time
import tracemalloc

ARRIVAL_INTERVAL = 0.005  # 5 ms ごとに 1 件到着する（200 件/秒）
SERVICE_TIME = 0.010      # 1 件の処理に 10 ms かかる（100 件/秒）
DURATION = 4.0            # 4 秒間だけ要求を作る
MAXSIZE = 50              # 上限ありキューの長さ
PAYLOAD = 10_000          # 1 件あたり 10 KB のデータを持たせる


async def run(mode):
    queue = asyncio.Queue(maxsize=0 if mode == "unbounded" else MAXSIZE)
    stats = {"sent": 0, "rejected": 0, "done": 0,
             "samples": [], "waits": []}
    start = time.monotonic()

    async def producer():
        n = 0
        while True:
            now = time.monotonic() - start
            if now >= DURATION:
                return
            item = (time.monotonic(), bytes(PAYLOAD))
            if mode == "reject":
                try:
                    queue.put_nowait(item)
                except asyncio.QueueFull:
                    stats["rejected"] += 1
            else:
                await queue.put(item)  # unbounded は即座に返る。block は空くまで待つ
            stats["sent"] += 1
            n += 1
            if mode == "block":
                await asyncio.sleep(ARRIVAL_INTERVAL)  # 待たされた分だけ後ろへずれる
            else:
                # 到着は外から決まった時刻に来る（遅れても取り戻す）
                await asyncio.sleep(max(0, n * ARRIVAL_INTERVAL - now))

    async def consumer():
        while True:
            enqueued, _ = await queue.get()
            stats["waits"].append((time.monotonic() - start,
                                   time.monotonic() - enqueued))
            await asyncio.sleep(SERVICE_TIME)
            stats["done"] += 1

    async def sampler():
        while True:
            stats["samples"].append((time.monotonic() - start, queue.qsize()))
            await asyncio.sleep(0.1)

    tracemalloc.start()
    tasks = [asyncio.create_task(consumer()), asyncio.create_task(sampler())]
    await producer()
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    for t in tasks:
        t.cancel()
    stats["peak_mb"] = peak / 1_000_000
    stats["left"] = queue.qsize()  # 4 秒の時点でまだ並んでいる件数
    return stats


def main():
    results = {}
    print(f"{'mode':<10}{'sent':>6}{'rejected':>9}{'done':>6}"
          f"{'left':>6}{'max_wait_s':>11}{'last_wait_s':>12}{'peak_MB':>9}")
    for mode in ["unbounded", "block", "reject"]:
        s = asyncio.run(run(mode))
        results[mode] = s
        print(f"{mode:<10}{s['sent']:>6}{s['rejected']:>9}{s['done']:>6}"
              f"{s['left']:>6}{max(w for _, w in s['waits']):>11.2f}"
              f"{s['left'] * SERVICE_TIME:>12.2f}{s['peak_mb']:>9.1f}")
    if len(sys.argv) > 1:
        with open(sys.argv[1], "w") as f:
            json.dump(results, f)


main()
```

</details>

<br>

Python 3.14.4 で実行した結果です。ローカルのタイマー精度に左右されるので、数値は実行のたびに少し変わります。

```text
$ python3 queue_experiment.py results.json
mode        sent rejected  done  left max_wait_s last_wait_s  peak_MB
unbounded    800        0   376   423       2.12        4.23      4.4
block        430        0   379    50       0.54        0.50      0.6
reject       800      372   377    50       0.54        0.50      0.6
```

列の意味は、`sent` が Producer の作った件数、`rejected` が断った件数、`done` が処理を終えた件数、`left` が 4 秒の時点でまだ並んでいる件数です。`max_wait_s` はリクエストを作ってから Consumer が取り出すまでの実測時間の最大値、`last_wait_s` は `left` の件数を公称の 1 件 10 ms で処理した場合に、実験終了時点から最後尾の処理を始めるまでの時間の見積もりです。

キュー長と待ち時間を時系列で描くと、以下の通りです。

{{< figure src="images/queue_growth.svg" alt="到着 200 件/秒・処理 100 件/秒で 4 秒動かした結果。上限なしのキューは長さも待ち時間も直線的に伸び、上限 50 件のキューは block と reject のどちらも 50 件と約 0.5 秒で頭打ちになる" caption="3 種類のキューで測ったキュー長と待ち時間の推移" align="center" >}}

上限なしのキュー（図の unbounded）は、800 件全てを受け付け、1 件も断っていません。しかし処理を終えたのは 376 件、処理中が 1 件で、423 件はメモリ上に並んだまま、最後尾は 4 秒以上待つ見込みです。Python が確保したメモリの最大値も 4.4 MB と、上限ありの 7 倍に増えました。4 秒で止めたので小さな値ですが、この速度差が続く限り、キュー長と待ち時間の線は伸び続けます。

上限ありの 2 つ（図の bounded: block と bounded: reject）は、キュー長が 50 件、待ち時間が約 0.5 秒で止まりました。設定は 100 件/秒ですが、`asyncio.sleep` が指定より少し長く眠るので、1 件は約 10.6 ms かかり、処理率は約 94 件/秒（4 秒で 377 件）に下がりました。

満杯の時にキューに入れる率はこの処理率と同じなので、Little の法則からキュー内での平均待ち時間は W = 50 ÷ 94 ≒ 0.53 秒となり、測った最大値の 0.54 秒に近い値です。処理率が保たれる間は、上限の長さが待ち時間の上限を決めます。

---

### 上限に達した時の 3 つの選択

キューに上限を付けると、満杯になった時に何をするかを選ぶ必要があります。実験の block と reject に加えて、古いリクエストか新しいリクエストを黙って捨てる（drop）選択もあります。

{{< note-panels caption="どれを選んでも、超過分の負担を誰かが引き受けます。違うのは、その負担がどこに現れるかです。" >}}
- title: 待たせる（block）
  body: 空きが出るまで Producer を止める。
  items:
  - 満杯でもリクエストを捨てない
  - Producer の速度が Consumer に合う
  - Producer の前で別の待ちが生まれる
- title: 捨てる（drop）
  body: 満杯の時にリクエストを黙って捨てる。
  items:
  - Producer は止まらない
  - 送った側は失われたことを知らない
  - 欠けても困らない計測値などで使う
- title: 断る（reject）
  body: 満杯の時にエラーを返す。
  items:
  - Producer が失敗を知り、判断できる
  - 1 件の処理時間に上限があれば、キューでの待ち時間にも上限が付く
  - 再試行の扱いを上流が決める必要がある
{{< /note-panels >}}

block は、Producer が自分の速度を変えられる時に、何も失わずに流量を合わせられます。実験の block では、Producer が 4 秒で作った件数が 430 件まで減り、Consumer の速度に合わせて遅くなりました。ファイルを読んで送るバッチ処理なら、影響はファイルを読む速度が落ちることだけです。

しかし、Producer の前にユーザーからのリクエストが届き続ける構成では、block は待ちを上流に移すだけです。Web サーバーのスレッドが下流の空きを待って止まると、そのスレッドの前に新しいリクエストが並びます。上流が待たされた状態をさらに上流に伝える手段を持たないなら、どこかの層で drop か reject を選ぶ必要があります。

---

### 送る量を決める側

キューの外では、Producer と Consumer の間で「どれだけ送って良いか」を誰が決めるか、3 つの例で比べます。以下の図では、黄土色の積み上がりが、処理や送信を待つリクエストの場所を表します。

{{< figure src="images/backpressure_flow_control.svg" alt="3 段の図。Push は Producer が作った分だけ Consumer に送り、Consumer の手前にリクエストが積み上がる。Pull は Consumer が fetch した分だけが届く。Credit-based は Consumer が request(n) で許可し、Producer は n 件までを送り、残りは Producer の手元で待つ" caption="Push・Pull・Credit-based の送る量の決め方" align="center" >}}

Push は、Webhook（イベントを相手の URL に POST する仕組み）のように Producer が作った分だけ送る方式です。届くまでの遅延が小さい代わりに、Consumer の処理速度が生産速度を下回ると、超過分が Consumer 側に溜まります。

[Apache Kafka](https://kafka.apache.org/42/design/design/) が Consumer に取りに行かせる Pull 型を選んだ理由の 1 つも、Push 型ではこの状態で Consumer が溢れることです。[Transactional Outbox](../transactional-outbox/) で outbox テーブルからメッセージを取り出して送る処理（relay）も、テーブルから自分の間隔で取り出しに行く Pull 型です。

その代わりに、Pull 型ではデータが無い時も問い合わせを繰り返す無駄が生じます。Kafka は、データが届くまでリクエストを待たせておく long poll でこの無駄を避けています。

Credit-based は、Push の速さを残したまま Pull と同じ上限を付ける方式です。[Reactive Streams](https://www.reactive-streams.org/) では送り手を Publisher、受け手を Subscriber と呼び、Subscriber が `Subscription.request(n)` で受け取れる件数を伝え、[仕様](https://github.com/reactive-streams/reactive-streams-jvm/blob/v1.0.4/README.md)のルール 1.1 で、Publisher が送る `onNext` の総数はそれまでに要求された総数以下と定めています。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    S->>P: request(2)
    P->>S: onNext(1)
    P->>S: onNext(2)
    Note over P,S: 許可を使い切ったので<br/>3 件目は送らない
    S->>S: 処理が終わる
    S->>P: request(1)
    P->>S: onNext(3)
```

上記の図で、Publisher は 3 件目を手元に持っていても、Subscriber の `request(1)` が届くまで送りません。待つ場所が Subscriber のキューではなく Publisher 側になり、Subscriber に届く件数は、それまでに許可した件数を超えません。

なお、`request(Long.MAX_VALUE)` は「事実上無制限」とみなして良いとルール 3.17 にあり、これを呼ぶと、送る件数の上限は Push と変わりません。

TCP も同じ構造です。[RFC 9293](https://www.rfc-editor.org/rfc/rfc9293#section-3.8.6) では、受信側が各セグメントで受け取れるシーケンス番号の範囲（受信ウィンドウ）を広告し、送信側はその範囲に収まるように送ります。アプリケーションが受信バッファを読まなければウィンドウは 0 まで縮み、送信側は新しいデータを送れなくなります。

ちなみに [RFC 9293 の 3.8.6.1](https://www.rfc-editor.org/rfc/rfc9293#section-3.8.6.1) では、受信側がウィンドウを閉じたまま無期限に待つ場面として、RFC 1122 にある「プリンタの紙切れ」の例が引かれています。紙が補充されるまで、送信側はウィンドウが開いたかを確認する小さなセグメント（zero-window probe）を定期的に送りながら接続を保ちます。

[HTTP/2](https://www.rfc-editor.org/rfc/rfc9113#section-5.2) は、1 本の TCP 接続に複数のストリームを載せるので、ストリームごとと接続全体の 2 段でウィンドウを持ちます。初期値はどちらも 65,535 バイトで、対象は DATA フレームだけです。受信側は追加で受け取れるバイト数を `WINDOW_UPDATE` フレームで知らせ、送信側が送れる量を広げます。

この制御は隣り合う 2 点の間だけで閉じています。中継するプロキシは `WINDOW_UPDATE` を次の接続に転送しません（[RFC 9113 の 6.9](https://www.rfc-editor.org/rfc/rfc9113#section-6.9)）。それでも、プロキシの先にある受信側が転送を絞れば、プロキシの受信バッファが埋まり、その影響は間接的に元の送信者まで伝わり得ます。

つまり、各区間がそれぞれ上限を持ち、満杯の時に上流からの受け取りを止めていれば、下流の詰まりは区間ごとの満杯の連鎖として上流に届きます。どこか 1 つの区間に上限の無いバッファがあると、連鎖はそこで止まり、詰まりはそのバッファに溜まります。

---

### タイムアウトと再試行による増幅

Backpressure で流量を絞っても、上流が失敗を再試行で埋め合わせると、届く量は逆に増えます。問題になるのは、下流の遅れがタイムアウトを超えた時です。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant C as 呼び出し側
    participant S as 遅くなったサーバー
    C->>S: リクエスト A
    Note over C: 1 秒でタイムアウト
    C->>S: リクエスト A（再試行）
    Note over S: 1 回目の A を<br/>まだ処理している
    Note over C: 再びタイムアウト
    C->>S: リクエスト A（2 回目の再試行）
    Note over S: 同じ A を 3 つ<br/>抱えている
```

呼び出し側から見ると、遅いだけのサーバーと止まったサーバーは区別が付きません（[Heartbeat](../heartbeat/) と同じ問題です）。呼び出し側がタイムアウトで諦めても、サーバーは 1 回目に受けたリクエストを処理し続けることがあります。そのため、遅いサーバーほど同じリクエストを重ねて抱え、さらに遅くなります。

再試行で同じ処理が 2 回実行されても結果がおかしくならないようにする話は [Idempotency](../idempotency/) で説明しており、ここでは量の話だけをします。

複数の層がそれぞれ独立に再試行すると、回数は掛け算で増えます。次のコードは、最下層が失敗し続け、各層が下の層で失敗するたびに再試行する前提で、1 操作で最下層に届く試行回数の最大値を計算します。`budget10%` の列は、各層の初回試行 100 件につき再試行を 10 件までとした時、最下層に届く試行総数が、再試行しない場合に比べて何倍になるかを示します。

```python
"""各層が独立に再試行した時、最下層に届く試行回数の最大値を計算する。

前提: 1 回のユーザー操作が L 層を順に呼び出す。最下層が失敗し続け、
各層は下の層の失敗を受けるたびに再試行し、全ての試行が最下層まで届く。
"""


def worst_case(retries, layers):
    return (1 + retries) ** layers  # 1 層あたり 1 + retries 回呼ぶ


def retry_only_at_one_layer(retries):
    return 1 + retries  # 拒否した層の直上だけが再試行する


def with_budget(ratio, layers):
    # 単純化: SRE 本の 10% はクライアントごとの再試行の比率で、各層が要求数の
    # ratio 倍までしか再試行しないとみなして層の数だけ掛ける
    return (1 + ratio) ** layers  # 各層の再試行を要求数の ratio 倍までに抑える


print("layers  retry=1  retry=2  retry=3  one-layer(r=3)  budget10%")
for layers in range(1, 6):
    print(f"{layers:>6} {worst_case(1, layers):>8} {worst_case(2, layers):>8}"
          f" {worst_case(3, layers):>8} {retry_only_at_one_layer(3):>15}"
          f" {with_budget(0.1, layers):>10.2f}")
```

```text
$ python3 retry_amplification.py
layers  retry=1  retry=2  retry=3  one-layer(r=3)  budget10%
     1        2        3        4               4       1.10
     2        4        9       16               4       1.21
     3        8       27       64               4       1.33
     4       16       81      256               4       1.46
     5       32      243     1024               4       1.61
```

上記の出力を層の数ごとに描くと、以下の通りです。縦軸は対数です。

{{< figure src="images/backpressure_retry.svg" alt="各層が再試行する 3 本は層が増えるごとに一定の倍率で増え、5 層で 32 倍・243 倍・1024 倍になる。1 層だけが再試行する場合は 4 倍のまま、retry budget 10% では最下層に届く試行総数が 5 層でも元の操作数の 1.61 倍に留まる" caption="下の層を呼び出す層が増えると、最下層に届く試行総数は何倍になるか" align="center" >}}

各層が再試行する線は、対数の軸で直線になります。層を 1 つ足すごとに、同じ倍率が掛かるからです。

3 層がそれぞれ 3 回再試行すると、1 回の操作が最下層では 64 回の試行になります。Google の [SRE 本の Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/) にも、同じ条件の例として 64 回（4³）が出てきます。

AWS の [Timeouts, retries, and backoff with jitter](https://builder.aws.com/content/3EumjoZascWd1oZiEgL8ORlv3qE/timeouts-retries-and-backoff-with-jitter) では、5 層で最下層への呼び出しが 243 倍になる例が紹介されています。243 は 3⁵ で、1 層あたり合計 3 回の試行として計算した値なので、上記の出力にある retry=2 の列と同じ値です。下流が遅れて失敗し、各層が上限まで再試行すると、この最大値に達します。

増幅を抑える方法のうち 2 つは、上記の出力にある右 2 列に対応します。

- 再試行する層を 1 つに絞る。拒否した層の直上だけが再試行し、それより上には「過負荷なので再試行しない」というエラーを返す（SRE 本の [Handling Overload](https://sre.google/sre-book/handling-overload/)）
- 再試行の回数に上限（retry budget）を設ける。同じ章の例は、1 リクエストあたり最大 3 回に加えて、クライアントごとに再試行をリクエスト数の 10% までに抑える形で、上記の計算では 5 層でも約 1.6 倍に収まる
- 再試行の間隔を指数的に延ばし（[指数バックオフ](../retry-backoff/)）、乱数で散らす（jitter）。散らさないと、同時に失敗したクライアントが同時に再送し、負荷の山が周期的に戻ってくる

---

### 下流の遅延を上流に伝える方法

HTTP の API には、リクエストの件数を `request(n)` のように許可する仕組みが無いので、サーバーは断るレスポンスで詰まりを伝えます。[RFC 6585](https://www.rfc-editor.org/rfc/rfc6585#section-4) の 429 Too Many Requests は、クライアントが[一定時間に送りすぎた](../rate-limiting/)時のレスポンスです。[RFC 9110](https://www.rfc-editor.org/rfc/rfc9110#section-15.6.4) の 503 Service Unavailable は、一時的な過負荷や保守で処理できない時のレスポンスです。

どちらも `Retry-After` ヘッダで、次に送るまで待つ秒数か日時（例えば `Retry-After: 30`）を付けられます。

上限ありのキューが満杯になった時に 503 を返す処理は、load shedding（負荷の一部を意図的に捨てる処理）の一種です。クライアントがタイムアウトする状況では、全部を遅く処理して全部をタイムアウトさせるより、一部を早く断って残りを時間内に返す方が、成功するリクエストの数は多くなります。しかし、断る処理にもコストがかかります。リクエストの解析や認証の後で断るなら、その分の CPU は使ってしまいます。

詰まりを判断する基準は、キュー長より待ち時間の方が向いています。100 件のキューでも、1 件 1 ms で処理できるなら 0.1 秒、1 件 1 秒かかるなら 100 秒待つからです。

ネットワーク機器のキュー管理アルゴリズム [CoDel（RFC 8289）](https://www.rfc-editor.org/rfc/rfc8289)は、パケットのキュー長ではなくキューに滞在した時間を見て、滞在時間が目標を超えた状態が続いた時に捨て始めます。サーバーのキューでも、取り出したリクエストの待ち時間が閾値を超えていたら処理せずに断る、という形で応用できます。

待ち時間の判断は、リクエストに期限を持たせると層を越えて伝わります。deadline propagation は、最上位の層が期限（deadline）を決めて下の層に渡し、各層が期限を過ぎたリクエストを処理せずに捨てる方法です（SRE 本の Addressing Cascading Failures）。これにより、呼び出し側が既に諦めたリクエストの処理をサーバーが新しく始める状態を避けられます。

似た目的の仕組みに [Circuit Breaker](/notes/software-architecture/circuit-breaker/) があります。Circuit Breaker は、失敗が続いている下流への呼び出しを一定時間止める仕組みです。Backpressure は、下流が処理できる量に流量を合わせる仕組みで、下流が正常に動いていても速度差があれば働きます。そのため 2 つは併用できます。

---

### 利点

- メモリとキュー長に上限が付き、過負荷で Consumer のプロセスが落ちる事態を避けられる
- 1 件の処理時間に上限があれば、待ち時間にも上限が付き、受け付けたリクエストは一定時間内に処理される見込みが立つ
- 上流が、下流の遅れをエラーや速度の低下として知ることができる
- 一部を断ることで、残りのリクエストを時間内に成功させられる

### 欠点

Backpressure は、受け付ける量を下流の処理能力に合わせます。その代わりに、次の制約があります。

- 超過分のリクエストは待たされるか断られるので、上流かユーザーが失敗を受け止める必要がある
- block を選ぶと、上流のスレッドや接続が止まり、待ちが上流に移るだけになる場合がある
- 上限の長さや待ち時間の閾値を負荷に合わせて決める必要があり、小さすぎると一時的な山でも断ってしまう
- 経路のどこか 1 か所に上限の無いバッファがあると、信号がそこで途切れる

### 適さないケース

- 到着が処理能力を上回るのが一瞬だけで、上限なしのキューでも十分に吸収できる場合
- Producer が速度を落とせず、断ったリクエストの行き場も無い場合（センサーの計測値を落とすしかない時など）
- 断られたリクエストを上流が即座に再試行し、再試行の上限もバックオフも無い場合

最後の項目は、Backpressure の信号が上流で再試行に変換されてしまう状態です。429 や 503 を返しても、上流がすぐに再送するなら負荷は減りません。断る側の上限と、再試行する側の上限とバックオフは、合わせて設計します。
