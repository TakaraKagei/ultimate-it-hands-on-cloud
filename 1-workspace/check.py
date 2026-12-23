"""演習の動作確認。作業フォルダ（1-workspace）で実行する。

    python check.py CA01-WEB-002-H1

中身は 2-materials/tools/runner.py にあります。
"""

import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parents[1] / "2-materials" / "tools" / "runner.py"), run_name="__main__")
