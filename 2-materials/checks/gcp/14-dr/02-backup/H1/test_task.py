"""CG01-DR-002-H1 のチェック内容（バックアップを大阪に置き、書き出しと証憑を消せなくする）。"""

import re

from helpers import read


def flat(text):
    return re.sub(r"\s+", " ", text)


def test_1_自動バックアップとPITR():
    d = flat(read("infra/db.tf"))
    assert "backup_configuration { enabled = true" in d, "自動バックアップを有効に"
    assert "point_in_time_recovery_enabled = true" in d, "ポイントインタイムリカバリ（PITR）を有効に"
    assert re.search(r"retained_backups = \d+", d), "残すバックアップの数（retained_backups）"


def test_2_バックアップの置き場所():
    d = flat(read("infra/db.tf"))
    assert 'location = "asia-northeast2"' in d, "バックアップの置き場所を大阪に（決めないと、近くのマルチリージョン）"
    assert 'region = "asia-northeast1"' in d, "DB そのものは東京"


def test_3_つなげるのは手元だけ():
    d = flat(read("infra/db.tf"))
    assert 'ssl_mode = "ENCRYPTED_ONLY"' in d, "暗号化した接続だけを受け付ける"
    assert 'value = "${var.my_ip}/32"' in d, "つなげるのは手元の PC の IP アドレスだけ"
    assert re.search(r"password = random_password\.\w+\.result", d), "パスワードはファイルに書かず、作らせる"


def test_4_保持ポリシー():
    s = flat(read("infra/storage.tf"))
    assert s.count("retention_policy {") >= 2, "証憑と書き出しの、両方のバケットに保持ポリシー"
    assert 'location = "asia-northeast2"' in s, "書き出しのバケットは大阪に"
    assert 'role = "roles/storage.objectCreator"' in s, "Cloud SQL には、書く権限だけを与える（消す権限は与えない）"
    assert s.count('public_access_prevention = "enforced"') >= 2, "公開しない"
