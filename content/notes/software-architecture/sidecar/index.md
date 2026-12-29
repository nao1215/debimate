---
title: "Sidecar - 同じ Pod に置く補助コンテナの起動と停止"
date: 2026-08-08
draft: false
series: ["技術ノート", "Software Architecture"]
tags: ["software-architecture", "design-pattern", "kubernetes"]
weight: 5
wrapTables: true
topics: ["Container Patterns"]
---

Kubernetes の Job（完了したら終わるバッチ処理）に、ログを送るコンテナを 1 つ足しただけで、Job が終わらなくなることがあります。処理のコンテナは 5 秒で終わっているのに、`kubectl get jobs` で見ると完了の数は 0 のままです。以下は、ローカルの Kubernetes v1.34.0 で、同じ処理の Job を 3 通りの構成で動かした結果です。

{{< figure src="images/sidecar_jobs.webp" alt="3 つの Job の時間の流れ。普通のコンテナとして同居させると、main は 5 秒で終わるが log-shipper（sidecar）は動き続け、30 秒後も Job は未完了。Sidecar Containers にすると Job は完了するが、sidecar が SIGTERM を無視すると main の終了の約 30 秒後に強制終了され（exit 137）、完了まで 42 秒。SIGTERM で止まる sidecar なら main の 1 秒後に終わり、12 秒で完了する" caption="同じ Job を 3 通りの構成で動かした時の、main と sidecar の終わり方" align="center" >}}

