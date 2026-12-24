"""CA01-SEC-002-H1 のチェック内容（KMS の鍵で、写真・予約・秘密の値を守る）。"""

import re

from helpers import read


def flat(text):
    return re.sub(r"\s+", " ", text)


def statement(kms, sid):
    m = re.search(r'Sid\s*=\s*"' + sid + r'"(.*?)(?=Sid\s*=|\Z)', kms, re.S)
    assert m, f"鍵のポリシーに {sid} の文を書こう"
    return m.group(1)


def test_1_管理する人と使う人を分ける():
    kms = read("infra/kms.tf")
    admin = statement(kms, "KeyAdministrators")
    assert "kms:*" not in admin, "鍵を管理する人に kms:* を許すと、復号もできてしまう"
    for a in ("kms:Decrypt", "kms:Encrypt", "kms:GenerateDataKey"):
        assert a not in admin, f"鍵を管理する人には {a} を許さない"
    users = statement(kms, "KeyUsersThroughServices")
    assert "kms:Decrypt" in users and "kms:ViaService" in users, \
        "使う人（アプリ）は、S3・DynamoDB などのサービスを通したときだけ使える（kms:ViaService）"
    assert "AccountRoot" in kms, "AccountRoot の文がないと、だれも鍵を管理できなくなることがある"


def test_2_鍵の設定():
    kms = flat(read("infra/kms.tf"))
    assert "enable_key_rotation = true" in kms, "鍵の自動ローテーションを有効に"
    assert re.search(r"deletion_window_in_days = (var\.\w+|\d+)", kms), "消すまでの待ち日数（7〜30日）を決めよう"
    assert "aws_kms_alias" in kms, "鍵には別名（alias）を付けて、ID を覚えなくてよいようにしよう"


def test_3_写真のバケット():
    s = flat(read("infra/storage.tf"))
    for k in ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets"):
        assert f"{k} = true" in s, f"パブリックアクセスのブロック：{k} = true"
    assert 'sse_algorithm = "aws:kms"' in s and "kms_master_key_id" in s, "自分の鍵（KMS）で暗号化しよう"
    assert "bucket_key_enabled = true" in s, "バケットキーで、KMS を呼ぶ回数（費用）を減らそう"
    assert "aws:SecureTransport" in s, "暗号化されていない通信（http://）を断ろう（DenyNonTLS）"
    assert "s3:x-amz-server-side-encryption-aws-kms-key-id" in s, "ほかの鍵で置かれるのを断ろう（DenyOtherKeys）"


def test_4_予約と秘密の値():
    s = flat(read("infra/storage.tf"))
    assert re.search(r"server_side_encryption \{ enabled = true kms_key_arn = aws_kms_key\.\w+\.arn", s), \
        "DynamoDB のテーブルも、自分の鍵で暗号化しよう"
    assert "point_in_time_recovery { enabled = true" in s, "間違えて消したときのため、PITR を有効に"
    sec = flat(read("infra/secrets.tf"))
    assert "kms_key_id = aws_kms_key." in sec, "秘密の値も、自分の鍵で暗号化しよう"
    assert "aws_secretsmanager_secret_rotation" in sec and "automatically_after_days" in sec, "秘密の値を、決まった日数で変えよう"
    assert "lifecycle { ignore_changes" in sec, "ローテーションで変わる値を、Terraform が元に戻さないように"
