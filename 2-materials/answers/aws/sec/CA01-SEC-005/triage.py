"""GuardDuty の検出結果と、Config の決まりに合わないものを、危ない順に並べる（CA01-SEC-005-H2）。

使い方：
  python triage.py --findings ../data/detect/guardduty_findings.json --config ../data/detect/config_compliance.json
  python triage.py --live [--include-sample]     # 自分のアカウントから読む（読むだけ）
High 以上が1つでもあれば、終了コード 1。
"""

import argparse
import json
import sys

# GuardDuty の重大度の区分（公式の範囲：Low 1.0-3.9、Medium 4.0-6.9、High 7.0-8.9、Critical 9.0-10.0）
LEVELS = [(9.0, "Critical"), (7.0, "High"), (4.0, "Medium"), (0.0, "Low")]

# 検出の種類（Type の頭）ごとに、まずすること
ACTIONS = [
    ("UnauthorizedAccess:IAMUser", "そのアクセスキーを無効にし、だれの鍵か確かめる"),
    ("CryptoCurrency:", "サーバーをネットワークから切り離し、スナップショットを取る"),
    ("Backdoor:", "サーバーをネットワークから切り離し、スナップショットを取る"),
    ("Policy:IAMUser/RootCredentialUsage", "ルートユーザーを使った人と理由を確かめ、MFA を確かめる"),
    ("Recon:", "開いているポートとセキュリティグループを見直す"),
    ("Discovery:S3", "そのバケットのデータイベント（03 の証跡）で、何が読まれたか確かめる"),
]

# Config の決まりごとの重大度と、すること
RULES = {
    "restricted-ssh": (8.0, "SSH の 0.0.0.0/0 を消し、Session Manager で入る"),
    "s3-bucket-public-read": (8.0, "バケットのポリシーと ACL を直し、パブリックアクセスのブロックを有効にする"),
    "s3-bucket-versioning-enabled": (4.0, "バージョニングを有効にする（消しても前の版に戻せる）"),
}


def level(severity):
    """重大度の数から、区分の名前。"""
    return next(name for low, name in LEVELS if severity >= low)


def is_sample(finding):
    """サンプルの検出結果か。印は Service.AdditionalInfo.Value の、文字列の中の JSON にある。"""
    raw = finding.get("Service", {}).get("AdditionalInfo", {}).get("Value") or "{}"
    try:
        return bool(json.loads(raw).get("sample"))
    except json.JSONDecodeError:
        return False


def action_for(kind):
    return next((a for prefix, a in ACTIONS if kind.startswith(prefix)), "内容を読み、持ち主に確かめる")


def guardduty_items(findings, include_sample=False):
    out = []
    for f in findings:
        if is_sample(f) and not include_sample:
            continue
        sev = float(f["Severity"])
        out.append({"source": "guardduty", "kind": f["Type"], "resource": f["Resource"]["ResourceType"],
                    "severity": sev, "level": level(sev), "count": f.get("Service", {}).get("Count", 1),
                    "action": action_for(f["Type"])})
    return out


def rule_key(rule_name):
    """uitho-aoba-restricted-ssh → restricted-ssh（名前の頭を外して、RULES の名前に合わせる）。"""
    return next((k for k in RULES if rule_name.endswith(k)), None)


def config_items(evaluations):
    out = []
    for e in evaluations:
        if e["ComplianceType"] != "NON_COMPLIANT":
            continue
        key = rule_key(e["ConfigRuleName"])
        sev, act = RULES.get(key, (4.0, "決まりの内容を読み、持ち主に確かめる"))
        out.append({"source": "config", "kind": key or e["ConfigRuleName"], "resource": e["ResourceType"],
                    "resource_id": e["ResourceId"], "severity": sev, "level": level(sev), "count": 1, "action": act})
    return out


def triage(findings, evaluations, include_sample=False):
    """全部をまとめ、重大度の高い順に並べる。"""
    items = guardduty_items(findings, include_sample) + config_items(evaluations)
    return sorted(items, key=lambda x: (-x["severity"], x["source"], x["kind"]))


def live(include_sample):
    import boto3
    gd, cfg = boto3.client("guardduty"), boto3.client("config")
    findings = []
    for d in gd.list_detectors()["DetectorIds"]:
        ids = [i for page in gd.get_paginator("list_findings").paginate(DetectorId=d) for i in page["FindingIds"]]
        for i in range(0, len(ids), 50):
            findings += gd.get_findings(DetectorId=d, FindingIds=ids[i:i + 50])["Findings"]
    evaluations = []
    for page in cfg.get_paginator("describe_config_rules").paginate():
        for r in page["ConfigRules"]:
            if not r["ConfigRuleName"].startswith("uitho-"):
                continue
            res = cfg.get_compliance_details_by_config_rule(ConfigRuleName=r["ConfigRuleName"], ComplianceTypes=["NON_COMPLIANT"])
            for e in res["EvaluationResults"]:
                q = e["EvaluationResultIdentifier"]["EvaluationResultQualifier"]
                evaluations.append({"ConfigRuleName": q["ConfigRuleName"], "ResourceType": q["ResourceType"],
                                    "ResourceId": q["ResourceId"], "ComplianceType": e["ComplianceType"]})
    return triage(findings, evaluations, include_sample)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--findings")
    ap.add_argument("--config")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--include-sample", action="store_true")
    a = ap.parse_args()
    if a.live:
        items = live(a.include_sample)
    else:
        with open(a.findings, encoding="utf-8") as f:
            findings = json.load(f)["Findings"]
        with open(a.config, encoding="utf-8") as f:
            evaluations = json.load(f)
        items = triage(findings, evaluations, a.include_sample)
    for x in items:
        print(f"{x['level']:8} {x['severity']:4.1f} {x['source']:9} {x['kind'][:55]:55} {x['action']}")
    print(f"{len(items)} 件")
    return 1 if any(x["severity"] >= 7.0 for x in items) else 0


if __name__ == "__main__":
    sys.exit(main())
