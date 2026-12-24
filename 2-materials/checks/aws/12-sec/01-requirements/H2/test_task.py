"""CA01-SEC-001-H2 のチェック内容（IAM ポリシーの広すぎる許可を見つける）。"""

from helpers import WORKSPACE, load


def rules(st):
    return {r for _, r, _ in load("review_iam").review_statement(st)}


def test_1_管理者とNotAction():
    assert "ADMIN" in rules({"Effect": "Allow", "Action": "*", "Resource": "*"}), "Action が * なら管理者と同じ"
    assert "NOT_ACTION" in rules({"Effect": "Allow", "NotAction": "iam:*", "Resource": "*"}), "NotAction と Allow は、書いていない操作をすべて許す"
    assert rules({"Effect": "Deny", "Action": "*", "Resource": "*"}) == set(), "Deny は広くても問題ない"


def test_2_サービスのすべての操作():
    r = load("review_iam").review_statement({"Effect": "Allow", "Action": "s3:*", "Resource": "*"})
    assert ("high", "SERVICE_WILDCARD") in {(s, n) for s, n, _ in r}, "s3:* をすべてのリソースに、は high"
    r = load("review_iam").review_statement({"Effect": "Allow", "Action": ["s3:*"], "Resource": "arn:aws:s3:::b/*"})
    assert ("medium", "SERVICE_WILDCARD") in {(s, n) for s, n, _ in r}, "リソースを絞っていれば medium"


def test_3_PassRoleと書き込み():
    assert "PASSROLE_ANY" in rules({"Effect": "Allow", "Action": "iam:PassRole", "Resource": "*"}), "どのロールでも渡せる"
    assert "PASSROLE_ANY" not in rules({"Effect": "Allow", "Action": "iam:PassRole", "Resource": "arn:aws:iam::1:role/app"})
    assert "WRITE_ANY_RESOURCE" in rules({"Effect": "Allow", "Action": ["dynamodb:DeleteItem"], "Resource": "*"}), "書き込みをすべてのリソースに"
    assert rules({"Effect": "Allow", "Action": ["dynamodb:GetItem"], "Resource": "arn:aws:dynamodb:x:1:table/t"}) == set(), "絞った読み取りは問題なし"


def test_4_クリニックのポリシー():
    i = load("review_iam")
    found = i.review_dir(WORKSPACE / "aws" / "12-sec" / "data" / "policies")
    high = {(f["file"], f["rule"]) for f in found if f["severity"] == "high"}
    assert high == {("shared-admin.json", "ADMIN"), ("app-server.json", "SERVICE_WILDCARD"),
                    ("reception.json", "NOT_ACTION"), ("deploy.json", "PASSROLE_ANY")}, "data/policies の high は4つ"
    assert not any(f["file"] == "backup.json" for f in found), "backup.json は、操作もリソースも絞れている"
    assert found[0]["severity"] == "high", "重いものから順に"
