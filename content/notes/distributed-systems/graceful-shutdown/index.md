---
title: "Graceful Shutdown - 新しいリクエストが来なくなってから待ち受けを閉じる"
date: 2026-12-05
draft: false
series: ["技術ノート", "Distributed Systems"]
tags: ["distributed-systems", "reliability", "kubernetes", "go"]
weight: 18
wrapTables: true
topics: ["Reliability"]
crossTopics:
  computer-systems: ["Linux / Userland"]
  software-architecture: ["Release / Migration"]
---

サーバーを入れ替えるたびに、ロードバランサーが 502 Bad Gateway を数十件返すことがあります。サーバーは停止を求めるシグナルの SIGTERM を受けてから止まっていて、ログにも異常はありません。以下は、ロードバランサーの背後に Go の HTTP サーバーを A と B の 2 台置き、A に SIGTERM を送った時、A に振られたリクエストの成否を送信時刻順に並べた図で、サーバーの止め方を 4 通りに変えています。

{{< figure src="images/rolling_results.webp" alt="横軸は負荷をかけ始めてからの秒数。2.52 秒に A へ SIGTERM を送り、4.02 秒にロードバランサーが A を外す。シグナルを扱わない場合と、Shutdown を呼ぶが main が先に終わる場合は、SIGTERM の直前に送った処理中のリクエストが切られ、SIGTERM から外されるまでのリクエストが接続を拒否され、失敗は 91 件と 90 件。Shutdown の完了を待つ場合は処理中のリクエストは終わるが、外されるまでのリクエストが拒否され 75 件。ヘルスチェックにだけ 503 を返し、外されてから Shutdown する場合は 0 件" caption="1 台に SIGTERM を送った時、止め方ごとに A に振られたリクエストの成否" align="center" >}}

グレースフルシャットダウン（graceful shutdown）は、プロセスを止める時に、新しいリクエストを受け付けるのをやめ、処理中のリクエストを終えてから終了することです。Kubernetes のローリングアップデート（Pod を 1 つずつ新しいバージョンに入れ替えるデプロイ）、台数を減らすオートスケール、ノードの保守では、サーバーのプロセスが日常的に止められます。止め方を誤ると、止まるたびにリクエストが失敗します。

図の 3 段目は、Go の標準ライブラリにある `Server.Shutdown` を正しく使っていますが、それでも 75 件が失敗しました。失敗したのは、SIGTERM から A が外されるまでの 1.5 秒に A へ振られたリクエストです。A が待ち受けを先に閉じていたので、接続を拒否されました。

処理中のリクエストを守るだけでは足りず、ロードバランサーが送るのをやめてから待ち受けを閉じる必要があります。

<br>

本記事では、サーバーの止め方を書こうとしている人と、デプロイのたびに出る 5xx（500 番台のエラー）に出会った人に向けて、次の疑問に答えます。

- 何もしないサーバーは、SIGTERM を受けた時に何を失うのか。
- Go の `Server.Shutdown` は、何をどの順に止めるのか。
- `Shutdown` の完了を待っても 502 が出るのはなぜか。
- 終わらないリクエストがあると、`Shutdown` はどうなるのか。
- 止まるまでの待ち時間は、Kubernetes の猶予期間にどう収めるのか。

実験は全て自分の PC で動かしました。ロードバランサーは Go で書いた簡単なもので、実際の製品より単純です。

---

### 実験の構成

クライアントは、10 ms ごと（100 件/秒）に POST のリクエストをロードバランサー（図では LB）へ送ります。ロードバランサーはリクエストをサーバー A と B に交互に振り、どちらのサーバーも 1 件を 300 ms で処理します。

ロードバランサーは 1 秒ごとに各サーバーの `/healthz` を呼び、2 回続けて失敗したサーバーにはリクエストを振らなくなります。この確認をヘルスチェック（health check）と呼びます。生きているかを定期的に確かめて判定する考え方は、[Heartbeat](../heartbeat/) のノートで説明しています。

