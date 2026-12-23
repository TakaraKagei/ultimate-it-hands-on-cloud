"""2-materials/lessons/ のフォルダ構成から zensical.toml の nav を作り直すスクリプト（制作者向け）。

- 2-materials/lessons/aws/ と gcp/ の下の章フォルダ（00-start など）を、コースごとに番号順に並べる
- 章のタイトルは各章の index.md の最初の見出し（# ...）を使う
- レッスンはファイル名順（01-..., 02-...）

使い方:
    python 2-materials/tools/build_nav.py
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "2-materials" / "lessons"
CONFIG = ROOT / "zensical.toml"
TRACKS = [("aws", "AWSコース"), ("gcp", "Google Cloudコース")]


def first_heading(path: Path) -> str:
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return path.stem


def main() -> None:
    lines = ["nav = [", '  { "ホーム" = "index.md" },']
    for track, label in TRACKS:
      lines += [f'  {{ "{label}" = [', f'    "{track}/index.md",']
      for chapter in sorted(p for p in (DOCS / track).iterdir() if p.is_dir()):
        index = chapter / "index.md"
        if not index.exists():
            continue
        title = first_heading(index).replace('"', '\\"')
        pages = [f'"{track}/{chapter.name}/index.md"'] + [
            f'"{track}/{chapter.name}/{p.name}"'
            for p in sorted(chapter.glob("*.md")) if p.name != "index.md"
        ]
        lines.append(f'    {{ "{title}" = [')
        lines += [f"      {p}," for p in pages]
        lines.append("    ] },")
      lines.append("  ] },")
    lines += ['  { "用語辞典" = "glossary/index.md" },', "]"]
    new_nav = "\n".join(lines)

    text = CONFIG.read_text(encoding="utf-8")
    text = re.sub(r"^nav = \[.*?^\]", new_nav, text, count=1, flags=re.S | re.M)
    CONFIG.write_text(text, encoding="utf-8")
    print("zensical.toml の nav を更新しました")


if __name__ == "__main__":
    main()
