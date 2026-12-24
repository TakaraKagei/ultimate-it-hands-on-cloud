"""CA01-SEC-004-H1 のチェック内容（terraform plan の結果から、危ない設定を見つける）。"""

import json

from helpers import WORKSPACE, load

BEFORE = WORKSPACE / "aws" / "12-sec" / "04-review" / "plan-before.json"


def plan(resources, config=()):
    return {"planned_values": {"root_module": {"resources": [
        {"address": f"{t}.{n}", "type": t, "values": v} for t, n, v in resources]}},
        "configuration": {"root_module": {"resources": list(config)}}}


def rules(p):
    return {(f["address"], f["rule"]) for f in load("review_plan").review(p)}


def test_1_データベースと入口():
    p = plan([("aws_db_instance", "d", {"publicly_accessible": True, "storage_encrypted": False, "password": "x"}),
              ("aws_security_group", "s", {"ingress": [{"from_port": 0, "to_port": 65535, "cidr_blocks": ["0.0.0.0/0"]}]})])
    r = rules(p)
    for rule in ("DB_PUBLIC", "DB_UNENCRYPTED", "HARDCODED_SECRET"):
        assert ("aws_db_instance.d", rule) in r, f"{rule} を見つけよう"
    assert ("aws_security_group.s", "OPEN_ADMIN_PORT") in r, "22 番を含む範囲（0〜65535）を開けているのも見つける"
    ok = plan([("aws_db_instance", "d", {"publicly_accessible": False, "storage_encrypted": True, "manage_master_user_password": True})])
    assert rules(ok) == set(), "直したデータベースは何も出さない"


def test_2_ポリシー():
    pub = json.dumps({"Statement": [{"Effect": "Allow", "Principal": "*", "Action": "s3:GetObject", "Resource": "*"}]})
    tls = json.dumps({"Statement": [{"Effect": "Deny", "Principal": "*", "Action": "s3:*", "Resource": "*",
                                     "Condition": {"Bool": {"aws:SecureTransport": "false"}}}]})
    adm = json.dumps({"Statement": [{"Effect": "Allow", "Action": "*", "Resource": "*"}]})
    r = rules(plan([("aws_s3_bucket_policy", "p", {"policy": pub}), ("aws_s3_bucket_policy", "q", {"policy": tls}),
                    ("aws_iam_policy", "a", {"policy": adm})]))
    assert ("aws_s3_bucket_policy.p", "PUBLIC_POLICY") in r, "Principal が * の Allow"
    assert not any(a == "aws_s3_bucket_policy.q" for a, _ in r), "Principal が * でも、Deny は守るための書き方"
    assert ("aws_iam_policy.a", "IAM_ADMIN") in r


def test_3_バケットのつながり():
    cfg = [{"type": "aws_s3_bucket_public_access_block", "expressions": {"bucket": {"references": ["aws_s3_bucket.a.id", "aws_s3_bucket.a"]}}}]
    r = rules(plan([("aws_s3_bucket", "a", {}), ("aws_s3_bucket", "b", {})], cfg))
    assert ("aws_s3_bucket.b", "NO_PUBLIC_ACCESS_BLOCK") in r and ("aws_s3_bucket.a", "NO_PUBLIC_ACCESS_BLOCK") not in r, \
        "どのバケットにブロックが付いているかは、設定（configuration）の参照で見る"


def test_4_委託先のTerraform():
    found = load("review_plan").review(json.loads(BEFORE.read_text()))
    high = {(f["address"], f["rule"]) for f in found if f["severity"] == "high"}
    assert len(high) == 8, f"plan-before.json の high は 8 件（いまは {len(high)} 件）"
    assert ("aws_security_group.app", "OPEN_ADMIN_PORT") in high and ("aws_s3_bucket.backup", "NO_PUBLIC_ACCESS_BLOCK") in high
    assert found[0]["severity"] == "high", "重いものから順に"