```mermaid
flowchart LR
    C[クライアント<br/>100 件/秒] --> LB[ロードバランサー<br/>1 秒ごとにヘルスチェック]
    LB --> A[サーバー A<br/>2.5 秒後に SIGTERM]
    LB --> B[サーバー B<br/>止めない]
```

負荷をかけ始めて 2.5 秒後に A へ SIGTERM を送り、9 秒で負荷を止めます。A の止め方は、サーバーのプロセスを起動する時のフラグ `-mode` で、次の 4 通りに切り替えます。

`drain` で SIGTERM を受けてから `Shutdown` を呼ぶまで待つ長さの `drainDelay` は 5 秒、`Shutdown` を待つ上限の `shutdownLimit` は 20 秒にしました。以下は [rolling/main.go](https://github.com/nao1215/debimate/blob/main/content/notes/distributed-systems/graceful-shutdown/lab/rolling/main.go) の抜粋で、ロードバランサー、負荷、集計の部分は省いています。

```go
switch *mode {
case "none":
	// シグナルを扱わない。Go の既定では SIGTERM でそのまま終わる。
	log.Println(srv.ListenAndServe())

case "exit-early":
	// Shutdown は呼ぶが、ListenAndServe が返った時点で main が終わる。
	go func() {
		ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGTERM)
		defer stop()
		<-ctx.Done()
		sctx, cancel := context.WithTimeout(context.Background(), shutdownLimit)
		defer cancel()
		srv.Shutdown(sctx)
	}()
	log.Println(srv.ListenAndServe()) // Shutdown が始まるとすぐ ErrServerClosed で返る

case "shutdown", "drain":
	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGTERM)
	defer stop()
	errc := make(chan error, 1)
	go func() { errc <- srv.ListenAndServe() }()
	select {
	case err := <-errc:
		log.Fatal(err)
	case <-ctx.Done():
	}
	if *mode == "drain" {
		// ヘルスチェックに 503 を返し、ロードバランサーが外すまで普通に処理を続ける。
		draining.Store(true)
		time.Sleep(drainDelay) // 5 秒
	}
	sctx, cancel := context.WithTimeout(context.Background(), shutdownLimit)
	defer cancel()
	if err := srv.Shutdown(sctx); err != nil {
		log.Println("shutdown:", err)
	}
	<-errc
}
```

3 回実行した結果は、失敗の中では `reset` の件数だけが違いました（`none` で 15〜16 件、`shutdown` で 0〜1 件）。以下は 3 回目の出力です。

```text
mode         sent    ok  refused  reset   other  events
none          898   807       75     16       0  SIGTERM to A=2.52s lb removed A=4.02s A exited=2.52s
exit-early    898   808       75     15       0  SIGTERM to A=2.52s lb removed A=4.02s A exited=2.52s
shutdown      898   823       75      0       0  SIGTERM to A=2.52s lb removed A=4.02s A exited=3.07s
drain         898   898        0      0       0  SIGTERM to A=2.52s lb removed A=4.02s A exited=7.52s
```

`sent` はクライアントがロードバランサーへ送ったリクエストの合計（100 件/秒 × 約 9 秒）、`ok` は成功したリクエストです。

`refused` は A への接続が拒否されたリクエスト、`reset` は A への接続がレスポンスを受け取る前に切れたリクエスト（connection reset・broken pipe・EOF）で、どちらもロードバランサーが 502 を返しました。`other` はそれ以外の失敗です。最初の図の「失敗 91 件」は、`refused` と `reset` の合計です。

`events` は、SIGTERM を送った時刻、ロードバランサーが A を外した時刻、A のプロセスが終わった時刻です。最初の図は、この結果のうち A に振られたリクエストだけを送った時刻に並べたものです。

---

### SIGTERM で失うリクエスト

シグナルを扱わない `none` では、A は SIGTERM を受けた瞬間に終わりました。Go のプログラムは、[os/signal](https://pkg.go.dev/os/signal#hdr-Default_behavior_of_signals_in_Go_programs) にあるとおり、何も設定しなければ SIGTERM で終了します。

この時、A が処理していた 16 件のリクエストが切られました。A には 1 秒に 50 件が届き、1 件に 0.3 秒かかるので、どの瞬間も約 15 件を処理しています。その全てが、レスポンスを返す前に接続ごと消えます。

`exit-early` は、SIGTERM を受けて `Shutdown` を呼んでいるのに、結果は `none` とほとんど同じでした。

`Shutdown` を呼ぶと、`ListenAndServe` はその場で `ErrServerClosed` を返します。`main` が `ListenAndServe` の戻りを待つだけの作りでは、ここで `main` が終わり、Go のプログラムは `main` が終わると、他の goroutine（Go が並行に動かす軽い処理の単位）を待たずに終了します。つまり、`Shutdown` が処理中のリクエストを待っている最中に、プロセスごと消えるわけです。

以下の図は、SIGTERM の時に A が処理していたリクエストを 1 件ずつ横棒にしたものです。

{{< figure src="images/exit_early.webp" alt="横軸は負荷をかけ始めてからの秒数。exit-early では、2.52 秒の SIGTERM と同時に ListenAndServe が返って main が終わり、処理中の 15 件がレスポンスを返す前に切られる。shutdown では、処理中の 15 件が最後まで処理され、3.07 秒に Shutdown が返って main が終わる" caption="SIGTERM の時に処理していたリクエストの終わり方（exit-early と shutdown）" align="center" >}}

[Server.Shutdown の説明](https://pkg.go.dev/net/http#Server.Shutdown)にも、`ListenAndServe` がすぐ返ることと、プログラムを終わらせずに `Shutdown` が返るまで待つよう書かれています。正しい形は、上記のコードにある `shutdown` のように、`ListenAndServe` を goroutine で動かし、`main` は `Shutdown` が返るのを待ってから終わります。

`shutdown` では `reset` が 0 件になり、A は SIGTERM の 0.55 秒後に終わりました。処理中のリクエストを全て返してから止まったことになります。

---

### Server.Shutdown が止める順番

サーバーは、待ち受け（listen している TCP のソケット）で新しい接続を受け、接続ごとにリクエストを読みます。HTTP/1.1 の Keep-Alive では、1 本の TCP 接続で複数のリクエストを順に送るので、レスポンスを返した後も接続は開いたまま次のリクエストを待ちます。この状態の接続をアイドルな接続と呼びます。Go 1.26.4 の `Shutdown` は、[server.go](https://github.com/golang/go/blob/go1.26.4/src/net/http/server.go#L3150) で次の順に止めます。

{{< note-steps caption="Server.Shutdown が呼ばれてから返るまで" >}}
- title: 停止中のフラグを立てる
  body: "以後のレスポンスに Connection: close のヘッダを付け、接続を使い回させない。"
- title: 待ち受け（listener）を閉じる
  body: 新しい接続は OS が拒否する。
- title: 登録した関数を呼ぶ
  body: RegisterOnShutdown の関数を goroutine で始める。
- title: アイドルな接続を閉じる
  body: 1 ms から 500 ms まで間隔を倍にしながら、全ての接続がアイドルになるまで繰り返す。
- title: 返る
  body: 全て閉じたら待ち受けを閉じた時のエラー（通常は nil）、期限が来たら context のエラー。
{{< /note-steps >}}

接続ごとに見ると、閉じる時機は次のように分かれます。

{{< figure src="images/shutdown_order.webp" alt="Shutdown の前は、待ち受けが新しい接続を受け付け、アイドルな接続は次のリクエストを待ち、処理中の接続はリクエストを処理している。Shutdown を呼んだ直後は、待ち受けが閉じて新しい接続は OS が拒否し、アイドルな接続は閉じ、処理中の接続は最後まで処理してレスポンスに Connection: close を付ける。処理中のリクエストが終わると、その接続もアイドルになって閉じ、全て閉じたので Shutdown が返る" caption="Shutdown の前後で、待ち受けと接続がどうなるか" align="center" >}}

`Shutdown` は、処理中の接続を閉じず、リクエストを返し終えてアイドルになった所で閉じます。A が SIGTERM から 0.55 秒後に終わったのは、長くても 0.3 秒で終わる処理中のリクエストを待ち、さらに `Shutdown` がアイドルな接続を確かめる間隔の分だけ遅れたためです。

期限が来て `Shutdown` がエラーを返しても、処理中のハンドラは止まりません。止めるには後の節のように context を取り消します。期限の後に `main` が終われば、ハンドラはプロセスごと消えます。

`Shutdown` が待つのは HTTP のリクエストだけです。ハンドラが起動してリクエストより長く動く goroutine や、WebSocket のように `Hijack` で HTTP サーバーの手を離れた接続は待ちません。前者は `sync.WaitGroup` などで自分で待ち、後者は `RegisterOnShutdown` で止まることを知らせます。

この順番には、取りこぼしが 1 つあります。サーバーがアイドルな接続を閉じると同時に、クライアントがその接続で次のリクエストを送ると、そのリクエストはレスポンスを受け取れません。サーバーが先に閉じていれば、クライアントは書き込みかレスポンスの読み取りで失敗し、リクエストを読んだ後なら、サーバーは停止中のフラグを見てレスポンスを返さずに接続を閉じます。後者の処理は [server.go の 2000 行目](https://github.com/golang/go/blob/go1.26.4/src/net/http/server.go#L2000)にあります。3 回の実行のうち 1 回目では `reset` が 1 件あり、この取りこぼしと考えられます。リクエストごとの記録は 3 回目の分しか残していないので、推定です。

---

### ロードバランサーが外すまでの 1.5 秒

`shutdown` で失敗した 75 件は、全て `refused`（接続の拒否）です。SIGTERM の 2.52 秒から、ロードバランサーが A を外した 4.02 秒までの 1.5 秒に、A に振られたリクエストが 1 秒 50 件ずつ拒否されました。1.5 × 50 = 75 で、件数とも合います。

A は `Shutdown` の最初に待ち受けを閉じたので、新しい接続は OS が拒否します。`/healthz` への接続も拒否されますが、ロードバランサーはヘルスチェックが 2 回続けて失敗するまで、A が止まったことを知りません。`none` と `exit-early` の 75 件も同じ 1.5 秒の拒否で、この 2 つではプロセスごと消えたので接続が拒否されました。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant C as クライアント
    participant LB as ロードバランサー
    participant A as サーバー A
    Note over A: 2.52 秒 SIGTERM<br/>待ち受けを閉じる
    C->>LB: リクエスト
    LB->>A: 接続
    A-->>LB: OS が TCP 接続を拒否
    LB-->>C: HTTP 502
    LB->>A: 約 3 秒 ヘルスチェック（1 回目の失敗）
    LB->>A: 4.0 秒 ヘルスチェック（2 回目の失敗）
    Note over LB: 4.02 秒 A を外す
    C->>LB: リクエスト
    Note over LB: A には送らず、B に振る
```

Kubernetes でも、同じ時間差が起きます。Kubernetes では、コンテナをまとめた Pod を各ノードの kubelet というエージェントが動かし、クラスタ全体の状態はコントロールプレーン（API サーバーと各種コントローラー）が管理します。複数の Pod にリクエストを振り分ける入口が Service で、Service が振り分ける先の Pod は EndpointSlice という一覧に載ります。

[Pod が終了する時の説明](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/)によれば、Pod の削除が決まると、kubelet が Pod を止め始めるのと同時に、コントロールプレーンが EndpointSlice でその Pod を終了中に変えます。止める処理と振り分け先の更新は同時に始まるので、どちらが先に終わるかは決まっていません。kubelet は、SIGTERM の前に preStop フックという処理を実行します。preStop フックで待つ方法は、この節の後半で説明します。

振り分け先の変更は、各ノードで Service への通信を振り分ける kube-proxy、クラスタの外からの HTTP を Service に振り分ける Ingress のコントローラー、この変更を使うクラウドのロードバランサーへ伝わり、それぞれが変更を反映するまでに遅れがあります。

{{< figure src="images/k8s_paths.webp" alt="Pod の削除が決まると、上の経路では kubelet が preStop を実行し、SIGTERM を送り、アプリが待ち受けを閉じる。下の経路ではコントロールプレーンが EndpointSlice で Pod を終了中にし、kube-proxy と Ingress のコントローラーがそれぞれの間隔で振り分けを変える。2 つは同時に始まり、どちらが先に終わるかは決まっていない。変更が伝わる前にアプリが待ち受けを閉じると、新しい接続は拒否される。EndpointSlice を見ずに自分で /healthz を呼ぶクラウドのロードバランサーも、アプリにリクエストを送る" caption="Pod の削除が決まった後の 2 つの経路" align="center" >}}

例えば、Phil Pearl 氏は 2019 年に、Google Cloud の Kubernetes（GKE）で Ingress の背後に置いた Pod を入れ替えるたびに 502 が出る問題を[報告](https://philpearl.github.io/post/k8s_ingress/)しました。原因は、Pod が SIGTERM ですぐに新しい接続を断り、Ingress が振り分け先を変えるのはそれより遅かったことでした。

<br>

直し方は、実験の `drain` のように、SIGTERM を受けてもすぐには待ち受けを閉じないことです。`drain` は、ヘルスチェックにだけ 503 を返し、普通のリクエストは処理し続けながら 5 秒待ってから `Shutdown` を呼びます。この間にロードバランサーが A を外すので、`Shutdown` の時点で新しいリクエストはもう来ません。失敗は 0 件でした。

以下の動画は、`shutdown` と `drain` の 3 回目の実行を実測した時刻のとおりに並べて再生したものです。

{{< figure src="images/rolling_animation.webp" alt="上は shutdown、下は drain。2.52 秒の SIGTERM で、shutdown の A は待ち受けを閉じ、A に振られたリクエストが接続を拒否されて失敗が増え続ける。3.02 秒（推定）と 4.02 秒のヘルスチェックが失敗し、4.02 秒にロードバランサーが A を外すと失敗は 75 件で止まる。drain の A はヘルスチェックにだけ 503 を返してリクエストを処理し続け、4.02 秒に外されるとリクエストが来なくなり、7.52 秒に Shutdown して終わる。失敗は 0 件" caption="SIGTERM からロードバランサーが A を外すまで（実測した時刻を 0.25 倍速で再生し、drain で Shutdown を呼ぶ前の 4.6〜7.3 秒は省略）" align="center" >}}

```go
var draining atomic.Bool // SIGTERM を受けたら true にする

mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
	if draining.Load() {
		http.Error(w, "draining", http.StatusServiceUnavailable)
		return
	}
	io.WriteString(w, "ok")
})
```

待つ長さは、ロードバランサーが外すまでの遅れより長くします。実験では遅れの 1.5 秒に対して 5 秒待ったので、A が外れてから `Shutdown` を呼ぶまでに 3.5 秒あり、その間に除外前に送ったリクエストに応答が返りました。待ちすぎると、その分だけデプロイが遅くなります。

Kubernetes では、preStop フックで待つ方法もあります。preStop フックは、コンテナに SIGTERM を送る前に実行する処理で、これが終わってから SIGTERM が送られます。そのため、アプリケーションを変えずに、待ち受けを閉じる時機を遅らせられます。[コンテナのライフサイクルフック](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/)には、[sleep コマンドのないイメージでも使える](https://github.com/kubernetes/enhancements/blob/master/keps/sig-node/3960-pod-lifecycle-sleep-action/README.md) `sleep` アクションがあり、[Kubernetes 1.34 で GA](https://kubernetes.io/docs/reference/command-line-tools-reference/feature-gates/)（正式機能）になりました。

```yaml
lifecycle:
  preStop:
    sleep:
      seconds: 5
```

アプリケーションの中で待つこともできます。Kubernetes の readiness probe は、リクエストを振り分けてよいかを kubelet が定期的に確かめる仕組みで、失敗した Pod は振り分け先から外れます。VictoriaMetrics の[ブログ](https://victoriametrics.com/blog/go-graceful-shutdown/index.html)は、SIGTERM の後に readiness probe へ 503 を返し、5 秒待ってから `Shutdown` を呼ぶ例を載せています。実験の `drain` と同じ形です。

Pod の削除が決まれば EndpointSlice は自動で終了中になるので、kube-proxy などクラスタ内の振り分けには、readiness probe が失敗しなくても伝わります。`/healthz` が 503 を返すことで振り分け先から外れるのは、クラウドのロードバランサーのように、EndpointSlice を見ずに自分で `/healthz` を呼ぶ相手だけです。

実験のロードバランサーも、この形で `/healthz` を呼んでいます。

止まる途中で 503 を返す確認は、readiness probe に付けます。

似た仕組みの liveness probe は、失敗するとコンテナを再起動します。Pod の削除中は kubelet が liveness probe を確かめない（[kubelet の worker.go](https://github.com/kubernetes/kubernetes/blob/master/pkg/kubelet/prober/worker.go)）ので、削除の途中で再起動されることはありません。同じ確認を liveness probe に付けると、削除中は効果が無く、削除中以外に 503 を返した時にはコンテナが再起動されます。

| 確認 | 失敗した時に起きること | 止まる途中の 503 |
|---|---|---|
| readiness probe | 振り分け先から外す | 返してよい |
| liveness probe | コンテナを再起動する（Pod の削除中は確かめない） | 付けない |

ロードバランサーからサーバーへの接続にも注意が要ります。ロードバランサーは、サーバーへの接続を Keep-Alive で使い回します。外される前に `Shutdown` がアイドルな接続を閉じると、その接続にリクエストを送った時に、前の節で述べた取りこぼしが起きることがあります。ロードバランサーが外した後に `Shutdown` を呼べば、その時にはもうリクエストが来ないので、取りこぼしも起きません。

502 になったリクエストをクライアントが送り直せば、利用者からは失敗が見えない場合もあります。ただし、POST のように送り直すと 2 回実行されるリクエストは、そのままでは送り直せません。送り直しの扱いは [Retry and Backoff](../retry-backoff/) と [Idempotency](../idempotency/) のノートで説明しています。

---

### 終わらないリクエスト

`Shutdown` は処理中のリクエストを待ちますが、Server-Sent Events（サーバーからイベントを送り続ける HTTP のレスポンス）のようにサーバーが送り続けるレスポンスは終わりません。ロングポーリングのようにイベントが来るまで返さないリクエストも、`Shutdown` の上限までに終わるとは限りません。

[stream/main.go](https://github.com/nao1215/debimate/blob/main/content/notes/distributed-systems/graceful-shutdown/lab/stream/main.go) で、200 ms ごとにデータを送り続けるストリームを 1 本開き、0.5 秒に普通のリクエストを 1 件送り、1 秒後に上限 5 秒の `Shutdown` を呼びました。

普通のリクエストは、DB へのクエリの代わりに、context を見ながら 1 秒待つ処理です。止まることをハンドラに伝える形は、3 通りに変えています。

```text
$ go run ./stream
mode         shutdown_took    shutdown_err               stream_saw                               work_saw
plain        5s               context deadline exceeded  cut at 6.000s (unexpected EOF), last="data: 28" 200 "done" at 1.501s
cancel       1ms              nil                        closed at 1.001s, last="data: server is shutting down" 500 "canceled" at 1.001s
stream-only  528ms            nil                        closed at 1.001s, last="data: server is shutting down" 200 "done" at 1.502s
```

`stream_saw` はクライアントから見たストリームの終わり方で、`last` は最後に受け取った行です。`work_saw` は、普通のリクエストに返ったレスポンスです。時刻は、どちらもストリームを開いてからの秒数です。

{{< figure src="images/stream_shutdown.webp" alt="横軸はストリームを開いてからの秒数。1 秒に Shutdown を呼ぶ。何もしない場合、Shutdown は上限の 5 秒で期限切れになり、ストリームはその後の srv.Close() で切断され、普通のリクエストは 200。BaseContext を取り消す場合、Shutdown は 1 ms で返り、ストリームは bye を送って正常に閉じるが、普通のリクエストは途中で 500。ストリームにだけ伝える場合、ストリームは正常に閉じ、普通のリクエストは 200 で、Shutdown は 528 ms で返る" caption="終わらないストリームと普通のリクエストを処理中に Shutdown を呼んだ時" align="center" >}}

何もしない `plain` では、`Shutdown` は上限の 5 秒まで待ってから、期限切れのエラーを返しました。ストリームはその間も止まりません。期限切れそのものは接続を切らず、実験のコードが `Shutdown` の後に `srv.Close()` で接続を閉じた時に、クライアントは途中で切れた（`unexpected EOF`）と受け取りました。プロセスが終わる時も同じ切れ方になります。

`cancel` は、止まることを全てのハンドラに知らせました。`Server` の `BaseContext` は、各リクエストの context（`r.Context()`）の親になる context を返す関数です。親を取り消すと、そこから作った各リクエストの context も取り消されます。

そこで取り消せる context を渡し、`RegisterOnShutdown` で `Shutdown` の始めに取り消します。

```go
base, cancel := context.WithCancel(context.Background())
srv.BaseContext = func(net.Listener) context.Context { return base }
srv.RegisterOnShutdown(cancel)
```

ハンドラは `r.Context().Done()` で取り消しを受け、最後に終わりを伝えるイベント（`event: bye`）を送って正常に返ります。ストリームは正常に閉じ、`Shutdown` は 1 ms で返りました。

その代わり、各リクエストに渡した context が全て取り消されるので、普通のリクエストも途中で止まって 500 を返しました。短いリクエストの中でも、DB や外部 API の呼び出しのように `r.Context()` を受け取る処理は取り消され、リクエストは失敗します。

`stream-only` は、ストリームのハンドラにだけ止まることを伝えます。

```go
stopping := make(chan struct{})
srv.RegisterOnShutdown(func() { close(stopping) })

// ストリームのハンドラの中。普通のハンドラは stopping を見ないので、最後まで処理される
select {
case <-stopping:
	fmt.Fprintf(w, "event: bye\ndata: server is shutting down\n\n")
	return
case <-t.C:
	// 次のデータを送る
}
```

ストリームは `cancel` と同じく正常に閉じ、普通のリクエストは最後まで処理されて 200 を返しました。`Shutdown` は普通のリクエストが終わるのを待ち、528 ms で返りました。短いリクエストとストリームが同じサーバーにあるなら、この形にします。

もう 1 つの形は、VictoriaMetrics がブログで示したように、`Shutdown` が返った後（期限切れを含む）に `BaseContext` を取り消すものです。期限までに終わったリクエストは最後まで処理され、終わらなかったリクエストだけが取り消されます。その代わり、ストリームは `Shutdown` の上限まで待たされます。

---

### 猶予期間への収め方

止まるまで待つ時間にも上限があります。Kubernetes は Pod の削除を決めると猶予期間（`terminationGracePeriodSeconds`、デフォルトは 30 秒）をカウントし始め、尽きたらコンテナのプロセスを SIGKILL で強制終了します（[Pod の終了](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/)）。preStop で待つ時間も、この 30 秒に含まれます。猶予期間が尽きた時に preStop がまだ動いていれば、1 回だけ 2 秒延ばします。

SIGKILL は捕まえられないので、それまでに終わらなかったリクエストは、`none` と同じく切られます。SIGKILL で終わったコンテナは終了コード 137 で記録され、同じ時間切れの例を [Sidecar](/notes/software-architecture/sidecar/) のノートで実験しています。

コンテナで最初に起動したプロセス（PID 1）は、自分で処理を登録していないシグナルを無視します。シェルスクリプトを PID 1 にしてシグナルを扱わないと、SIGTERM では止まらず、猶予期間の後に SIGKILL で切られます。この問題も Sidecar のノートで扱っています。Go のプログラムは、ランタイムが SIGTERM の処理を登録するので、`none` のままでも PID 1 で SIGTERM を受けて終わります。ただし、処理中のリクエストを待つには、`shutdown` のように SIGTERM を自分で受け取る作りにします。

そのため、止まる手順の待ち時間は、足し合わせて猶予期間に収めます。以下の図は、ロードバランサーが外すまで 5 秒待ち、`Shutdown` の上限を 15 秒、DB などを閉じるのに 3 秒を見込み、残りの 7 秒を余裕にした例です。

{{< figure src="images/budget.webp" alt="横軸は Pod の削除が決まってからの秒数。上の段は割り当ての例で、0〜5 秒は preStop で待ち、5 秒に SIGTERM、5〜20 秒は処理中のリクエストを待つ（Shutdown の上限 15 秒）、20〜23 秒は DB などを閉じ、見込みどおりなら 23 秒以内にプロセスが終わり、23〜30 秒は使わずに残る。30 秒でまだ動いていれば SIGKILL。下の段は preStop が終わらない例で、30 秒を過ぎると 1 回だけ 2 秒延ばし、32 秒に SIGKILL" caption="デフォルトの猶予期間 30 秒に止まる手順を割り当てた例と、preStop が終わらない例" align="center" >}}

この例で後始末まで見込みどおりに進めば、プロセスは 23 秒以内に終わるので、30 秒の SIGKILL は届きません。下の段は、preStop が 30 秒を過ぎても終わらない場合で、1 回だけ 2 秒延ばしてから SIGKILL を送ります。

DB の接続プールやメッセージキューへの接続は、`Shutdown` が返り、それらを使うハンドラの処理が終わってから閉じます。先に閉じると、まだ処理中のリクエストが DB を使えずに失敗します。作った時と逆の順に閉じると、使う側が使われる側より先に止まります。

`docker stop` も同じ形で、SIGTERM を送ってからデフォルトで（Linux のコンテナでは）10 秒待ち、終わらなければ SIGKILL を送ります。止まるまでに長くかかるサーバーでは、`docker stop -t` や `terminationGracePeriodSeconds` を延ばすか、待ち時間を短縮します。

---

### 入れ替えのたびに失敗していないか確かめる

入れ替えの時にリクエストが失敗していないかは、サーバーのログでは分かりません。失敗したリクエストは、サーバーに届く前に拒否されるか、サーバーが消えた後に切られるので、失敗の記録はロードバランサーのログにしか残りません。まず、デプロイの時刻にロードバランサーの 5xx が増えていないかを見ます。

増えていれば、次の順に確かめます。

- SIGTERM を受け取れているか（PID 1 がシグナルを無視していないか）
- `Shutdown` が返るまで `main` が終わらないか
- ロードバランサーが振り分け先から外すまで待ってから、待ち受けを閉じているか
- 終わらないリクエストに、止まることを伝えているか
- 待ち時間の合計が、猶予期間以内か

`Shutdown` を呼ぶことは、この一覧の 1 つでしかありません。サーバーの中だけで完結する手順ではなく、ロードバランサーが振り分け先を変えるのを待ってから待ち受けを閉じるまでが graceful shutdown です。
