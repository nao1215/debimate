#!/usr/bin/env bash
# EIP-7708 の前（osaka）と後（amsterdam）の Anvil を 127.0.0.1 で 1 つずつ起動し、experiment.py を同じ手順で走らせて止める。
# 公開のネットワーク・実資産・秘密鍵は使わない。Anvil の開発用アカウントを使う。
set -euo pipefail
cd "$(dirname "$0")"
command -v anvil >/dev/null && command -v cast >/dev/null && command -v solc >/dev/null || {
  echo "anvil・cast（Foundry 1.10.0 以降）と solc 0.8.28 を PATH に入れてください" >&2; exit 1; }
mkdir -p output
solc --combined-json abi,bin --evm-version cancun Lab.sol -o output --overwrite 2>/dev/null
{ anvil --version | head -1; solc --version | tail -1; } > output/VERSION.txt
port=18707
for fork in osaka amsterdam; do
  anvil --host 127.0.0.1 --port "$port" --hardfork "$fork" --steps-tracing --silent &
  pid=$!
  for _ in $(seq 50); do
    cast chain-id --rpc-url "http://127.0.0.1:$port" >/dev/null 2>&1 && break
    sleep 0.1
  done
  RPC="http://127.0.0.1:$port" FORK="$fork" python3 experiment.py
  kill "$pid"; wait "$pid" 2>/dev/null || true
  port=$((port + 1))
done
