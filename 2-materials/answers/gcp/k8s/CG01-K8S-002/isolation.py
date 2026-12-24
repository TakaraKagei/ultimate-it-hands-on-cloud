"""テナントの Pod の中から、ほかのテナントと分かれているかを確かめる（CG01-K8S-002）。

使い方：kubectl exec -n tenant-himawari deploy/api -i -- \
          python - uitho-shift-himawari-xxxxxx uitho-shift-kamome-xxxxxx tenant-kamome < isolation.py
Pod の中の app.py（/app）の read_object を使う。結果は1行の JSON で出す。
"""

import json
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, "/app")


def bucket(read, name):
    """バケットの shifts.json を読めるか。状態コード（200・403 など）を返す。"""
    try:
        read(name, "shifts.json")
        return 200
    except urllib.error.HTTPError as e:
        return e.code


def reach(url, timeout=3):
    """URL に届くか。届けば状態コード、届かなければ 0 と、かかったミリ秒を返す。"""
    t = time.time()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status, int((time.time() - t) * 1000)
    except urllib.error.HTTPError as e:
        return e.code, int((time.time() - t) * 1000)
    except OSError:
        return 0, int((time.time() - t) * 1000)


def main(argv=None):
    import app

    mine, other, other_ns = (argv or sys.argv[1:])[:3]
    code, ms = reach(f"http://api.{other_ns}.svc.cluster.local/healthz")
    print(json.dumps({"own_bucket": bucket(app.read_object, mine),
                      "other_bucket": bucket(app.read_object, other),
                      "other_api": code, "other_api_ms": ms}))


if __name__ == "__main__":
    main()
