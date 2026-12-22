"""2-materials/lessons/ の front matter にある新しいレッスンIDを ids.yml に追記するスクリプト（制作者向け）。

既存のIDは変更しない（IDは一度公開したら変えないため）。

使い方:
    python 2-materials/tools/register_ids.py
"""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "2-materials" / "ids.yml"


def main() -> None:
    data = yaml.safe_load(REGISTRY.read_text(encoding="utf-8"))
    lessons = data.get("lessons") or {}
    added = []
    for page in sorted((ROOT / "2-materials" / "lessons").rglob("*.md")):
        text = page.read_text(encoding="utf-8")
        if not text.startswith("---\n"):
            continue
        meta = yaml.safe_load(text[4:text.find("\n---", 4)])
        lesson_id = (meta or {}).get("id")
        if lesson_id and lesson_id not in lessons:
            lessons[lesson_id] = page.relative_to(ROOT).as_posix()
            added.append(lesson_id)
    if not added:
        print("新しいIDはありません")
        return
    text = REGISTRY.read_text(encoding="utf-8")
    head, _, tail = text.partition("\nrenamed:")
    head = head.rstrip("\n") + "\n" + "".join(f"  {i}: {lessons[i]}\n" for i in added)
    REGISTRY.write_text(head + "\nrenamed:" + tail, encoding="utf-8")
    print("追加したID:", ", ".join(added))


if __name__ == "__main__":
    main()
