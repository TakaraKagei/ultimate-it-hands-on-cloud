"""社内規程を「条」ごとに分け、キーワード検索のベースラインを測る（CG01-GENAI-001）。

使い方：python chunk.py ../data/rules ../data/eval.yml
標準ライブラリだけで書く。
"""

import json
import re
import sys
from pathlib import Path

HEADING = re.compile(r"^## (第\d+条（[^）]+）)\s*$", re.M)
EFFECTIVE = re.compile(r"(\d{4})年(\d{1,2})月(\d{1,2})日(?:施行|改定)")


def load_docs(root):
    """root 直下の *.md だけを読む。private/ と archive/ の下は読まない。"""
    docs = []
    for path in sorted(Path(root).glob("*.md")):
        text = path.read_text(encoding="utf-8")
        title = text.splitlines()[0].lstrip("# ").strip()
        m = EFFECTIVE.search(text)
        effective = f"{int(m[1]):04d}-{int(m[2]):02d}-{int(m[3]):02d}" if m else None
        docs.append({"doc": path.name, "title": title, "effective": effective, "text": text})
    return docs


def chunk(doc):
    """1つの規程を、条ごとのかたまりに分ける。どのかたまりにも、規程の名前と条を入れる。"""
    parts = HEADING.split(doc["text"])
    chunks = []
    for i in range(1, len(parts), 2):
        article, body = parts[i], parts[i + 1].strip()
        num = re.match(r"第(\d+)条", article)[1]
        chunks.append({
            "id": f"{doc['doc'].removesuffix('.md')}#{num}",
            "doc": doc["doc"],
            "title": doc["title"],
            "article": article,
            "effective": doc["effective"],
            "text": f"{doc['title']} {article}\n{body}",
        })
    return chunks


def chunk_all(root):
    return [c for d in load_docs(root) for c in chunk(d)]


def bigrams(s):
    s = re.sub(r"\s+", "", s)
    return {s[i:i + 2] for i in range(len(s) - 1)}


def keyword_search(chunks, query, k=3):
    """ベースライン：質問と、かたまりの文字の2文字の組がいくつ重なるかで並べる。"""
    q = bigrams(query)
    scored = sorted(chunks, key=lambda c: len(q & bigrams(c["text"])), reverse=True)
    return scored[:k]


def load_questions(path):
    """eval.yml を読む（PyYAML を使わず、このファイルの形だけを読む）。"""
    items, cur = [], None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s.startswith("- id:"):
            cur = {"id": s.split(":", 1)[1].strip(), "sources": []}
            items.append(cur)
        elif cur is not None and ":" in s and not s.startswith("#"):
            key, val = (x.strip() for x in s.split(":", 1))
            if key in ("kind", "question"):
                cur[key] = val
            elif key == "sources":
                cur["sources"] = [x.strip() for x in val.strip("[]").split(",") if x.strip()]
    return items


def hit_rate(chunks, eval_path, k=3, search=keyword_search):
    """答えのある質問のうち、上位 k 件に正しい規程が入った割合（%）と、外れた質問の id。"""
    qs = [q for q in load_questions(eval_path) if q.get("kind") == "answer"]
    misses = []
    for q in qs:
        got = {c["doc"] for c in search(chunks, q["question"], k)}
        if not got & set(q["sources"]):
            misses.append(q["id"])
    return round(100 * (len(qs) - len(misses)) / len(qs), 1), misses


def main(argv=None):
    argv = argv or sys.argv[1:]
    root, eval_path = argv[0], argv[1]
    chunks = chunk_all(root)
    with open("chunks.jsonl", "w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    docs = sorted({c["doc"] for c in chunks})
    print(f"{len(docs)}つの規程から、{len(chunks)}個のかたまり（chunks.jsonl）")
    for k in (1, 3):
        rate, misses = hit_rate(chunks, eval_path, k)
        print(f"キーワード検索 上位{k}件の正解率：{rate}%　外れ：{', '.join(misses) or 'なし'}")


if __name__ == "__main__":
    main()
