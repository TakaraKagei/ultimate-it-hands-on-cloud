"""CG01-SEC-005-H1 のチェック内容（Cloud Asset Inventory のフィードで、危ない変更をすぐ知る）。"""

import re

from helpers import TARGET, Terraform, read

TF = None


def tf():
    global TF
    TF = TF or Terraform(TARGET / "infra")
    return TF


def flat(text):
    return re.sub(r"\s+", " ", text)


def test_1_知らせる先():
    assert tf().resource("google_pubsub_topic") is not None, "フィードが送る先の Pub/Sub トピック"
    assert tf().resource("google_pubsub_subscription") is not None, "手元で読むためのサブスクリプション"


def test_2_送る権限():
    f = flat(read("infra/feeds.tf"))
    assert "google_project_service_identity" in f and "cloudasset.googleapis.com" in f, \
        "Cloud Asset Inventory のサービスエージェントは、初めて使うまでない。google_project_service_identity で作ろう"
    assert "google_pubsub_topic_iam_member" in f and "roles/pubsub.publisher" in f, \
        "サービスエージェントに、このトピックへ送る権限だけを付けよう（プロジェクト全体には付けない）"


def test_3_フィード():
    feeds = tf().resources("google_cloud_asset_project_feed")
    assert feeds, "フィード（google_cloud_asset_project_feed）を作ろう"
    f = read("infra/feeds.tf")
    assert "compute.googleapis.com/Firewall" in f and '"RESOURCE"' in f, "ファイアウォールのルールの変化（RESOURCE）"
    assert "cloudresourcemanager.googleapis.com/Project" in f and '"IAM_POLICY"' in f, "プロジェクトの IAM ポリシーの変化（IAM_POLICY）"
    assert "storage.googleapis.com/Bucket" in f and "allUsers" in f, "バケットをだれでも読めるようにした変化"
    assert "condition" in f and "pubsub_destination" in f, "条件に合うものだけを、トピックに送ろう"


def test_4_条件():
    f = flat(read("infra/feeds.tf"))
    assert "temporal_asset.deleted" in f, "消したものまで知らせないように（temporal_asset.deleted）"
    assert '"0.0.0.0/0"' in f and "sourceRanges" in f and "IPProtocol" in f, \
        "送り元が 0.0.0.0/0 で、22番を開けるルール。resource.data のフィールドは API と同じ名前（sourceRanges・IPProtocol）"
    assert "has(" in f, "ないフィールドを読むと評価が失敗し、知らせが届かない。has() で確かめよう"
    assert "prior_asset" in f, "前からあった基本ロールでは知らせず、新しく付いたときだけ知らせよう（prior_asset と比べる）"
