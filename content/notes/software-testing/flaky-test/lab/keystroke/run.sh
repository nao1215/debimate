#!/bin/sh
# prompt v0.0.13 と v0.0.14 で作った REPL を pty で動かし、Enter を送るまでの間隔ごとに 20 回ずつ打つ。
# どちらも go-tty v0.0.8 と組み合わせる（sqly が v0.0.13 を使っていた時の組み合わせ）。
# 出力: ../output/keystroke.jsonl
set -eu
cd "$(dirname "$0")"
for v in v0.0.13 v0.0.14; do
  go mod edit -require=github.com/nao1215/prompt@$v -require=github.com/mattn/go-tty@v0.0.8
  GOFLAGS=-mod=mod go mod tidy
  go build -o repl-$v .
done
: > ../output/keystroke.jsonl
for v in v0.0.13 v0.0.14; do
  python3 drive.py ./repl-$v 20 0,100,200,300,400,500,600,700,800,1000 >> ../output/keystroke.jsonl
done
python3 timeline.py ./repl-v0.0.13 ./repl-v0.0.14 > ../output/timeline.json
rm -f repl-v0.0.13 repl-v0.0.14
