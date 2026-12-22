"""C01-CNTR-004-H1 のチェック内容（試験 → 両方のクラウドへ届けるワークフロー）。"""

import re

from helpers import load_yaml, read

NAME = "repo/.github/workflows/release.yml"


def wf():
    data = load_yaml(NAME)
    if True in data and "on" not in data:  # YAML 1.1 では on が true と読まれる
        data["on"] = data.pop(True)
    return data


def jobs():
    return wf().get("jobs") or {}


def runs(job):
    return "\n".join(str(s.get("run", "")) for s in job.get("steps", []))


def deploy_jobs():
    js = jobs()
    gcp = [j for j in js.values() if "gcloud run" in runs(j)]
    aws = [j for j in js.values() if "aws ecs" in runs(j)]
    assert gcp, "gcloud run deploy で Cloud Run に届けるジョブを書こう"
    assert aws, "aws ecs update-service で ECS に届けるジョブを書こう"
    return gcp[0], aws[0]


def test_1_試験に通ってから届ける():
    data = wf()
    push = (data.get("on") or {}).get("push") or {}
    assert push.get("branches") == ["main"], "push の branches は [main] だけにしよう（信頼の設定と合わせる）"
    js = jobs()
    tests = [k for k, j in js.items() if "docker build" in runs(j) and "docker push" not in runs(j)]
    assert tests, "届ける前に、イメージを作って中で動かす試験のジョブを書こう"
    gcp, aws = deploy_jobs()
    for j in (gcp, aws):
        needs = j.get("needs")
        needs = [needs] if isinstance(needs, str) else (needs or [])
        assert set(tests) & set(needs), "届けるジョブに needs: test を書いて、試験に通ってから動くようにしよう"
    conc = data.get("concurrency") or {}
    assert conc and conc.get("cancel-in-progress") is False, \
        "concurrency で、リリースを1つずつ流そう。途中で止めると半端な状態が残るので cancel-in-progress: false"


def test_2_権限はジョブごとに最小():
    data = wf()
    assert data.get("permissions") == {}, "ワークフローの先頭は permissions: {}（何も許さない）にして、ジョブで足そう"
    gcp, aws = deploy_jobs()
    for j in (gcp, aws):
        p = j.get("permissions") or {}
        assert p.get("id-token") == "write" and p.get("contents") == "read", \
            "届けるジョブだけに id-token: write と contents: read"
        assert set(p) <= {"id-token", "contents"}, f"ほかの権限は要らない：{p}"
    for k, j in jobs().items():
        if j not in (gcp, aws):
            assert (j.get("permissions") or {}).get("id-token") is None, f"{k} に id-token は要らない（クラウドにログインしない）"
    text = read(NAME)
    assert not re.search(r"AWS_ACCESS_KEY_ID|AWS_SECRET_ACCESS_KEY|credentials_json|\$\{\{\s*secrets\.", text), \
        "アクセスキーや鍵を Secrets に置かない。OIDC でログインしよう"
    for j in jobs().values():
        for s in j.get("steps", []):
            if "actions/checkout" in str(s.get("uses", "")):
                assert (s.get("with") or {}).get("persist-credentials") is False, \
                    "checkout は persist-credentials: false（GitHub のトークンを後のステップに残さない）"
            if "uses" in s:
                assert re.search(r"@[0-9a-f]{40}$", s["uses"]), f"{s['uses']}：40文字のコミットハッシュで固定しよう"


def test_3_イメージはコミットで名付け両方の形で作る():
    text = read(NAME)
    assert re.search(r"TAG:\s*\$\{\{\s*github\.sha\s*\}\}", text), "env の TAG は ${{ github.sha }}（どのコミットか分かる）"
    assert not re.search(r":latest\b|--to-latest", text), "latest を使わない（タグも、トラフィックの切り替えも）"
    gcp, aws = deploy_jobs()
    assert "linux/amd64" in runs(gcp) or "builds submit" in runs(gcp), "Cloud Run には amd64 のイメージが要る（--platform linux/amd64）"
    arm = "arm" in str(aws.get("runs-on")) or "linux/arm64" in runs(aws)
    assert arm, "Fargate は ARM64。arm の実行環境（ubuntu-24.04-arm）か --platform linux/arm64 で作ろう"


def test_4_Cloud__Runは試してから切り替える():
    gcp, _ = deploy_jobs()
    r = runs(gcp)
    assert "--no-traffic" in r and "--tag" in r, "gcloud run deploy に --no-traffic と --tag を付け、利用者に届けずに出そう"
    assert re.search(r"curl[^\n]*health", r), "切り替える前に、タグの URL で /health を呼んで確かめよう"
    assert "update-traffic" in r, "確かめてから、gcloud run services update-traffic で切り替えよう"
    back = [s for s in gcp.get("steps", []) if "failure()" in str(s.get("if", "")) and "update-traffic" in str(s.get("run", ""))]
    assert back, "失敗したら前のリビジョンに戻すステップ（if: failure()）を書こう"


def test_5_ECSは新しい版で落ち着いたかを確かめる():
    _, aws = deploy_jobs()
    r = runs(aws)
    assert "register-task-definition" in r or "amazon-ecs-deploy-task-definition" in read(NAME), \
        "今のタスク定義をもとに、イメージだけを替えた新しい版を登録しよう"
    assert "describe-images" in r, "届ける前に、そのタグが ECR にあるか（aws ecr describe-images）を確かめよう"
    assert "PRIMARY" in r and "rolloutState" in r, \
        "services-stable だけでは、サーキットブレーカーが戻しても成功に見える。PRIMARY のタスク定義と rolloutState を確かめよう"
    back = [s for s in aws.get("steps", []) if "failure()" in str(s.get("if", "")) and "update-service" in str(s.get("run", ""))]
    assert back, "失敗したら前のタスク定義に戻すステップ（if: failure()）を書こう"
