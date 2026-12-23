"""CG01-EVNT-003-H2 のチェック内容（デプロイと片付け）。"""

import re

from helpers import read


def test_1_安全に止まる():
    d = read("deploy.sh")
    assert "set -euo pipefail" in d, "途中で失敗したら止まるように、set -euo pipefail を"
    assert "project=uitho-cloud" in d, "作るものに、印のラベル（project=uitho-cloud）を付けよう"


def test_2_非公開と最小の権限():
    d = read("deploy.sh")
    assert "--no-allow-unauthenticated" in d and "roles/run.invoker" in d, \
        "まねっこは非公開。ワークフローのサービスアカウントにだけ run.invoker"
    assert "datastore.user" in d, "まねっこのサービスアカウントには、Firestore の読み書き（datastore.user）を"
    assert "--service-account" in d, "ワークフローとまねっこは、それぞれ専用のサービスアカウントで動かそう"


def test_3_待ってやり直す():
    d = read("deploy.sh")
    assert re.search(r"for i in .*\n(.*\n){0,3}.*add-iam-policy-binding", d), \
        "作ったばかりのサービスアカウントは、行き渡るまで時間がかかる。権限の付与を、待ってやり直そう"
    assert "--set-env-vars" in d and "SERVICES_URL" in d, "呼び先の URL は、環境変数で渡そう（書き込まない）"


def test_4_片付け():
    c = read("cleanup.sh")
    for what in ("workflows delete", "run services delete", "service-accounts delete", "cloud-run-source-deploy"):
        assert what in c, f"cleanup.sh で {what} も"
