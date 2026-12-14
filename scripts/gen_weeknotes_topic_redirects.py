#!/usr/bin/env python3
"""見出しを直して消えた Weeknotes の話題 URL を、今の話題へ転送する。

話題ページの URL は見出し行の SHA-256 から作る（content/weeknotes/_content.gotmpl）。
見出しを 1 文字直すだけで URL が変わり、Google に登録済みの旧 URL が 404 になる。
転送表を人が書かずに済むよう、git の履歴から過去の見出しを全部拾い、
今の見出しに無いハッシュについて、ビルド済みの public/ へ meta refresh の
スタブを書き出す。転送先は同じ週で一番近い見出しの話題、近いものが
無ければ（話題ごと消したとき）その週のページにする。

Hugo のビルドの後に実行する。履歴を読むので、CI では fetch-depth: 0 が要る。
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import html
import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
WEEKNOTES = Path("content/weeknotes")
BASE_URL = "https://debimate.jp"
# これより似ていなければ別の話題とみなし、週のページへ送る
SIMILARITY_THRESHOLD = 0.6

FENCE = re.compile(r"(?ms)^`{3,}[^\n]*\n.*?^`{3,}\s*$|^~{3,}[^\n]*\n.*?^~{3,}\s*$")
HEADING = re.compile(r"(?m)^####[ \t]+[^\r\n]+")
WEEK_FILE = re.compile(r"^content/weeknotes/(\d{4})/(\d{2}-\d{2})/index\.md$")


def headings(source: str) -> list[str]:
    """layouts/partials/weeknotes/headings.html と同じ規則で見出し行を取り出す。"""
    return HEADING.findall(FENCE.sub("", source))


def topic_key(heading: str) -> str:
    return hashlib.sha256(heading.encode()).hexdigest()[:12]


def plain(heading: str) -> str:
    text = re.sub(r"^####[ \t]+", "", heading)
    text = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", text)
    return re.sub(r"\s+", "", text)


def plan(current: list[str], past: list[str], week_url: str) -> dict[str, str]:
    """消えた見出しのハッシュ → 転送先の URL を返す。"""
    current_keys = {topic_key(h) for h in current}
    redirects: dict[str, str] = {}
    for heading in past:
        key = topic_key(heading)
        if key in current_keys or key in redirects:
            continue
        best, score = None, 0.0
        for candidate in current:
            ratio = difflib.SequenceMatcher(None, plain(heading), plain(candidate)).ratio()
            if ratio > score:
                best, score = candidate, ratio
        if best is not None and score >= SIMILARITY_THRESHOLD:
            redirects[key] = f"{week_url}{topic_key(best)}/"
        else:
            redirects[key] = week_url
    return redirects


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO_ROOT, check=True,
                          capture_output=True, text=True).stdout


def past_headings(path: str) -> list[str]:
    seen: list[str] = []
    for rev in git("log", "--format=%H", "--", path).split():
        try:
            source = git("show", f"{rev}:{path}")
        except subprocess.CalledProcessError:
            continue  # 削除したコミットなど、その時点にファイルが無い
        for heading in headings(source):
            if heading not in seen:
                seen.append(heading)
    return seen


def render_stub(target: str) -> str:
    url = html.escape(f"{BASE_URL}{target}")
    return (
        "<!DOCTYPE html>\n"
        '<html lang="ja">\n'
        "  <head>\n"
        '    <meta charset="utf-8">\n'
        f"    <title>{url}</title>\n"
        f'    <link rel="canonical" href="{url}">\n'
        '    <meta name="robots" content="noindex">\n'
        f'    <meta http-equiv="refresh" content="0; url={url}">\n'
        "  </head>\n"
        "  <body></body>\n"
        "</html>\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--public", default="public", help="Hugo の出力先")
    args = parser.parse_args()
    public = (REPO_ROOT / args.public).resolve()

    written = 0
    for source in sorted((REPO_ROOT / WEEKNOTES).glob("[0-9]*/[0-9]*/index.md")):
        rel = source.relative_to(REPO_ROOT).as_posix()
        match = WEEK_FILE.match(rel)
        if not match:
            continue
        week = f"{match.group(1)}-{match.group(2)}"
        week_dir = public / "weeknotes" / week
        if not (week_dir / "index.html").is_file():
            continue  # 下書きなど、公開していない週
        week_url = f"/weeknotes/{week}/"
        for key, target in plan(headings(source.read_text()), past_headings(rel), week_url).items():
            stub = week_dir / key / "index.html"
            if stub.exists():
                continue  # 今の話題ページは上書きしない
            stub.parent.mkdir(parents=True, exist_ok=True)
            stub.write_text(render_stub(target), encoding="utf-8")
            written += 1
    print(f"Weeknotes topic redirects written: {written}")


if __name__ == "__main__":
    main()
