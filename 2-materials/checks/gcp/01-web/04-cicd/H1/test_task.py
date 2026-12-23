"""CG01-WEB-004-H1 のチェック内容（GitHub Actions がキーなしでログインするための信頼の設定）。"""

import re

from helpers import TARGET, Terraform


def aws():
    return Terraform(TARGET / "oidc")


def gcp():
    return Terraform(TARGET / "oidc")


def test_1_プールの入口を番号で絞る():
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


def test_2_権限も最小に():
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


def test_3_番号やIDを書き込まない():
    for sub in ("oidc",):
        for f in (TARGET / "oidc").glob("*.tf"):
            text = f.read_text(encoding="utf-8")
            assert not re.search(r"'\d{6,}'|\"\d{6,}\"", text), f"{sub}/{f.name} に GitHub の番号を直接書かない（変数で渡そう）"
            assert not re.search(r"uitho-cloud-[0-9a-f]{6}\b", text), f"{sub}/{f.name} にプロジェクトのIDを書かない"
    assert "gcs" in gcp().backend(), "状態ファイルは、00章のバケット（gcs）に置こう"
