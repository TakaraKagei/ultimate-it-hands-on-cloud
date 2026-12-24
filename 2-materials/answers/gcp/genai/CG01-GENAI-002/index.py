"""社内規程を条ごとに BigQuery に入れ、BigQuery の中で埋め込む（CG01-GENAI-002）。

使い方：python index.py ../data/rules [--no-scope]
  --no-scope を付けると、第1条の1文目を足さずに入れる（比べるため）。
01 の chunk.py を使う（../01-requirements/chunk.py）。
"""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "01-requirements"))
import chunk  # noqa: E402
import gcp  # noqa: E402

DATASET = "uitho_hoshizora"
DIM = 768


def add_scope(chunks):
    """各規程の第1条（対象・期間）の1文目を、同じ規程のほかの条の先頭にも入れる。

    例：繁忙期の特例の第2条（勤務時間）には「2月1日から3月15日まで」が書かれていない。
    第1条の1文目を足すと、「2月は何時に出社？」で見つかるようになる。
    """
    scope = {}
    for c in chunks:
        if c["id"].endswith("#1"):
            body = c["text"].split("\n", 1)[1].strip()
            scope[c["doc"]] = re.split(r"(?<=。)", body)[0]
    out = []
    for c in chunks:
        s = scope.get(c["doc"])
        text = c["text"] if not s or c["id"].endswith("#1") else c["text"].replace("\n", f"\n（{s}）\n", 1)
        out.append({**c, "text": text})
    return out


def load_chunks(chunks, proj):
    """かたまりを chunks の表に入れ直す（毎回まるごと置き換える。古い条は残らない）。"""
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps({k: c[k] for k in ("id", "doc", "title", "article", "effective", "text")},
                               ensure_ascii=False) + "\n")
    subprocess.run(["bq", "--location", gcp.LOCATION, "load", "--replace", "--source_format=NEWLINE_DELIMITED_JSON",
                    f"{proj}:{DATASET}.chunks", f.name,
                    "id:STRING,doc:STRING,title:STRING,article:STRING,effective:STRING,text:STRING"],
                   check=True, capture_output=True)
    Path(f.name).unlink()


def embed_sql(proj):
    """chunks の本文を埋め込み、vectors の表を作り直す SQL。"""
    return f"""
CREATE OR REPLACE TABLE `{proj}.{DATASET}.vectors` AS
SELECT id, doc, title, article, effective, text,
  ml_generate_embedding_result AS embedding, ml_generate_embedding_status AS status
FROM ML.GENERATE_EMBEDDING(
  MODEL `{proj}.{DATASET}.embedder`,
  (SELECT *, text AS content FROM `{proj}.{DATASET}.chunks`),
  STRUCT(TRUE AS flatten_json_output, 'RETRIEVAL_DOCUMENT' AS task_type, {DIM} AS output_dimensionality))
"""


def main(argv=None):
    argv = argv or sys.argv[1:]
    proj = gcp.project()
    chunks = chunk.chunk_all(argv[0])
    if "--no-scope" not in argv:
        chunks = add_scope(chunks)
    load_chunks(chunks, proj)
    gcp.bq(embed_sql(proj), proj=proj)
    # 失敗した行は、エラーが status に入り、埋め込みは空になる（行は消えない）
    r = gcp.bq(f"""SELECT COUNTIF(ARRAY_LENGTH(embedding) = {DIM}) AS ok, COUNTIF(status != '') AS ng
                   FROM `{proj}.{DATASET}.vectors`""", proj=proj)[0]
    print(f"{len(chunks)}個のかたまりのうち、{r['ok']}個を埋め込みました（失敗：{r['ng']}個）")


if __name__ == "__main__":
    main()
