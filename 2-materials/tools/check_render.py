"""ビルドしたサイト（site/）で、Markdown の書き方が画面に出てしまっていないかを確かめる。

    zensical build --strict && python 2-materials/tools/check_render.py

見つけるもの：
- 太字にならずに `**` が見えている（例：`**無効化（invalidation）**で` のように、閉じる `**` の前がかっこ）
- 箇条書きにならずに `- ` が文の中に残っている（文のすぐ下に、空行なしで箇条書きを書いた）
"""

import re
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parents[2] / "site"


def main() -> int:
    if not SITE.exists():
        print("site/ がありません。先に zensical build を実行してください。")
        return 1
    problems = []
    for page in sorted(SITE.rglob("*.html")):
        text = re.sub(r"<(pre|script|style)[^>]*>.*?</\1>", "", page.read_text(encoding="utf-8"), flags=re.S)
        for block in re.findall(r"<(?:p|li|td)>(.*?)</(?:p|li|td)>", text, flags=re.S):
            plain = re.sub(r"<code>.*?</code>", "", block)
            if "**" in plain:
                problems.append((page, "太字になっていない", block))
            elif re.search(r"\n- ", plain):
                problems.append((page, "箇条書きになっていない（前に空行を入れる）", block))
    for page, kind, block in problems:
        print(f"❌ {page.relative_to(SITE)}：{kind}：{re.sub(r'<[^>]+>', '', block)[:80]}")
    if problems:
        print(f"\n{len(problems)} か所。太字は、閉じる ** の前をかっこにしないか、<strong> を使う。")
        return 1
    print("✅ 表示の崩れは見つかりませんでした")
    return 0


if __name__ == "__main__":
    sys.exit(main())
