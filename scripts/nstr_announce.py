#!/usr/bin/env python3
"""debimate の新しいページを Nostr へ「種類：題名 + 改行 + URL」で投稿する。

対象・範囲・上限は msky_announce.py と同じ。timeline にはフォロー先のノートも混じるため、
whoami の id と user.id が一致する kind-1 ノートだけを投稿済み URL の判定に使う。
URL はパーセントエンコードのまま載せる。本文には Mastodon のような 500 字制限を設けない。
"""

from __future__ import annotations

import json
import re
import subprocess
import sys

import announce_common
import bsky_announce as ba


def me() -> str:
    """設定された公開鍵を whoami の id（hex）で返す。秘密鍵は読まない。"""
    out = subprocess.run(["nstr", "whoami", "--json"], check=True, capture_output=True, text=True).stdout
    return json.loads(out)["id"]


def urls_from_jsonl(out: str, actor: str) -> set[str]:
    urls: set[str] = set()
    for line in out.splitlines():
        if not line.startswith("{"):
            continue
        n = json.loads(line)
        if n.get("kind") != 1 or (n.get("user") or {}).get("id") != actor:
            continue
        urls.update(ba.norm(u) for u in re.findall(r"https?://\S+", n.get("text") or ""))
    return urls


def posted_urls(actor: str, limit: int = 300) -> set[str]:
    out = subprocess.run(
        ["nstr", "timeline", "-n", str(limit), "--json"],
        check=True, capture_output=True, text=True,
    ).stdout
    return urls_from_jsonl(out, actor)


def post_text(kind: str, title: str, url: str) -> str:
    return f"{ba.PREFIXES[kind]}{title}\n{url}"


def main() -> int:
    # nstr-v0.1.0 の post --dry-run は送信・署名・通信をしない。本文は JSON で表示する。
    return announce_common.main(__doc__, me, posted_urls, post_text, "nstr", ("--dry-run", "--json"))


if __name__ == "__main__":
    sys.exit(main())
