"""C01-CNTR-004-H2 のチェック内容（リリース用のロールと、Workload Identity の権限）。"""

from helpers import TARGET, Terraform


def aws():
    return Terraform(TARGET / "oidc" / "aws")


def gcp():
    return Terraform(TARGET / "oidc" / "gcp")


def statements(t, name):
    doc = t.data("aws_iam_policy_document").get(name)
    assert doc, f"data \"aws_iam_policy_document\" \"{name}\" を書こう"
    return doc.get("statement") or []


def test_1_信頼はこのリポジトリのmainだけ():
    t = aws()
    conds = [c for s in statements(t, "trust") for c in s.get("condition", [])]
    sub = {c.get("variable"): c for c in conds}.get("token.actions.githubusercontent.com:sub")
    assert sub and sub.get("test") == "StringEquals", "sub を StringEquals で、このリポジトリの main だけにしよう"
    p = gcp().resource("google_iam_workload_identity_pool_provider")
    cond = str(p.get("attribute_condition") or "")
    assert "repository_id" in cond and "refs/heads/" in cond, "attribute_condition で、リポジトリの番号とブランチを絞ろう"


def test_2_AWSはこのリポジトリとこのサービスだけ():
    st = statements(aws(), "release")
    acts = {a: s for s in st for a in s.get("actions", [])}
    for a in acts:
        assert "*" not in a, f"{a}：* を使わず、操作を1つずつ書こう"
    for need in ("ecr:PutImage", "ecr:DescribeImages", "ecs:RegisterTaskDefinition", "ecs:UpdateService", "ecs:DescribeServices", "iam:PassRole"):
        assert need in acts, f"{need} が足りない"
    for a in ("ecr:PutImage", "ecs:UpdateService"):
        res = acts[a].get("resources") or []
        assert "*" not in res, f"{a} は * ではなく、03 で作ったリポジトリ・サービスだけに許そう"
    for bad in ("ecs:CreateService", "ecs:DeleteService", "iam:CreateRole", "ecr:DeleteRepository"):
        assert bad not in acts, f"{bad} は、届けるのに要らない"


def test_3_PassRoleはECSに2つのロールだけ():
    st = statements(aws(), "release")
    ps = [s for s in st if "iam:PassRole" in s.get("actions", [])]
    res = [r for s in ps for r in s.get("resources", [])]
    assert res and "*" not in res, "iam:PassRole は、実行ロールとタスクロールだけにしよう（* だと強いロールを渡せてしまう）"
    assert len(res) == 2, "渡せるのは、タスク定義に書く2つのロール（実行ロールとタスクロール）"
    conds = [c for s in ps for c in s.get("condition", [])]
    assert any(c.get("variable") == "iam:PassedToService" and c.get("values") == ["ecs-tasks.amazonaws.com"] for c in conds), \
        "iam:PassedToService = ecs-tasks.amazonaws.com の条件で、ECS のタスクに渡すときだけにしよう"


def test_4_Google__Cloudはリソースの単位で渡す():
    t = gcp()
    assert not t.resources("google_project_iam_member"), \
        "プロジェクト全体に役割を付けない。リポジトリ・サービス・サービスアカウントの単位で付けよう"
    ar = t.resource("google_artifact_registry_repository_iam_member")
    assert ar.get("role") == "roles/artifactregistry.writer", "Artifact Registry は、そのリポジトリに roles/artifactregistry.writer"
    run = t.resource("google_cloud_run_v2_service_iam_member")
    assert run.get("role") in ("roles/run.developer",), "Cloud Run は、そのサービスに roles/run.developer（roles/run.admin は IAM まで変えられる）"
    sa = t.resource("google_service_account_iam_member")
    assert sa.get("role") == "roles/iam.serviceAccountUser", \
        "リビジョンを専用のサービスアカウントで動かすため、そのアカウントだけに roles/iam.serviceAccountUser"
    assert "-run@" in str(sa.get("service_account_id")), "serviceAccountUser は、02 で作った Cloud Run 用のアカウントだけに付けよう"
