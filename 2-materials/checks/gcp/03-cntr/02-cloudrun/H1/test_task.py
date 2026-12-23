"""CG01-CNTR-002-H1 のチェック内容（Cloud Run に届けるスクリプト）。

クラウドにはつながず、スクリプトの書き方を読み取って確かめる。
gcloud を関数（例：gc）で包んでいてもよい。
"""

import re

from helpers import commands, option, read


def variables():
    """スクリプトの「名前=値」を読み取る（${X:-既定} は既定の値を使う）。"""
    found = {}
    for m in re.finditer(r'^\s*([A-Z_][A-Z0-9_]*)=(.*)$', read("deploy.sh"), re.M):
        value = m.group(2).strip().strip('"')
        value = re.sub(r"\$\{\w+:-([^}]*)\}", r"\1", value)
        found[m.group(1)] = value
    return found


def expand(word, vars_, depth=0):
    if depth > 5:
        return word
    new = re.sub(r"\$\{?([A-Z_][A-Z0-9_]*)\}?", lambda m: vars_.get(m.group(1), m.group(0)), word)
    return new if new == word else expand(new, vars_, depth + 1)


def gcloud_cmds():
    """gcloud のコマンドを、先頭のグローバルなオプションを除いた単語の並びにする。"""
    result = []
    text = read("deploy.sh")
    wrappers = {"gcloud"} | set(re.findall(r"^\s*(\w+)\s*\(\)\s*\{[^}]*\bgcloud\b", text, re.M))
    for c in commands("deploy.sh"):
        if not c or c[0] not in wrappers or c[0] in ("{",):
            continue
        vars_ = variables()
        rest = [expand(w, vars_) for w in c[1:]]
        while rest and rest[0].startswith("-"):
            rest = rest[2:] if "=" not in rest[0] and rest[0] in ("--project", "--region") else rest[1:]
        result.append(rest)
    return result


def find(*words):
    n = len(words)
    return [c for c in gcloud_cmds() if c[:n] == list(words)]


def test_1_イメージの置き場所とビルド():
    repo = find("artifacts", "repositories", "create")
    assert repo, "gcloud artifacts repositories create で、イメージの置き場所を作ろう"
    assert "--immutable-tags" in repo[0], "--immutable-tags で、同じタグの上書きを禁止しよう"
    builds = find("builds", "submit")
    assert builds, "gcloud builds submit で、Cloud Build にイメージを作らせよう（Cloud Run は linux/amd64 が要る）"
    tag = option(builds[0], "--tag")
    assert tag and not tag[0].endswith(":latest") and ":" in tag[0], "イメージのタグは latest にしない（git のコミットなど）"


def test_2_専用のサービスアカウント():
    assert find("iam", "service-accounts", "create"), "Cloud Run 専用のサービスアカウントを作ろう（既定のサービスアカウントを使わない）"
    roles = [option(c, "--role")[0] for c in find("projects", "add-iam-policy-binding") if option(c, "--role")]
    for r in roles:
        assert r not in ("roles/editor", "roles/owner", "roles/datastore.owner"), f"{r}：強すぎる。Firestore の読み書きなら roles/datastore.user"
    sec = find("secrets", "add-iam-policy-binding")
    assert sec and "roles/secretmanager.secretAccessor" in option(sec[0], "--role"), \
        "秘密を読む権限は、その秘密だけに付けよう（gcloud secrets add-iam-policy-binding）"


def test_3_秘密を表示せずに入れる():
    assert find("secrets", "create"), "gcloud secrets create で秘密を作ろう"
    adds = find("secrets", "versions", "add")
    assert adds and "--data-file=-" in " ".join(adds[0]) or (adds and "-" in option(adds[0], "--data-file")), \
        "値は --data-file=- で、標準入力から渡そう（コマンドの履歴や画面に残さない）"
    text = read("deploy.sh")
    assert not re.search(r"[0-9a-f]{32,}", text), "秘密の値をスクリプトに書かない"


def test_4_デプロイの設定():
    d = find("run", "deploy")
    assert d, "gcloud run deploy を書こう"
    d = d[-1]
    assert option(d, "--service-account"), "--service-account で、専用のサービスアカウントを指定しよう"
    secrets = " ".join(option(d, "--set-secrets", "--update-secrets"))
    assert "QR_SECRET=" in secrets, "--set-secrets で、QR_SECRET を Secret Manager から渡そう"
    assert not re.search(r"QR_SECRET=[^,]*:latest", secrets), "秘密のバージョンは latest ではなく、番号で固定しよう（いつ変わったか分かるように）"
    envs = " ".join(option(d, "--set-env-vars", "--update-env-vars"))
    assert "QR_SECRET" not in envs, "QR_SECRET を --set-env-vars（平文）で渡さない"
    mn, mx = option(d, "--min-instances"), option(d, "--max-instances")
    assert mn and mn[0] not in ("0",), "R2：--min-instances を1以上に（コールドスタートを避ける）"
    assert mx, "--max-instances で、増えすぎ（費用）を止めよう"


def test_5_印と繰り返し():
    d = find("run", "deploy")[-1]
    assert "project=uitho-cloud" in " ".join(option(d, "--labels")), "--labels で project=uitho-cloud の印を付けよう"
    text = read("deploy.sh")
    assert "set -euo pipefail" in text or "set -eu" in text, "set -euo pipefail で、途中の失敗で止まるようにしよう"
    assert re.search(r"describe[^\n]*\|\|", text), "「なければ作る」（describe ... || create）にして、何度動かしても同じ結果にしよう"
