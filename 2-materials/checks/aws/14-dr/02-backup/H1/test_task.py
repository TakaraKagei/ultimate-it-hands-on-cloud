"""CA01-DR-002-H1 のチェック内容（毎日取り、大阪のロックしたボールトへコピーし、証憑を消せなくする）。"""

import re

from helpers import read


def flat(text):
    return re.sub(r"\s+", " ", text)


def test_1_DBの自動バックアップ():
    d = flat(read("infra/db.tf"))
    m = re.search(r"backup_retention_period = (\d+)", d)
    assert m and int(m.group(1)) >= 1, "RDS の自動バックアップ（PITR）を有効に（backup_retention_period を1以上）"
    assert "manage_master_user_password = true" in d, "パスワードは Secrets Manager に任せ、ファイルに書かない"
    assert 'backup = "daily"' in d, "AWS Backup の対象にするタグ（backup = \"daily\"）"


def test_2_計画とコピー():
    b = flat(read("infra/backup.tf"))
    assert 'resource "aws_backup_vault" "osaka" { provider = aws.osaka' in b, "大阪にボールトを作る（provider = aws.osaka）"
    assert "copy_action { destination_vault_arn = aws_backup_vault.osaka.arn" in b, "計画のルールで、大阪のボールトへコピーする"
    assert re.search(r'schedule = "cron\(', b), "毎日取る（schedule）"
    assert "selection_tag" in b and 'key = "backup"' in b, "タグで対象を選ぶ"


def test_3_ボールトロック():
    b = flat(read("infra/backup.tf"))
    m = re.search(r'resource "aws_backup_vault_lock_configuration" "\w+" \{ provider = aws\.osaka (.*?) \}', b)
    assert m, "大阪のボールトにロックをかける（aws_backup_vault_lock_configuration）"
    assert "min_retention_days" in m.group(1), "消せない最短の日数（min_retention_days）"


def test_4_証憑のバケット():
    r = flat(read("infra/receipts.tf"))
    assert "object_lock_enabled = true" in r, "Object Lock は、バケットを作るときに有効にする"
    assert re.search(r'default_retention \{ mode = "(GOVERNANCE|COMPLIANCE)"', r), "既定の保持（default_retention）を決める"
    assert "block_public_acls = true" in r, "証憑のバケットは公開しない"
