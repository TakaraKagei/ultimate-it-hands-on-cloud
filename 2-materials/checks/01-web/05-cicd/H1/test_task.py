"""C01-WEB-005-H1 のチェック内容（GitHub Actions がキーなしでログインするための信頼の設定）。"""

import re

from helpers import TARGET, Terraform


def aws():
    return Terraform(TARGET / "oidc" / "aws")


def gcp():
    return Terraform(TARGET / "oidc" / "gcp")


def locals_of(t):
    out = {}
    for item in t.blocks.get("locals", []):
        out.update(item)
    return out


def statements(t, name):
    doc = t.data("aws_iam_policy_document").get(name)
    assert doc, f"data \"aws_iam_policy_document\" \"{name}\" を書こう"
    return doc.get("statement") or []


def test_1_AWSの信頼はこのリポジトリのmainだけ():
    t = aws()
    p = t.resource("aws_iam_openid_connect_provider")
    assert p.get("url") == "https://token.actions.githubusercontent.com", "OIDC の発行元は https://token.actions.githubusercontent.com"
    assert p.get("client_id_list") == ["sts.amazonaws.com"], "client_id_list は [\"sts.amazonaws.com\"]"
    conds = [c for s in statements(t, "trust") for c in s.get("condition", [])]
    by_var = {c.get("variable"): c for c in conds}
    aud = by_var.get("token.actions.githubusercontent.com:aud")
    assert aud and aud.get("values") == ["sts.amazonaws.com"], "aud を sts.amazonaws.com に限ろう"
    sub = by_var.get("token.actions.githubusercontent.com:sub")
    assert sub, "sub の条件を書こう。書かないと、GitHub のどのリポジトリからでもロールを使える"
    assert sub.get("test") == "StringEquals", "sub は StringLike ではなく StringEquals で、ぴったり1つに決めよう"
    value = " ".join(str(v) for v in sub.get("values", []))
    if "local." in value:
        value += " " + " ".join(str(v) for v in locals_of(t).values())
    assert "*" not in value, "sub に * を使わない"
    assert "@" in value and "github_owner_id" in value and "github_repo_id" in value, \
        "2026年7月15日より後に作ったリポジトリの sub は repo:所有者@番号/リポジトリ@番号:ref:... の形。番号を変数で入れよう"
    assert "ref:refs/heads/" in value, "sub の最後に :ref:refs/heads/<ブランチ> を入れて、ブランチを限ろう"


def test_2_AWSの権限は配る作業の分だけ():
    t = aws()
    st = statements(t, "deploy")
    actions = [a for s in st for a in s.get("actions", [])]
    resources = [r for s in st for r in s.get("resources", [])]
    assert actions, "data \"aws_iam_policy_document\" \"deploy\" に、配るのに要る操作を書こう"
    for a in actions:
        assert "*" not in a, f"{a}：* を使わず、操作を1つずつ書こう"
    for need in ("s3:PutObject", "s3:DeleteObject", "s3:ListBucket", "cloudfront:CreateInvalidation"):
        assert need in actions, f"{need} が足りない（aws s3 sync --delete と無効化に要る）"
    for r in resources:
        assert r != "*", "resources に * を使わず、バケットとディストリビューションを指そう"
    assert any("distribution/" in r for r in resources), "無効化は、03 のディストリビューションだけに許そう"
    assert t.resources("aws_iam_role_policy") or t.resources("aws_iam_policy"), "ロールにポリシーを付けよう"


def test_3_Google__Cloudはプールの入口を番号で絞る():
    t = gcp()
    p = t.resource("google_iam_workload_identity_pool_provider")
    cond = str(p.get("attribute_condition") or "")
    assert cond, "attribute_condition を必ず書こう（書かないと、GitHub のだれのトークンでもプールに入れる）"
    assert "repository_id" in cond and "repository_owner_id" in cond, \
        "名前（repository）ではなく、取り直されない番号（repository_id・repository_owner_id）で絞ろう"
    assert "refs/heads/" in cond, "assertion.ref でブランチも絞ろう"
    mapping = p.get("attribute_mapping") or {}
    assert mapping.get("google.subject") == "assertion.sub", "attribute_mapping に google.subject = assertion.sub を入れよう"
    assert "attribute.repository_id" in mapping, "IAM で使うために、attribute.repository_id を対応づけよう"


def test_4_Google__Cloudの権限も最小に():
    t = gcp()
    roles = [m.get("role") for k in ("google_storage_bucket_iam_member", "google_project_iam_member") for m in t.resources(k).values()]
    for bad in ("roles/owner", "roles/editor", "roles/storage.admin", "roles/compute.admin", "roles/compute.loadBalancerAdmin"):
        assert bad not in roles, f"{bad} は広すぎる。配るのに要る分だけにしよう"
    for m in t.resources("google_project_iam_member").values():
        assert "custom_role" in str(m.get("role")), "プロジェクト全体に渡すのは、無効化だけのカスタムロールにしよう"
    cr = t.resource("google_project_iam_custom_role")
    assert set(cr.get("permissions") or []) <= {"compute.urlMaps.get", "compute.urlMaps.invalidateCache", "compute.urlMaps.list"}, \
        "カスタムロールの権限は compute.urlMaps.get と compute.urlMaps.invalidateCache だけにしよう"
    assert "compute.urlMaps.invalidateCache" in (cr.get("permissions") or []), "カスタムロールに compute.urlMaps.invalidateCache を入れよう"
    bucket_roles = [m.get("role") for m in t.resources("google_storage_bucket_iam_member").values()]
    assert "roles/storage.objectUser" in bucket_roles, "バケットに roles/storage.objectUser（置く・消す）を渡そう"
    assert any(r in ("roles/storage.legacyBucketReader", "roles/storage.bucketViewer") for r in bucket_roles), \
        "gcloud storage rsync はバケットの情報（storage.buckets.get）を読む。バケットの読み取りの役割も足そう"
    for m in t.resources("google_storage_bucket_iam_member").values():
        assert "principalSet://" in str(m.get("member")) or "local." in str(m.get("member")), "member はプールの principalSet にしよう"


def test_5_番号やIDを書き込まない():
    for sub in ("aws", "gcp"):
        for f in (TARGET / "oidc" / sub).glob("*.tf"):
            text = f.read_text(encoding="utf-8")
            assert not re.search(r"\b\d{12}\b", text), f"{sub}/{f.name} にアカウントIDを書かない（data \"aws_caller_identity\" を使おう）"
            assert not re.search(r"'\d{6,}'|\"\d{6,}\"", text), f"{sub}/{f.name} に GitHub の番号を直接書かない（変数で渡そう）"
            assert not re.search(r"uitho-cloud-[0-9a-f]{6}\b", text), f"{sub}/{f.name} にプロジェクトのIDを書かない"
    assert "s3" in aws().backend() and "gcs" in gcp().backend(), "状態ファイルは、00章のバケット（s3・gcs）に置こう"
