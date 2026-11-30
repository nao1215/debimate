#!/usr/bin/env bash
# 一致させる桁数を 4〜8 桁で変え、似せアドレスが見つかるまでの時間を測る。結果は output/ に JSON Lines で残す。
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p output
go build -o output/vanity .
./output/vanity -selftest
grep -m1 "model name" /proc/cpuinfo > output/machine.txt
nproc >> output/machine.txt
go version >> output/machine.txt
./output/vanity -bench 20s > output/bench.json
./output/vanity -bench 20s -workers 1 >> output/bench.json
: > output/runs.jsonl
./output/vanity -prefix 2 -suffix 2 -runs 30 >> output/runs.jsonl
./output/vanity -prefix 3 -suffix 2 -runs 30 >> output/runs.jsonl
./output/vanity -prefix 3 -suffix 3 -runs 20 >> output/runs.jsonl
./output/vanity -prefix 3 -suffix 4 -runs 10 >> output/runs.jsonl
./output/vanity -prefix 4 -suffix 4 -runs 5 >> output/runs.jsonl
rm -f output/vanity
