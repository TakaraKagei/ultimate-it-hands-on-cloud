"""まるやまスーパー ネットスーパーの、VM の台数と月の費用を見積もる（Google Cloud）。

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


def instances_per_zone(peak, capacity_rpm, target_utilization, zones, survive_zone_loss=True):
    """1つのゾーンに置く台数。

    1台が使ってよい能力 = capacity_rpm × target_utilization（余裕を残す）
    survive_zone_loss が True なら、1つのゾーンが止まっても、残りのゾーン（zones - 1）だけで山を受けられる台数にする。
    どの場合も、1つのゾーンに最低1台は置く。
    """
    usable = capacity_rpm * target_utilization
    alive = zones - 1 if survive_zone_loss else zones
    if alive < 1:
        raise ValueError("ゾーンが1つでは、ゾーンの停止に耐えられない")
    return max(1, math.ceil(peak / (alive * usable)))


def vm_hour(machine_type, pricing):
    """E2 の VM 1台の、1時間あたりの費用（米ドル）。vCPU の割合 × 単価 + メモリー × 単価。"""
    ce = pricing["compute_engine"]
    m = ce["machine_types"][machine_type]
    return m["vcpu"] * ce["e2_vcpu_hour"] + m["ram_gib"] * ce["e2_ram_gib_hour"]


def egress_hours(option, total_instances, pricing):
    """外へ出る道の、1時間あたりの費用（米ドル）。処理量の費用は含めない。

    cloud_nat  ：Cloud NAT。使う VM の台数ぶん（32台まで）と、NAT の外部 IP 1つ
    external_ip：VM ごとに外部 IP を付ける（インターネットから VM が見える）
    pga_only   ：外へ出ない。限定公開の Google アクセスだけ（パッケージはイメージに入れておく）
    """
    if option == "cloud_nat":
        nat = pricing["cloud_nat"]
        return nat["vm_hour"] * min(total_instances, nat["vm_cap"]) + nat["ip_hour"]
    if option == "external_ip":
        return pricing["external_ip_hour"] * total_instances
    if option == "pga_only":
        return 0.0
    raise ValueError(f"知らない選択肢：{option}")


def sql_hour(db_ha, pricing, vcpu=1, ram_gib=3.75):
    """Cloud SQL（専用コア）の1時間あたりの費用。高可用性（regional）は、ゾーンの構成の2倍。"""
    d = pricing["cloud_sql_postgres"]["dedicated"]
    kind = "regional" if db_ha else "zonal"
    return vcpu * d["vcpu_hour"][kind] + ram_gib * d["ram_gib_hour"][kind]


def monthly_usd(total_instances, egress_option, db_ha, pricing, machine_type="e2-small"):
    """1か月の費用（米ドル）を、項目ごとの辞書で返す。データ転送・処理量・ディスク以外の主な費用。"""
    h = pricing["hours_per_month"]
    return {
        "compute": vm_hour(machine_type, pricing) * total_instances * h,
        "lb": pricing["load_balancer"]["forwarding_rule_hour"] * h,
        "cloud_sql": sql_hour(db_ha, pricing) * h,
        "network": egress_hours(egress_option, total_instances, pricing) * h,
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
    print(f"{'ゾーン':>4}{'1ゾーン':>6}{'合計':>4}  {'外への道':<12}{'月額$':>8}{'月額円':>9}")
    for zones in (2, 3):
        per_zone = instances_per_zone(peak, cap, util, zones)
        total = per_zone * zones
        for egress in ("cloud_nat", "external_ip", "pga_only"):
            usd = sum(monthly_usd(total, egress, True, pricing).values())
            print(f"{zones:>4}{per_zone:>6}{total:>4}  {egress:<12}{usd:>8.1f}{usd * pricing['usd_jpy']:>9,.0f}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
