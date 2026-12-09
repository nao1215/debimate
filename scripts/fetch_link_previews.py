#!/usr/bin/env python3
"""Fetch OGP for external links so the hover card can show them.

The hover card (assets/js/link-preview.js) never contacts other sites while
a reader browses. This script fetches each external page once, saves its
og:image as a small WebP under static/link-previews/ and records the title,
description, site name and fetch date in data/link_previews.json. Hugo puts
the entries for the links on a page into that page, and the card reads them.

Links to debimate.jp and to github.com/nao1215/<repo> are skipped: the card
builds those from this site's pages and data/github_repos.json. Amazon is
skipped because it refuses automated requests. A URL that fails stays without
a card and is tried again on the next run.

    scripts/fetch_link_previews.py content/weeknotes/2026/12-07/index.md --match nintendo
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent / "weeknotes"))
import fetch_link_cards as cards  # noqa: E402  (shared fetch and OGP parsing)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "link_previews.json"
IMAGES = ROOT / "static" / "link-previews"
IMAGE_WIDTH = 480  # The card shows the image at 240px; 2x keeps it sharp.

SKIP_HOSTS = {"debimate.jp", "www.debimate.jp", "amazon.co.jp", "www.amazon.co.jp", "amzn.to", "amzn.asia"}
OWN_REPO = re.compile(r"^/nao1215/[^/]+", re.I)
MD_LINK = re.compile(r"\]\((https?://[^)\s]+)\)")
AUTOLINK = re.compile(r"<(https?://[^>\s]+)>")
BARE = re.compile(r"(?<![(<\"'=\]])\bhttps?://[^\s<>()\"'\]]+")


def body_lines(markdown: str) -> list[str]:
    """Lines outside front matter and code fences."""
    lines = markdown.splitlines()
    start = 0
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                start = i + 1
                break
    out: list[str] = []
    fence = None
    for line in lines[start:]:
        match = cards.FENCE.match(line)
        if fence:
            if match and match.group(1)[0] == fence[0] and len(match.group(1)) >= len(fence):
                fence = None
            continue
        if match:
            fence = match.group(1)
            continue
        out.append(line)
    return out


def external_links(markdown: str) -> list[str]:
    found: list[str] = []
    for line in body_lines(markdown):
        line = re.sub(r"`[^`]*`", "", line)
        found += MD_LINK.findall(line) + AUTOLINK.findall(line) + BARE.findall(line)
    urls: list[str] = []
    for url in found:
        url = url.rstrip(".,;:")
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        if host in SKIP_HOSTS or cards.SKIP_EXT.search(parsed.path):
            continue
        if host == "github.com" and OWN_REPO.match(parsed.path):
            continue
        if url not in urls:
            urls.append(url)
    return urls


def load() -> dict:
    return json.loads(DATA.read_text()) if DATA.exists() else {}


def save(entries: dict) -> None:
    DATA.write_text(json.dumps(dict(sorted(entries.items())), ensure_ascii=False, indent=2) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+", type=Path, help="Markdown files to take links from")
    ap.add_argument("--match", default="", help="only URLs matching this regular expression")
    ap.add_argument("--refetch", action="store_true", help="fetch URLs that already have an entry again")
    args = ap.parse_args()

    cards.IMAGE_WIDTH = IMAGE_WIDTH
    IMAGES.mkdir(parents=True, exist_ok=True)
    entries = load()
    pattern = re.compile(args.match) if args.match else None
    changed = 0
    for path in args.files:
        for url in external_links(path.read_text()):
            if pattern and not pattern.search(url):
                continue
            key = cards.href_key(url)
            entry = entries.get(key)
            if entry and not args.refetch:
                if "image_url" in entry and cards.retry_image(entry, url, IMAGES):
                    changed += 1
                continue
            print(url)
            try:
                entries[key] = cards.fetch_card(url, IMAGES)
            except (HTTPError, URLError, TimeoutError, ValueError, OSError) as err:
                print(f"  failed, no card: {err}", file=sys.stderr)
                continue
            entry = entries[key]
            print(f"  {entry['title']}" + (f" / {entry['image']}" if "image" in entry else " / no image"))
            changed += 1
    if changed:
        save(entries)
    return 0


if __name__ == "__main__":
    sys.exit(main())
