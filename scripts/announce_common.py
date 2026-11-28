"""Misskey・Mastodon・Nostr の告知で、対象の選定と投稿の上限を揃える。

RSS・git 差分・URL の正規化・公開確認は bsky_announce の関数を使う。
サービスごとの本人確認・投稿済み URL・本文だけを呼び出し側から受け取る。
"""

from __future__ import annotations

import argparse
import datetime as dt
import subprocess
import sys
import time
from collections.abc import Callable

import bsky_announce as ba


def main(
    description: str,
    me: Callable[[], str],
    posted_urls: Callable[[str], set[str]],
    post_text: Callable[[str, str, str], str],
    command: str,
    dry_run_args: tuple[str, ...] = ("--dry-run",),
) -> int:
    ap = argparse.ArgumentParser(description=description, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=("recent", "yesterday", "since", "latest"), default="recent")
    ap.add_argument("--date", help="yesterday ではその日だけ、since ではその日から今日まで（JST、YYYY-MM-DD）")
    ap.add_argument("--max", type=int, default=ba.MAX_POSTS, help=f"これより多ければ何も投稿しない（既定 {ba.MAX_POSTS}）")
    ap.add_argument("--kinds", default=",".join(ba.KINDS), help=f"対象の種類（カンマ区切り）: {','.join(ba.KINDS)}")
    ap.add_argument("--dry-run", action="store_true", help="投稿せずに表示だけする")
    args = ap.parse_args()

    kinds = [k for k in args.kinds.split(",") if k]
    if bad := set(kinds) - set(ba.KINDS):
        ap.error(f"知らない種類: {', '.join(sorted(bad))}")

    candidates: list[dict] = []
    rss = ba.rss_items() if set(kinds) & {"post", "notes", "ml"} else []
    today = dt.datetime.now(ba.JST).date()
    if args.mode in ("recent", "yesterday", "since"):
        if args.mode == "recent":
            first, last, end = today - dt.timedelta(days=1), today, None
        elif args.mode == "since":
            if not args.date:
                ap.error("since には --date が要る")
            first, last, end = dt.date.fromisoformat(args.date), today, None
        else:
            first = last = dt.date.fromisoformat(args.date) if args.date else today - dt.timedelta(days=1)
            end = dt.datetime.combine(last + dt.timedelta(days=1), dt.time(), ba.JST)
        print(f"対象: {first} 〜 {last}（JST）")
        base, head = ba.window(dt.datetime.combine(first, dt.time(), ba.JST), end)
        titles = ba.published_titles(base, head)
        candidates += [i for i in rss if i["kind"] in kinds and (first <= i["date"] <= last or i["title"] in titles)]
        if "weeknotes" in kinds and head:
            candidates += ba.topics_added(base, head)
    else:
        for k in kinds:
            if k == "weeknotes":
                candidates += ba.weeknotes_latest()
            else:
                candidates += [i for i in rss if i["kind"] == k][:1]

    done = posted_urls(me())
    todo, seen = [], set()
    for c in candidates:
        key = ba.norm(c["url"])
        if key in done or key in seen:
            print(f"投稿済みのため飛ばす: {c['url']}")
            continue
        if not ba.is_live(c["url"]):
            print(f"まだ公開されていないため飛ばす: {c['url']}")
            continue
        seen.add(key)
        todo.append(c)

    if len(todo) > args.max:
        print(f"投稿が {len(todo)} 件あり上限 {args.max} を超えるため、何も投稿しない", file=sys.stderr)
        for c in todo:
            print(f"  {c['kind']}: {c['title']} {c['url']}", file=sys.stderr)
        return 1
    if not todo:
        print("投稿するものは無い")
        return 0

    for i, c in enumerate(todo):
        text = post_text(c["kind"], c["title"], c["url"])
        print(f"[{c['kind']}] {text.replace(chr(10), ' ')}")
        if args.dry_run:
            # 各 CLI の dry-run で、送らずに本文を確かめる
            subprocess.run([command, "post", *dry_run_args, text], check=True)
            continue
        if i:
            time.sleep(5)
        subprocess.run([command, "post", text], check=True)
    return 0

