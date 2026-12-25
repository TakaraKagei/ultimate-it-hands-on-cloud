"""設定の誤りと強すぎる権限を、Cloud Asset Inventory で探す（CG01-SEC-005-H2）。

Security Command Center の Security Health Analytics が見つけるものの一部を、組織がなくても使える
Cloud Asset Inventory の検索で探す。分類の名前は Security Health Analytics に合わせる（判定は簡単にしたもの）。

使い方：
  python scan.py --data ../data/detect [--accepted ../data/detect/accepted.yml]   # 練習用のファイル
  python scan.py --project プロジェクトID [--accepted accepted.yml]                # 自分のプロジェクト（読むだけ）
急ぎ「高」のものが、受け入れたもの以外に1つでもあれば、終了コード 1。
"""

import argparse
import datetime
import json
import subprocess
import sys
from pathlib import Path

PUBLIC = {"0.0.0.0/0", "::/0"}
BASIC_ROLES = ("roles/owner", "roles/editor", "roles/viewer")
# OPEN_FIREWALL で数えないもの（Security Health Analytics の説明にある例外）
FIREWALL_EXCEPTIONS = {("tcp", 22), ("tcp", 443), ("tcp", 3389), ("udp", 3389), ("sctp", 22)}
URGENCY = {3: "高", 2: "中", 1: "低"}

FIX = {
    "OPEN_SSH_PORT": "送り元を IAP の範囲（35.235.240.0/20）や社内のアドレスに絞る。要らなければ消す",
    "OPEN_RDP_PORT": "送り元を IAP の範囲や社内のアドレスに絞る。要らなければ消す",
    "OPEN_FIREWALL": "開けるポートと送り元を、使うものだけにする",
    "PRIMITIVE_ROLES_USED": "仕事に合った事前定義ロールに替え、基本ロールを外す",
    "PUBLIC_BUCKET_ACL": "allUsers・allAuthenticatedUsers を外し、公開アクセスの防止を有効にする",
    "USER_MANAGED_SERVICE_ACCOUNT_KEY": "鍵を消し、サービスアカウントの借用や Workload Identity 連携に替える",
}


# ---------- 判定 ----------

def _ports(spec_list):
    """["22", "8000-8100"] → [(22, 22), (8000, 8100)]。ポートの指定がなければ全部。"""
    if not spec_list:
        return [(0, 65535)]
    out = []
    for p in spec_list:
        lo, _, hi = str(p).partition("-")
        out.append((int(lo), int(hi or lo)))
    return out


def _opens(allowed, proto, port):
    """allowed のどれかが、proto の port を開けているか。"""
    for a in allowed or []:
        ap = a.get("IPProtocol", "").lower()
        if ap == "all" or (ap == proto and any(lo <= port <= hi for lo, hi in _ports(a.get("ports")))):
            return True
    return False


def _opens_other(allowed):
    """例外のポート以外を開けているか（ICMP は数えない）。"""
    for a in allowed or []:
        ap = a.get("IPProtocol", "").lower()
        if ap == "all":
            return True
        if ap == "icmp":
            continue
        for lo, hi in _ports(a.get("ports")):
            if lo != hi or (ap, lo) not in FIREWALL_EXCEPTIONS:
                return True
    return False


def firewall_findings(resources):
    """search-all-resources（Firewall、versionedResources 付き）の結果から。"""
    out = []
    for r in resources:
        vr = r.get("versionedResources") or []
        fw = vr[0]["resource"] if vr else {}
        if fw.get("direction", "INGRESS") != "INGRESS" or fw.get("disabled"):
            continue
        if not PUBLIC & set(fw.get("sourceRanges", [])):
            continue
        name, allowed = r.get("displayName", ""), fw.get("allowed")
        if _opens(allowed, "tcp", 22) or _opens(allowed, "sctp", 22):
            out.append(finding("OPEN_SSH_PORT", 3, name, "インターネットから 22番"))
        if _opens(allowed, "tcp", 3389) or _opens(allowed, "udp", 3389):
            out.append(finding("OPEN_RDP_PORT", 3, name, "インターネットから 3389番"))
        if _opens_other(allowed):
            out.append(finding("OPEN_FIREWALL", 2, name, "インターネットから、例外以外のポート"))
    return out


def iam_findings(policies):
    """search-all-iam-policies（基本ロール）の結果から。"""
    out = []
    for p in policies:
        resource = p["resource"].rsplit("/", 1)[-1]
        for b in p["policy"].get("bindings", []):
            if b["role"] not in BASIC_ROLES:
                continue
            for m in b["members"]:
                urgency = 2 if b["role"] == "roles/viewer" else 3
                out.append(finding("PRIMITIVE_ROLES_USED", urgency, resource, f"{m} に {b['role']}", member=m))
    return out


