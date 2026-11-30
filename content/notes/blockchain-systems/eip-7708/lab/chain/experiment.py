#!/usr/bin/env python3
"""ETH の動き方ごとに、EIP-7708 の前（osaka）と後（amsterdam）の Anvil で、受け取り（receipt）のログと trace を比べる。

登場人物（Anvil の開発用アカウント）: alice = 0 番（送り主）、bob = 1 番（受取人）
場面:
  plain     : alice が bob に 1 ETH を送る
  zero      : alice が bob に 0 ETH を送る
  self      : alice が自分に 1 ETH を送る
  wallet    : alice が Wallet.execute に 1 ETH を付けて呼び、Wallet が bob へ 1 ETH を送る
  rejected  : Wallet が Rejecter へ送ろうとして失敗し、Wallet は失敗を記録して処理を続ける
  reverted  : Wallet.executeOrRevert が Rejecter への失敗でトランザクションごと失敗する
  proxy     : DELEGATECALL のプロキシが、Wallet のコードを借りて bob へ 1 ETH を送る
  create    : Factory が 1 ETH を付けて新しいコントラクトを作る
  selfdestr : 作ってあった Bomb が selfdestruct で残りの 1 ETH を bob へ送る

公開のネットワークには繋がない。RPC は環境変数 RPC（run.sh が 2 つの Anvil を起動して渡す）。
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
RPC = os.environ["RPC"]
FORK = os.environ["FORK"]
ETH = 10**18
SYSTEM = "0xfffffffffffffffffffffffffffffffffffffffe"
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"


def rpc(method, *params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": list(params)}).encode()
    req = urllib.request.Request(RPC, body, {"Content-Type": "application/json"})
    res = json.loads(urllib.request.urlopen(req, timeout=20).read())
    if "error" in res:
        raise RuntimeError(f"{method}: {res['error']}")
    return res["result"]


def calldata(sig, *args):
    return subprocess.check_output(["cast", "calldata", sig, *map(str, args)], text=True).strip()


def balance(a):
    return int(rpc("eth_getBalance", a, "latest"), 16)


def send(frm, to, data="0x", value=0, gas=1_000_000):
    tx = {"from": frm, "data": data, "gas": hex(gas), "value": hex(value)}
    if to:
        tx["to"] = to
    h = rpc("eth_sendTransaction", tx)
    for _ in range(500):
        r = rpc("eth_getTransactionReceipt", h)
        if r:
            return r
        time.sleep(0.01)
    raise RuntimeError("no receipt")


def deploy(frm, name, args="", value=0):
    r = send(frm, None, "0x" + BIN[name] + args, value, gas=3_000_000)
    assert r["status"] == "0x1", name
    return r["contractAddress"]


def label(a):
    a = a.lower()
    return NAMES.get(a, a)


def decode_logs(r):
    out = []
    for l in r["logs"]:
        if l["topics"][0] == TRANSFER and l["address"].lower() == SYSTEM:
            out.append({"kind": "ETH Transfer", "from": label("0x" + l["topics"][1][-40:]),
                        "to": label("0x" + l["topics"][2][-40:]), "wei": str(int(l["data"], 16)),
                        "logIndex": int(l["logIndex"], 16)})
        else:
            out.append({"kind": "contract event", "address": label(l["address"]), "logIndex": int(l["logIndex"], 16)})
    return out


def value_calls(h):
    """callTracer の木から、value が 0 でない呼び出しを順に取り出す。"""
    found = []

    def walk(c, failed_above):
        failed = failed_above or "error" in c
        v = int(c.get("value", "0x0"), 16)
        if v and c["type"] != "DELEGATECALL":
            found.append({"type": c["type"], "from": label(c["from"]), "to": label(c.get("to", "")),
                          "wei": str(v), "failed": failed})
        for s in c.get("calls", []):
            walk(s, failed)

    walk(rpc("debug_traceTransaction", h, {"tracer": "callTracer"}), False)
    return found


combined = json.load(open(os.path.join(HERE, "output", "combined.json")))["contracts"]
BIN = {k.split(":")[1]: v["bin"] for k, v in combined.items()}
accounts = rpc("eth_accounts")
alice, bob = accounts[0].lower(), accounts[1].lower()
NAMES = {alice: "alice", bob: "bob", SYSTEM: "SYSTEM_ADDRESS"}

wallet = deploy(alice, "Wallet")
rejecter = deploy(alice, "Rejecter")
proxy = deploy(alice, "Proxy", wallet[2:].rjust(64, "0"))
factory = deploy(alice, "Factory")
bomb = deploy(alice, "Bomb", value=ETH)
for a, n in [(wallet, "Wallet"), (rejecter, "Rejecter"), (proxy, "Proxy"), (factory, "Factory"), (bomb, "Bomb")]:
    NAMES[a.lower()] = n

coinbase = rpc("eth_getBlockByNumber", "latest", False)["miner"].lower()
NAMES.setdefault(coinbase, "coinbase")

cases = [
    ("plain", alice, bob, "0x", ETH),
    ("zero", alice, bob, "0x", 0),
    ("self", alice, alice, "0x", ETH),
    ("wallet", alice, wallet, calldata("execute(address,uint256)", bob, ETH), ETH),
    ("rejected", alice, wallet, calldata("execute(address,uint256)", rejecter, ETH), ETH),
    ("reverted", alice, wallet, calldata("executeOrRevert(address,uint256)", rejecter, ETH), ETH),
    ("proxy", alice, proxy, calldata("execute(address,uint256)", bob, ETH), ETH),
    ("create", alice, factory, calldata("make()"), ETH),
    ("selfdestr", alice, bomb, calldata("boom(address)", bob), 0),
]

results = []
for name, frm, to, data, value in cases:
    before = balance(frm)
    cb_before = balance(coinbase)
    r = send(frm, to, data, value)
    fee = int(r["gasUsed"], 16) * int(r["effectiveGasPrice"], 16)
    logs = decode_logs(r)
    if name == "create":
        for l in logs:
            if l["kind"] == "ETH Transfer" and l["from"] == "Factory":
                NAMES[l["to"]] = "Child"
                l["to"] = "Child"
    results.append({
        "case": name,
        "status": int(r["status"], 16),
        "gas_used": int(r["gasUsed"], 16),
        "logs": logs,
        "value_calls_in_trace": value_calls(r["transactionHash"]),
        "sender_balance_change_wei": str(balance(frm) - before),
        "fee_wei": str(fee),
        "eth_logged_out_of_sender_wei": str(sum(int(l["wei"]) for l in logs
                                                if l["kind"] == "ETH Transfer" and l["from"] == label(frm))),
        "coinbase_balance_change_wei": str(balance(coinbase) - cb_before),
    })

out = os.path.join(HERE, "output", f"results_{FORK}.json")
json.dump({"fork": FORK, "results": results}, open(out, "w"), indent=1)
for x in results:
    eth = [f'{l["from"]}->{l["to"]}' for l in x["logs"] if l["kind"] == "ETH Transfer"]
    print(f'{FORK:9} {x["case"]:9} status={x["status"]} gas={x["gas_used"]:6} eth_logs={eth} '
          f'trace={[(c["from"], c["to"], c["failed"]) for c in x["value_calls_in_trace"]]}', file=sys.stderr)
