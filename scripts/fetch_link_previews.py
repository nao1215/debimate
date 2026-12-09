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
a card and is recorded in data/link_previews_failed.json, so later runs skip it
until --retry-failed is given.

Requests to one host run one at a time with a pause between them; different
hosts run in parallel. A host that answers 403 or 429 is left alone for the
rest of the run.

    scripts/fetch_link_previews.py                      # every page under content/
    scripts/fetch_link_previews.py content/weeknotes/2026/12-07/index.md --match nintendo
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent / "weeknotes"))
import fetch_link_cards as cards  # noqa: E402  (shared fetch and OGP parsing)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "link_previews.json"
FAILED = ROOT / "data" / "link_previews_failed.json"
CONTENT = ROOT / "content"
HOST_PAUSE = 1.0  # seconds between requests to the same host
WORKERS = 8
SAVE_EVERY = 50
THIN_DESCRIPTION = 25  # characters; shorter descriptions say little more than the title
# Hosts that serve many linked pages and take a few requests at once.
# A 403 or 429 on any lane stops every lane of that host.
HOST_LANES = {"github.com": 3}
IMAGES = ROOT / "static" / "link-previews"
IMAGE_WIDTH = 480  # The card shows the image at 240px; 2x keeps it sharp.

SKIP_HOSTS = {"debimate.jp", "www.debimate.jp", "amazon.co.jp", "www.amazon.co.jp", "amzn.to", "amzn.asia"}
OWN_REPO = re.compile(r"^/nao1215/[^/]+", re.I)
MD_LINK = re.compile(r"\]\((https?://[^)\s]+)\)")
AUTOLINK = re.compile(r"<(https?://[^>\s]+)>")
ATTR = re.compile(r"""\b(?:href|link)=["'](https?://[^"'\s]+)["']""")
# A bare URL ends at the first non-ASCII character: Japanese text often
# follows it without a space ("http://localhost:8001にアクセス").
BARE = re.compile(r"(?<![(<\"'=\]])\bhttps?://[!-~]+?(?=[\s<>()\"'\]]|[^!-~]|$)")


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
        found += MD_LINK.findall(line) + AUTOLINK.findall(line) + ATTR.findall(line) + BARE.findall(line)
    urls: list[str] = []
    for url in found:
        url = url.rstrip(".,;:")
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        if host in SKIP_HOSTS or cards.SKIP_EXT.search(parsed.path):
            continue
        if host == "localhost" or host.endswith(".local") or re.match(r"^(127|10|192\.168)\.|^\[?::1", host) or "." not in host:
            continue
        if host == "github.com" and OWN_REPO.match(parsed.path):
            continue
        if url not in urls:
            urls.append(url)
    return urls


def load(path: Path) -> dict:
    return json.loads(path.read_text()) if path.exists() else {}


def save(path: Path, entries: dict) -> None:
    path.write_text(json.dumps(dict(sorted(entries.items())), ensure_ascii=False, indent=2) + "\n")


def mark_thin(entries: dict) -> None:
    """Mark cards that would only repeat the link: no image, and a description
    that echoes the title, is too short, or is the same site-wide boilerplate
    on three or more pages of one host. Hugo leaves these out."""
    def host(url: str) -> str:
        return (urlparse(url).hostname or "").lower()

    def norm(text: str) -> str:
        return re.sub(r"\W", "", text.lower())

    shared = defaultdict(int)
    for key, entry in entries.items():
        if entry.get("description"):
            shared[(host(key), entry["description"])] += 1
    for key, entry in entries.items():
        entry.pop("thin", None)
        if entry.get("image"):
            continue
        description = entry.get("description", "")
        if (
            not description
            or norm(description) in norm(entry["title"])
            or len(description) < THIN_DESCRIPTION
            or shared[(host(key), description)] >= 3
        ):
            entry["thin"] = True


