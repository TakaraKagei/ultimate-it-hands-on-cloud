"""VPC の中から名前を引き、結果をコンソールに書く（CG01-NET-004）。

使い方：python dnsprobe.py [--loop] [--console /dev/console] 名前 …
結果は「DNS {"名前": [アドレス…] / "NXDOMAIN" / "ERROR"}」の1行。
"""

import argparse
import json
import socket
import time


def resolve(name, lookup=socket.getaddrinfo):
    """name の IPv4 アドレスを、重ならないように並べて返す。名前がなければ "NXDOMAIN"。"""
    try:
        infos = lookup(name, None, socket.AF_INET, socket.SOCK_STREAM)
    except socket.gaierror as e:
        if e.errno in (socket.EAI_NONAME, getattr(socket, "EAI_NODATA", -5)):
            return "NXDOMAIN"
        return "ERROR"
    return sorted({info[4][0] for info in infos})


def compare(results, expected):
    """結果と、期待する値を比べて、違うものを [(名前, 期待, 結果)] で返す。

    expected の値：アドレスのリスト、"NXDOMAIN"、または "PUBLIC"（10. で始まらないアドレスが1つ以上）
    """
    diffs = []
    for name, want in expected.items():
        got = results.get(name)
        if want == "PUBLIC":
            ok = isinstance(got, list) and got and not any(a.startswith("10.") for a in got)
        else:
            ok = got == want
        if not ok:
            diffs.append((name, want, got))
    return diffs


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="+")
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--console")
    a = ap.parse_args(argv)
    while True:
        line = "DNS " + json.dumps({n: resolve(n) for n in a.names})
        print(line, flush=True)
        if a.console:
            try:
                with open(a.console, "w") as c:
                    c.write(line + "\n")
            except OSError:
                pass
        if not a.loop:
            return 0
        time.sleep(15)


if __name__ == "__main__":
    raise SystemExit(main())
