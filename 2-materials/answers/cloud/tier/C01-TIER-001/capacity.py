"""まるやまスーパー ネットスーパーの、サーバーの台数と月の費用を見積もる。

    python capacity.py requests.csv load_test.yml pricing.yml
"""

import csv
import math
import sys

import yaml


def load_requests(path):
    """CSV（date,hour,rpm）を読み、(日付, 時, 1分あたりのリクエスト数) のリストを返す。"""
    with open(path, encoding="utf-8") as f:
        return [(r["date"], int(r["hour"]), int(r["rpm"])) for r in csv.DictReader(f)]


def peak_rpm(rows):
    """いちばん多い時間の、1分あたりのリクエスト数。"""
    return max(rpm for _, _, rpm in rows)


def instances_per_az(peak, capacity_rpm, target_utilization, azs, survive_az_loss=True):
    """1つのゾーンに置く台数。

    1台が使ってよい能力 = capacity_rpm × target_utilization（余裕を残す）
    survive_az_loss が True なら、1つのゾーンが止まっても、残りのゾーン（azs - 1）だけで山を受けられる台数にする。
    どの場合も、1つのゾーンに最低1台は置く。
    """
    usable = capacity_rpm * target_utilization
    zones = azs - 1 if survive_az_loss else azs
    if zones < 1:
        raise ValueError("ゾーンが1つでは、ゾーンの停止に耐えられない")
    return max(1, math.ceil(peak / (zones * usable)))


def nat_hours(option, azs, pricing):
    """外へ出る道の、1時間あたりの費用（米ドル）。処理量の費用は含めない。

    zonal_single：ゾーン型の NAT を1つ（そのゾーンが止まると、全部のサーバーが外へ出られない）
    regional    ：リージョナル NAT（サーバーのあるゾーンの数だけかかる）
    endpoints   ：NAT を置かず、インターフェース型のエンドポイントを使う（ssm・ssmmessages・ec2messages・secretsmanager の4つ）
    """
    if option == "zonal_single":
        return pricing["nat_gateway"]["hour"]
    if option == "regional":
        return pricing["nat_gateway"]["hour"] * azs
    if option == "endpoints":
        return pricing["vpc_endpoint"]["interface_hour"] * 4 * azs
    raise ValueError(f"知らない選択肢：{option}")


def monthly_usd(total_instances, azs, nat_option, db_multi_az, pricing, instance_type="t4g.micro"):
    """1か月の費用（米ドル）を、項目ごとの辞書で返す。データ転送・LCU・ストレージ以外の主な費用。"""
    h = pricing["hours_per_month"]
    rds = pricing["rds_postgres"]["db.t4g.micro"]
    return {
        "ec2": pricing["ec2"][instance_type] * total_instances * h,
        "alb": pricing["alb"]["hour"] * h,
        "rds": (rds["multi_az"] if db_multi_az else rds["single_az"]) * h,
        "network": nat_hours(nat_option, azs, pricing) * h,
    }


def main(req_path, load_path, pricing_path):
    rows = load_requests(req_path)
    with open(load_path, encoding="utf-8") as f:
        load = yaml.safe_load(f)
    with open(pricing_path, encoding="utf-8") as f:
        pricing = yaml.safe_load(f)
    peak = peak_rpm(rows)
    cap, util = load["capacity_rpm"], load["target_utilization"]
    print(f"山：1分あたり {peak:,} リクエスト／1台が使ってよい能力：{cap * util:,.0f}")
    print(f"{'ゾーン':>4}{'1ゾーン':>6}{'合計':>4}  {'外への道':<14}{'月額$':>8}{'月額円':>9}")
    for azs in (2, 3):
        per_az = instances_per_az(peak, cap, util, azs)
        total = per_az * azs
        for nat in ("zonal_single", "regional", "endpoints"):
            usd = sum(monthly_usd(total, azs, nat, True, pricing).values())
            print(f"{azs:>4}{per_az:>6}{total:>4}  {nat:<14}{usd:>8.1f}{usd * pricing['usd_jpy']:>9,.0f}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
