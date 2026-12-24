"""CA01-SEC-004-H2 のチェック内容（委託先の Terraform を直し、plan で確かめる）。"""

import json

from helpers import load, read


def after():
    return json.loads(read("after/plan-after.json"))


def test_1_危ない設定がない():
    found = load("review_plan").review(after())
    high = [f"{f['address']} {f['rule']}" for f in found if f["severity"] == "high"]
    assert not high, f"直した plan に、まだ high がある：{high}"


def test_2_必要なものは残っている():
    addrs = {r["address"] for r in after()["planned_values"]["root_module"]["resources"]}
    for a in ("aws_s3_bucket.photos", "aws_s3_bucket.backup", "aws_db_instance.reservations", "aws_security_group.app", "aws_iam_policy.app"):
        assert a in addrs, f"{a} を消して直すのではなく、設定を直そう"


def test_3_直し方():
    tf = read("after/main.tf")
    assert "manage_master_user_password" in tf, "パスワードは Secrets Manager に任せる"
    assert 'sse_algorithm     = "aws:kms"' in tf or 'sse_algorithm = "aws:kms"' in tf, "患者さんのデータのバケットは KMS の鍵で"
    assert "Password" not in tf and "Aoba2024" not in tf, "パスワードの文字列を残さない"
    assert "from_port   = 22" not in tf and "from_port = 22" not in tf, "SSH の入口を閉じる（Session Manager を使う）"
