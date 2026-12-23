"""CG01-CNTR-001-H1 のチェック内容（Dockerfile のレビューと書き直し）。"""

import re

from helpers import read


def lines():
    """継続行（\\）をつなぎ、コメントと空行を除いた命令の並び。"""
    text = re.sub(r"\\\n", " ", read("Dockerfile"))
    return [l.strip() for l in text.splitlines() if l.strip() and not l.strip().startswith("#")]


def instr(name):
    return [l for l in lines() if l.split()[0].upper() == name]


def test_1_ベースイメージを固定する():
    froms = instr("FROM")
    assert froms, "FROM を書こう"
    for f in froms:
        image = f.split()[1]
        if image.lower() in {a.split()[-1].lower() for a in froms if " AS " in a.upper()}:
            continue  # 前の段を参照している
        assert ":latest" not in image and ":" in image, f"{image}：latest やタグなしにしない。バージョンを書こう"
        assert "@sha256:" in image, f"{image}：ダイジェスト（@sha256:...）まで書いて、中身を固定しよう"
        assert "slim" in image or "distroless" in image or "alpine" in image, f"{image}：小さいイメージ（slim など）を選ぼう"


def test_2_秘密をイメージに入れない():
    for l in instr("ENV") + instr("ARG"):
        assert not re.search(r"SECRET|PASSWORD|TOKEN|KEY", l, re.I), f"「{l}」：秘密の値をイメージに入れない（docker history で見える）。動かすときに渡そう"


def test_3_rootで動かさない():
    users = instr("USER")
    assert users, "USER で、root 以外の利用者に切り替えよう"
    assert users[-1].split()[1] not in ("root", "0"), "最後の USER を root 以外にしよう"
    assert any("useradd" in l or "adduser" in l for l in instr("RUN")) or users[-1].split()[1].isdigit(), \
        "利用者を作る（useradd）か、数字の UID を指定しよう"


def test_4_要るものだけを入れる():
    assert len(instr("FROM")) >= 2, "マルチステージビルドにして、ライブラリを入れる段と動かす段を分けよう"
    for l in instr("RUN"):
        assert not re.search(r"\b(vim|curl)\b", l), f"「{l}」：動かすのに要らない道具を入れない"
        if "pip install" in l:
            assert "--no-cache-dir" in l or "PIP_NO_CACHE_DIR" in read("Dockerfile"), "pip のキャッシュを残さない（--no-cache-dir か PIP_NO_CACHE_DIR）"
    for l in instr("COPY"):
        assert not re.match(r"COPY\s+\.\s", l) or "--from" in l, "COPY . で全部をコピーしない。要るファイルだけを指定しよう"
    ignore = read(".dockerignore")
    assert ".git" in ignore and ".env" in ignore, ".dockerignore に .git と .env を書こう"


def test_5_起動のしかた():
    cmd = instr("CMD") + instr("ENTRYPOINT")
    assert cmd, "CMD を書こう"
    assert "[" in cmd[-1], "CMD は exec 形式（[\"python\", \"app.py\"]）で書こう。シェル形式だと SIGTERM がアプリに届かない"
    assert "PYTHONUNBUFFERED" in read("Dockerfile"), "PYTHONUNBUFFERED=1 で、ログをすぐ出そう（バッファにためない）"
