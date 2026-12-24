"""CG01-DR-003-H1 のチェック内容（大阪で戻す訓練の決めごと）。"""

from helpers import load_yaml


def cfg():
    return load_yaml("drill/drill.yml")


def test_1_大阪へ戻す():
    c = cfg()
    assert c["region"] == "asia-northeast2", "東京が使えない前提。戻す先は大阪（asia-northeast2）"
    assert c["backup_location"] == "asia-northeast2", "大阪に置いたバックアップから戻す"


def test_2_別のインスタンスに戻す():
    c = cfg()
    assert c["target_instance"] != c["source_instance"], "元のインスタンスを上書きしない。新しいインスタンスに戻す"
    assert c["target_instance"].startswith("uitho-"), "名前の頭は uitho-"


def test_3_つなぎ方():
    c = cfg()
    assert c["ssl_mode"] == "ENCRYPTED_ONLY", "戻した DB も、暗号化した接続だけを受け付ける"
    assert c["tier"] == "db-f1-micro", "訓練は小さい形で"


def test_4_目標と片付け():
    c = cfg()
    assert 0 < c["rto_goal_minutes"] <= 40, "手順書の DB の分（40分）を目標にする"
    assert c["delete_after"] is True and c.get("expected"), "比べる要約を決め、終わったら消す"
