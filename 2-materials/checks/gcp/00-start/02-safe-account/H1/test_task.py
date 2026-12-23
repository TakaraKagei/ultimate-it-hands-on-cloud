"""CG01-START-002-H1 のチェック内容（安全のための設定を確かめるスクリプト）。"""

import re

from helpers import calls, commands, option, read


def cmds():
    return commands("guardrails.sh")


def test_1_ログインしている人を確かめる():
    assert calls(cmds(), "gcloud", "auth", "list"), "gcloud auth list で、いまログインしている人（自分のアカウントか）を確かめよう"


def test_2_練習用のプロジェクトとラベルを確かめる():
    found = calls(cmds(), "gcloud", "projects", "describe")
    assert found, "gcloud projects describe で、練習用のプロジェクトと、そのラベルを確かめよう"
    assert "labels" in " ".join(found[0]), "--format で labels（ラベル）も表示しよう"


def test_3_オーナーを持つ人を確かめる():
    found = calls(cmds(), "gcloud", "projects", "get-iam-policy")
    assert found, "gcloud projects get-iam-policy で、オーナー（roles/owner）を持つ人を確かめよう"
    words = " ".join(found[0])
    assert "roles/owner" in words, "--filter で roles/owner に絞ろう"
    assert option(found[0], "--flatten"), "--flatten=\"bindings[].members\" で、1人ずつの行にしよう"


def test_4_サービスアカウントの鍵がないか確かめる():
    found = calls(cmds(), "gcloud", "iam", "service-accounts", "keys", "list")
    assert found, "gcloud iam service-accounts keys list で、サービスアカウントの鍵を確かめよう"
    assert option(found[0], "--managed-by") == ["user"], "--managed-by=user で、自分で作った鍵（漏れると危ない鍵）に絞ろう"


def test_5_予算を確かめる():
    found = calls(cmds(), "gcloud", "billing", "budgets", "list")
    assert found, "gcloud billing budgets list で、予算を確かめよう"
    assert option(found[0], "--billing-account"), "budgets list には --billing-account が要ります"


def test_6_IDや秘密をスクリプトに書かない():
    text = read("guardrails.sh")
    assert not re.search(r"[0-9A-F]{6}-[0-9A-F]{6}-[0-9A-F]{6}", text), "請求先アカウントのIDを書かない。環境変数（BILLING_ACCOUNT）で渡そう"
    assert not re.search(r"uitho-cloud-[a-z0-9]{4,}", text), "プロジェクトのIDを書かない。環境変数（PROJECT_ID）で渡そう"
    for c in cmds():
        verbs = {"create", "delete", "update", "add", "remove", "set"}
        assert not (c[:1] == ["gcloud"] and any(w.split("-")[0] in verbs for w in c[1:5])), f"確かめるだけのスクリプトに、作る・変えるコマンドを入れない：{' '.join(c[:5])}"
