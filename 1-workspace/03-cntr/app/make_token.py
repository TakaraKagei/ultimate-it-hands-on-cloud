"""動作確認用：今日の QR コードの token を作る。

    QR_SECRET=... python make_token.py M0001
"""
import os
import sys
from datetime import datetime, timedelta, timezone

from app import expected_token

day = datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d")
print(expected_token(os.environ["QR_SECRET"].encode(), sys.argv[1], day))