足したコンテナのように、主となるアプリケーションと同じ実行単位に置き、ログの転送や通信の仲介のような共通の機能を足す補助コンテナを Sidecar と呼びます。実行単位とは、同じマシンにまとめて置かれ、まとめて作られ消されるコンテナの集まりで、Kubernetes の [Pod](https://kubernetes.io/docs/concepts/workloads/pods/) や Amazon ECS の Task です。

図の 2・3 段目の Sidecar Containers は、sidecar を扱うために Kubernetes に入った機能の名前で、2 段目と 3 段目の違いは、sidecar が停止の合図（SIGTERM）に従って止まるかどうかだけです。図の 1 段目の Job が終わらないのも、2 段目が 42 秒も掛かるのも、sidecar がいつ止まるかを誰が決めるのか、という問題です。

<br>

本記事では、sidecar をこれから足す人と、既存のシステムで sidecar に出会った人に向けて、次の疑問に答えます。

- 機能をライブラリや同じコンテナに入れず、なぜ別のコンテナに置くのか。
- 同じ Pod のコンテナは、何を共有し、何を分けるのか。
- sidecar を足した Job が終わらないのは、なぜか。
- Kubernetes の Sidecar Containers で、何が直り、何が残るのか。
- 起動の直後に、sidecar 経由の通信が失敗するのは、なぜか。
- sidecar をやめて、ノード（マシン）ごとに置く構成は、何を解決するのか。

実験には、[kind](https://kind.sigs.k8s.io/)（Docker の上で Kubernetes を動かすツール）で作った 1 台のクラスタを使いました。

---

### 機能を足す 4 つの置き場所

ログの転送のような共通の機能は、sidecar の他にも置き場所があります。以下は、Go・Java・Python で書いた 3 つのアプリケーションにログの転送を足す場合の比較です。

| 置き場所 | 実装の数 | 資源の上限 | 更新するもの | 動く数 |
|---|---|---|---|---|
| ライブラリ | 言語の数（3） | アプリと共有 | 各アプリ | アプリと同じ |
| 同じコンテナに同梱 | 1 | アプリと共有 | アプリのイメージ | アプリと同じ |
| sidecar | 1 | コンテナごと | sidecar のイメージ | Pod ごとに 1 つ |
| ノードごとに 1 つ | 1 | コンテナごと | そのコンテナだけ | ノードごとに 1 つ |

表の「同じコンテナに同梱」は、1 つのコンテナの中で 2 つのプロセスを動かす方式です。「ノードごとに 1 つ」は、マシン（Kubernetes ではノード）ごとに 1 つ置く方式で、Kubernetes では [DaemonSet](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/) で置きます。資源の上限は CPU とメモリの上限で、例えば Istio で注入した sidecar のイメージを入れ替える時は Pod を作り直します。

sidecar の強みは「実装の数」と「資源の上限」の列です。実装は 1 つで済み、言語を問わず同じイメージを付けられます。

コンテナごとに上限を設定した例です。転送先が止まってログ転送のプロセスがメモリを使い切り、そのコンテナの上限に達すると、[OOM Killer](/notes/computer-systems/oom-killer/) がプロセスを止めます。止められるのはログ転送のコンテナだけで、上限を共有していないアプリケーションまでは及びません。同梱の方式では、2 つのプロセスが 1 つの上限を分け合います。cgroup v2 で動く Kubernetes のデフォルトでは、上限を超えるとコンテナで動くプロセスがまとめて止められるので、原因はログの転送なのにアプリケーションも止まります。資源を用途ごとに区切って、1 つの用途の失敗を他に広げない考え方は、[Bulkhead](/notes/software-architecture/bulkhead/) と同じです。

一方で、「動く数」の列が弱みです。Pod を 100 個動かせば sidecar も 100 個動き、それぞれに確保しておく CPU とメモリの量（requests）を指定すれば、その枠が Pod の数だけ予約されます。

---

### 共有するものと分けるもの

<br>

<details><summary>余談: Sidecar という名前とパターン</summary>

Kubernetes の文脈では、Brendan Burns 氏が 2015 年 6 月に公開したブログ「[The Distributed System ToolKit: Patterns for Composite Containers](https://kubernetes.io/blog/2015/06/the-distributed-system-toolkit-patterns/)」が、よく見かける 3 つのパターンとして、メインのコンテナを拡張し強化する Sidecar、通信を仲介する [Ambassador](../ambassador/)、出力の形を揃える [Adapter](../adapter/) を紹介しました。翌年の論文「[Design Patterns for Container-based Distributed Systems](https://www.usenix.org/conference/hotcloud16/workshop-program/presentation/burns)」でも、同じ 3 つに分けています。sidecar という語自体は、それより前の 2014 年に Netflix が公開した [Prana](https://github.com/Netflix/Prana) の説明文「A Sidecar for your Netflix PaaS based Applications」（Netflix の PaaS で動くアプリケーションのための sidecar）にも出てきます。今の Kubernetes の周辺では、通信を仲介するプロキシも含めて、同居する補助コンテナ全般を sidecar と呼ぶことが多く、本記事もその広い意味で使っています。

</details>

<br>

sidecar が隣のアプリケーションに機能を足せるのは、同じ Pod のコンテナが一部の資源を共有するからです。以下は、Web サーバーのログを転送する構成の図です。

{{< figure src="images/sidecar_concept.webp" alt="実行単位の枠の中で main（Web サーバー）と sidecar（log-shipper）の 2 つの箱が重なり、重なった領域に双方がマウントした volume と共有のネットワークが 1 つずつある。コンテナイメージと資源の上限は重ならない部分にそれぞれ別々に置かれ、クライアントは main を呼び、sidecar は main が volume に書いたログを読んで外のストレージに送る" caption="main と sidecar が共有するものと分けるもの（資源の上限を個別に設定した例）" align="center" >}}

Kubernetes の Pod では、コンテナはネットワークを共有するので、互いを `localhost` とポート番号で呼べます。ファイルは volume で共有します。volume は Pod に宣言するファイルの置き場で、双方のコンテナがマウントすれば同じ内容が見えます。Web サーバーはログをファイルに書くだけで、転送先も再試行も知りません。

図では、イメージと資源の上限をコンテナごとに分けています。異常終了したコンテナの再起動も、コンテナごとです。何をどこまで分けられるかは実行基盤ごとに違い、デフォルトが分離とは限りません。Amazon ECS には、コンテナの停止を Task の全体に波及させるかを決める `essential` という設定があり、[公式ドキュメント](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task_definition_parameters.html)によるとデフォルトは true です。そのままでは sidecar が止まると Task ごと止まるので、切り離したい sidecar は明示的に false にします。

---

### sidecar を足した Job が終わらない理由

最初の図で 1 段目は、次のマニフェストです。処理のコンテナ `main` は 5 秒で終わり、ログを送る想定の `log-shipper` は動き続けます。`restartPolicy: Never` はコンテナを再起動しない、`backoffLimit: 0` は失敗した Job を再試行しない設定です。

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: job-plain
spec:
  backoffLimit: 0
  template:
    spec:
      restartPolicy: Never
      containers:
      - name: main
        image: busybox:1.37
        command: ["sh", "-c", "echo work; sleep 5; echo done"]
      - name: log-shipper
        image: busybox:1.37
        command: ["sh", "-c", "while true; do sleep 1; done"]
```

30 秒後に Job と Pod のコンテナを見ると、次の通りでした（出力は抜粋）。

```text
succeeded:   active: 1  start: 2026-11-11T14:11:19Z
log-shipper: {"running":{"startedAt":"2026-11-11T14:11:19Z"}}
main: {"terminated":{"exitCode":0,"finishedAt":"2026-11-11T14:11:24Z","reason":"Completed",...}}
```

`main` は 5 秒で正常に終わっていますが、成功した Pod の数（`succeeded`）は空のままで、`active` が 1 です。この Job が完了するのは Pod が成功で終わった時で、Pod は `containers` に並べたコンテナが全て終わるまで終わりません。`log-shipper` は `main` が終わったことを知らないので動き続け、Job はいつまでも終わりません。

この問題は、2016 年 5 月に Kubernetes の [Issue](https://github.com/kubernetes/kubernetes/issues/25908) として報告されました。当時の対処は、sidecar に `main` の終了を検知させ、自分で止まるように改造することでした。例えば、`main` が終わる時に共有 volume にファイルを置き、sidecar がそれを見つけて止まる方法です。

#### Sidecar Containers で直る箇所

Kubernetes の [Sidecar Containers](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/) は、1.29 以降はデフォルトで使え、1.33 で正式な機能になりました。`initContainers` は本来、`main` より前に順に動いて終わる準備用のコンテナを書く所です。そこに `restartPolicy: Always` を付けて置くと、終わらずに動き続ける sidecar として扱われます。Kubernetes は sidecar を `main` より先に起動し、`main` が終わったら sidecar を止めに行くので、sidecar が Pod の完了を妨げません。最初の図では、下の 2 段とも Job が始まってから `main` が終わるまでに 7 秒掛かっています。先ほどのマニフェストとの違いは、`log-shipper` を `initContainers` に移し、`restartPolicy: Always` を付けたことです。

```yaml
      initContainers:
      - name: log-shipper
        image: busybox:1.37
        restartPolicy: Always
        command: ["sh", "-c", "while true; do sleep 1; done"]
      containers:
      - name: main
        image: busybox:1.37
        command: ["sh", "-c", "echo work; sleep 5; echo done"]
```

この Job は完了しました。ただし、最初の図で 2 段目のように、完了までに 42 秒掛かりました。

```text
succeeded: 1  start: 2026-11-11T14:11:49Z  completion: 2026-11-11T14:12:31Z
main: finished 2026-11-11T14:11:56Z exit 0
log-shipper: finished 2026-11-11T14:12:27Z exit 137
```

`log-shipper` が止まったのは `main` の約 30 秒後です。終了コード 137 は 128 にシグナルの番号 9 を足した値で、強制終了の SIGKILL で止められたことと合います。Job の完了が記録されたのは、さらに 4 秒後でした。Kubernetes は、`main` が止まった後に sidecar へ SIGTERM を送り、止まるのを待ちます。待つ長さは Pod の [terminationGracePeriodSeconds](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination) で、デフォルトは 30 秒です。`docker stop` が SIGTERM の後にデフォルトでは 10 秒待って SIGKILL を送るのと同じ形です。

実験の `log-shipper` は、コンテナで最初に動くプロセス（PID 1）のシェルが回す無限ループです。PID 1 のプロセスは、SIGTERM を受け取る処理を書いていなければ SIGTERM を無視するので、止まらずに 30 秒待たされた後、強制終了されました。

#### 残る箇所: sidecar が止まり方を知っていること

SIGTERM を受けたら止まるように、`log-shipper` のコマンドに `trap` を足しました。

```yaml
        command: ["sh", "-c", "trap 'echo got SIGTERM; exit 0' TERM; while true; do sleep 1; done"]
```

```text
succeeded: 1  start: 2026-11-11T14:12:31Z  completion: 2026-11-11T14:12:43Z
main: finished 2026-11-11T14:12:38Z exit 0
log-shipper: finished 2026-11-11T14:12:39Z exit 0
```

`log-shipper` は `main` の 1 秒後に終了コード 0 で止まり、Job は最初の図で 3 段目のとおり 12 秒で完了しました。Sidecar Containers が決めるのは「いつ止めるか」で、「止まれるか」は sidecar 自身の作りに残ります。実際にログを転送するソフトウェアなら、SIGTERM を受けた時に、溜めたログを送り切ってから止まるかどうかも確認しておきたいです。処理中の仕事を終えてから止まる手順は、[Graceful Shutdown](/notes/distributed-systems/graceful-shutdown/) のノートで説明しています。

---

### 起動の直後に通信が失敗する理由

プロキシを先に起動しても、待ち受けが始まるまでは接続できません。普通のコンテナとして並べたコンテナは、隣が待ち受けの準備を終えたかを待たずに起動します。通信を仲介するプロキシを sidecar に置き、アプリケーションは `localhost` のプロキシ経由で外と通信する構成では、プロキシが待ち受けを始める前にアプリケーションが接続すると失敗します。

実験では、`main` が起動するとすぐ `localhost:8080` に接続し、プロキシ役のコンテナは待ち受けを始めるまで 3 秒掛かるようにしました。2 つを普通のコンテナとして並べると、次の通りでした。

```text
main: restarts=2 ready=true
proxy: restarts=0 ready=true
-- main の直前（2 回目）の失敗のログ（--previous）
wget: can't connect to remote host (127.0.0.1): Connection refused
```

`main` は接続を拒否されて落ち、2 回再起動した後で繋がりました。以下は、Pod の作成からの時刻で、この結果と、次に試す置き方を並べた図です。

{{< figure src="images/sidecar_startup.webp" alt="動く図。上の段は普通のコンテナとして並べた場合で、0 秒と約 1 秒に起動した main は接続に失敗し、proxy は 1 秒後に起動して Pod 作成から約 4 秒で待ち受けを始める。main は再起動を待たされ（back-off、赤い破線）、17 秒に再起動した回で接続する。下の段は Sidecar Containers と startupProbe の場合で、proxy が 0 秒に起動して約 3 秒で待ち受けを始め、main は 4 秒後に起動して 1 回目で接続する" caption="プロキシの置き方ごとの、Pod の作成から接続に成功した main の起動まで（開始時刻は実測、接続成功はログの connected で確認。待ち受けの開始は sleep 3 からの概算。2 倍速で再生）" align="center" >}}

プロキシは 1 秒後に起動し、マニフェストにある `sleep 3` の分を足すと、待ち受けを始めたのは約 4 秒後です。それでも `main` が繋がったのは、17 秒後に再起動した回でした。失敗を繰り返したコンテナは、再起動の前に待たされるからです。この待ちを back-off と呼びます。同じ Pod で隣にあるコンテナの起動が遅れただけで、アプリケーションが再起動する回数と起動にかかる時間が増えます。監視では「起動直後にだけ時々落ちるアプリ」に見えます。

<br>

プロキシを Sidecar Containers として置き、待ち受けを始めたかを [startupProbe](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) の TCP の接続で確認するようにすると、次の通りでした。

```yaml
  initContainers:
  - name: proxy
    image: busybox:1.37
    restartPolicy: Always
    command: ["sh", "-c", "sleep 3; mkdir -p /www; echo ok > /www/index.html; httpd -f -p 8080 -h /www"]
    startupProbe:
      tcpSocket:
        port: 8080
      periodSeconds: 1
      failureThreshold: 30
```

```text
proxy: restarts=0 ready=true
main: restarts=0 ready=true
-- コンテナの開始時刻
pod created 2026-11-11T14:13:24Z
proxy started 2026-11-11T14:13:24Z
main started 2026-11-11T14:13:28Z
```

Kubernetes は、sidecar の startupProbe が通るまで `main` を起動せず、上の図の下の段のとおり、`main` はプロキシの 4 秒後に起動して、1 回目で繋がりました。止める時は向きが逆で、[公式ドキュメント](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/)によると、`main` が止まってから sidecar を止めます。

他の実行基盤にも、同じことを宣言する手段があります。Amazon ECS では Task 定義の `dependsOn` に `condition: HEALTHY` を書き、補助コンテナに health check を設定しておくと、それが通るまでメインを起動させません。

service mesh は、サービス間の通信をプロキシで仲介し、暗号化や計測をする仕組みです。その実装の 1 つの [Istio](https://istio.io/) には、プロキシが通信を受けられるまでアプリケーションの起動を待たせる [holdApplicationUntilProxyStarts](https://istio.io/latest/docs/reference/config/istio.mesh.v1alpha1/) という設定がありますが、デフォルトは false です。どの手段も無い実行基盤では、アプリケーションのコードに接続の再試行を書くことになり、その間隔は [Retry and Backoff](/notes/distributed-systems/retry-backoff/) の考え方で決めます。

---

### sidecar をやめる構成

sidecar の弱みは、表の「動く数」でした。Pod ごとに 1 つ動くので、requests を指定すれば Pod の数だけ資源を予約します。Istio では、注入した sidecar を入れ替える時に Pod を作り直します。以下は、プロキシを Pod ごとに置く場合と、ノードごとに 1 つ置く場合を並べた図です。

{{< figure src="images/sidecar_per_node.webp" alt="左はノードの中の Pod 4 つのそれぞれに proxy がある。右は同じ 4 つの Pod が、ノードに 1 つだけ置いた proxy を共有する" caption="プロキシを Pod ごとに置く場合と、ノードごとに 1 つ置く場合" align="center" >}}

service mesh の Istio は、プロキシの [Envoy](https://www.envoyproxy.io/) を sidecar として全ての Pod に置く方式を長く使ってきました。2022 年 9 月に ambient mesh として発表した方式（今の名前は ambient mode）の[発表のブログ](https://istio.io/latest/blog/2022/introducing-ambient-mesh/)では、sidecar の限界として次の 3 つが挙げられています。

- 入れる・更新するたびに、Pod を作り直す必要がある
- Pod ごとに最悪の負荷に合わせて予約するので、資源が余る
- 通信の捕捉と HTTP の処理が重く、規格外の通信を壊すことがある

3 つ目の通信の捕捉は、Pod の通信を横取りしてプロキシへ回すことです。HTTP の実装が規格に沿わないアプリケーションでは、プロキシが HTTP として解釈し直す所で通信が壊れることがあります。

ambient mode は、暗号化のような基本の処理をノードごとに 1 つのプロキシにまとめ、HTTP の処理が必要な時だけ別のプロキシを通します。2 つの方式の違いは、Istio の[データプレーンの比較](https://istio.io/latest/docs/overview/dataplane-modes/)にまとまっています。ログの転送で DaemonSet を使うのも、同じ考え方です。どちらも、資源の上限と障害の範囲が Pod ごとに独立するという利点を一部手放して、数を減らしています。

---

### sidecar を足す前に確認すること

Job やバッチのように終わる処理に足すなら、Kubernetes 1.29 以降では Sidecar Containers で、`initContainers` に `restartPolicy: Always` を付けて置きます。そのうえで、sidecar が SIGTERM を受けて止まるかを確認します。止まらなかった例でも Job は完了しましたが、デフォルトの猶予時間（約 30 秒）を待ちました。

通信を仲介する sidecar なら、待ち受けを始めたことを startupProbe や `dependsOn` で実行基盤に伝えます。伝えないと、この実験の `main` のように起動の直後に接続を拒否されたアプリケーションが落ち、再起動の回数が増えます。

sidecar が止まった時にアプリケーションも止めるべきかを決めます。ログの転送なら止めない方がよく、通信の仲介なら sidecar が止まると、それを経由する通信も止まります。Amazon ECS では `essential` のデフォルトが true なので、止めないなら明示します。

最後に、全ての Pod に 1 つずつ必要なのかを考えます。言語が 1 つで足したい機能も 1 つならライブラリの方が軽く、全 Pod に同じ処理を置くならノードごとに 1 つ置く方式も候補です。

実験のマニフェスト・実行用のスクリプト・出力の全体は [lab/](https://github.com/nao1215/debimate/tree/main/content/notes/software-architecture/sidecar/lab) にあります。
