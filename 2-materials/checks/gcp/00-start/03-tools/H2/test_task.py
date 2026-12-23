"""CG01-START-003-H2 のチェック内容（消し忘れを探すスクリプト）。"""

from helpers import calls, commands, option, read


def cmds():
    return commands("leftovers.sh")


def test_1_印の付いたものを探す():
    found = calls(cmds(), "gcloud", "asset", "search-all-resources")
    assert found, "gcloud asset search-all-resources で、ラベルの付いたものを探そう"
    q = " ".join(option(found[0], "--query"))
    assert "labels.project" in q and "uitho-cloud" in q, "--query=\"labels.project=uitho-cloud\" で、印の付いたものだけにしよう"
    assert option(found[0], "--scope"), "--scope で、練習用のプロジェクトだけを探そう（ほかのプロジェクトを見ない）"


def test_2_IDを書かない():
    import re
    assert not re.search(r"uitho-cloud-[a-z0-9]{4,}", read("leftovers.sh")), "プロジェクトのIDを書かない。環境変数（PROJECT_ID）で渡そう"


def test_3_探すだけで消さない():
    for c in cmds():
        assert not any(w in ("delete", "rm", "destroy", "remove") for w in c[:4]), f"探すスクリプトでは、消すコマンドを使わない：{' '.join(c[:4])}。消すのは、確かめてから自分で"
