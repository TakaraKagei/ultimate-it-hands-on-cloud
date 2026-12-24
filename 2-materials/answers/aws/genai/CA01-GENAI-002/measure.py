"""検索の当たり具合を「条」の単位で測る（CA01-GENAI-002）。

使い方：VECTOR_BUCKET=uitho-hoshizora-xxxxxx python measure.py ../data/rules ../data/eval.yml
eval.yml の chunks（答えが書いてある条）が、上位 k 件に入った割合を、キーワード検索と比べる。
"""

import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "01-requirements"))
import chunk  # noqa: E402

import ask  # noqa: E402


def chunk_hit_rate(results, questions, k):
    """results：{質問の id: 上位から並んだ条の id}。正解率（%）と、外れた id を返す。"""
    misses = [q["id"] for q in questions if not set(results[q["id"]][:k]) & set(q["chunks"])]
    return round(100 * (len(questions) - len(misses)) / len(questions), 1), misses


def main(argv=None):
    argv = argv or sys.argv[1:]
    chunks = chunk.chunk_all(argv[0])
    questions = [q for q in yaml.safe_load(Path(argv[1]).read_text(encoding="utf-8"))["questions"]
                 if q["kind"] == "answer"]
    keyword = {q["id"]: [c["id"] for c in chunk.keyword_search(chunks, q["question"], 8)] for q in questions}
    vector = {q["id"]: [h["id"] for h in ask.retrieve(q["question"], 8)] for q in questions}
    for name, results in (("キーワード", keyword), ("埋め込み", vector)):
        for k in (4, 6):
            rate, misses = chunk_hit_rate(results, questions, k)
            print(f"{name} 上位{k}件：{rate}%　外れ：{', '.join(misses) or 'なし'}")


if __name__ == "__main__":
    main()
