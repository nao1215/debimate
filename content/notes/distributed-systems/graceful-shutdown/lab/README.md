# Graceful Shutdown のノートの実験

Go 1.26.4 だけで動き、外部の依存も通信も無い（127.0.0.1 の空いているポートだけを使う）。
2026-12-05 に Ubuntu 26.04.1（カーネル 7.0.0-44）、AMD Ryzen AI Max+ 395 で取った。

| ファイル | 内容 |
|---|---|
| rolling/main.go | ロードバランサー（httputil.ReverseProxy、1 秒ごとのヘルスチェック、2 回続けて失敗したら外す）の後ろにサーバー 2 台を置き、100 件/秒で POST を送る。2.5 秒後に A へ SIGTERM を送り、止め方 4 通りで失敗を数える |
| rolling_output.txt | rolling を 3 回実行した出力 |
| results/*.csv | 3 回目のリクエストごとの記録（送った時刻、レスポンスまでの時間、状態コード、振られたサーバー、エラーの種類） |
| results/*_events.txt | 3 回目の SIGTERM、ロードバランサーが A を外した時刻、A のプロセスが終わった時刻 |
| stream/main.go | 終わらないストリーム（200 ms ごとに 1 件送る）と、0.5 秒に送る普通のリクエスト（context を見ながら 1 秒待つ）を処理中に Shutdown を呼ぶ。止まることを伝えない plain、BaseContext を取り消す cancel、ストリームにだけ伝える stream-only の 3 通りで、Shutdown が返るまでの時間と 2 つのリクエストの終わり方を測る |
| stream_output.txt | stream の出力 |

止め方は次の 4 通り（rolling の -mode）。

| mode | SIGTERM を受けた時 |
|---|---|
| none | 何もしない（Go の既定でそのまま終わる） |
| exit-early | Shutdown を呼ぶが、ListenAndServe が ErrServerClosed で返った時点で main が終わる |
| shutdown | Shutdown を呼び、返るまで待つ |
| drain | ヘルスチェックに 503 を返しながら 5 秒処理を続け、その後に Shutdown を呼ぶ |

```sh
go build -o rolling-bin ./rolling
./rolling-bin run -out results   # 3 回実行し、出力を rolling_output.txt に並べた
go run ./stream > stream_output.txt
```
