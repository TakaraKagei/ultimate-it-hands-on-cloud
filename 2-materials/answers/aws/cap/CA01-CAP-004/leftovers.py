"""片付けのあとに、タグの付いたリソースが残っていないかを確かめる（CA01-CAP-004-H2）。

使い方：python leftovers.py --tag lesson=16-cap [--region ap-northeast-1]
残っていれば一覧を出して、終了コード 1。
"""

import argparse
import json
import sys


def parse_arn(arn):
    """arn:aws:<service>:<region>:<account>:<resource> を (service, resource) に分ける。"""
    parts = arn.split(":", 5)
    return parts[2], parts[5]


def group(arns):
    """サービスごとにまとめる。アカウントIDは出さない。"""
    out = {}
    for a in arns:
        service, res = parse_arn(a)
        out.setdefault(service, []).append(res)
    return {k: sorted(v) for k, v in sorted(out.items())}


def tagged_arns(tagging, key, value):
    """Resource Groups Tagging API で、タグの付いたリソースの ARN を集める（ページをたどる）。"""
    arns, token = [], ""
    while True:
        kw = {"TagFilters": [{"Key": key, "Values": [value]}]}
        if token:
            kw["PaginationToken"] = token
        page = tagging.get_resources(**kw)
        arns += [m["ResourceARN"] for m in page.get("ResourceTagMappingList", [])]
        token = page.get("PaginationToken", "")
        if not token:
            return arns


def tagged_roles(iam, key, value):
    """IAM のロールは、リージョンの Tagging API に出てこないので、別に調べる。"""
    out = []
    for page in iam.get_paginator("list_roles").paginate():
        for r in page["Roles"]:
            if not r["RoleName"].startswith("uitho-"):
                continue
            tags = {t["Key"]: t["Value"] for t in iam.list_role_tags(RoleName=r["RoleName"])["Tags"]}
            if tags.get(key) == value:
                out.append(r["Arn"])
    return out


def find(key, value, tagging, iam):
    return group(tagged_arns(tagging, key, value) + tagged_roles(iam, key, value))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True, help="key=value")
    ap.add_argument("--region", default="ap-northeast-1")
    a = ap.parse_args()
    import boto3
    key, value = a.tag.split("=", 1)
    left = find(key, value, boto3.client("resourcegroupstaggingapi", region_name=a.region), boto3.client("iam"))
    print(json.dumps(left, ensure_ascii=False, indent=1))
    return 1 if left else 0


if __name__ == "__main__":
    sys.exit(main())
