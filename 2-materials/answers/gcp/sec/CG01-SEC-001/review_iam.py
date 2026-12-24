"""プロジェクトの IAM ポリシーと、サービスアカウントの鍵を読み、危ない許可を見つける（CG01-SEC-001）。

使い方：python review_iam.py ../data/iam-policy.json ../data/sa-keys.json [今日の日付 2027-09-15]
  見つけたものを、重さ（high → medium）の順に出す。high が1つでもあれば、終了コード 1。
  iam-policy.json は gcloud projects get-iam-policy --format=json の形。
"""

import json
import sys
from datetime import date, datetime

PUBLIC = ("allUsers", "allAuthenticatedUsers")
BASIC = ("roles/owner", "roles/editor", "roles/viewer")
IMPERSONATE = ("roles/iam.serviceAccountUser", "roles/iam.serviceAccountTokenCreator")
ORDER = {"high": 0, "medium": 1}


def review_binding(b):
    """1つの binding（role と members）を見て、[(重さ, 決まりの名前, だれ, 説明)] を返す。"""
    role, out = b.get("role", ""), []
    for m in b.get("members", []):
        kind = m.split(":", 1)[0]
        if m in PUBLIC:
            out.append(("high", "PUBLIC", m, f"{role} を、インターネットのだれにでも与えている"))
        elif role in BASIC and kind == "serviceAccount" and role != "roles/viewer":
            out.append(("high", "SA_BASIC_ROLE", m, f"アプリのアカウントに {role}（プロジェクトのほぼすべて）を与えている"))
        elif role in BASIC:
            sev = "medium" if role == "roles/viewer" else "high"
            out.append((sev, "BASIC_ROLE", m, f"{role} は広すぎる。仕事に合う、決まった役割（定義済みのロール）にする"))
        elif role in IMPERSONATE and not b.get("condition"):
            out.append(("medium", "SA_IMPERSONATION", m, f"{role} をプロジェクト全体で与えると、どのサービスアカウントでも使える（なりすませる）"))
    return out


def review_policy(policy):
    found = []
    for b in policy.get("bindings", []):
        for sev, rule, who, msg in review_binding(b):
            found.append({"what": b.get("role"), "who": who, "severity": sev, "rule": rule, "message": msg})
    return found


def review_keys(keys, today, max_days=90):
    """利用者が作った鍵（USER_MANAGED）を見つける。max_days より古ければ high。"""
    found = []
    for k in keys:
        if k.get("keyType") != "USER_MANAGED":
            continue
        made = datetime.fromisoformat(k["validAfterTime"].replace("Z", "+00:00")).date()
        age = (today - made).days
        sev = "high" if age > max_days else "medium"
        found.append({"what": "key", "who": k["serviceAccount"], "severity": sev, "rule": "USER_MANAGED_KEY",
                      "message": f"鍵ファイルが {age} 日使われている。鍵を使わない方法（アカウントの付け替え）にする"})
    return found


def main(argv=None):
    argv = argv or sys.argv[1:]
    policy = json.load(open(argv[0] if argv else "../data/iam-policy.json"))
    keys = json.load(open(argv[1] if len(argv) > 1 else "../data/sa-keys.json"))
    today = date.fromisoformat(argv[2]) if len(argv) > 2 else date.today()
    found = sorted(review_policy(policy) + review_keys(keys, today), key=lambda f: (ORDER[f["severity"]], f["rule"]))
    for f in found:
        print(f"{f['severity']:<7}{f['rule']:<18}{f['who']:<52}{f['message']}")
    print(f"high {sum(f['severity'] == 'high' for f in found)} 件、medium {sum(f['severity'] == 'medium' for f in found)} 件")
    return 1 if any(f["severity"] == "high" for f in found) else 0


if __name__ == "__main__":
    sys.exit(main())
