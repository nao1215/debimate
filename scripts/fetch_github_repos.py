#!/usr/bin/env python3
"""Snapshot nao1215's public repositories for the hover cards (requires gh).

本文の github.com/nao1215/<repo> にマウスを置いた時のカードに使う。
data/oss_catalog.json に無い repo (アーカイブ済みなど) は、ここの GitHub の
説明で補う。閲覧時に GitHub へ取りに行かないよう、ビルド前に取得しておく。
取得に失敗したら前のスナップショットのまま公開する (警告だけ出して 0 で終わる)。
"""
import json
from pathlib import Path
import subprocess
import sys

OUTPUT = Path(__file__).resolve().parents[1] / 'data/github_repos.json'


def snapshot(repos):
    result = {}
    for repo in sorted(repos, key=lambda r: r['name'].lower()):
        # このブログ自身。本文から lab のコードへ大量にリンクしており、カードは要らない
        if repo['name'].lower() == 'debimate':
            continue
        language = repo.get('primaryLanguage') or {}
        result[repo['name'].lower()] = {
            'name': repo['name'],
            'description': (repo.get('description') or '').strip(),
            'language': language.get('name') or '',
            'stars': repo.get('stargazerCount') or 0,
            'archived': bool(repo.get('isArchived')),
        }
    return result


def main():
    try:
        response = subprocess.run(
            ['gh', 'repo', 'list', 'nao1215', '--visibility', 'public', '--source', '--limit', '1000',
             '--json', 'name,description,primaryLanguage,stargazerCount,isArchived'],
            text=True, capture_output=True, check=True,
        )
        repos = json.loads(response.stdout)
        if not repos:
            raise ValueError('GitHub returned no repositories')
    except (subprocess.CalledProcessError, ValueError, json.JSONDecodeError) as error:
        print(f'warning: keeping the previous {OUTPUT.name}: {error}', file=sys.stderr)
        return
    temporary = OUTPUT.with_suffix('.tmp')
    temporary.write_text(json.dumps(snapshot(repos), ensure_ascii=False, indent=1) + '\n')
    temporary.replace(OUTPUT)
    print(f'Updated GitHub repository snapshot: {OUTPUT} ({len(repos)} repositories)')


if __name__ == '__main__':
    main()
