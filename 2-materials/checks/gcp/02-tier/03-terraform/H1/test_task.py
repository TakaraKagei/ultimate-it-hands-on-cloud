"""CG01-TIER-003-H1 のチェック内容（3層を Terraform で書く：Google Cloud）。"""

import re

from helpers import TARGET, Terraform, block, read, ref


def tf():
    return Terraform(TARGET / "infra")


def default_of(t, value):
    r = ref(value)
    if isinstance(r, str) and r.startswith("var."):
        cfg = t.variables().get(r[4:].split(".")[0])
        cfg = cfg[0] if isinstance(cfg, list) else (cfg or {})
        return cfg.get("default")
    return value


def test_1_ネットワークとファイアウォール():
    t = tf()
    assert t.resource("google_compute_network").get("auto_create_subnetworks") is False, "VPC は auto_create_subnetworks = false にして、サブネットを自分で決めよう"
    assert t.resource("google_compute_subnetwork").get("private_ip_google_access") is True, "外部 IP のない VM から Secret Manager を使うため、private_ip_google_access = true"
    assert t.resources("google_compute_router_nat"), "パッケージを取りに出るため、Cloud NAT を置こう"
    rules = t.resources("google_compute_firewall")
    assert rules, "ファイアウォールの規則を書こう"
    for name, r in rules.items():
        ranges = r.get("source_ranges", [])
        assert "0.0.0.0/0" not in ranges, f"{name}：0.0.0.0/0 から入れない。ヘルスチェックや IAP の範囲だけにしよう"
        assert r.get("target_tags") or r.get("target_service_accounts"), f"{name}：target_tags で、規則を当てる VM を絞ろう"
    all_ranges = " ".join(" ".join(r.get("source_ranges", [])) for r in rules.values())
    assert "35.191.0.0/16" in all_ranges and "130.211.0.0/22" in all_ranges, "ロードバランサーのヘルスチェックの範囲（35.191.0.0/16、130.211.0.0/22）を許可しよう"


def test_2_Cloud__SQLは非公開で高可用性():
    t = tf()
    psa = t.resource("google_compute_global_address")
    addrs = [a for a in t.resources("google_compute_global_address").values() if a.get("purpose") == "VPC_PEERING"]
    assert addrs and psa is not None, "プライベートサービスアクセス用のアドレス（purpose = \"VPC_PEERING\"）を予約しよう"
    assert t.resources("google_service_networking_connection"), "google_service_networking_connection で、Cloud SQL へのピアリングを作ろう"
    db = t.resource("google_sql_database_instance")
    s = block(db, "settings")
    assert default_of(t, s.get("availability_type")) == "REGIONAL", "R3：availability_type を REGIONAL（変数なら既定を REGIONAL）に"
    ip = block(s, "ip_configuration")
    assert ip.get("ipv4_enabled") is False, "R5：ipv4_enabled = false（公開 IP を持たない）"
    assert ip.get("private_network"), "private_network で、自分の VPC につなごう"
    assert ip.get("ssl_mode") in ("ENCRYPTED_ONLY", "TRUSTED_CLIENT_CERTIFICATE_REQUIRED"), "ssl_mode で、暗号化していない接続を断ろう"
    b = block(s, "backup_configuration")
    assert b.get("enabled") is True and b.get("point_in_time_recovery_enabled") is True, "R4：バックアップとポイントインタイムリカバリを有効にしよう"
    assert "google_service_networking_connection" in str(db.get("depends_on")), "Cloud SQL は、ピアリングができてから作る（depends_on）"


