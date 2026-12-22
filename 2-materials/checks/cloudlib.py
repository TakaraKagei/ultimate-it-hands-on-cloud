"""クラウド編の動作確認で使う共通部品（すべての章で使う）。

クラウドには接続しない。学習者の書いたファイル（Terraform・シェルスクリプト・YAML）を読み取って確かめる。
"""

import os
import re
import shlex
import importlib
import sys
from pathlib import Path

import yaml

TARGET = Path(os.environ.get("UITHO_TARGET", "."))
WORKSPACE = Path(os.environ.get("UITHO_WORKSPACE", "."))
PLACEHOLDERS = ("____", "TODO")
SEPARATORS = {"&&", "||", ";", "|"}


# ---------- ファイル ----------

def read(name: str, folder: Path | None = None) -> str:
    path = (folder or TARGET) / name
    assert path.exists(), f"{name} がありません"
    text = path.read_text(encoding="utf-8")
    for p in PLACEHOLDERS:
        assert p not in text, f"{name} に {p} が残っています"
    return text


def load_yaml(name: str, folder: Path | None = None) -> dict:
    try:
        data = yaml.safe_load(read(name, folder))
    except yaml.YAMLError as e:
        raise AssertionError(f"{name} が YAML として読めません（字下げを確かめよう）：{e}") from None
    assert isinstance(data, dict), f"{name} の中身が空か、形が違います"
    return data


# ---------- Terraform ----------

def _clean(value):
    """python-hcl2 の出力から、引用符と __is_block__ の印を取り除く。"""
    if isinstance(value, dict):
        return {_unquote(k): _clean(v) for k, v in value.items() if k != "__is_block__"}
    if isinstance(value, list):
        return [_clean(v) for v in value]
    if isinstance(value, str):
        return _unquote(value)
    return value


def _unquote(s: str) -> str:
    if len(s) >= 2 and s[0] == s[-1] == '"':
        return s[1:-1]
    return s


class Terraform:
    """フォルダの中の .tf をすべて読み、種類ごとに引けるようにする。

    tf.resources("aws_s3_bucket") → {名前: 設定}
    tf.resource("aws_s3_bucket")  → 1つだけのときの設定（なければ AssertionError）
    """

    def __init__(self, folder: Path | None = None):
        import hcl2

        self.folder = folder or TARGET
        files = sorted(self.folder.glob("*.tf"))
        assert files, f"{self.folder.name}/ に .tf のファイルがありません"
        self.blocks: dict[str, list] = {}
        for f in files:
            text = read(f.name, self.folder)
            try:
                data = hcl2.loads(text)
            except Exception as e:  # 書き方の誤り
                raise AssertionError(f"{f.name} を Terraform として読めません（括弧や引用符を確かめよう）：{e}") from None
            for key, items in data.items():
                self.blocks.setdefault(key, []).extend(_clean(items))

    def _two_level(self, key: str, kind: str) -> dict:
        found = {}
        for item in self.blocks.get(key, []):
            for k, names in item.items():
                if k == kind:
                    found.update(names)
        return found

    def resources(self, kind: str) -> dict:
        return self._two_level("resource", kind)

    def data(self, kind: str) -> dict:
        return self._two_level("data", kind)

    def resource(self, kind: str) -> dict:
        found = self.resources(kind)
        assert found, f"resource \"{kind}\" を書こう"
        return next(iter(found.values()))

    def variables(self) -> dict:
        out = {}
        for item in self.blocks.get("variable", []):
            out.update(item)
        return out

    def outputs(self) -> dict:
        out = {}
        for item in self.blocks.get("output", []):
            out.update(item)
        return out

    def providers(self, name: str) -> list[dict]:
        return [cfg for item in self.blocks.get("provider", []) for k, cfg in item.items() if k == name]

    def required_providers(self) -> dict:
        out = {}
        for t in self.blocks.get("terraform", []):
            for rp in t.get("required_providers", []):
                out.update(rp)
        return out

    def backend(self) -> dict:
        for t in self.blocks.get("terraform", []):
            for b in t.get("backend", []):
                return b
        return {}

    def all_resource_types(self) -> list[str]:
        return [k for item in self.blocks.get("resource", []) for k in item]


def ref(value) -> str:
    """"${aws_s3_bucket.site.id}" → "aws_s3_bucket.site.id"。参照でなければそのまま。"""
    if isinstance(value, str):
        m = re.fullmatch(r"\$\{(.+)\}", value.strip())
        if m:
            return m.group(1).strip()
    return value


def block(cfg: dict, name: str) -> dict:
    """設定の中の、1つだけのブロック（例：versioning_configuration）を返す。なければ {}。"""
    items = cfg.get(name) or []
    if isinstance(items, list):
        return items[0] if items else {}
    return items


# ---------- シェルスクリプト ----------

def commands(name: str, folder: Path | None = None) -> list[list[str]]:
    """シェルスクリプトの中のコマンドを、単語のリストにして返す。

    コメントを除き、行末の \\ でつながった行を1行にし、&& || ; | で区切る。
    """
    lines, current = [], ""
    for raw in read(name, folder).splitlines():
        line = raw.strip()
        if not current and (not line or line.startswith("#")):
            continue
        if line.endswith("\\"):
            current += line[:-1] + " "
            continue
        lines.append(current + line)
        current = ""
    result = []
    for line in lines:
        try:
            words = shlex.split(line, comments=True)
        except ValueError as e:
            raise AssertionError(f"{name} の次の行を読み取れません（{e}）：{line}") from None
        cmd = []
        for w in words:
            if w in SEPARATORS:
                if cmd:
                    result.append(cmd)
                cmd = []
            else:
                cmd.append(w.rstrip(";"))
        if cmd:
            result.append(cmd)
    return result


def calls(cmds, *prefix):
    """先頭が prefix で始まるコマンドだけを返す（例：calls(cmds, "aws", "s3api")）。"""
    n = len(prefix)
    return [c for c in cmds if c[:n] == list(prefix)]


def option(cmd, *names):
    """コマンドの中の、オプション names の値のリスト（--x y と --x=y の両方）。"""
    values = []
    for i, w in enumerate(cmd):
        for n in names:
            if w == n and i + 1 < len(cmd):
                values.append(cmd[i + 1])
            elif w.startswith(n + "="):
                values.append(w.split("=", 1)[1])
    return values


def load(name: str, folder: Path | None = None):
    """学習者のフォルダから、モジュール name（例："estimate"）を新しく読み込む。"""
    folder = folder or TARGET
    top = name.split(".")[0]
    for key in [k for k in sys.modules if k == top or k.startswith(top + ".")]:
        del sys.modules[key]
    sys.path.insert(0, str(folder))
    try:
        return importlib.import_module(name)
    except SyntaxError as e:
        raise AssertionError(f"{e.filename} の {e.lineno}行目に、書き方の誤りがあります") from None
    except ModuleNotFoundError as e:
        if e.name == top:
            raise AssertionError(f"{name}.py が見つかりません") from None
        raise
    finally:
        sys.path.remove(str(folder))
