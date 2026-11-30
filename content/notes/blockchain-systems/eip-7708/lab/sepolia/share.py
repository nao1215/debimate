"""直近 N ブロックの Transfer ログを、ERC-20 などのコントラクトが出したものと SYSTEM_ADDRESS が出したものに分けて数える。
SYSTEM_ADDRESS のログは、トランザクションの value に当たるもの（tx）と、実行の途中の CALL などで出たもの（内部）に分ける。"""
import json, os, sys
from collections import Counter
from rpc import call, SYSTEM, TRANSFER

N = int(os.environ.get("BLOCKS", "200"))
start = int(os.environ["FROM"]) if "FROM" in os.environ else int(call("eth_blockNumber", []), 16) - N + 1
latest = start + N - 1
c = Counter()
examples = []
missing = Counter()
internal_from = Counter()
missing_examples = []
for n in range(start, latest + 1):
    b = call("eth_getBlockByNumber", [hex(n), True])
    txs = {t["hash"]: t for t in b["transactions"]}
    c["txs"] += len(txs)
    c["value_txs"] += sum(1 for t in txs.values() if int(t["value"], 16) > 0)
    c["value_create_txs"] += sum(1 for t in txs.values() if int(t["value"], 16) > 0 and not t.get("to"))
    logs = call("eth_getLogs", [{"fromBlock": hex(n), "toBlock": hex(n)}])
    c["logs"] += len(logs)
    first_seen = set()
    for l in logs:
        if not l["topics"] or l["topics"][0] != TRANSFER:
            continue
        c["transfer_logs"] += 1
        if l["address"].lower() != SYSTEM:
            c["token_transfer_logs"] += 1
            continue
        c["eth_logs"] += 1
        t = txs[l["transactionHash"]]
        frm = "0x" + l["topics"][1][-40:]
        to = "0x" + l["topics"][2][-40:]
        val = int(l["data"], 16)
        # トランザクションの value のログは、そのトランザクションで最初のログ。作成のトランザクションでは to が無い
        is_tx_level = (l["transactionHash"] not in first_seen and frm == t["from"].lower()
                       and (not t.get("to") or to == t["to"].lower()) and val == int(t["value"], 16))
        first_seen.add(l["transactionHash"])
        if is_tx_level:
            c["eth_tx_level"] += 1
        else:
            c["eth_internal"] += 1
            internal_from[frm] += 1
            if len(examples) < 5:
                examples.append({"block": n, "tx": l["transactionHash"], "tx_from": t["from"], "tx_to": t.get("to"),
                                 "log_from": frm, "log_to": to, "wei": str(val), "logIndex": int(l["logIndex"], 16)})
    logged = {l["transactionHash"] for l in logs if l["topics"] and l["topics"][0] == TRANSFER
              and l["address"].lower() == SYSTEM and int(l["logIndex"], 16) == min(int(x["logIndex"], 16) for x in logs if x["transactionHash"] == l["transactionHash"])}
    for h, t in txs.items():
        if int(t["value"], 16) == 0 or h in logged:
            continue
        r = call("eth_getTransactionReceipt", [h])
        why = "self" if t.get("to") and t["to"].lower() == t["from"].lower() else ("failed" if r["status"] == "0x0" else "other")
        missing[why] += 1
        if why == "other" and len(missing_examples) < 5:
            missing_examples.append(h)
    if (n - start) % 50 == 0:
        print(n, dict(c), file=sys.stderr)
out = {"from_block": start, "to_block": latest, "blocks": N, "counts": dict(c), "internal_examples": examples,
       "value_tx_without_log": dict(missing),
       "internal_top_senders": internal_from.most_common(15), "other_examples": missing_examples}
json.dump(out, open("output/share.json", "w"), indent=1)
print(json.dumps(out, indent=1))
