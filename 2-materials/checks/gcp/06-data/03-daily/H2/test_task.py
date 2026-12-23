"""CG01-DATA-003-H2 のチェック内容（毎朝6時に動かす仕組みと、失敗に気づく仕組み）。"""

import re

from helpers import read


def code(name):
    return "\n".join(l for l in read(name).splitlines() if not l.lstrip().startswith("#"))


def test_1_ジョブはやり直さない():
    d = code("deploy.sh")
    assert "set -euo pipefail" in d
    assert re.search(r"run jobs deploy", d) and "--max-retries 0" in d, "Cloud Run ジョブは --max-retries 0（品質の問題はやり直さない）"
    assert "USER" in read("job/Dockerfile"), "コンテナは root で動かさない（USER）"


def test_2_時刻と起動():
    d = code("deploy.sh")
    assert re.search(r'--time-zone\s+"?Asia/Tokyo', d), "Scheduler の時刻帯は Asia/Tokyo（書かないと UTC）"
    assert re.search(r"jobs/\$JOB:run|jobs/[\w${}-]+:run", d), "Scheduler は、ジョブの :run の URI を呼ぶ"


def test_3_権限():
    d = code("deploy.sh")
    assert re.search(r"run jobs add-iam-policy-binding.*\n?.*roles/run.invoker", d), \
        "Scheduler のサービスアカウントには、このジョブの run.invoker だけ"
    assert "roles/bigquery.dataEditor" in d and "ON SCHEMA" in d, "ジョブの書き込みは、このデータセットだけ（GRANT … ON SCHEMA）"


def test_4_片付け():
    c = code("cleanup.sh")
    for what in ("scheduler jobs delete", "run jobs delete", "service-accounts delete"):
        assert what in c, f"cleanup.sh で {what} も"
