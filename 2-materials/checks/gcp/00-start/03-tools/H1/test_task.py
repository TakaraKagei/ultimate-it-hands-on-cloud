"""CG01-START-003-H1 のチェック内容（Terraform の土台：バージョン・状態ファイル・印）。"""

import re

from helpers import TARGET, Terraform


def tf():
    return Terraform(TARGET / "infra")


def test_1_バージョンを固定する():
    t = tf()
    required = [b.get("required_version") for b in t.blocks.get("terraform", []) if b.get("required_version")]
    assert required, "terraform ブロックに required_version を書こう（例：\">= 1.10\"）"
    rp = t.required_providers()
    assert "google" in rp, "required_providers に google を書こう"
    assert rp["google"].get("source") == "hashicorp/google", "google の source は hashicorp/google"
    version = str(rp["google"].get("version", ""))
    assert re.fullmatch(r"~>\s*8(\.\d+)*", version.strip()), f"google の version は \"~> 8.0\" のように、メジャー番号を固定しよう（今は {version or 'なし'}）"


def test_2_状態ファイルをCloud__Storageに置く():
    b = tf().backend()
    assert "gcs" in b, "backend は \"gcs\" にしよう"
    assert b["gcs"].get("bucket") and b["gcs"].get("prefix"), "backend \"gcs\" に bucket と prefix を書こう"


def test_3_作るものすべてに印を付ける():
    g = tf().providers("google")
    assert g, "provider \"google\" を書こう"
    labels = g[0].get("default_labels") or {}
    assert labels.get("project") == "uitho-cloud", "provider \"google\" の default_labels で、project = \"uitho-cloud\" を付けよう"
    assert g[0].get("region") == "asia-northeast1", "provider \"google\" の region は asia-northeast1（東京）にしよう"


def test_4_IDをファイルに書かない():
    t = tf()
    project = t.providers("google")[0].get("project")
    assert str(project).startswith("${var."), "provider \"google\" の project は、変数（var.project_id）にしよう。プロジェクトのIDをファイルに書かない"
    assert "project_id" in t.variables(), "variable \"project_id\" を書こう"
    assert t.resources("google_pubsub_topic"), "main.tf に、ラベルを確かめる google_pubsub_topic を書こう"
