"""公開の Sepolia ノードへ JSON-RPC を送る小さな補助。呼び出しの間に間隔を置く。"""
import json, os, time, urllib.request

URL = os.environ.get("SEPOLIA_RPC", "https://ethereum-sepolia-rpc.publicnode.com")
SYSTEM = "0xfffffffffffffffffffffffffffffffffffffffe"
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"


def call(method, params, url=URL):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    for attempt in range(5):
        req = urllib.request.Request(url, body, {"content-type": "application/json", "user-agent": "note-lab"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                res = json.load(r)
            time.sleep(0.2)
            if "error" in res:
                raise RuntimeError(res["error"])
            return res["result"]
        except (OSError, RuntimeError):
            if attempt == 4:
                raise
            time.sleep(2 * (attempt + 1))
