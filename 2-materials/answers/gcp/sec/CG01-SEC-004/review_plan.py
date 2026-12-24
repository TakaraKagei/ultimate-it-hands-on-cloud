"""terraform plan の結果（terraform show -json）を読み、危ない設定を見つける（CG01-SEC-004）。

使い方：
  terraform plan -out=plan.out && terraform show -json plan.out > plan.json
  python review_plan.py plan.json
high が1つでもあれば、終了コード 1（CI で apply を止められる）。
"""

import json
import sys

ADMIN_PORTS = {22: "SSH", 3389: "RDP", 5432: "PostgreSQL", 3306: "MySQL"}
PUBLIC_MEMBERS = {"allUsers", "allAuthenticatedUsers"}
BASIC_ROLES = {"roles/owner", "roles/editor"}
ORDER = {"high": 0, "medium": 1}


def resources(plan):
    """作る予定のリソース：{address: (type, values)}。"""
    return {r["address"]: (r["type"], r.get("values") or {})
            for r in plan.get("planned_values", {}).get("root_module", {}).get("resources", [])}


def unknown(plan):
    """apply のときに決まる値（after_unknown）：{address: dict}。参照先の ID などは、plan では分からない。"""
    return {c["address"]: (c.get("change") or {}).get("after_unknown") or {} for c in plan.get("resource_changes", [])}


def first(blocks):
    """Terraform のブロック（リストで入っている）の1つ目。なければ空の dict。"""
    return blocks[0] if blocks else {}


def opens(port_spec, port):
    """ports の1つ（"22" や "0-65535"）が、port を含むか。"""
    lo, _, hi = str(port_spec).partition("-")
    return int(lo) <= port <= int(hi or lo)


def members(v):
    if "member" in v:
        return [v["member"]]
    return v.get("members") or []


def review(plan):
    found = []

    def add(addr, sev, rule, msg):
        found.append({"address": addr, "severity": sev, "rule": rule, "message": msg})

    later = unknown(plan)
    for addr, (t, v) in resources(plan).items():
        if t == "google_storage_bucket":
            if v.get("public_access_prevention") != "enforced":
                add(addr, "high", "NO_PUBLIC_ACCESS_PREVENTION", "公開アクセスの防止（public_access_prevention = enforced）がない")
            if not v.get("uniform_bucket_level_access"):
                add(addr, "medium", "NO_UNIFORM_ACCESS", "均一なバケットレベルのアクセスでない（オブジェクトごとの ACL が使える）")
            enc_later = later.get(addr, {}).get("encryption")
            kms_later = isinstance(enc_later, list) and first(enc_later).get("default_kms_key_name")
            if not first(v.get("encryption")).get("default_kms_key_name") and not kms_later:
                add(addr, "medium", "NO_CMEK", "自分で管理する鍵（CMEK）で暗号化していない")
        elif t.endswith("_iam_member") or t.endswith("_iam_binding"):
            if PUBLIC_MEMBERS & set(members(v)):
                add(addr, "high", "PUBLIC_IAM", f"{v.get('role')} を allUsers / allAuthenticatedUsers に付けている")
            if t.startswith("google_project_iam") and v.get("role") in BASIC_ROLES:
                add(addr, "high", "BASIC_ROLE", f"プロジェクト全体に {v.get('role')} を付けている")
        elif t == "google_service_account_key":
            add(addr, "high", "SA_KEY", "サービスアカウントのキー（長く使える秘密）を作っている")
        elif t == "google_sql_database_instance":
            ip = first(first(v.get("settings")).get("ip_configuration"))
            if ip.get("ipv4_enabled") and any(n.get("value") == "0.0.0.0/0" for n in ip.get("authorized_networks") or []):
                add(addr, "high", "DB_PUBLIC", "データベースに、インターネットのどこからでもつなげる")
        elif t == "google_sql_user" and v.get("password"):
            add(addr, "high", "HARDCODED_SECRET", "パスワードをコードに書いている（IAM のデータベース認証などに任せる）")
        elif t == "google_compute_firewall":
            if "0.0.0.0/0" in (v.get("source_ranges") or []):
                for rule in v.get("allow") or []:
                    ports = rule.get("ports") or ["0-65535"]  # ports を書かないと、すべての番号
                    for port, name in ADMIN_PORTS.items():
                        if rule.get("protocol") in ("tcp", "all") and any(opens(p, port) for p in ports):
                            add(addr, "high", "OPEN_ADMIN_PORT", f"{name}（{port}）をインターネットのだれにでも開けている")
    return sorted(found, key=lambda f: (ORDER[f["severity"]], f["address"], f["rule"]))


def main(argv=None):
    argv = argv or sys.argv[1:]
    found = review(json.load(open(argv[0] if argv else "plan.json")))
    for f in found:
        print(f"{f['severity']:<7}{f['rule']:<29}{f['address']:<44}{f['message']}")
    print(f"high {sum(f['severity'] == 'high' for f in found)} 件、medium {sum(f['severity'] == 'medium' for f in found)} 件")
    return 1 if any(f["severity"] == "high" for f in found) else 0


if __name__ == "__main__":
    sys.exit(main())
