"""アドレスの計画を確かめる（CA01-NET-001）。

使い方：python cidr_plan.py network.yml
問題があれば1行ずつ出し、終了コード 1。
"""

import ipaddress
import sys

import yaml


def net(cidr):
    return ipaddress.ip_network(cidr, strict=True)


def overlaps(named):
    """[(名前, CIDR)] から、重なっている組を [(名前1, 名前2)] で返す。"""
    nets = [(n, net(c)) for n, c in named]
    return [(a, b) for i, (a, x) in enumerate(nets) for b, y in nets[i + 1:] if x.overlaps(y)]


def usable(cidr, reserved):
    """サブネットで、機械に付けられるアドレスの数。"""
    return net(cidr).num_addresses - reserved


def next_free(supernet, used, prefix):
    """supernet の中で、used と重ならない、最初の /prefix の範囲。なければ None。"""
    taken = [net(c) for c in used]
    for cand in net(supernet).subnets(new_prefix=prefix):
        if not any(cand.overlaps(t) for t in taken):
            return str(cand)
    return None


def check(plan):
    """計画を確かめて、問題の説明のリストを返す。"""
    issues = []
    cloud = plan["cloud"]
    reserved = cloud.get("reserved_per_subnet", 5)
    sup = net(cloud["supernet"])
    top = [(s["name"], s["cidr"]) for s in plan["sites"]]
    top += [(v["name"], v["cidr"]) for v in cloud["vpcs"]]
    top += [(r["name"], r["cidr"]) for r in cloud.get("reserved_for_future", [])]
    for a, b in overlaps(top):
        issues.append(f"OVERLAP {a} と {b} が重なっている")
    for v in cloud["vpcs"] + cloud.get("reserved_for_future", []):
        if not net(v["cidr"]).subnet_of(sup):
            issues.append(f"OUTSIDE {v['name']}（{v['cidr']}）が supernet（{sup}）の外にある")
    for v in cloud["vpcs"]:
        subs = v.get("subnets", [])
        for s in subs:
            if not net(s["cidr"]).subnet_of(net(v["cidr"])):
                issues.append(f"OUTSIDE {v['name']}/{s['name']} が VPC の外にある")
            elif usable(s["cidr"], reserved) < s.get("hosts", 0):
                issues.append(f"TOO_SMALL {v['name']}/{s['name']}：{usable(s['cidr'], reserved)} 個しか使えない（{s['hosts']} 個ほしい）")
        for a, b in overlaps([(s["name"], s["cidr"]) for s in subs]):
            issues.append(f"OVERLAP {v['name']} の {a} と {b} が重なっている")
        if len({s.get("az") for s in subs if s.get("az")}) == 1:
            issues.append(f"ONE_AZ {v['name']} のサブネットが1つのアベイラビリティゾーンにしかない")
    return issues


def main(argv=None):
    argv = argv or sys.argv[1:]
    plan = yaml.safe_load(open(argv[0] if argv else "network.yml", encoding="utf-8"))
    issues = check(plan)
    for i in issues:
        print(i)
    used = [v["cidr"] for v in plan["cloud"]["vpcs"]] + [r["cidr"] for r in plan["cloud"].get("reserved_for_future", [])]
    print(f"問題 {len(issues)} 件。次に使える /16：{next_free(plan['cloud']['supernet'], used, 16)}")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
