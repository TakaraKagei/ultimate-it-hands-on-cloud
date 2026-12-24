"""CG01-NET-002-H1 のチェック内容（外の IP アドレスを持たないサーバーから、Google のサービスを使う）。"""

import re

from helpers import read


def flat(text):
    return re.sub(r"\s+", " ", text)


def test_1_カスタムモードのVPC():
    v = flat(read("infra/vpc.tf"))
    assert "auto_create_subnetworks = false" in v, "カスタムモード（auto_create_subnetworks = false）で、範囲を自分で決めよう"
    assert re.search(r'ip_cidr_range = "10\.16\.', v), "01 で決めた範囲（10.16.0.0/22）を使おう"
    assert "private_ip_google_access = var." in v or "private_ip_google_access = true" in v, \
        "サブネットで、限定公開の Google アクセスを有効に"
    assert "google_compute_router_nat" not in v, "Cloud NAT は作らない（出口を作らない）"


def test_2_入口はIAPからだけ():
    v = flat(read("infra/vpc.tf"))
    assert "35.235.240.0/20" in v, "SSH は、IAP の TCP 転送の範囲（35.235.240.0/20）からだけ"
    assert '"0.0.0.0/0"' not in v, "どこからでも入れる規則は作らない"


def test_3_外のIPアドレスを持たない():
    p = flat(read("infra/probe.tf"))
    assert "google_compute_instance" in p, "確かめ用のサーバーを作ろう"
    assert "access_config {" not in p and "access_config{" not in p, "access_config を書かない（外の IP アドレスを持たせない）"
    assert "google_service_account" in p and "roles/storage.objectViewer" in p, \
        "サーバー専用のサービスアカウントに、読むだけの権限を"


def test_4_結果をシリアルポートで読む():
    p = read("infra/probe.tf")
    assert "startup-script" in p and "probe.py" in p, "起動したら probe.py を動かそう（startup-script）"
    assert "e2-micro" in p, "確かめには、いちばん小さい e2-micro で十分"
