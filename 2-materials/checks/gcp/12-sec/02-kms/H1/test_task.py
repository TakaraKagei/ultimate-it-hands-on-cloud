"""CG01-SEC-002-H1 のチェック内容（Cloud KMS の鍵で、写真と秘密の値を守る）。"""

import re

from helpers import read


def flat(text):
    return re.sub(r"\s+", " ", text)


def test_1_鍵():
    k = flat(read("infra/kms.tf"))
    assert "google_kms_key_ring" in k and "google_kms_crypto_key" in k
    assert re.search(r"rotation_period = (var\.\w+|\"\d+s\")", k), "鍵の新しい版を、決まった間隔で作ろう"
    assert "destroy_scheduled_duration" in k, "破棄を予約してから消えるまでの時間を決めよう"


def test_2_管理する人と使うもの():
    k = flat(read("infra/kms.tf"))
    assert '"roles/cloudkms.admin"' in k, "鍵を管理する人には cloudkms.admin（暗号化・復号は入っていない）"
    assert '"roles/cloudkms.cryptoKeyEncrypterDecrypter"' in k, "鍵を使うものに、暗号化・復号の役割"
    assert "google_storage_project_service_account" in k, "Cloud Storage のサービスエージェントに、鍵を使わせよう"
    assert "secretmanager.googleapis.com" in k, "Secret Manager のサービスエージェントにも"
    assert not re.search(r"google_project_iam_\w+\"[^}]*cloudkms", k), "鍵の権限は、プロジェクト全体ではなく、その鍵に付けよう"


def test_3_写真のバケット():
    s = flat(read("infra/storage.tf"))
    assert 'public_access_prevention = "enforced"' in s, "公開アクセスの防止"
    assert "uniform_bucket_level_access = true" in s, "均一なバケットレベルのアクセス"
    assert "default_kms_key_name = google_kms_crypto_key." in s, "自分の鍵（CMEK）で暗号化"
    assert "depends_on" in s, "サービスエージェントに鍵の権限を付けてから、バケットを作ろう"
    assert '"roles/storage.objectViewer"' in s, "写真を見るだけの人（受付）"


def test_4_秘密の値():
    s = flat(read("infra/secrets.tf"))
    assert "customer_managed_encryption { kms_key_name = google_kms_crypto_key." in s, "秘密の値も、自分の鍵で"
    assert "rotation {" in s and "rotation_period" in s and "next_rotation_time" in s, "変える時期を知らせる設定"
    assert "topics {" in s and '"roles/pubsub.publisher"' in s, "知らせる先のトピックと、Secret Manager が書ける権限"
    assert "ignore_changes" in s, "Terraform が、変わった値や時刻を元に戻さないように"
    assert '"roles/secretmanager.secretAccessor"' in s, "アプリには、秘密の値の読み取りだけ"
