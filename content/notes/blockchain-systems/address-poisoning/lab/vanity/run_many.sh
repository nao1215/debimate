#!/usr/bin/env bash
# 狙う相手を 100 万件に増やし、どれか 1 つに一致するアドレスが見つかるまでの時間を測る。
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p output
go build -o output/vanity .
: > output/runs_many.jsonl
./output/vanity -targets 1000000 -prefix 4 -suffix 4 -runs 10 >> output/runs_many.jsonl
./output/vanity -targets 1000000 -prefix 4 -suffix 6 -runs 10 >> output/runs_many.jsonl
./output/vanity -targets 1000000 -prefix 6 -suffix 6 -runs 5 >> output/runs_many.jsonl
rm -f output/vanity
