#!/usr/bin/env python3
"""debimate の新しいページを Misskey へ「種類：題名 + 改行 + URL」で投稿する（.github/workflows/msky-announce.yml から呼ぶ）。

対象・範囲・上限は scripts/bsky_announce.py と同じで、その関数をそのまま使う。違うのは次の3つ。
- 投稿は msky（nao1215/misskey-terminal-client）の `msky post` に任せる。
- 二重投稿の防止: 投稿前に `msky author` で自分のノートを遡り、本文にある URL と同じものがあれば飛ばす。
- URL はパーセントエンコードのまま載せる。Misskey は日本語を含む URL を途中までしかリンクにしないため。
  Misskey の本文の上限は 3000 字なので、bsky の 300 字の切り詰めは要らない。
"""

from __future__ import annotations

import json
import re
import subprocess
import sys

import announce_common
import bsky_announce as ba

MAX_TEXT = 3000  # Misskey の既定の maxNoteTextLength


def me() -> str:
    """ログイン中のアカウント（MSKY_TOKEN と MSKY_HOST）を @name@host で返す。"""
    out = subprocess.run(["msky", "whoami", "--json"], check=True, capture_output=True, text=True).stdout
    u = json.loads(out)
    return f"@{u['username']}@{u['host']}"


def posted_urls(actor: str, limit: int = 300) -> set[str]:
    out = subprocess.run(
        ["msky", "author", actor, "-n", str(limit), "--filter", "no-replies", "--json"],
        check=True, capture_output=True, text=True,
    ).stdout
    urls: set[str] = set()
    for line in out.splitlines():
        if not line.startswith("{"):
            continue
        n = json.loads(line)
        urls.update(ba.norm(u) for u in re.findall(r"https?://\S+", n.get("text") or ""))
    return urls


def post_text(kind: str, title: str, url: str) -> str:
    prefix = ba.PREFIXES[kind]
    room = MAX_TEXT - len(prefix) - len(url) - 1  # 改行の分
    if len(title) > room:
        title = title[: max(room - 1, 0)] + "…"
    return f"{prefix}{title}\n{url}"


def main() -> int:
    return announce_common.main(__doc__, me, posted_urls, post_text, "msky")


if __name__ == "__main__":
    sys.exit(main())
