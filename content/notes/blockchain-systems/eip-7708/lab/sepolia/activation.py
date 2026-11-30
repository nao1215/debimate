"""EIP-7773 の Sepolia の有効化時刻 1791294816 を跨ぐブロックを二分探索で探し、前後のブロックの Transfer ログを数える。"""
import json
from rpc import call, SYSTEM, TRANSFER

FORK_TS = 1791294816
latest = int(call("eth_blockNumber", []), 16)
lo, hi = 0, latest
while lo < hi:
    mid = (lo + hi) // 2
    ts = int(call("eth_getBlockByNumber", [hex(mid), False])["timestamp"], 16)
    if ts >= FORK_TS:
        hi = mid
    else:
        lo = mid + 1
first = lo
rows = []
for n in range(first - 3, first + 3):
    b = call("eth_getBlockByNumber", [hex(n), False])
    logs = call("eth_getLogs", [{"fromBlock": hex(n), "toBlock": hex(n), "topics": [TRANSFER]}])
    sys_logs = [l for l in logs if l["address"].lower() == SYSTEM]
    rows.append({"block": n, "timestamp": int(b["timestamp"], 16), "has_bal_hash": "blockAccessListHash" in b,
                 "transfer_logs": len(logs), "from_system_address": len(sys_logs)})
out = {"fork_timestamp": FORK_TS, "first_block": first, "rows": rows}
json.dump(out, open("output/activation.json", "w"), indent=1)
print(json.dumps(out, indent=1))
