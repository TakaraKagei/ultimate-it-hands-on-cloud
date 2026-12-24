"""terraform plan の結果（terraform show -json）を読み、危ない設定を見つける（CA01-SEC-004）。

使い方：
  terraform plan -out=plan.out && terraform show -json plan.out > plan.json
  python review_plan.py plan.json
high が1つでもあれば、終了コード 1（CI で apply を止められる）。
"""

import json
import sys

ADMIN_PORTS = {22: "SSH", 3389: "RDP", 5432: "PostgreSQL", 3306: "MySQL"}
ORDER = {"high": 0, "medium": 1}


def resources(plan):
    """作る予定のリソース：{address: (type, values)}。"""
    return {r["address"]: (r["type"], r.get("values") or {})
            for r in plan.get("planned_values", {}).get("root_module", {}).get("resources", [])}


def bucket_links(plan, rtype):
    """rtype のリソースが、どのバケットを指しているか（設定の参照から）。{バケットのアドレス}"""
    linked = set()
    for r in plan.get("configuration", {}).get("root_module", {}).get("resources", []):
        if r["type"] == rtype:
            for ref in r.get("expressions", {}).get("bucket", {}).get("references", []):
                if ref.startswith("aws_s3_bucket.") and ref.count(".") == 1:
                    linked.add(ref)
    return linked


def as_list(x):
    return x if isinstance(x, list) else [x]


def check_policy_doc(doc):
    """ポリシーの JSON（文字列）から、[(重さ, 決まり, 説明)]。"""
    out = []
    for st in as_list(json.loads(doc).get("Statement", [])):
        if st.get("Effect") != "Allow":
            continue
        if "*" in as_list(st.get("Action", [])):
            out.append(("high", "IAM_ADMIN", "すべての操作を許している"))
        p = st.get("Principal")
        if (p == "*" or (isinstance(p, dict) and "*" in as_list(p.get("AWS", [])))) and not st.get("Condition"):
            out.append(("high", "PUBLIC_POLICY", "だれにでも許している（Principal が *）"))
    return out


def review(plan):
    found = []

    def add(addr, sev, rule, msg):
        found.append({"address": addr, "severity": sev, "rule": rule, "message": msg})

    res = resources(plan)
    with_pab, with_sse = bucket_links(plan, "aws_s3_bucket_public_access_block"), set()
    for r in plan.get("configuration", {}).get("root_module", {}).get("resources", []):
        if r["type"] == "aws_s3_bucket_server_side_encryption_configuration":
            text = json.dumps(r.get("expressions", {}))
            if "aws:kms" in text:
                with_sse |= {ref for ref in r["expressions"].get("bucket", {}).get("references", []) if ref.count(".") == 1}
    for addr, (t, v) in res.items():
        if t == "aws_s3_bucket":
            if addr not in with_pab:
                add(addr, "high", "NO_PUBLIC_ACCESS_BLOCK", "パブリックアクセスのブロックがない")
            if addr not in with_sse:
                add(addr, "medium", "NO_CMK", "自分で管理する鍵（KMS）で暗号化していない（既定の SSE-S3 のまま）")
        elif t == "aws_s3_bucket_public_access_block":
            off = [k for k in ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets") if not v.get(k)]
            if off:
                add(addr, "high", "PUBLIC_ACCESS_ALLOWED", f"{', '.join(off)} が false")
        elif t in ("aws_s3_bucket_policy", "aws_iam_policy", "aws_iam_role_policy") and v.get("policy"):
            for sev, rule, msg in check_policy_doc(v["policy"]):
                add(addr, sev, rule, msg)
        elif t == "aws_security_group":
            for ing in v.get("ingress") or []:
                if "0.0.0.0/0" in (ing.get("cidr_blocks") or []):
                    for port, name in ADMIN_PORTS.items():
                        if ing.get("from_port", 0) <= port <= ing.get("to_port", 0):
                            add(addr, "high", "OPEN_ADMIN_PORT", f"{name}（{port}）をインターネットのだれにでも開けている")
        elif t == "aws_db_instance":
            if v.get("publicly_accessible"):
                add(addr, "high", "DB_PUBLIC", "データベースに、インターネットからつなげる")
            if not v.get("storage_encrypted"):
                add(addr, "high", "DB_UNENCRYPTED", "データベースの保存を暗号化していない")
            if v.get("password") and not v.get("manage_master_user_password"):
                add(addr, "high", "HARDCODED_SECRET", "パスワードをコードに書いている（Secrets Manager に任せる）")
    return sorted(found, key=lambda f: (ORDER[f["severity"]], f["address"], f["rule"]))


def main(argv=None):
    argv = argv or sys.argv[1:]
    found = review(json.load(open(argv[0] if argv else "plan.json")))
    for f in found:
        print(f"{f['severity']:<7}{f['rule']:<24}{f['address']:<42}{f['message']}")
    print(f"high {sum(f['severity'] == 'high' for f in found)} 件、medium {sum(f['severity'] == 'medium' for f in found)} 件")
    return 1 if any(f["severity"] == "high" for f in found) else 0


if __name__ == "__main__":
    sys.exit(main())
