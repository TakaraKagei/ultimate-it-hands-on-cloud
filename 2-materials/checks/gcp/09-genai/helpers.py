"""09章の動作確認で使う共通部品。共通の部品（cloudlib.py）をそのまま使う。"""

import sys
from pathlib import Path

from cloudlib import TARGET, WORKSPACE, Terraform, block, calls, commands, load, load_yaml, option, read, ref  # noqa: F401

TRACK = "gcp"
ANSWERS = Path(__file__).resolve().parents[3] / "answers" / TRACK / "genai"


def use_prior(*lessons):
    """前のレッスンで作ったファイルを読み込めるようにする。

    lessons：("01-requirements", "C?01-GENAI-001") のような組。学習者のフォルダを先に探し、
    なければ模範解答のフォルダを使う（模範解答を確かめるとき）。
    """
    for folder, answer_id in reversed(lessons):
        sys.path.insert(0, str(ANSWERS / answer_id))
    for folder, answer_id in reversed(lessons):
        sys.path.insert(0, str(WORKSPACE / TRACK / "09-genai" / folder))