def dedupe_images(entries: dict) -> None:
    """Name each image after its bytes, so pages sharing one og:image (every
    page of a GitHub repo, a site-wide logo) share one file, and drop files
    no entry points at."""
    renamed: dict[str, str] = {}
    for entry in entries.values():
        old = entry.get("image")
        if not old:
            continue
        if old not in renamed:
            path = IMAGES / old
            if not path.exists():
                del entry["image"]
                continue
            new = f"card-{hashlib.sha256(path.read_bytes()).hexdigest()[:12]}.webp"
            if new != old:
                if (IMAGES / new).exists():
                    path.unlink()
                else:
                    path.rename(IMAGES / new)
            renamed[old] = new
        entry["image"] = renamed[old]
    used = {entry["image"] for entry in entries.values() if entry.get("image")}
    for path in IMAGES.glob("*.webp"):
        if path.name not in used:
            path.unlink()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*", type=Path, help="Markdown files to take links from (default: all of content/)")
    ap.add_argument("--match", default="", help="only URLs matching this regular expression")
    ap.add_argument("--refetch", action="store_true", help="fetch URLs that already have an entry again")
    ap.add_argument("--retry-failed", action="store_true", help="try URLs and card images that failed before again")
    args = ap.parse_args()

    cards.IMAGE_WIDTH = IMAGE_WIDTH
    IMAGES.mkdir(parents=True, exist_ok=True)
    entries = load(DATA)
    failed = load(FAILED)
    pattern = re.compile(args.match) if args.match else None
    files = args.files or sorted(CONTENT.rglob("*.md"))

    if not args.files and not pattern:
        # A run over all of content/ also forgets links no page has any more.
        linked = {cards.href_key(url) for path in files for url in external_links(path.read_text())}
        for store in (entries, failed):
            for key in [key for key in store if key not in linked]:
                print(f"gone {key}", flush=True)
                del store[key]

    todo: list[str] = []
    retry_images: list[str] = []
    for path in files:
        for url in external_links(path.read_text()):
            if pattern and not pattern.search(url):
                continue
            key = cards.href_key(url)
            if url in todo or url in retry_images:
                continue
            if key in entries and not args.refetch:
                if "image_url" in entries[key] and args.retry_failed:
                    retry_images.append(url)
                continue
            if key in failed and not args.retry_failed:
                continue
            todo.append(url)
    by_host: dict[str, list[str]] = defaultdict(list)
    for url in todo + retry_images:
        by_host[(urlparse(url).hostname or "").lower()].append(url)
    print(f"{len(todo)} to fetch, {len(retry_images)} images to retry, {len(by_host)} hosts", flush=True)

    lock = threading.Lock()
    done = [0]

    def record(url: str, entry: dict | None, error: str = "") -> None:
        key = cards.href_key(url)
        with lock:
            if entry is not None:
                entries[key] = entry
                failed.pop(key, None)
                print(f"ok   {url}" + ("" if "image" in entry else " (no image)"), flush=True)
            else:
                failed[key] = {"error": error[:200], "date": date.today().isoformat()}
                print(f"fail {url}: {error[:120]}", flush=True)
            done[0] += 1
            if done[0] % SAVE_EVERY == 0:
                save(DATA, entries)
                save(FAILED, failed)

    blocked: dict[str, str] = {}

    def run_host(urls: list[str]) -> None:
        host = (urlparse(urls[0]).hostname or "").lower()
        for i, url in enumerate(urls):
            if host in blocked:
                record(url, None, f"host refused earlier in this run ({blocked[host]})")
                continue
            if i:
                time.sleep(HOST_PAUSE)
            key = cards.href_key(url)
            try:
                if url in retry_images:
                    entry = dict(entries[key])
                    cards.retry_image(entry, url, IMAGES)
                    record(url, entry)
                else:
                    record(url, cards.fetch_card(url, IMAGES))
            except HTTPError as err:
                if err.code in (403, 429):
                    blocked[host] = f"HTTP {err.code}"
                record(url, None, f"HTTP {err.code}")
            except Exception as err:  # One bad URL must not stop the run.
                record(url, None, f"{type(err).__name__}: {err}")

    lanes: list[list[str]] = []
    for host, urls in by_host.items():
        n = HOST_LANES.get(host, 1)
        lanes += [urls[i::n] for i in range(n) if urls[i::n]]
    with ThreadPoolExecutor(WORKERS) as pool:
        list(pool.map(run_host, lanes))
    dedupe_images(entries)
    mark_thin(entries)
    save(DATA, entries)
    save(FAILED, failed)
    print(f"{len(entries)} entries, {len(failed)} failed", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
