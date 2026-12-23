"""CG01-TIER-002-H1 のチェック内容（ネットワークを確かめるスクリプト）。

クラウドにはつながず、スクリプトの書き方を読み取って確かめる。
"""

import re

from helpers import read


def code():
    """コメントを除いた中身。"""
    return "\n".join(l for l in read("netcheck.sh").splitlines() if not l.lstrip().startswith("#"))


def test_1_ネットワークは名前で受け取る():
    c = code()
    assert re.search(r"\$\{?NETWORK", c), "ネットワークの名前は、環境変数 NETWORK で受け取ろう"
    assert not re.search(r"--network[= ]uitho-", c), "ネットワークの名前をスクリプトに書かない"
    assert re.search(r"subnet_mode|subnetMode|autoCreateSubnetworks", c), "サブネットを自分で決めるモード（custom）かを確かめよう"


def test_2_アプリのサブネット():
    c = code()
    assert re.search(r"subnets\s+describe", c) and re.search(r"privateIpGoogleAccess", c), \
        "アプリのサブネットで、限定公開の Google アクセス（privateIpGoogleAccess）がオンかを確かめよう"


def test_3_受け入れの規則():
    c = code()
    assert re.search(r"firewall-rules\s+list", c), "gcloud compute firewall-rules list で、受け入れの規則を調べよう"
    assert "0.0.0.0/0" in c, "インターネット全体（0.0.0.0/0）から受け入れる規則がないかを確かめよう"
    assert "35.235.240.0/20" in c, "22番は IAP の範囲（35.235.240.0/20）からだけかを確かめよう"
    assert "35.191.0.0/16" in c and "130.211.0.0/22" in c, "8080番は、ヘルスチェックの範囲からだけかを確かめよう"
    assert re.search(r"[Tt]ags", c), "8080番の規則が、タグの付いた VM にだけ効くか（targetTags）も見よう"


def test_4_調べられないときは合格にしない():
    c = code()
    assert re.search(r"firewall-rules\s+list[\s\S]{0,400}?\|\|", c), \
        "一覧を取るコマンドが失敗したら、OK にせず止めよう（cmd || { ng ...; exit 1; }）"
    assert re.search(r"-gt\s+0|-ge\s+1|-eq\s+0", c), \
        "調べた規則が0個なら、読み取りに失敗しているかもしれない。数を数えて確かめよう"


def test_5_プライベートサービスアクセスと終わり方():
    c = code()
    assert re.search(r"VPC_PEERING", c), "Cloud SQL のための範囲（purpose=VPC_PEERING）があるかを確かめよう"
    assert re.search(r"vpc-peerings\s+list", c), "servicenetworking とのピアリングがあるかを確かめよう"
    assert re.search(r"\bexit\s+(\$\w+|1)", c), "1つでも NG があったら、0 以外の終了コードで終わろう"
