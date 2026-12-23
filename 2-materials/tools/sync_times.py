"""レッスンの front matter の time_min を、章の目次と各コース（aws/・gcp/）のトップページに反映する。

使い方:
    python 2-materials/tools/sync_times.py
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LESSONS = ROOT / "2-materials" / "lessons"


def main() -> None:
    for track in ("aws", "gcp"):
        sync(LESSONS / track)


def sync(LEVEL_DIR: Path) -> None:
    required = optional = 0
    for chapter in sorted(p for p in LEVEL_DIR.iterdir() if p.is_dir()):
        index = chapter / "index.md"
        if not index.exists():
            continue
        text = index.read_text(encoding="utf-8")
        for lesson in sorted(chapter.glob("0*.md")):
            meta = lesson.read_text(encoding="utf-8")
            minutes = int(re.search(r"^time_min: (\d+)$", meta, re.M).group(1))
            if re.search(r"^required: true$", meta, re.M):
                required += minutes
            else:
                optional += minutes
            text = re.sub(
                rf"(\]\({re.escape(lesson.name)}\) \| (?:必須|任意) \| )\d+分( \|)",
                rf"\g<1>{minutes}分\g<2>",
                text,
            )
        index.write_text(text, encoding="utf-8")

    top = LEVEL_DIR / "index.md"
    text = top.read_text(encoding="utf-8")
    text = re.sub(r"^- 必須コース：約\d+時間$", f"- 必須コース：約{round(required / 60)}時間", text, flags=re.M)
    text = re.sub(r"^- 任意レッスン：約\d+時間", f"- 任意レッスン：約{round(optional / 60)}時間", text, flags=re.M)
    top.write_text(text, encoding="utf-8")
    print(f"{LEVEL_DIR.name}: 必須 {required / 60:.1f} 時間、任意 {optional / 60:.1f} 時間")


if __name__ == "__main__":
    main()
