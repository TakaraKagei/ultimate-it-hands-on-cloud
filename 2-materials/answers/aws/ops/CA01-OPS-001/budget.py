"""SLO のエラーバジェットと燃え方を計算する（CA01-OPS-001）。

使い方：python budget.py SLO 件数 失敗の数
  例：python budget.py 0.995 120000 900
"""

import sys

# すぐに起こす・あとで見る、の決まり（Google の SRE Workbook の、窓を2つ使う燃え方のアラート）
RULES = [
    {"action": "page", "burn_rate": 14.4, "long": "1h", "short": "5m"},
    {"action": "page", "burn_rate": 6, "long": "6h", "short": "30m"},
    {"action": "ticket", "burn_rate": 1, "long": "3d", "short": "6h"},
]


def budget_minutes(slo, days=28):
    """全部止まったとしたら、何分まで許されるか。"""
    return round((1 - slo) * days * 24 * 60, 1)


def allowed_bad(total, slo):
    """件数 total のうち、失敗してよい数。"""
    return int(total * (1 - slo) + 1e-9)


def burn_rate(bad, total, slo):
    """燃え方：失敗の割合が、SLO で許す割合の何倍か。1 なら、ちょうど期間の終わりに予算を使い切る。"""
    if total == 0:
        return 0.0
    return (bad / total) / (1 - slo)


def budget_used(bad, total, slo):
    """期間の件数 total のうち、失敗 bad で、予算の何割を使ったか。"""
    allowed = total * (1 - slo)
    return bad / allowed if allowed else 0.0


def days_to_exhaust(rate, days=28):
    """燃え方 rate が続いたら、予算を何日で使い切るか。"""
    return float("inf") if rate <= 0 else days / rate


def decide(rates):
    """窓ごとの燃え方（例：{"5m": 20, "1h": 15}）から、page・ticket・none を決める。

    長い窓と短い窓の両方が超えたときだけ鳴らす。長い窓で「本当に燃えている」を確かめ、
    短い窓で「今も燃えている」を確かめる（直ったあとに鳴り続けない）。
    """
    for r in RULES:
        if rates.get(r["long"], 0) >= r["burn_rate"] and rates.get(r["short"], 0) >= r["burn_rate"]:
            return r["action"]
    return "none"


def main(argv=None):
    argv = argv or sys.argv[1:]
    slo, total, bad = float(argv[0]), int(argv[1]), int(argv[2])
    rate = burn_rate(bad, total, slo)
    print(f"予算（全部止まったとして）：28日で {budget_minutes(slo)} 分")
    print(f"失敗してよい数：{allowed_bad(total, slo)} 件 / {total} 件")
    print(f"燃え方：{rate:.2f} 倍（このままだと {days_to_exhaust(rate):.1f} 日で使い切る）")


if __name__ == "__main__":
    main()
