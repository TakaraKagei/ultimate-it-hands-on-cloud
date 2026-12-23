"""各レッスンの「覚えておく言葉」の表から、用語辞典（2-materials/lessons/glossary/index.md）を作り直すスクリプト（制作者向け）。

- 2-materials/lessons/aws/ と gcp/ の章フォルダを番号順に、レッスンをファイル名順に読む
- 「| ★用語 | 意味 |」「| ☆用語 | 意味 |」の行を集める
- AWSとGoogle Cloudで節を分ける。同じ節で同じ用語が複数のページにあるときは、最初に出てきたページを載せる

使い方:
    python 2-materials/tools/build_glossary.py
"""

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "2-materials" / "lessons"
OUTPUT = DOCS / "glossary" / "index.md"
TRACKS = [("aws", "AWSコース"), ("gcp", "Google Cloudコース")]
STAR = '<span class="term-star">★</span>'
# 用語の行：1列目が ★ か ☆ で始まる表の行。2列目を意味として使う（3列以上の表もある）
ROW = re.compile(r"^\|\s*(" + re.escape(STAR) + r"|☆)\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|")

HEADER = """# 用語辞典

クラウド編の各レッスンの「覚えておく言葉」をまとめたページです。詳しい説明は、「学ぶページ」のレッスンで確認しましょう。

- <span class="term-star">★</span> 説明できる：自分の言葉で説明できるようにする用語
- ☆ 聞いたことがある：名前と大まかな位置づけが分かればよい用語

このページは `tools/build_glossary.py` で自動で作っています。直接編集せず、各レッスンの表を直してください。
"""


def front_matter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}
    return yaml.safe_load(text.split("---", 2)[1]) or {}


def first_heading(path: Path) -> str:
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return path.stem


def render() -> tuple[str, int]:
    """用語辞典の中身（Markdown）と語数を返す。"""
    total = 0
    parts = [HEADER]
    for track, label in TRACKS:
      seen = set()
      parts.append(f"## {label}\n")
      for chapter in sorted(p for p in (DOCS / track).iterdir() if p.is_dir()):
        rows = []
        for lesson in sorted(chapter.glob("*.md")):
            if lesson.name == "index.md":
                continue
            meta = front_matter(lesson)
            link = f"[{meta.get('title', lesson.stem)}](../{track}/{chapter.name}/{lesson.name})"
            for line in lesson.read_text(encoding="utf-8").splitlines():
                match = ROW.match(line)
                if not match:
                    continue
                mark, term, meaning = match.groups()
                if term in seen:
                    continue
                seen.add(term)
                rows.append(f"| {mark}{term} | {meaning} | {link} |")
        if rows:
            parts.append(f"### {first_heading(chapter / 'index.md')}\n")
            parts.append("| 用語 | 意味 | 学ぶページ |\n|---|---|---|\n" + "\n".join(rows) + "\n")
      total += len(seen)
    return "\n".join(parts), total


def main() -> None:
    text, count = render()
    OUTPUT.write_text(text, encoding="utf-8")
    print(f"{OUTPUT.relative_to(ROOT)} に {count} 語を書き出しました")


if __name__ == "__main__":
    main()