def test_3_パスワードを状態ファイルに残さない():
    t = tf()
    user = t.resource("google_sql_user")
    assert "password" not in user, "google_sql_user に password を書かない（状態ファイルに残る）。password_wo を使おう"
    assert "ephemeral." in str(user.get("password_wo")), "password_wo に、ephemeral の random_password を渡そう"
    assert "password_wo_version" in user, "password_wo_version も書こう（変えるときに番号を上げる）"
    ver = t.resource("google_secret_manager_secret_version")
    assert "secret_data" not in ver and "ephemeral." in str(ver.get("secret_data_wo")), "秘密の値は secret_data_wo で、同じ ephemeral の値を渡そう"
    assert "ephemeral" in read("infra/database.tf"), "random_password は ephemeral のブロックで作ろう"


def test_4_VMは外部IPなし__最小権限():
    t = tf()
    tpl = t.resource("google_compute_instance_template")
    ni = block(tpl, "network_interface")
    assert "access_config" not in ni, "network_interface に access_config を書かない（外部 IP を持たない）"
    sa = block(tpl, "service_account")
    assert "google_service_account" in str(sa.get("email")), "VM には専用のサービスアカウントを付けよう（既定のサービスアカウントを使わない）"
    members = t.resources("google_secret_manager_secret_iam_member")
    assert members and all(m.get("role") == "roles/secretmanager.secretAccessor" for m in members.values()), \
        "秘密を読む権限は、その秘密だけに（google_secret_manager_secret_iam_member で secretAccessor）"
    for m in t.resources("google_project_iam_member").values():
        assert m.get("role") not in ("roles/editor", "roles/owner", "roles/secretmanager.secretAccessor"), "プロジェクト全体に強い権限を付けない"
    start = read("infra/startup.sh")
    assert "gcloud secrets versions access" in start, "startup.sh で、パスワードを Secret Manager から読もう"
    assert re.search(r"DB_SSLMODE=verify-(ca|full)", start), "データベースへの接続は、証明書まで確かめよう（verify-ca）"


def test_5_自動修復は浅いヘルスチェック():
    t = tf()
    mig = t.resource("google_compute_region_instance_group_manager")
    ah = block(mig, "auto_healing_policies")
    hc_ref = str(ah.get("health_check"))
    assert hc_ref, "auto_healing_policies で自動修復を設定しよう"
    name = hc_ref.split(".")[1] if "google_compute_health_check." in hc_ref else None
    hcs = t.resources("google_compute_health_check")
    assert name in hcs, "自動修復のヘルスチェックは、google_compute_health_check を参照しよう"
    hc = hcs[name]
    path = block(hc, "http_health_check").get("request_path")
    assert path != "/health", "自動修復に、データベースまで確かめる /health を使わない。データベースが止まると全台を作り直してしまう（TCP など浅いものに）"
    be = t.resource("google_compute_backend_service")
    assert be.get("load_balancing_scheme") == "EXTERNAL_MANAGED", "ロードバランサーは EXTERNAL_MANAGED（外部アプリケーションロードバランサー）"
    be_hc = str(be.get("health_checks"))
    lb_name = be_hc.split("google_compute_health_check.")[1].split(".")[0] if "google_compute_health_check." in be_hc else None
    assert lb_name in hcs and block(hcs[lb_name], "http_health_check").get("request_path") == "/health", \
        "ロードバランサーのヘルスチェックは /health（データベースまで確かめる）"
    mn = default_of(t, block(t.resource("google_compute_region_autoscaler"), "autoscaling_policy").get("min_replicas"))
    if isinstance(mn, dict):
        mn = mn.get("min")
    assert mn is None or mn >= 2, "最小は2台以上"


def test_6_印とID():
    t = tf()
    assert "gcs" in t.backend(), "状態ファイルは gcs の backend に置こう"
    p = t.providers("google")[0]
    assert (p.get("default_labels") or {}).get("project") == "uitho-cloud", "default_labels で project = \"uitho-cloud\""
    for f in list((TARGET / "infra").glob("*.tf")) + [TARGET / "infra" / "startup.sh"]:
        text = f.read_text(encoding="utf-8")
        assert not re.search(r"uitho-cloud-[0-9a-f]{6}", text), f"{f.name} にプロジェクトIDを書かない（変数で受け取ろう）"
