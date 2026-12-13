#!/usr/bin/env python3
"""年の振り返り記事に載せる GitHub の数値を集計し、総スター数のグラフを作る。

使い方:
    python3 scripts/yearly_github_stats.py 2026 \
        "content/post/ja/2026-12-31-2026年の振り返り/images/2026-github-stars.webp"

集計する数値（個人アカウントの所有リポジトリ、フォークは除く）:
    - その年に作った公開リポジトリ数（非公開は参考に表示）
    - その年にアーカイブしたリポジトリ数
    - その年に獲得したスター数と、現在の総スター数
    - グラフ: /oss/ と同じ Star History を 2022-01-01 開始で描いたもの

スターは今付いているものを starredAt で数えるので、外されたスターや
削除したリポジトリのスターは入らない。gh・go・google-chrome が要る。
"""

import argparse
import json
import os
import re
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

import yaml
from PIL import Image

OWNER = "nao1215"
FIRST_YEAR = 2022
SHOWCASE_VERSION = "v0.7.0"
SHOWCASE_CONFIG = Path(__file__).resolve().parent.parent / ".github" / "readme-showcase.yml"

REPOS_QUERY = """
query($endCursor: String) {
  user(login: "%s") {
    repositories(first: 100, after: $endCursor, ownerAffiliations: OWNER) {
      pageInfo { hasNextPage endCursor }
      nodes { name isFork isPrivate isArchived archivedAt createdAt stargazerCount }
    }
  }
}
""" % OWNER

STARS_QUERY = """
query($endCursor: String, $name: String!) {
  repository(owner: "%s", name: $name) {
    stargazers(first: 100, after: $endCursor) {
      pageInfo { hasNextPage endCursor }
      edges { starredAt }
    }
  }
}
""" % OWNER


def gh_lines(query, jq, **fields):
    cmd = ["gh", "api", "graphql", "--paginate", "-f", f"query={query}", "--jq", jq]
    for k, v in fields.items():
        cmd += ["-f", f"{k}={v}"]
    out = subprocess.run(cmd, check=True, capture_output=True, text=True).stdout
    return [line for line in out.splitlines() if line]


def fetch_repos():
    lines = gh_lines(REPOS_QUERY, ".data.user.repositories.nodes[] | tojson")
    return [json.loads(line) for line in lines]


def fetch_star_dates(repos):
    """公開リポジトリごとに、スターが付いた日時（ISO 文字列）を返す。"""
    stars = {}
    for r in repos:
        if r["isPrivate"] or r["stargazerCount"] == 0:
            continue
        stars[r["name"]] = gh_lines(
            STARS_QUERY, ".data.repository.stargazers.edges[].starredAt", name=r["name"]
        )
    return stars


def draw_chart(out_path):
    """OSS ページと同じ Star History を FIRST_YEAR 年 1 月 1 日開始で作り、WebP にする。

    グラフは action-readme-showcase（starHistory.since は v0.7.0 から）で描き、
    ヘッドレス Chrome で PNG にしてから WebP に変換する。
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        with open(SHOWCASE_CONFIG) as f:
            cfg = yaml.safe_load(f)
        cfg["starHistory"]["since"] = f"{FIRST_YEAR}-01-01"
        (tmp / "cfg.yml").write_text(yaml.safe_dump(cfg, allow_unicode=True))
        (tmp / "README.md").write_text("<!-- showcase:start -->\n<!-- showcase:end -->\n")
        token = subprocess.run(["gh", "auth", "token"], check=True, capture_output=True, text=True).stdout.strip()
        subprocess.run(
            ["go", "run", f"github.com/nao1215/action-readme-showcase@{SHOWCASE_VERSION}",
             "-config", "cfg.yml", "-readme", "README.md", "-cards", "cards"],
            cwd=tmp, check=True, env={**os.environ, "GITHUB_TOKEN": token},
        )
        svg = tmp / "cards" / "star-history-light.svg"
        # 凡例の総スター数（GitHub の star history API の値）。stargazers を数えた値と数個ずれることがあり、
        # 記事の表はグラフと揃えてこちらを使う
        m = re.search(r"<title>Star history: total \(all public\) (\d[\d,]*\d|\d)", svg.read_text())
        graph_total = m.group(1) if m else "?"
        png = tmp / "star-history.png"
        subprocess.run(
            ["google-chrome", "--headless=new", "--disable-gpu", "--hide-scrollbars",
             "--force-device-scale-factor=2", "--window-size=808,300",
             f"--screenshot={png}", svg.as_uri()],
            check=True, capture_output=True,
        )
        Image.open(png).save(out_path, "WEBP", quality=90)
    return graph_total


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("year", type=int)
    ap.add_argument("chart", help="出力する WebP のパス")
    args = ap.parse_args()
    y = str(args.year)

    repos = [r for r in fetch_repos() if not r["isFork"]]
    created = [r for r in repos if r["createdAt"][:4] == y]
    created_public = sorted((r for r in created if not r["isPrivate"]), key=lambda r: r["createdAt"])
    archived = sorted((r for r in repos if (r["archivedAt"] or "")[:4] == y), key=lambda r: r["archivedAt"])

    star_dates = fetch_star_dates(repos)
    gained = Counter({n: sum(d[:4] == y for d in ds) for n, ds in star_dates.items()})
    total = sum(len(ds) for ds in star_dates.values())

    print(f"== {y}年に作った公開リポジトリ: {len(created_public)} 個"
          f"（非公開 {len(created) - len(created_public)} 個）")
    for r in created_public:
        print(f"  {r['createdAt'][:10]} {r['name']}  ★{r['stargazerCount']}"
              + ("  (archived)" if r["isArchived"] else ""))
    print(f"== {y}年にアーカイブしたリポジトリ: {len(archived)} 個")
    for r in archived:
        print(f"  {r['archivedAt'][:10]} {r['name']}  (作成 {r['createdAt'][:4]})")
    print(f"== {y}年に獲得したスター: {sum(gained.values())} 個 / 総スター数: {total} 個")
    for name, n in gained.most_common(15):
        if n:
            print(f"  {n:4d} {name}")

    per_year = Counter(d[:4] for ds in star_dates.values() for d in ds)
    cum = {str(yr): sum(v for k, v in per_year.items() if k <= str(yr))
           for yr in range(FIRST_YEAR, args.year + 1)}
    print("== 各年末の総スター数: " + ", ".join(f"{k}: {v:,}" for k, v in cum.items()))

    graph_total = draw_chart(args.chart)
    print(f"== グラフの総スター数（記事の表の「総スター数」に使う）: {graph_total} 個")
    print(f"グラフ: {args.chart}")


if __name__ == "__main__":
    main()