def public_bucket_findings(policies):
    """search-all-iam-policies（allUsers・allAuthenticatedUsers、バケット）の結果から。"""
    out = []
    for p in policies:
        bucket = p["resource"].rsplit("/", 1)[-1]
        for b in p["policy"].get("bindings", []):
            for m in b["members"]:
                if m in ("allUsers", "allAuthenticatedUsers"):
                    out.append(finding("PUBLIC_BUCKET_ACL", 3, bucket, f"{m} に {b['role']}", member=m))
    return out


def key_findings(resources):
    """search-all-resources（ServiceAccountKey）の結果から。Google が管理する鍵は数えない。"""
    out = []
    for r in resources:
        vr = r.get("versionedResources") or []
        key = vr[0]["resource"] if vr else {}
        if key.get("keyType") == "USER_MANAGED" and not key.get("disabled"):
            sa = r["name"].split("/serviceAccounts/")[-1].split("/keys/")[0]
            out.append(finding("USER_MANAGED_SERVICE_ACCOUNT_KEY", 2, sa, f"期限 {key.get('validBeforeTime', '?')}"))
    return out


def finding(category, urgency, resource, detail, member=None):
    return {"category": category, "urgency": urgency, "resource": resource, "detail": detail,
            "member": member, "fix": FIX[category]}


# ---------- 受け入れたもの ----------

def is_accepted(f, accepted, today):
    """受け入れたもの（理由と期限つき）に合うか。期限が過ぎたものは合わない。"""
    for a in accepted:
        if a["category"] != f["category"] or a["resource"] != f["resource"]:
            continue
        if a.get("member") and a["member"] != f["member"]:
            continue
        if datetime.date.fromisoformat(str(a["until"])) < today:
            continue
        return a
    return None


def scan(sources, accepted=(), today=None):
    """sources：firewalls・basic_roles・public_buckets・keys の検索結果。→ (見つかったもの, 受け入れたもの)。"""
    today = today or datetime.date.today()
    found = (firewall_findings(sources.get("firewalls", [])) + iam_findings(sources.get("basic_roles", []))
             + public_bucket_findings(sources.get("public_buckets", [])) + key_findings(sources.get("keys", [])))
    open_, ok = [], []
    for f in found:
        a = is_accepted(f, accepted, today)
        (ok if a else open_).append({**f, "reason": a["reason"]} if a else f)
    key = lambda x: (-x["urgency"], x["category"], x["resource"])  # noqa: E731
    return sorted(open_, key=key), sorted(ok, key=key)


# ---------- 読み込み ----------

def gcloud(args):
    out = subprocess.run(["gcloud", *args, "--format=json"], capture_output=True, text=True, check=True).stdout
    return json.loads(out or "[]")


def live(project, run=gcloud):
    scope = f"--scope=projects/{project}"
    mask = "--read-mask=name,displayName,versionedResources"
    roles = " OR ".join(BASIC_ROLES)
    return {
        "firewalls": run(["asset", "search-all-resources", scope, "--asset-types=compute.googleapis.com/Firewall", mask]),
        "basic_roles": run(["asset", "search-all-iam-policies", scope, f"--query=roles:({roles})",
                            "--asset-types=cloudresourcemanager.googleapis.com/Project"]),
        "public_buckets": run(["asset", "search-all-iam-policies", scope,
                               "--query=memberTypes:(allUsers OR allAuthenticatedUsers)",
                               "--asset-types=storage.googleapis.com/Bucket"]),
        "keys": run(["asset", "search-all-resources", scope, "--asset-types=iam.googleapis.com/ServiceAccountKey", mask]),
    }


def from_files(folder):
    folder = Path(folder)
    return {k: json.loads((folder / f"{k}.json").read_text(encoding="utf-8"))
            for k in ("firewalls", "basic_roles", "public_buckets", "keys")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data")
    ap.add_argument("--project")
    ap.add_argument("--accepted")
    a = ap.parse_args()
    sources = live(a.project) if a.project else from_files(a.data)
    accepted = []
    if a.accepted:
        import yaml
        accepted = yaml.safe_load(Path(a.accepted).read_text(encoding="utf-8")) or []
    open_, ok = scan(sources, accepted)
    for f in open_:
        print(f"{URGENCY[f['urgency']]}  {f['category']:33} {f['resource'][:30]:30} {f['detail']}")
        print(f"    → {f['fix']}")
    for f in ok:
        print(f"受け入れ済み  {f['category']:26} {f['resource'][:30]:30} {f['reason']}")
    print(f"{len(open_)} 件（受け入れ済み {len(ok)} 件）")
    return 1 if any(f["urgency"] == 3 for f in open_) else 0


if __name__ == "__main__":
    sys.exit(main())
