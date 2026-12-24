"""アドレスの計画を確かめる（CG01-NET-001）。

使い方：python cidr_plan.py network.yml
問題があれば1行ずつ出し、終了コード 1。
"""

import ipaddress
import sys

import yaml

AUTO_MODE_RANGE = "10.128.0.0/9"         # 自動モードの VPC が、サブネットに使う範囲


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
    reserved = cloud.get("reserved_per_subnet", 4)
    sup = net(cloud["supernet"])
    if sup.overlaps(net(AUTO_MODE_RANGE)):
        issues.append(f"AUTO_RANGE supernet（{sup}）が、自動モードの範囲（{AUTO_MODE_RANGE}）と重なっている")
    top = [(s["name"], s["cidr"]) for s in plan["sites"]]
    top += [(v["name"], v["cidr"]) for v in cloud["vpcs"]]
    top += [(r["name"], r["cidr"]) for r in cloud.get("reserved_for_future", [])]
    for a, b in overlaps(top):
        issues.append(f"OVERLAP {a} と {b} が重なっている")
    for v in cloud["vpcs"] + cloud.get("reserved_for_future", []):
        if not net(v["cidr"]).subnet_of(sup):
            issues.append(f"OUTSIDE {v['name']}（{v['cidr']}）が supernet（{sup}）の外にある")
    for v in cloud["vpcs"]:
        if v.get("mode", "custom") == "auto":
            issues.append(f"AUTO_MODE {v['name']} が自動モード。範囲を自分で決められない")
        subs = v.get("subnets", [])
        for s in subs:
            if not net(s["cidr"]).subnet_of(net(v["cidr"])):
                issues.append(f"OUTSIDE {v['name']}/{s['name']} が VPC の範囲の外にある")
            elif usable(s["cidr"], reserved) < s.get("hosts", 0):
                issues.append(f"TOO_SMALL {v['name']}/{s['name']}：{usable(s['cidr'], reserved)} 個しか使えない（{s['hosts']} 個ほしい）")
            if not s.get("private_google_access", False):
                issues.append(f"NO_PGA {v['name']}/{s['name']} で限定公開の Google アクセスが無効")
        for a, b in overlaps([(s["name"], s["cidr"]) for s in subs]):
            issues.append(f"OVERLAP {v['name']} の {a} と {b} が重なっている")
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
