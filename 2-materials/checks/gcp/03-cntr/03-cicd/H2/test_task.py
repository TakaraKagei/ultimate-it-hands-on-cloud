"""CG01-CNTR-003-H2 のチェック内容（Workload Identity 連携の信頼と権限）。"""

from helpers import TARGET, Terraform


def gcp():
    return Terraform(TARGET / "oidc")


def test_1_信頼はこのリポジトリのmainだけ():
    p = gcp().resource("google_iam_workload_identity_pool_provider")
    cond = str(p.get("attribute_condition") or "")
    assert "repository_id" in cond and "refs/heads/" in cond, "attribute_condition で、リポジトリの番号とブランチを絞ろう"


def test_2_リソースの単位で渡す():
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
