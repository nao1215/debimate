#!/usr/bin/env python3
"""debimate の新しいページを Mastodon へ「種類：題名 + 改行 + URL」で投稿する。

対象・範囲・上限は msky_announce.py と同じ。mstdn whoami と author で投稿済み URL を調べる。
URL はパーセントエンコードのまま載せ、23 字として数えて本文を既定の 500 字以内に収める。
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from html.parser import HTMLParser

import announce_common
import bsky_announce as ba

MAX_TEXT = 500  # Mastodon の既定の上限
URL_LENGTH = 23  # URL は実際の長さによらず 23 字として数える


def me() -> str:
    """MSTDN_HOST 上の MSTDN_TOKEN のアカウントを @name@host で返す。"""
    out = subprocess.run(["mstdn", "whoami", "--json"], check=True, capture_output=True, text=True).stdout
    u = json.loads(out)
    return f"@{u['username']}@{u['host']}"


class Links(HTMLParser):
    """省略表示されたリンクも content の href から元の URL を拾う。"""

    def __init__(self):
        super().__init__()
        self.urls: set[str] = set()

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            for key, value in attrs:
                if key == "href" and value and value.startswith(("https://", "http://")):
                    self.urls.add(ba.norm(value))


def urls_from_jsonl(out: str) -> set[str]:
    urls: set[str] = set()
    for line in out.splitlines():
        if not line.startswith("{"):
            continue
        n = json.loads(line)
        if n.get("repostOf"):
            continue
        urls.update(ba.norm(u) for u in re.findall(r"https?://\S+", n.get("text") or ""))
        links = Links()
        links.feed(n.get("content") or "")
        urls.update(links.urls)
    return urls


def posted_urls(actor: str, limit: int = 300) -> set[str]:
    out = subprocess.run(
        ["mstdn", "author", actor, "-n", str(limit), "--filter", "no-replies", "--json"],
        check=True, capture_output=True, text=True,
    ).stdout
    return urls_from_jsonl(out)


def post_text(kind: str, title: str, url: str) -> str:
    prefix = ba.PREFIXES[kind]
    room = MAX_TEXT - len(prefix) - URL_LENGTH - 1  # 改行の分
    if len(title) > room:
        title = title[: max(room - 1, 0)] + "…"
    return f"{prefix}{title}\n{url}"


def main() -> int:
    return announce_common.main(__doc__, me, posted_urls, post_text, "mstdn")


if __name__ == "__main__":
    sys.exit(main())
