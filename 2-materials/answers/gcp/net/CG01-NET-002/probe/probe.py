"""VPC の中から、どこに届くかを試す（CG01-NET-002）。

サーバーの中で動かす。結果は「PROBE {JSON}」の1行で、シリアルポートに出す。
外の IP アドレスがなくても、メタデータサーバー（169.254.169.254）には届く。
"""

import json
import sys
import time
import urllib.error
import urllib.request

METADATA = "http://metadata.google.internal/computeMetadata/v1"
TIMEOUT_SECONDS = 5


def http_get(url, headers=None, timeout=TIMEOUT_SECONDS):
    """GET して、状態コード（数）を返す。届かなければ "TIMEOUT"。"""
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            r.read()
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except OSError:  # つながらない・時間切れ
        return "TIMEOUT"


def metadata(path, get_text):
    return get_text(f"{METADATA}/{path}")


def object_url(bucket, name):
    return f"https://storage.googleapis.com/storage/v1/b/{bucket}/o/{name}?alt=media"


def probe(get, token, data_bucket, outside_bucket):
    """試すことを順に行い、結果の辞書を返す。get(url, headers) は状態コードか "TIMEOUT" を返す。"""
    auth = {"Authorization": f"Bearer {token}"} if token else {}
    return {
        "gcs_get_own": get(object_url(data_bucket, "hello.txt"), auth),
        "gcs_get_outside": get(object_url(outside_bucket, "hello.txt"), auth),
        "internet": get("https://example.com/", {}),
    }


def get_text(url):
    req = urllib.request.Request(url, headers={"Metadata-Flavor": "Google"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as r:
        return r.read().decode()


def run_once():
    token = json.loads(metadata("instance/service-accounts/default/token", get_text))["access_token"]
    data = metadata("instance/attributes/data-bucket", get_text)
    outside = metadata("instance/attributes/outside-bucket", get_text)
    result = probe(http_get, token, data, outside)
    line = "PROBE " + json.dumps(result, sort_keys=True)
    print(line, flush=True)
    try:
        with open("/dev/ttyS0", "w") as tty:  # シリアルポート：ネットワークがなくても、外から読める
            tty.write(line + "\n")
    except OSError:
        pass
    return result


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    while True:
        run_once()
        if "--loop" not in argv:
            return 0
        time.sleep(20)


if __name__ == "__main__":
    sys.exit(main())
