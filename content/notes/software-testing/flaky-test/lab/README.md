# Flaky Test ノートの実験

2026-11-30 に Linux（x86_64、32 コア）と Go 1.26.4 で実行しました。測った時のマシンは、ほかの作業でも負荷が掛かっていました（`output/select_load.txt` に前後の `uptime`）。

| ディレクトリ | 内容 | 出力 |
|---|---|---|
| `select/` | 止める合図を閉じた後に、20µs のタイマーと合図を 1 つの `select` で待つ関数を 200,000 回呼び、誤って true を返した回数を数える。そのまま・`-race`・1 つの CPU に負荷 3 個・負荷と `-race` の両方で 20 回ずつ。最後に直した後の関数を、負荷と `-race` の両方で 20 回 | `output/select.tsv`、`output/select_load.txt` |
| `keystroke/` | 受け取った行を `got:<行>` と出すだけの REPL を、[prompt](https://github.com/nao1215/prompt) の v0.0.13 と v0.0.14 で作る（どちらも go-tty v0.0.8 と組み合わせる）。疑似端末で起動し、プロンプトが出たら `hello` を書き、間隔を置いて Enter を書く。間隔ごとに 20 回 | `output/keystroke.jsonl`、`output/timeline.json` |

```sh
./select/run.sh      # 5 分ほど。taskset を使う
./keystroke/run.sh   # 8 分ほど。届かなかった回は 1.5 秒待つので遅い
```

`keystroke.jsonl` の 1 行は、1 つの版と 1 つの間隔の結果です。`intact` は hello がそのまま届いた回数、`chars_lost` は Enter は届いたが文字が欠けた回数、`not_submitted` は Enter が届かず 1.5 秒待っても行が出なかった回数です。

`timeline.json` は、hello を書いて 300ms 後に Enter を書いた 1 回の、REPL の出力とその時刻です。出力の中の `\x1b[14t` は、端末に画面の大きさを画素で尋ねる問い合わせです。

図は 1 つ上の `figures.py` が `output/` を読んで描きます（`python3 figures.py`）。
