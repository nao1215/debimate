#!/bin/sh
# 止める合図を閉じた後に pause を 200,000 回呼ぶ測定を、条件ごとに 20 回ずつ繰り返す。
# 最後の条件だけ直した後の版（FN=after）で、ほかは直す前の版。
# 出力: ../output/select.tsv（条件・回目・true を返した回数）
set -eu
cd "$(dirname "$0")"
out=../output/select.tsv
printf 'condition\trun\twrong\n' > "$out"
uptime > ../output/select_load.txt
go version >> ../output/select_load.txt
measure() { # 条件の名前 と go test に渡す引数
  name=$1; shift
  for i in $(seq 1 20); do
    n=$(MEASURE=1 "$@" | sed -n 's/.*wrong=\([0-9]*\).*/\1/p')
    printf '%s\t%s\t%s\n' "$name" "$i" "$n" >> "$out"
  done
}
measure plain go test -run TestMeasure -count=1 -v .
measure race go test -race -run TestMeasure -count=1 -v .
# 1 つの CPU に test と、CPU を使い切るプロセス 3 個を一緒に載せる（共有のランナーで CPU を取り合う場面の代わり）
go test -c -o pause.test . && go test -race -c -o pause_race.test .
cpu=$(($(nproc) - 1))
hogs=""
for k in 1 2 3; do taskset -c "$cpu" sh -c 'while :; do :; done' & hogs="$hogs $!"; done
trap 'kill $hogs 2>/dev/null' EXIT
measure shared taskset -c "$cpu" ./pause.test -test.run TestMeasure -test.count=1 -test.v
measure shared_race taskset -c "$cpu" ./pause_race.test -test.run TestMeasure -test.count=1 -test.v
FN=after measure after_shared_race taskset -c "$cpu" ./pause_race.test -test.run TestMeasure -test.count=1 -test.v
kill $hogs
trap - EXIT
rm -f pause.test pause_race.test
uptime >> ../output/select_load.txt
