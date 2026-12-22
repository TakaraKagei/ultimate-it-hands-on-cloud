"""C01-START-003-H2 のチェック内容（消し忘れを探すスクリプト）。"""

from helpers import calls, commands, option, read


def cmds():
    return commands("leftovers.sh")


def test_1_AWSで印の付いたものを探す():
    found = calls(cmds(), "aws", "resourcegroupstaggingapi", "get-resources")
    assert found, "aws resourcegroupstaggingapi get-resources で、タグの付いたものを探そう"
    f = " ".join(option(found[0], "--tag-filters"))
    assert "Key=project" in f and "uitho-cloud" in f, "--tag-filters Key=project,Values=uitho-cloud で、印の付いたものだけにしよう"
    text = read("leftovers.sh")
    assert "us-east-1" in text, "どのリージョンにも属さないもの（予算・CloudFront など）は us-east-1 に出る。--region us-east-1 でも探そう"
    assert "ap-northeast-1" in text, "ふだん使う東京リージョン（ap-northeast-1）も、--region で明示して探そう"


def test_2_Google__Cloudで印の付いたものを探す():
    found = calls(cmds(), "gcloud", "asset", "search-all-resources")
    assert found, "gcloud asset search-all-resources で、ラベルの付いたものを探そう"
    q = " ".join(option(found[0], "--query"))
    assert "labels.project" in q and "uitho-cloud" in q, "--query=\"labels.project=uitho-cloud\" で、印の付いたものだけにしよう"
    assert option(found[0], "--scope"), "--scope で、練習用のプロジェクトだけを探そう（ほかのプロジェクトを見ない）"


def test_3_探すだけで消さない():
    for c in cmds():
        assert not any(w in ("delete", "rm", "destroy", "remove") for w in c[:4]), f"探すスクリプトでは、消すコマンドを使わない：{' '.join(c[:4])}。消すのは、確かめてから自分で"
