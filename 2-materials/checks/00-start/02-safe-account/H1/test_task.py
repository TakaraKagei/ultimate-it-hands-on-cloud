"""C01-START-002-H1 のチェック内容（安全のための設定を確かめるスクリプト）。"""

import re

from helpers import calls, commands, option, read


def cmds():
    return commands("guardrails.sh")


def test_1_ルートユーザーのMFAとキーを確かめる():
    found = calls(cmds(), "aws", "iam", "get-account-summary")
    assert found, "aws iam get-account-summary で、ルートユーザーの MFA とアクセスキーを確かめよう"
    q = " ".join(option(found[0], "--query"))
    assert "AccountMFAEnabled" in q and "AccountAccessKeysPresent" in q, "--query で AccountMFAEnabled と AccountAccessKeysPresent の2つを取り出そう"


def test_2_ルートで作業していないか確かめる():
    assert calls(cmds(), "aws", "sts", "get-caller-identity"), "aws sts get-caller-identity で、いま使っている人（ARN）を確かめよう"


def test_3_両方のクラウドの予算を確かめる():
    c = cmds()
    aws = calls(c, "aws", "budgets", "describe-budgets")
    assert aws, "aws budgets describe-budgets で、AWS の予算を確かめよう"
    assert option(aws[0], "--account-id"), "describe-budgets には --account-id が要ります"
    gcp = calls(c, "gcloud", "billing", "budgets", "list")
    assert gcp, "gcloud billing budgets list で、Google Cloud の予算を確かめよう"
    assert option(gcp[0], "--billing-account"), "budgets list には --billing-account が要ります"


def test_4_練習用のプロジェクトを確かめる():
    c = cmds()
    found = calls(c, "gcloud", "projects", "describe")
    assert found, "gcloud projects describe で、練習用のプロジェクトと、そのラベルを確かめよう"
    assert "labels" in " ".join(found[0]), "--format で labels（ラベル）も表示しよう"


def test_5_IDや秘密をスクリプトに書かない():
    text = read("guardrails.sh")
    assert not re.search(r"(?<!\d)\d{12}(?!\d)", text), "12けたのアカウントIDを書かない。aws sts get-caller-identity で取り出そう"
    assert not re.search(r"\bA[SK]IA[0-9A-Z]{16}\b", text), "アクセスキーを書かない"
    assert not re.search(r"[0-9A-F]{6}-[0-9A-F]{6}-[0-9A-F]{6}", text), "請求先アカウントのIDを書かない。環境変数（BILLING_ACCOUNT）で渡そう"
    for c in cmds():
        assert c[:3] != ["aws", "configure", "set"], "スクリプトの中で aws configure set をしない（確かめるだけのスクリプトにする）"
        verbs = {"create", "delete", "update", "put", "set"}
        assert not (c[:1] in (["aws"], ["gcloud"]) and any(w.split("-")[0] in verbs for w in c[1:4])), f"確かめるだけのスクリプトに、作る・変えるコマンドを入れない：{' '.join(c[:4])}"
