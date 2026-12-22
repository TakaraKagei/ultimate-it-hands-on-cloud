"""演習の動作確認（2-materials/checks/）を検査するスクリプト。

モード:
  （指定なし） 制作者向け。すべての演習について、
               - 作業フォルダに模範解答を置くと、動作確認に合格する
               - 作業フォルダが最初の状態（学習者がまだ何も作っていない）なら、不合格になる
               を、作業フォルダのコピーを使って確かめる。
  --changed BASE_REF
               学習者向け。BASE_REF から変更された作業フォルダの演習だけ、動作確認に合格するかを確かめる。

使い方:
    python 2-materials/tools/check_exercises.py
    python 2-materials/tools/check_exercises.py --changed origin/main
"""

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKSPACE = ROOT / "1-workspace"
RUNNER = ROOT / "2-materials" / "tools" / "runner.py"
IGNORE = shutil.ignore_patterns("__pycache__", ".pytest_cache", "progress", "*.db", ".DS_Store")


def exercises() -> list[dict]:
    return [yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "2-materials" / "checks").rglob("exercise.yml"))]


def run(ex_id: str, workspace: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(RUNNER), ex_id, "--workspace", str(workspace)],
                          capture_output=True, text=True, cwd=workspace, timeout=600)


def pristine_copy(tmp: Path) -> Path:
    """作業フォルダを、学習者がまだ何も作っていない状態でコピーする（Gitで管理しているファイルだけ）。"""
    ws = tmp / "1-workspace"
    tracked = subprocess.run(["git", "ls-files", "1-workspace"], capture_output=True, text=True, cwd=ROOT, check=True).stdout.split()
    for name in tracked:
        src = ROOT / name
        if src.exists():
            dst = tmp / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    ws.mkdir(exist_ok=True)
    return ws


def copy_solution_files(meta: dict, ws: Path, names: list[str]) -> None:
    for name in names:
        src = ROOT / meta["solution"] / name
        dst = ws / meta["target"] / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def standalone_failures(meta: dict) -> list[str]:
    """ほかの演習をしていなくても（files と needs のファイルだけで）合格できるかを確かめる。

    つまみ食いで、この演習だけをやった学習者と同じ状態を作って試す。
    choose_one の演習は、選べるファイルを1つずつ試す。
    """
    files = meta.get("files")
    if not files:
        return []
    needs = [n["file"] for n in meta.get("needs", [])]
    options = [[f] for f in files] if meta.get("choose_one") else [files]
    problems = []
    for option in options:
        with tempfile.TemporaryDirectory() as t:
            ws = pristine_copy(Path(t))
            copy_solution_files(meta, ws, option + needs)
            result = run(meta["id"], ws)
            if result.returncode != 0:
                problems.append(f"{', '.join(option)} だけでは合格しません（needs に足りないファイルがないか）\n   "
                                + result.stdout[-500:].replace("\n", "\n   "))
    return problems


def author_mode() -> int:
    failures = 0
    ids = {m["id"] for m in exercises()}
    for meta in exercises():
        with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2:
            ws = pristine_copy(Path(t1))
            shutil.copytree(ROOT / meta["solution"], ws / meta["target"], dirs_exist_ok=True, ignore=IGNORE)
            ok_solution = run(meta["id"], ws)
            ok_empty_fails = run(meta["id"], pristine_copy(Path(t2))).returncode != 0
        standalone = standalone_failures(meta) if ok_solution.returncode == 0 else []
        bad_needs = [n["from"] for n in meta.get("needs", []) if n["from"] not in ids]
        if ok_solution.returncode == 0 and ok_empty_fails and not standalone and not bad_needs:
            print(f"✅ {meta['id']}（1-workspace/{meta['target']}）")
        else:
            failures += 1
            if ok_solution.returncode != 0:
                print(f"❌ {meta['id']}: 模範解答 {meta['solution']} が動作確認に合格しません")
                print("   " + ok_solution.stdout[-800:].replace("\n", "\n   "))
            if not ok_empty_fails:
                print(f"❌ {meta['id']}: 何も作っていない状態で、動作確認に合格してしまいます")
            for problem in standalone:
                print(f"❌ {meta['id']}: {problem}")
            if bad_needs:
                print(f"❌ {meta['id']}: needs の from に、ない問題IDがあります：{bad_needs}")
    return 1 if failures else 0


def learner_mode(base: str) -> int:
    changed = subprocess.run(["git", "diff", "--name-only", f"{base}...HEAD"],
                             capture_output=True, text=True, check=True, cwd=ROOT).stdout.split()
    def touched(m: dict) -> bool:
        # 学習者が作るファイル（files）が決まっていれば、そのファイルが変わったときだけ確かめる。
        # 決まっていなければ（置いてあるファイルを直す演習）、フォルダの中が変わったときに確かめる。
        prefix = f"1-workspace/{m['target']}/"
        if m.get("files"):
            return any(prefix + f in changed for f in m["files"])
        return any(name.startswith(prefix) for name in changed)

    targets = [m for m in exercises() if touched(m)]
    if not targets:
        print("変更された演習はありません。")
        return 0
    failures = 0
    for meta in targets:
        result = run(meta["id"], WORKSPACE)
        print(f"===== {meta['id']} =====")
        print(result.stdout)
        failures += result.returncode != 0
    return 1 if failures else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--changed", metavar="BASE_REF")
    args = parser.parse_args()
    sys.exit(learner_mode(args.changed) if args.changed else author_mode())
