"""ノートで初めて出た EIP・ERC にリンクが付いているかを見る（2026-12-05 著者「基本的にはその技術ノートで初出の
EIP, ERC はリンクをつける」）。リンク先は EIP の原文か、その EIP を扱う技術ノート（相対パス）のどちらでもよい。

初出は、コード・図の shortcode・見出し・HTML の行を除いた本文で数える（図の中で初出なら、直近の本文に付ける）。
同じ文書の別名（ERC-20 と EIP-20）は、どちらかにリンクがあれば足りるとみなす。
"""
import re

NUM = re.compile(r"\b(?:EIP|ERC)-(\d+)\b")


def first_unlinked(body):
    """(行番号（body の中で 1 から）, 'EIP-123') のリスト。body は front matter を除いた本文。"""
    seen, out, incode = set(), [], False
    for i, line in enumerate(body.split("\n"), 1):
        if line.lstrip().startswith("```"):
            incode = not incode
            continue
        if incode or line.startswith("{{<") or line.startswith("#") or line.lstrip().startswith("<") or line.lstrip().startswith(">"):
            continue
        for m in NUM.finditer(line):
            n = m.group(1)
            if n in seen:
                continue
            seen.add(n)
            pre, post = line[:m.start()], line[m.end():]
            # [ ... EIP-123 ... ](url) の中にあるか
            linked = pre.rfind("[") > pre.rfind("]") and re.match(r"[^\[\]]*\]\(", post)
            if not linked:
                out.append((i, m.group(0)))
    return out
