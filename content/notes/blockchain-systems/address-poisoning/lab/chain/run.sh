#!/usr/bin/env bash
# ローカルの Anvil を 127.0.0.1:18646 で起動し、experiment.py を走らせて止める。
# 公開のネットワーク・実資産・秘密鍵は使わない。LOOKALIKE に lab/vanity で見つけた似せアドレスを渡す。
set -euo pipefail
cd "$(dirname "$0")"
command -v anvil >/dev/null && command -v cast >/dev/null && command -v solc >/dev/null || {
  echo "anvil・cast（Foundry）と solc 0.8.28 を PATH に入れてください" >&2; exit 1; }
: "${LOOKALIKE:?lab/vanity で見つけた似せアドレスを LOOKALIKE に入れてください}"
anvil --host 127.0.0.1 --port 18646 --silent &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for _ in $(seq 50); do
  cast chain-id --rpc-url http://127.0.0.1:18646 >/dev/null 2>&1 && break
  sleep 0.1
done
mkdir -p output; anvil --version | head -1 > output/VERSION.txt; solc --version | tail -1 >> output/VERSION.txt
python3 experiment.py
