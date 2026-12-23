"""CG01-DATA-002-H2 のチェック内容（データの置き場所と、作る・消すスクリプト）。"""

import re

from helpers import read


def code(name):
    return "\n".join(l for l in read(name).splitlines() if not l.lstrip().startswith("#"))


def test_1_止まるスクリプト():
    s = code("setup.sh")
    assert "set -euo pipefail" in s
    assert re.search(r'\$\{PROJECT_ID:\?', s) and re.search(r'\$\{SUFFIX:\?', s), "PROJECT_ID・SUFFIX がなければ止める"


def test_2_バケット():
    s = code("setup.sh")
    assert "--uniform-bucket-level-access" in s and "--public-access-prevention" in s, \
        "バケットは、均一なアクセス制御と、公開の防止"
    assert re.search(r"--location\s+\"?\$\{?LOCATION|asia-northeast1", s), "東京（asia-northeast1）に置く"
    assert "project=uitho-cloud" in s or "project:uitho-cloud" in s, "印（project=uitho-cloud）を付ける"


def test_3_データセットとクエリ():
    s = code("setup.sh")
    assert re.search(r"bq .*mk .*--dataset", s) and ("asia-northeast1" in s or "$LOCATION" in s), "データセットも東京に"
    assert "--maximum_bytes_billed" in s, "クエリには、読んでよい量の上限（--maximum_bytes_billed）を付ける"
    assert "--use_legacy_sql=false" in s, "標準 SQL で流す"


def test_4_片付け():
    c = code("cleanup.sh")
    assert re.search(r"bq .*rm .*-r", c) and "uitho_sakura" in c, "データセットを、中の表ごと消す（bq rm -r）"
    assert re.search(r"gcloud storage rm -r", c), "バケットも消す"
