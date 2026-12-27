"""構成図（.drawio）の中身を、AIが読むのと同じように文字で表示する。作業フォルダ（1-workspace）で実行する。

    python diagram.py aws/01-web/01-requirements/architecture.drawio

中身は 2-materials/checks/diagram.py にあります。
"""

import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parents[1] / "2-materials" / "checks" / "diagram.py"), run_name="__main__")
