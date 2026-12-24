"""CA01-DR-003-H2 のチェック内容（大阪で戻すための情報を作り、戻したデータと RTO を確かめる）。"""

import json
from datetime import datetime, timedelta, timezone

from helpers import TARGET, load

META = {
    "AllocatedStorage": "20", "AvailabilityZone": "ap-northeast-1c", "DBInstanceClass": "db.t4g.micro",
    "DBInstanceIdentifier": "uitho-iroha-journal", "DBName": "journal",
    "DBSnapshotIdentifier": "awsbackup:job-xxxx", "DBSubnetGroupName": "uitho-iroha-db", "Engine": "postgres",
    "InformationalOnly:EngineVersion": "18.3", "InformationalOnly:vpcId": "vpc-0123", "PubliclyAccessible": "true",
    "VpcSecurityGroupIds": "[\"sg-tokyo\"]", "aws:backup:request-id": "abc",
}


def mod():
    return load("drill", TARGET / "drill")


def test_1_渡せない情報を外す():
    out = mod().restore_metadata(dict(META), "uitho-iroha-drill", "uitho-iroha-dr", ["sg-osaka"])
    for k in ("InformationalOnly:EngineVersion", "InformationalOnly:vpcId", "aws:backup:request-id",
              "DBSnapshotIdentifier", "DBName", "AvailabilityZone"):
        assert k not in out, f"{k} は、戻すときに渡すと失敗する"
    assert out["Engine"] == "postgres" and out["DBInstanceClass"] == "db.t4g.micro", "ほかの情報は、そのまま使う"


def test_2_大阪のものに替える():
    out = mod().restore_metadata(dict(META), "uitho-iroha-drill", "uitho-iroha-dr", ["sg-osaka"])
    assert out["DBInstanceIdentifier"] == "uitho-iroha-drill" and out["DBSubnetGroupName"] == "uitho-iroha-dr"
    assert json.loads(out["VpcSecurityGroupIds"]) == ["sg-osaka"], "セキュリティグループは、JSON の文字列で渡す"


def test_3_データを比べる():
    m = mod()
    exp = {"rows": 2000, "sha256_16": "abc", "last_created_at": "x"}
    assert m.compare(exp, {"rows": 2000, "sha256_16": "abc", "last_created_at": "y"}) == [], "行数とハッシュが同じなら OK"
    assert m.compare(exp, {"rows": 1999, "sha256_16": "def"}) == ["rows", "sha256_16"], "違う項目の名前を返す"


def test_4_RTOを測る():
    t0 = datetime(2027, 11, 20, 1, 0, tzinfo=timezone.utc)
    marks = [("start", t0), ("restored", t0 + timedelta(minutes=12)), ("verified", t0 + timedelta(minutes=21, seconds=30))]
    assert mod().timeline(marks) == [("start", 0.0), ("restored", 12.0), ("verified", 21.5)], "始まりからの分（小数1桁）"
