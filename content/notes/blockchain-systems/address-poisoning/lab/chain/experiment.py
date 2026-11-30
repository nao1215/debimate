#!/usr/bin/env python3
"""アドレスポイズニングの 4 つの手口をローカルの Anvil で再現し、履歴の作り方ごとに何が見えるかを output/results.json に残す。

登場人物（Anvil の開発用アカウント）:
  被害者 V = 0 番、取引先 F = 1 番、攻撃者 A = 5 番、トークンの発行者 = 9 番
  似せアドレス L = F と先頭 4 桁・末尾 4 桁が一致するアドレス（lab/vanity で見つけた。秘密鍵は使わず、Anvil の impersonate で送る）

手口:
  zero  : A が本物のトークンで transferFrom(V, L, 0) を呼ぶ。許可が無くても通る
  dust  : L が本物のトークンを 0.000001 USDC だけ V に送る
  fake  : A が名前と記号を本物に揃えた偽トークンで、V→L に 1,000 USDC の Transfer を出す（残高は動かない）
  eth0  : L が V に 0 ETH を送る
  eth1  : L が V に 1 wei を送る

前提: anvil・cast・solc が PATH にあること（run.sh が用意する）。公開のネットワークには繋がない。
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")
RPC = "http://127.0.0.1:18646"
USDC = 10**6
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"


def rpc(method, *params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": list(params)}).encode()
    req = urllib.request.Request(RPC, body, {"Content-Type": "application/json"})
    res = json.loads(urllib.request.urlopen(req, timeout=10).read())
    if "error" in res:
        raise RuntimeError(f"{method}: {res['error']}")
    return res["result"]


def calldata(sig, *args):
    return subprocess.check_output(["cast", "calldata", sig, *map(str, args)], text=True).strip()


def send(frm, to, data="0x", value=0, gas=300_000):
    tx = {"from": frm, "data": data, "gas": hex(gas), "value": hex(value)}
    if to:
        tx["to"] = to
    h = rpc("eth_sendTransaction", tx)
    for _ in range(500):
        r = rpc("eth_getTransactionReceipt", h)
        if r:
            break
        time.sleep(0.01)
    assert r and r["status"] == "0x1", (frm, to, data[:10])
    return r


def compile_all():
    out = subprocess.check_output(["solc", "--combined-json", "abi,bin", "--optimize",
                                   os.path.join(HERE, "Poison.sol")], text=True)
    return {k.split(":")[-1]: v for k, v in json.loads(out)["contracts"].items()}


def deploy(c, frm, name, ctor=""):
    r = send(frm, None, "0x" + c[name]["bin"] + ctor, gas=3_000_000)
    return r["contractAddress"]


def topic_addr(a):
    return "0x" + "0" * 24 + a[2:].lower()


def short(a, head=4, tail=4):
    """多くのウォレットが使う形の省略。0x の後の先頭 head 桁と末尾 tail 桁。"""
    return a[: 2 + head] + "…" + a[-tail:]


def main():
    lookalike = os.environ["LOOKALIKE"]
    acct = rpc("eth_accounts")
    cs = lambda a: subprocess.check_output(["cast", "to-check-sum-address", a], text=True).strip()
    V, F, A, D = (cs(acct[i]) for i in (0, 1, 5, 9))
    L = cs(lookalike)
    c = compile_all()

    real = deploy(c, D, "RealUSD", calldata("f(uint256)", 1_000_000 * USDC)[10:])
    send(D, real, calldata("transfer(address,uint256)", V, 10_000 * USDC))
    start = int(rpc("eth_blockNumber"), 16) + 1

    steps = []

    def step(name, who, r):
        steps.append({"name": name, "sender": who, "block": int(r["blockNumber"], 16),
                      "tx": r["transactionHash"], "logs": len(r["logs"]), "gasUsed": int(r["gasUsed"], 16)})

    # 普段の送金: V が F に 1,000 USDC
    step("normal", V, send(V, real, calldata("transfer(address,uint256)", F, 1_000 * USDC)))

    # 似せアドレス L を動かせるようにする（秘密鍵は使わない）
    rpc("anvil_impersonateAccount", L)
    rpc("anvil_setBalance", L, hex(10**18))

    # 手口 1: 0 トークンの transferFrom（許可は 0 のまま）
    step("zero", A, send(A, real, calldata("transferFrom(address,address,uint256)", V, L, 0)))
    # 手口 2: dust。L に少しだけ持たせ、L から V へ 0.000001 USDC
    send(D, real, calldata("transfer(address,uint256)", L, 1))
    step("dust", L, send(L, real, calldata("transfer(address,uint256)", V, 1)))
    # 手口 3: 偽トークン。V→L に普段と同じ 1,000 USDC の Transfer を出す
    fake = deploy(c, A, "FakeUSD")
    step("fake", A, send(A, fake, calldata("emitTransfer(address,address,uint256)", V, L, 1_000 * USDC)))
    # 手口 4・5: ETH の 0 と 1 wei
    step("eth0", L, send(L, V, "0x", 0, gas=21_000))
    step("eth1", L, send(L, V, "0x", 1, gas=21_000))
    end = int(rpc("eth_blockNumber"), 16)

    # 見え方 1: ログから作る履歴（トークンの移転。ウォレットやインデクサーが eth_getLogs で集める形）
    logs = []
    for pos in (1, 2):
        topics = [TRANSFER, None, None]
        topics[pos] = topic_addr(V)
        logs += rpc("eth_getLogs", {"fromBlock": hex(start), "toBlock": hex(end), "topics": topics})
    log_rows = []
    for lg in sorted(logs, key=lambda x: (int(x["blockNumber"], 16), int(x["logIndex"], 16))):
        frm = "0x" + lg["topics"][1][-40:]
        to = "0x" + lg["topics"][2][-40:]
        log_rows.append({"block": int(lg["blockNumber"], 16), "contract": lg["address"],
                         "token": "real" if lg["address"].lower() == real.lower() else "fake",
                         "from": frm, "to": to, "value": int(lg["data"], 16)})

    # 見え方 2: ブロックのトランザクションから作る履歴（from か to が V の物）
    tx_rows = []
    for n in range(start, end + 1):
        b = rpc("eth_getBlockByNumber", hex(n), True)
        for t in b["transactions"]:
            if V.lower() in (t["from"].lower(), (t["to"] or "").lower()):
                tx_rows.append({"block": n, "from": t["from"], "to": t["to"], "value_wei": int(t["value"], 16),
                                "input": t["input"][:10]})

    # 残高（偽トークンでは何も動いていないこと、dust は 1 単位だけ動いたこと）
    bal = lambda tok, who: int(rpc("eth_call", {"to": tok, "data": calldata("balanceOf(address)", who)}, "latest"), 16)
    balances = {"V_real": bal(real, V), "F_real": bal(real, F), "L_real": bal(real, L), "L_fake": bal(fake, L)}

    # 表示の比較（省略の形ごとに F と L が同じに見えるか）
    forms = {f"{h}+{t}": [short(F, h, t), short(L, h, t), short(F, h, t) == short(L, h, t)]
             for h, t in ((4, 4), (6, 4), (4, 6), (6, 6))}

    # 対策ごとに、ログの履歴に残る手口
    def survives(rule):
        return sorted({next(s["name"] for s in steps if s["block"] == r["block"]) for r in log_rows if rule(r)})
    filters = {
        "none": survives(lambda r: True),
        "hide_zero": survives(lambda r: r["value"] > 0),
        "known_token_only": survives(lambda r: r["token"] == "real"),
        "hide_zero_and_known_token": survives(lambda r: r["value"] > 0 and r["token"] == "real"),
        "hide_zero_known_token_and_dust_lt_0.01": survives(
            lambda r: r["value"] >= USDC // 100 and r["token"] == "real"),
    }

    # 似たアドレスの検出: 過去に送った相手と先頭 4 桁・末尾 4 桁が同じで、全体が違うもの
    contacts = {F.lower()}
    def similar(a):
        a = a.lower()
        return any(a != k and a[2:6] == k[2:6] and a[-4:] == k[-4:] for k in contacts)
    flagged = sorted({x for r in log_rows for x in (r["from"], r["to"]) if similar(x)} |
                     {x for r in tx_rows for x in (r["from"], r["to"] or "") if similar(x)})

    res = {"V": V, "F": F, "A": A, "L": L, "real_token": real, "fake_token": fake,
           "steps": steps, "log_rows": log_rows, "tx_rows": tx_rows, "balances": balances,
           "short_forms": forms, "filters": filters, "similar_flagged": flagged}
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "results.json"), "w") as f:
        json.dump(res, f, indent=1, ensure_ascii=False)
    json.dump({k: res[k] for k in ("steps", "filters", "short_forms", "balances", "similar_flagged")},
              sys.stdout, indent=1, ensure_ascii=False)
    print()


if __name__ == "__main__":
    main()
