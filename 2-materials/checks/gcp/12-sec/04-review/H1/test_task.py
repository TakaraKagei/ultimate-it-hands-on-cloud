"""CG01-SEC-004-H1 のチェック内容（terraform plan の結果から、危ない設定を見つける）。"""

import json

from helpers import WORKSPACE, load

BEFORE = WORKSPACE / "gcp" / "12-sec" / "04-review" / "plan-before.json"


def plan(resources, unknown=None):
    return {"planned_values": {"root_module": {"resources": [
        {"address": f"{t}.{n}", "type": t, "values": v} for t, n, v in resources]}},
        "resource_changes": [{"address": a, "change": {"after_unknown": u}} for a, u in (unknown or {}).items()]}


def rules(p):
    return {(f["address"], f["rule"]) for f in load("review_plan").review(p)}


def test_1_公開():
    r = rules(plan([("google_storage_bucket_iam_member", "a", {"member": "allAuthenticatedUsers", "role": "roles/storage.objectViewer"}),
                    ("google_storage_bucket_iam_binding", "b", {"members": ["user:mori@example.com", "allUsers"], "role": "x"}),
                    ("google_storage_bucket_iam_member", "c", {"member": "user:mori@example.com", "role": "x"})]))
    assert ("google_storage_bucket_iam_member.a", "PUBLIC_IAM") in r, "allAuthenticatedUsers も、Google アカウントを持つだれでも"
    assert ("google_storage_bucket_iam_binding.b", "PUBLIC_IAM") in r, "_iam_binding は members（リスト）を見る"
    assert not any(a.endswith(".c") for a, _ in r)


def test_2_バケット():
    ok = {"public_access_prevention": "enforced", "uniform_bucket_level_access": True, "encryption": [{"default_kms_key_name": "k"}]}
    assert rules(plan([("google_storage_bucket", "ok", ok)])) == set()
    later = {"public_access_prevention": "enforced", "uniform_bucket_level_access": True, "encryption": [{}]}
    r = rules(plan([("google_storage_bucket", "l", later)], {"google_storage_bucket.l": {"encryption": [{"default_kms_key_name": True}]}}))
    assert r == set(), "鍵の ID は plan では決まらない（after_unknown）。そのときも、鍵を指定したとみなそう"
    r = rules(plan([("google_storage_bucket", "n", {})]))
    assert ("google_storage_bucket.n", "NO_PUBLIC_ACCESS_PREVENTION") in r and ("google_storage_bucket.n", "NO_CMEK") in r


def test_3_入口と権限():
    r = rules(plan([("google_compute_firewall", "all", {"source_ranges": ["0.0.0.0/0"], "allow": [{"protocol": "tcp", "ports": []}]}),
                    ("google_compute_firewall", "iap", {"source_ranges": ["35.235.240.0/20"], "allow": [{"protocol": "tcp", "ports": ["22"]}]}),
                    ("google_project_iam_member", "o", {"role": "roles/owner", "member": "serviceAccount:x"}),
                    ("google_service_account_key", "k", {})]))
    assert ("google_compute_firewall.all", "OPEN_ADMIN_PORT") in r, "ports を書かないと、すべての番号が開く"
    assert not any(a.endswith(".iap") for a, _ in r), "IAP の範囲からだけの SSH は、危なくない"
    assert ("google_project_iam_member.o", "BASIC_ROLE") in r and ("google_service_account_key.k", "SA_KEY") in r


def test_4_委託先のTerraform():
    found = load("review_plan").review(json.loads(BEFORE.read_text()))
    high = {(f["address"], f["rule"]) for f in found if f["severity"] == "high"}
    assert len(high) == 7, f"plan-before.json の high は 7 件（いまは {len(high)} 件）"
    assert ("google_sql_user.app", "HARDCODED_SECRET") in high and ("google_sql_database_instance.reservations", "DB_PUBLIC") in high
    assert found[0]["severity"] == "high", "重いものから順に"
