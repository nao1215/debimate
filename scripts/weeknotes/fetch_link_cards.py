#!/usr/bin/env python3
"""Fetch OGP for links that stand alone on a line in Weeknotes.

A line holding only a URL or only [text](url), with blank lines around it,
becomes a link card. This script fetches the page once, saves its og:image as
WebP into the week's bundle and records the title, description and fetch date
in link-cards.json next to index.md. Hugo builds the card from those files, so
builds stay offline.

Links inside sentences, list items and code blocks are never fetched. Links
to debimate.jp itself are rendered by Hugo from its own pages, so they are
skipped here. A URL that fails is left as a plain link and retried next run.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import time
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urljoin, urlparse
from urllib.request import Request, urlopen

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
WEEKNOTES = ROOT / "content" / "weeknotes"
CARDS_FILE = "link-cards.json"
USER_AGENT = "Mozilla/5.0 (compatible; weeknotes-link-card/1.0)"
TIMEOUT = 15
MAX_HTML = 2 * 1024 * 1024
MAX_IMAGE = 15 * 1024 * 1024
IMAGE_WIDTH = 1200
RETRIES = 3
PENDING_RETRY = 300  # seconds between image retries while watching
SELF_HOSTS = {"debimate.jp", "www.debimate.jp"}
SKIP_EXT = re.compile(r"\.(?:png|jpe?g|gif|webp|avif|svg|pdf|zip|mp4|mov|mp3)$", re.I)

FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
BARE = re.compile(r"^ {0,3}<?(https?://[^\s<>]+?)>?\s*$")
MD_LINK = re.compile(r"^ {0,3}\[([^\]\n]+)\]\((https?://[^)\s]+)\)\s*$")


def href_key(url: str) -> str:
    """Percent-encode the URL the way goldmark writes href attributes."""
    return quote(url, safe="!#$%&'()*+,-./:;=?@[]_~")


def standalone_links(markdown: str) -> list[str]:
    lines = markdown.splitlines()
    # Front matter is not body text.
    start = 0
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                start = i + 1
                break
    urls: list[str] = []
    fence = None
    for i in range(start, len(lines)):
        line = lines[i]
        match = FENCE.match(line)
        if fence:
            if match and match.group(1)[0] == fence[0] and len(match.group(1)) >= len(fence):
                fence = None
            continue
        if match:
            fence = match.group(1)
            continue
        prev_blank = i == start or not lines[i - 1].strip()
        next_blank = i + 1 == len(lines) or not lines[i + 1].strip()
        if not (prev_blank and next_blank):
            continue
        found = BARE.match(line) or MD_LINK.match(line)
        if not found:
            continue
        url = found.group(found.lastindex)
        parsed = urlparse(url)
        if parsed.hostname in SELF_HOSTS or SKIP_EXT.search(parsed.path):
            continue
        urls.append(url)
    return urls


class MetaParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        attrs = {k.lower(): (v or "") for k, v in attrs}
        if tag == "meta":
            key = (attrs.get("property") or attrs.get("name") or "").lower()
            if key and "content" in attrs and key not in self.meta:
                self.meta[key] = attrs["content"].strip()
        elif tag == "title" and not self.title:
            self._in_title = True

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data


def get(url: str, limit: int) -> tuple[bytes, str, str, str]:
    """GET with a short backoff on 429 and 5xx, which image CDNs return now and then."""
    # urllib sends the URL as ASCII; pages and og:image may hold raw Japanese.
    req = Request(href_key(url), headers={"User-Agent": USER_AGENT, "Accept-Language": "ja,en;q=0.8"})
    for attempt in range(RETRIES):
        try:
            with urlopen(req, timeout=TIMEOUT) as res:
                body = res.read(limit + 1)
                if len(body) > limit:
                    raise ValueError(f"larger than {limit} bytes")
                return body, res.headers.get_content_type(), res.headers.get_content_charset() or "", res.geturl()
        except HTTPError as err:
            if attempt + 1 == RETRIES or not (err.code == 429 or err.code >= 500):
                raise
            wait = err.headers.get("Retry-After", "")
            time.sleep(min(int(wait), 30) if wait.isdigit() else 2 * 3**attempt)
    raise AssertionError("unreachable")


def decode(body: bytes, charset: str) -> str:
    if not charset:
        found = re.search(rb'<meta[^>]+charset=["\']?([\w-]+)', body[:4096], re.I)
        charset = found.group(1).decode() if found else "utf-8"
    try:
        return body.decode(charset, errors="replace")
    except LookupError:
        return body.decode("utf-8", errors="replace")


def clean(text: str) -> str:
    # Broken markup such as content="">Title leaves a stray ">" in front.
    return re.sub(r"\s+", " ", text).strip().lstrip(">").strip()


def tidy(title: str, description: str) -> tuple[str, str]:
    """GitHub titles repeat the description: "GitHub - owner/repo: <desc>".
    Keep owner/repo as the title and drop the " - owner/repo" tail of the description."""
    found = re.match(r"^GitHub - ([\w.-]+/[\w.-]+)(?:: .*)?$", title)
    if found:
        title = found.group(1)
        description = re.sub(r" - " + re.escape(title) + r"$", "", description)
    return title, description


def fetch_card(url: str, bundle: Path) -> dict:
    body, ctype, charset, final = get(url, MAX_HTML)
    if ctype not in ("text/html", "application/xhtml+xml"):
        raise ValueError(f"not HTML ({ctype})")
    parser = MetaParser()
    parser.feed(decode(body, charset))
    meta = parser.meta
    title = clean(meta.get("og:title") or meta.get("twitter:title") or parser.title)
    if not title:
        raise ValueError("no title")
    description = clean(meta.get("og:description") or meta.get("twitter:description") or meta.get("description") or "")
    title, description = tidy(title, description)
    card = {
        "url": url,
        "title": title,
        "description": description,
        "site": clean(meta.get("og:site_name") or ""),
        "fetched": date.today().isoformat(),
    }
    image_url = meta.get("og:image:secure_url") or meta.get("og:image") or meta.get("twitter:image") or ""
    if image_url:
        card["image_url"] = urljoin(final, image_url)
        retry_image(card, url, bundle)
    return card


def retry_image(card: dict, url: str, bundle: Path) -> bool:
    """Save the card image. On failure keep image_url so a later run tries again."""
    try:
        card["image"] = save_image(card["image_url"], url, bundle)
    except Exception as err:  # A card without an image is still useful meanwhile.
        print(f"  image failed, will retry: {err}", file=sys.stderr)
        return False
    del card["image_url"]
    return True


def pad_wide(image: Image.Image) -> Image.Image:
    """Pad a banner much wider than 1.91:1 up to that ratio.

    The card's height follows the image, so a 3:1 banner leaves the text too
    little room. Only pad when the top and bottom rows are one flat color, so
    the added band blends in; otherwise keep the image as it is."""
    if image.width / image.height <= 2.2:
        return image
    rows = [image.getpixel((x, y)) for y in (0, image.height - 1) for x in range(0, image.width, 4)]
    base = rows[0]
    if any(max(abs(a - b) for a, b in zip(p, base)) > 12 for p in rows):
        return image
    height = round(image.width / 1.91)
    canvas = Image.new(image.mode, (image.width, height), base)
    canvas.paste(image, (0, (height - image.height) // 2))
    return canvas


def save_image(image_url: str, page_url: str, bundle: Path) -> str:
    body, _, _, _ = get(image_url, MAX_IMAGE)
    image = Image.open(io.BytesIO(body))
    image.load()
    if image.width < 180 or image.height < 94:
        raise ValueError(f"too small ({image.width}x{image.height})")
    image = image.convert("RGBA" if image.mode in ("RGBA", "LA", "P") else "RGB")
    if image.width > IMAGE_WIDTH:
        image = image.resize((IMAGE_WIDTH, round(image.height * IMAGE_WIDTH / image.width)), Image.LANCZOS)
    image = pad_wide(image)
    name = f"card-{hashlib.sha256(page_url.encode()).hexdigest()[:10]}.webp"
    image.save(bundle / name, "WEBP", quality=82, method=6)
    return name


def load_cards(bundle: Path) -> dict:
    path = bundle / CARDS_FILE
    if path.exists():
        return json.loads(path.read_text())
    return {}


def write_cards(bundle: Path, cards: dict) -> None:
    text = json.dumps(dict(sorted(cards.items())), ensure_ascii=False, indent=2) + "\n"
    (bundle / CARDS_FILE).write_text(text)


def process(index: Path, refetch: set[str]) -> int:
    bundle = index.parent
    urls = standalone_links(index.read_text())
    if not urls:
        return 0
    cards = load_cards(bundle)
    changed = 0
    for url in urls:
        key = href_key(url)
        if key in cards and url not in refetch:
            if "image_url" in cards[key]:
                print(f"{bundle.relative_to(ROOT)}: {url} (image)")
                if retry_image(cards[key], url, bundle):
                    print(f"  {cards[key]['image']}")
                    changed += 1
            continue
        print(f"{bundle.relative_to(ROOT)}: {url}")
        try:
            cards[key] = fetch_card(url, bundle)
        except (HTTPError, URLError, TimeoutError, ValueError, OSError) as err:
            print(f"  failed, left as a plain link: {err}", file=sys.stderr)
            continue
        print(f"  {cards[key]['title']}" + (f" / {cards[key]['image']}" if "image" in cards[key] else " / no image"))
        changed += 1
    if changed:
        write_cards(bundle, cards)
    return changed


def indexes() -> list[Path]:
    return sorted(WEEKNOTES.glob("[0-9][0-9][0-9][0-9]/*/index.md"))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--watch", action="store_true", help="keep running and fetch when index.md is saved")
    ap.add_argument("--refetch", action="append", default=[], metavar="URL", help="fetch this URL again")
    args = ap.parse_args()
    refetch = set(args.refetch)

    seen: dict[Path, float] = {}
    for index in indexes():
        process(index, refetch)
        seen[index] = index.stat().st_mtime
    if not args.watch:
        return 0
    last_retry = time.monotonic()
    while True:
        time.sleep(2)
        retry = time.monotonic() - last_retry >= PENDING_RETRY
        if retry:
            last_retry = time.monotonic()
        for index in indexes():
            mtime = index.stat().st_mtime
            if seen.get(index) != mtime:
                seen[index] = mtime
                process(index, set())
            elif retry and '"image_url"' in ((index.parent / CARDS_FILE).read_text() if (index.parent / CARDS_FILE).exists() else ""):
                process(index, set())


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(0)
