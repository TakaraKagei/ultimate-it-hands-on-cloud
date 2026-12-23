"""CA01-CNTR-003-H2 のチェック内容（リリース用のロールの信頼と権限）。"""

from helpers import TARGET, Terraform


def aws():
    return Terraform(TARGET / "oidc")



def statements(t, name):
    doc = t.data("aws_iam_policy_document").get(name)
    assert doc, f"data \"aws_iam_policy_document\" \"{name}\" を書こう"
    return doc.get("statement") or []


def test_1_信頼はこのリポジトリのmainだけ():
    t = aws()
    conds = [c for s in statements(t, "trust") for c in s.get("condition", [])]
    sub = {c.get("variable"): c for c in conds}.get("token.actions.githubusercontent.com:sub")
    assert sub and sub.get("test") == "StringEquals", "sub を StringEquals で、このリポジトリの main だけにしよう"


def test_2_このリポジトリとこのサービスだけ():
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
