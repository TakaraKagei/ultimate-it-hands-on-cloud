"""Google Cloud の REST API を呼ぶ小さな部品（CG01-GENAI-002）。

ライブラリを足さずに、gcloud のアクセストークンと urllib で呼ぶ。
"""

import json
import subprocess
import time
import urllib.error
import urllib.request

LOCATION = "asia-northeast1"
_token = {"value": None, "at": 0}


def project():
    return subprocess.run(["gcloud", "config", "get-value", "project"],
                          capture_output=True, text=True, check=True).stdout.strip()


def token():
    """アクセストークン（1時間有効）。50分ごとに取り直す。"""
    if not _token["value"] or time.time() - _token["at"] > 3000:
        _token["value"] = subprocess.run(["gcloud", "auth", "print-access-token"],
                                         capture_output=True, text=True, check=True).stdout.strip()
        _token["at"] = time.time()
    return _token["value"]


def post(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {token()}",
                                          "Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=120) as res:
            return json.loads(res.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{e.code} {e.read().decode()[:500]}") from None


def bq(sql, params=None, proj=None):
    """BigQuery で SQL を実行し、行を辞書のリストで返す。params：{名前: (型, 値)}"""
    body = {"query": sql, "useLegacySql": False, "location": LOCATION, "timeoutMs": 60000}
    if params:
        body["parameterMode"] = "NAMED"
        body["queryParameters"] = [
            {"name": k, "parameterType": {"type": t}, "parameterValue": {"value": v}}
            for k, (t, v) in params.items()]
    res = post(f"https://bigquery.googleapis.com/bigquery/v2/projects/{proj or project()}/queries", body)
    if not res.get("jobComplete"):
        raise RuntimeError("60秒で終わりませんでした")
    names = [f["name"] for f in res["schema"]["fields"]] if "schema" in res else []
    return [dict(zip(names, [c["v"] for c in r["f"]])) for r in res.get("rows", [])]
