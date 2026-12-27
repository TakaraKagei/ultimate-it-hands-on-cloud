"""教材の構造を検査するスクリプト。

検査内容:
  1. レッスンのfront matter（id, checked など）がそろっている
  2. レッスンIDが重複せず、ids.yml の台帳と一致している
  3. 本文中の問題ID（-Q1, -H1, -R1）がレッスンIDで始まっている
  4. すべての問題IDについて、answers/ に答え合わせの観点がある

使い方:
    python 2-materials/tools/check_content.py
"""

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "2-materials" / "lessons"
ANSWERS = ROOT / "2-materials" / "answers"
ID_RE = re.compile(r"^C[AG]\d{2}-[A-Z][A-Z0-9]*-\d{3}$")
TRACK = {"CA": "aws", "CG": "gcp"}
SUB_ID_RE = re.compile(r"\b(C[AG]\d{2}-[A-Z][A-Z0-9]*-\d{3})-([QHRD]\d+)\b")
REQUIRED_KEYS = ["id", "title", "level", "area", "required", "time_min", "cost", "env", "checked"]

errors: list[str] = []


def front_matter(path: Path) -> dict | None:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---", 4)
    return yaml.safe_load(text[4:end]) if end != -1 else None


def main() -> int:
    registry = yaml.safe_load((ROOT / "2-materials" / "ids.yml").read_text(encoding="utf-8"))["lessons"] or {}
    seen: dict[str, Path] = {}

    for page in sorted(DOCS.rglob("*.md")):
        meta = front_matter(page)
        rel = page.relative_to(ROOT).as_posix()
        if not meta or "id" not in meta:
            continue
        lesson_id = meta["id"]

        missing = [k for k in REQUIRED_KEYS if k not in meta]
        if missing:
            errors.append(f"{rel}: front matter に {missing} がありません")
        if not ID_RE.match(str(lesson_id)):
            errors.append(f"{rel}: ID の形式が正しくありません: {lesson_id}")
        if lesson_id in seen:
            errors.append(f"{rel}: ID {lesson_id} が {seen[lesson_id]} と重複しています")
        seen[lesson_id] = page
        if not rel.startswith(f"2-materials/lessons/{TRACK.get(str(lesson_id)[:2], '?')}/"):
            errors.append(f"{rel}: ID {lesson_id} のコース（CA=aws, CG=gcp）とフォルダが合っていません")
        if registry.get(lesson_id) != rel:
            errors.append(f"{rel}: ids.yml の {lesson_id} が {registry.get(lesson_id)!r} になっています")

        body = page.read_text(encoding="utf-8")
        sub_ids = {f"{lid}-{sub}" for lid, sub in SUB_ID_RE.findall(body) if lid == lesson_id}
        foreign = {f"{lid}-{sub}" for lid, sub in SUB_ID_RE.findall(body) if lid != lesson_id}
        # 他レッスンの問題IDへの言及は、答え合わせの例として許可する（存在確認のみ）
        for fid in foreign:
            if fid.rsplit("-", 1)[0] not in registry:
                errors.append(f"{rel}: 存在しないレッスンの問題ID {fid} を参照しています")

        if sub_ids:
            area = lesson_id.split("-")[1].lower()
            answer = ANSWERS / TRACK[lesson_id[:2]] / area / f"{lesson_id}.md"
            if not answer.exists():
                errors.append(f"{rel}: 答え合わせファイル {answer.relative_to(ROOT)} がありません")
                continue
            answer_text = answer.read_text(encoding="utf-8")
            for sid in sorted(sub_ids):
                if not re.search(rf"^## {re.escape(sid)}\s*$", answer_text, re.M):
                    errors.append(f"{answer.relative_to(ROOT)}: 「## {sid}」の見出しがありません")

    for lesson_id, rel in registry.items():
        if lesson_id not in seen:
            errors.append(f"ids.yml: {lesson_id}（{rel}）に対応するページがありません")

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import build_glossary
    glossary, _ = build_glossary.render()
    if build_glossary.OUTPUT.read_text(encoding="utf-8") != glossary:
        errors.append("2-materials/lessons/glossary/index.md が各レッスンの「覚えておく言葉」と合っていません。python 2-materials/tools/build_glossary.py を実行してください")

    if errors:
        print("❌ 教材の構造チェックで問題が見つかりました：")
        for e in errors:
            print("  -", e)
        return 1
    print(f"✅ 教材の構造チェックに合格しました（レッスン {len(seen)} 件）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
