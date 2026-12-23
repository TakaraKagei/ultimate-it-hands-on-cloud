"""演習の動作確認を実行する。

学習者は作業フォルダ（1-workspace）で、次のように実行する:
    python check.py CA01-WEB-002-H1

このスクリプトは「プログラムが正しく動くか」を確かめます。
理解できているかどうかは、Claudeとの答え合わせで確かめましょう。
テストの中身は 2-materials/checks/<章>/<レッスン>/<問題>/ にあります。
"""

import argparse
import importlib.util
import os
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKSPACE = ROOT / "1-workspace"
CHECKS = ROOT / "2-materials" / "checks"


def all_exercises() -> dict[str, Path]:
    """問題ID → テストのフォルダ"""
    found = {}
    for yml in sorted(CHECKS.rglob("exercise.yml")):
        meta = yaml.safe_load(yml.read_text(encoding="utf-8"))
        found[meta["id"]] = yml.parent
    return found


def load_meta(check_dir: Path) -> dict:
    return yaml.safe_load((check_dir / "exercise.yml").read_text(encoding="utf-8"))


def run_tests(check_dir: Path, target: Path, workspace: Path) -> int:
    """テストを1つずつ実行して結果を表示し、失敗した数を返す。"""
    os.environ["UITHO_TARGET"] = str(target)
    os.environ["UITHO_WORKSPACE"] = str(workspace)
    passed = failed = 0
    for test_file in sorted(check_dir.glob("test_*.py")):
        spec = importlib.util.spec_from_file_location(test_file.stem, test_file)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for name in sorted(n for n in dir(module) if n.startswith("test_")):
            # test_1_名前 → 「1 名前」。名前の中の __ は空白にする（例：Google__Cloud → Google Cloud）
            label = name.removeprefix("test_").replace("__", "\0").replace("_", " ", 1).replace("_", "").replace("\0", " ")
            try:
                getattr(module, name)()
            except AssertionError as error:
                failed += 1
                print(f"❌ {label}\n   → {error}")
            except Exception as error:  # ファイルがない、... が残っている、など
                failed += 1
                print(f"❌ {label}\n   → プログラムがエラーで止まりました：{type(error).__name__}: {error}")
            else:
                passed += 1
                print(f"✅ {label}")
    print()
    if failed == 0:
        print(f"合格：{passed}/{passed}。Claudeと答え合わせをしてみよう。")
    else:
        print(f"合格：{passed}/{passed + failed}。❌ のメッセージを読んで、直してからもう一度実行しよう。")
    return failed


def main() -> int:
    parser = argparse.ArgumentParser(description="演習の動作確認")
    parser.add_argument("id", nargs="?", help="問題ID（例：CA01-WEB-002-H1）")
    parser.add_argument("--target", help="（制作用）確かめるフォルダ")
    parser.add_argument("--workspace", help="（制作用）作業フォルダの代わりに使うフォルダ")
    args = parser.parse_args()
    exercises = all_exercises()
    if not args.id or args.id not in exercises:
        if args.id:
            print(f"問題ID「{args.id}」の動作確認は見つかりません。IDを確かめてください。\n")
        print("使い方：python check.py 問題ID　（例：python check.py CA01-WEB-002-H1）\n")
        print("動作確認がある問題：")
        for ex_id, folder in exercises.items():
            print(f"  {ex_id:<20} 1-workspace/{load_meta(folder)['target']}/")
        return 2
    check_dir = exercises[args.id]
    meta = load_meta(check_dir)
    workspace = Path(args.workspace) if args.workspace else WORKSPACE
    target = Path(args.target) if args.target else workspace / meta["target"]
    print(f"{args.id} の動作確認（確かめるフォルダ：{target.relative_to(workspace.parent) if target.is_relative_to(workspace.parent) else target}）\n")
    files = meta.get("files", [])
    missing = [f for f in files if not (target / f).exists()]
    if files and len(missing) == len(files):
        # まだ手を付けていない演習。失敗の一覧は出さずに、始め方だけを案内する
        print("この演習は、まだ始めていないようです（作るファイルが見つかりません）。")
        if meta.get("choose_one"):
            print("やってみるときは、レッスンのページの手順で、次のどれか1つを作ってから実行しましょう：")
        else:
            print("やってみるときは、レッスンのページの手順で、次のファイルを作ってから実行しましょう：")
        for f in missing:
            print(f"  {target / f}")
        print("\nどの演習から始めても大丈夫です。気になるものから選びましょう。")
        return 1
    needs = [n for n in meta.get("needs", []) if not (target / n["file"]).exists()]
    if needs:
        # 前の演習で作るファイルを使う演習。先にそちらを作るよう案内する
        print("この演習は、前の演習で作るファイルを使います。先に次の演習をやってから実行しましょう：")
        for n in needs:
            print(f"  {n['from']} で作る {target / n['file']}")
        return 1
    if meta.get("choose_one"):
        missing = []                 # どれか1つを作ればよい演習（AWSかGoogle Cloudを選ぶなど）
    if missing:
        print("まだ作られていないファイルがあります：")
        for f in missing:
            print(f"  {target / f}")
        print()
    sys.path.insert(0, str(CHECKS))                    # すべての章で使う共通部品（cloudlib.py）
    sys.path.insert(0, str(check_dir.parent.parent))   # 章ごとの共通部品（helpers.py）
    return 1 if run_tests(check_dir, target, workspace) else 0


if __name__ == "__main__":
    sys.exit(main())
