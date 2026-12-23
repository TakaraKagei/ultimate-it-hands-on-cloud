"""元のデータセットのアクセスの一覧に、承認済みビューを足す（bq show と bq update で、JSON を書き換える）。

usage: python authorize_views.py PROJECT_ID SOURCE_DATASET VIEW [VIEW ...]
VIEW は dataset.view の形。何回動かしても、同じビューは1回だけ登録する。
"""

import json
import subprocess
import sys
import tempfile

project, source, views = sys.argv[1], sys.argv[2], sys.argv[3:]
ds = json.loads(subprocess.check_output(["bq", "--project_id", project, "show", "--format=json", source]))
access = ds.get("access", [])
for v in views:
    dataset_id, table_id = v.split(".")
    entry = {"view": {"projectId": project, "datasetId": dataset_id, "tableId": table_id}}
    if entry not in access:
        access.append(entry)
with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
    json.dump({"access": access}, f)
subprocess.check_call(["bq", "--project_id", project, "update", "--source", f.name, source])
print(f"{source} に {len(views)} つのビューを承認しました")
