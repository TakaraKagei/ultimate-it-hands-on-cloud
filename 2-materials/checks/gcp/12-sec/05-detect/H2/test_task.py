"""CG01-SEC-005-H2 のチェック内容（設定の誤りと強すぎる権限を、Cloud Asset Inventory で探す）。"""

import datetime
import json

from helpers import WORKSPACE, load, load_yaml

DATA = WORKSPACE / "gcp" / "12-sec" / "data" / "detect"
TODAY = datetime.date(2027, 9, 20)


def sources():
    return {k: json.loads((DATA / f"{k}.json").read_text(encoding="utf-8"))
            for k in ("firewalls", "basic_roles", "public_buckets", "keys")}


def accepted():
    import yaml
    return yaml.safe_load((DATA / "accepted.yml").read_text(encoding="utf-8"))


def cats(findings):
    return sorted((f["category"], f["resource"]) for f in findings)


def test_1_ファイアウォール():
    s = load("scan")
    found = cats(s.firewall_findings(sources()["firewalls"]))
    assert ("OPEN_SSH_PORT", "allow-ssh-anywhere") in found, "0.0.0.0/0 から 22番"
    assert ("OPEN_FIREWALL", "allow-admin-range") in found, "8000-8100 のような範囲も、開けているポートとして数えよう"
    names = {r for _, r in found}
    assert "allow-ssh-iap" not in names, "送り元を IAP の範囲に絞ったものは出さない"
    assert "allow-https" not in names and "allow-icmp" not in names, "tcp:443 と ICMP は例外（Security Health Analytics と同じ）"
    assert "old-rdp-disabled" not in names, "無効にしたルールは出さない"
    assert "allow-internal" not in names, "送り元が社内のアドレスなら出さない"


def test_2_権限と鍵():
    s = load("scan")
    src = sources()
    roles = s.iam_findings(src["basic_roles"])
    assert len(roles) == 4, "基本ロール（持ち主・編集者・閲覧者）の、メンバー1人ずつ"
    assert {f["urgency"] for f in roles if "roles/viewer" in f["detail"]} == {2}, "閲覧者は、持ち主・編集者より急ぎを下げてよい"
    assert cats(s.public_bucket_findings(src["public_buckets"])) == [("PUBLIC_BUCKET_ACL", "aoba-insurance-photos-old")]
    keys = s.key_findings(src["keys"])
    assert len(keys) == 1 and keys[0]["category"] == "USER_MANAGED_SERVICE_ACCOUNT_KEY", \
        "利用者が管理する鍵（USER_MANAGED）だけ。Google が管理する鍵と、無効にした鍵は数えない"


def test_3_受け入れたもの():
    s = load("scan")
    open_, ok = s.scan(sources(), accepted(), today=TODAY)
    assert len(open_) == 6 and len(ok) == 2, "受け入れたもの2件は分ける"
    assert all(f.get("reason") for f in ok), "受け入れたものには、理由を出そう"
    assert [f["urgency"] for f in open_] == sorted((f["urgency"] for f in open_), reverse=True), "急ぐ順に"
    open_late, ok_late = s.scan(sources(), accepted(), today=datetime.date(2028, 1, 5))
    assert len(ok_late) == 0, "期限の過ぎた受け入れは、もう受け入れない（見直しを忘れないため）"


def test_4_結果():
    r = load_yaml("results.yml")
    assert r["security_command_center"]["reason"], "Security Command Center を使わなかった理由を書こう"
    assert r["feeds"]["open_ssh"]["latency_seconds"] < 60 and r["feeds"]["basic_role_granted"]["latency_seconds"] < 60
    assert "届かなかった" in r["feeds"]["open_ssh"]["restricted"], "絞ったルールでは届かないことも確かめよう"
    assert r["destroy"]["resources"] == r["apply"]["resources"], "作った数だけ消そう"
