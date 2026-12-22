"""C01-WEB-005-H2 のチェック内容（GitHub Actions のワークフロー）。"""

import re

from helpers import TARGET, load_yaml, read

NAME = "site-repo/.github/workflows/deploy.yml"


def wf():
    data = load_yaml(NAME)
    if True in data and "on" not in data:  # YAML 1.1 では on が true と読まれる
        data["on"] = data.pop(True)
    return data


def steps(data):
    return [s for job in (data.get("jobs") or {}).values() for s in job.get("steps", [])]


def test_1_mainへのpushで動く():
    on = wf().get("on") or {}
    push = on.get("push") if isinstance(on, dict) else None
    assert push, "on: push で動くようにしよう"
    assert push.get("branches") == ["main"], "push の branches は [main] だけにしよう（信頼の設定と合わせる）"


def test_2_権限はid__tokenとcontentsだけ():
    data = wf()
    perms = data.get("permissions")
    assert isinstance(perms, dict), "ワークフローの先頭に permissions を書こう（書かないと既定の権限が付く）"
    assert perms.get("id-token") == "write", "OIDC のトークンを取るために id-token: write"
    assert perms.get("contents") == "read", "contents: read（コードを読むだけ）"
    others = {k: v for k, v in perms.items() if k not in ("id-token", "contents")}
    assert not others, f"ほかの権限は要らない：{others}"
    text = read(NAME)
    assert not re.search(r"AWS_ACCESS_KEY_ID|AWS_SECRET_ACCESS_KEY|credentials_json|secrets\.", text), \
        "アクセスキーや鍵を Secrets に置かない。OIDC でログインしよう"


def test_3_アクションはハッシュで固定():
    uses = [s["uses"] for s in steps(wf()) if "uses" in s]
    assert uses, "steps に uses でアクションを書こう"
    for u in uses:
        assert re.search(r"@[0-9a-f]{40}$", u), f"{u}：タグ（@v6 など）は付け替えられる。40文字のコミットハッシュで固定しよう"
    joined = " ".join(uses)
    for need in ("aws-actions/configure-aws-credentials", "google-github-actions/auth"):
        assert need in joined, f"{need} を使って、OIDC でログインしよう"


def test_4_置く順番と無効化():
    text = read(NAME)
    runs = "\n".join(str(s.get("run", "")) for s in steps(wf()))
    assert "aws s3 sync" in runs and "gcloud storage rsync" in runs, "aws s3 sync と gcloud storage rsync で、両方のクラウドに置こう"
    aws_lines = [l for l in runs.splitlines() if "aws s3 sync" in l]
    assert "--exclude" in aws_lines[0] and "*.html" in aws_lines[0], \
        "最初の sync は HTML を除いて（--exclude \"*.html\"）、CSS などを先に置こう。HTML が先だと、古い CSS を指す時間ができる"
    assert any("--delete" in l for l in aws_lines), "最後に --delete で、消したファイルをバケットからも消そう"
    assert "create-invalidation" in runs, "CloudFront の無効化（aws cloudfront create-invalidation）を入れよう"
    assert "invalidate-cdn-cache" in runs, "Cloud CDN の無効化（gcloud compute url-maps invalidate-cdn-cache）を入れよう"
    assert "vars." in text, "バケットやロールは、リポジトリ変数（vars.）で渡そう"


def test_5_同時に走らせない():
    data = wf()
    conc = data.get("concurrency")
    assert conc, "concurrency を書いて、2つの更新が同時に走らないようにしよう"
    if isinstance(conc, dict):
        assert conc.get("cancel-in-progress") is not True, "cancel-in-progress: true だと、途中まで置いた状態で止まることがある。false にしよう"
    for name, job in (data.get("jobs") or {}).items():
        assert job.get("timeout-minutes"), f"ジョブ {name} に timeout-minutes を付けよう（既定は360分）"
