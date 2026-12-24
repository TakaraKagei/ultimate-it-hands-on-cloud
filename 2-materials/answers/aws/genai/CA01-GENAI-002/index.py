"""社内規程を条ごとに埋め込み、S3 Vectors の索引に入れる（CA01-GENAI-002）。

使い方：VECTOR_BUCKET=uitho-hoshizora-xxxxxx python index.py ../data/rules [--no-scope]
  --no-scope を付けると、第1条の1文目を足さずに入れる（比べるため）。
01 の chunk.py を使う（../01-requirements/chunk.py）。
"""

import json
import os
import re
import sys
from pathlib import Path

import boto3

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "01-requirements"))
import chunk  # noqa: E402

REGION = os.environ.get("AWS_REGION", "ap-northeast-1")
EMBED_MODEL = "amazon.titan-embed-text-v2:0"
INDEX = "rules"

bedrock = boto3.client("bedrock-runtime", region_name=REGION)
s3v = boto3.client("s3vectors", region_name=REGION)


def embed(text):
    """Titan Text Embeddings V2 で、1024次元の長さ1のベクトルにする。"""
    body = json.dumps({"inputText": text, "dimensions": 1024, "normalize": True})
    res = bedrock.invoke_model(modelId=EMBED_MODEL, body=body)
    return json.loads(res["body"].read())["embedding"]


def add_scope(chunks):
    """各規程の第1条（対象・期間）の1文目を、同じ規程のほかの条の先頭にも入れる。

    例：繁忙期の特例の第2条（勤務時間）には「2月1日から3月15日まで」が書かれていない。
    第1条の「この特例は、確定申告の時期（毎年2月1日から3月15日まで）に適用する。」を足すと、
    「2月は何時に出社？」で見つかるようになる。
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


def to_vector(c):
    """1つのかたまりを、S3 Vectors に入れる形にする。"""
    return {
        "key": c["id"],
        "data": {"float32": embed(c["text"])},
        "metadata": {k: c[k] for k in ("doc", "title", "article", "effective", "text")},
    }


def existing_keys(bucket):
    keys, token = set(), None
    while True:
        args = {"vectorBucketName": bucket, "indexName": INDEX}
        if token:
            args["nextToken"] = token
        res = s3v.list_vectors(**args)
        keys |= {v["key"] for v in res.get("vectors", [])}
        token = res.get("nextToken")
        if not token:
            return keys


def sync(bucket, chunks):
    """今の規程のかたまりを入れ、もうないかたまり（消した条・古い版）を消す。"""
    vectors = [to_vector(c) for c in chunks]
    for i in range(0, len(vectors), 50):
        s3v.put_vectors(vectorBucketName=bucket, indexName=INDEX, vectors=vectors[i:i + 50])
    stale = sorted(existing_keys(bucket) - {c["id"] for c in chunks})
    if stale:
        s3v.delete_vectors(vectorBucketName=bucket, indexName=INDEX, keys=stale)
    return len(vectors), stale


def main(argv=None):
    argv = argv or sys.argv[1:]
    bucket = os.environ["VECTOR_BUCKET"]
    chunks = chunk.chunk_all(argv[0])
    if "--no-scope" not in argv:
        chunks = add_scope(chunks)
    n, stale = sync(bucket, chunks)
    print(f"{n}個のかたまりを入れました。消したもの：{', '.join(stale) or 'なし'}")


if __name__ == "__main__":
    main()
