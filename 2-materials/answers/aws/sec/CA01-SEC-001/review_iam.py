"""IAM ポリシー（JSON）を読み、広すぎる許可を見つける（CA01-SEC-001）。

使い方：python review_iam.py ../data/policies
  見つけたものを、重さ（high → medium）の順に出す。high が1つでもあれば、終了コード 1。
"""

import json
import sys
from pathlib import Path

WRITE_WORDS = ("Put", "Delete", "Create", "Update", "Attach", "Detach", "Modify", "Write", "Remove", "Set", "Tag")
ORDER = {"high": 0, "medium": 1}


def as_list(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def is_write(action):
    """s3:PutObject のような、書き込み・変更の操作か。"""
    name = action.split(":", 1)[-1]
    return any(name.startswith(w) for w in WRITE_WORDS)


def review_statement(st):
    """1つの Statement を見て、[(重さ, 決まりの名前, 説明)] を返す。Deny は見ない。"""
    if st.get("Effect") != "Allow":
        return []
    out = []
    acts = as_list(st.get("Action"))
    res = as_list(st.get("Resource"))
    any_res = "*" in res
    if st.get("NotAction"):
        out.append(("high", "NOT_ACTION", "NotAction と Allow の組み合わせは、書いていない操作をすべて許す"))
    if "*" in acts:
        out.append(("high", "ADMIN", "すべての操作を許している（管理者と同じ）"))
    for a in acts:
        if a != "*" and a.endswith(":*"):
            sev = "high" if any_res else "medium"
            out.append((sev, "SERVICE_WILDCARD", f"{a}：サービスのすべての操作を許している"))
    if "iam:PassRole" in acts and any_res:
        out.append(("high", "PASSROLE_ANY", "どのロールでも渡せる。強いロールを渡して、権限を広げられる"))
    writes = [a for a in acts if a != "*" and not a.endswith(":*") and a != "iam:PassRole" and is_write(a)]
    if writes and any_res:
        out.append(("medium", "WRITE_ANY_RESOURCE", f"{', '.join(writes)}：書き込みの操作を、すべてのリソースに許している"))
    return out


def review(policy, name="policy"):
    """ポリシー全体を見て、[{file, sid, severity, rule, message}] を返す。"""
    found = []
    for i, st in enumerate(as_list(policy.get("Statement"))):
        for sev, rule, msg in review_statement(st):
            found.append({"file": name, "sid": st.get("Sid", f"#{i}"), "severity": sev, "rule": rule, "message": msg})
    return found


def review_dir(folder):
    found = []
    for p in sorted(Path(folder).glob("*.json")):
        found += review(json.loads(p.read_text()), p.name)
    return sorted(found, key=lambda f: (ORDER[f["severity"]], f["file"], f["sid"]))


def main(argv=None):
    argv = argv or sys.argv[1:]
    found = review_dir(argv[0] if argv else "../data/policies")
    for f in found:
        print(f"{f['severity']:<7}{f['rule']:<20}{f['file']:<20}{f['sid']:<14}{f['message']}")
    print(f"high {sum(f['severity'] == 'high' for f in found)} 件、medium {sum(f['severity'] == 'medium' for f in found)} 件")
    return 1 if any(f["severity"] == "high" for f in found) else 0


if __name__ == "__main__":
    sys.exit(main())
