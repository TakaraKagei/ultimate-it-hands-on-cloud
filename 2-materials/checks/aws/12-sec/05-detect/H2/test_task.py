"""CA01-SEC-005-H2 のチェック内容（検出結果と、決まりに合わないものを、危ない順に並べる）。"""

import json

from helpers import WORKSPACE, load, load_yaml

DATA = WORKSPACE / "aws" / "12-sec" / "data" / "detect"


def practice():
    with open(DATA / "guardduty_findings.json", encoding="utf-8") as f:
        findings = json.load(f)["Findings"]
    with open(DATA / "config_compliance.json", encoding="utf-8") as f:
        evaluations = json.load(f)
    return findings, evaluations


def test_1_区分():
    t = load("triage")
    assert [t.level(x) for x in (9.0, 8.9, 7.0, 6.9, 4.0, 3.9, 1.0)] == \
        ["Critical", "High", "High", "Medium", "Medium", "Low", "Low"], "重大度の区分：Low 1.0-3.9、Medium 4.0-6.9、High 7.0-8.9、Critical 9.0-10.0"


def test_2_サンプルを分ける():
    t = load("triage")
    findings, _ = practice()
    samples = [f["Type"] for f in findings if t.is_sample(f)]
    assert sorted(samples) == ["Backdoor:EC2/C&CActivity.B!DNS", "CryptoCurrency:EC2/BitcoinTool.B!DNS"], \
        "サンプルの印は Service.AdditionalInfo.Value の、文字列の中の JSON にある"
    assert t.is_sample({"Service": {}}) is False


def test_3_危ない順():
    t = load("triage")
    findings, evaluations = practice()
    items = t.triage(findings, evaluations)
    assert len(items) == 9, "サンプル2つと、決まりに合っている（COMPLIANT）2つを除いて9件"
    sev = [x["severity"] for x in items]
    assert sev == sorted(sev, reverse=True), "重大度の高い順に"
    assert {x["kind"] for x in items[:4]} == {"restricted-ssh", "s3-bucket-public-read", "Discovery:S3/MaliciousIPCaller",
                                              "UnauthorizedAccess:IAMUser/InstanceCredentialExfiltration.OutsideAWS"}, \
        "SSH を開けたもの・だれでも読めるバケットは、GuardDuty の High と同じくらい急ぐ"
    assert all(x["action"] for x in items), "1件ごとに、まずすることを付けよう"
    assert len(t.triage(findings, evaluations, include_sample=True)) == 11


def test_4_結果():
    r = load_yaml("results.yml")
    assert r["guardduty"]["free_trial_days"] == 30
    assert r["guardduty"]["alert"]["latency_seconds"] < 60 and r["guardduty"]["alert"]["delivered"] == ["High"], \
        "重大度 7 以上だけが届いたことを確かめよう"
    assert r["config"]["ssh_open"]["noncompliant_alert_seconds"] > 0 and r["config"]["ssh_fixed"]["compliant_seconds"] > 0
    assert r["destroy"]["resources"] == r["apply"]["resources"], "作った数だけ消そう"
