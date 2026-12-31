"""新しいPythonの書き方を、説明する前に使っていないかを確かめる。

学習者が書く・読むコード（レッスンの ```python のブロックと、演習の模範解答の .py）に出てくる
構文・関数・メソッド・import を、レッスンの順に調べます。

- 構文・演算子・組み込み関数・文字列やリストなどのメソッドは、そのレッスンか、それより前のレッスンの
  「小さく試そう」の例（```pycon のブロック。>>> で始まる行）に、一度は出てきていなければなりません。
- ライブラリの関数・メソッドと import は、「小さく試そう」の例か、本文の説明（表や文の中の `名前`）の
  どちらかに、使う前に出てきていなければなりません（サーバーやクラウドの中でしか動かせないものがあるため）。

    python 2-materials/tools/check_intro.py            # 検査する（問題があれば終了コード 1）
    python 2-materials/tools/check_intro.py --list     # レッスンごとに、初めて試す書き方を一覧にする

「小さく試そう」の例は、使う前に、その書き方だけを短く動かして結果を見るためのものです。
例を置くときは、何をする書き方なのかを、例のすぐ前の文で説明します。

一般形（その書き方の決まった形）も、初めて試す例より前に示します。
- 文の形（if・for・def など）：```python title="一般形" のブロックに、置きかえる所を日本語で書いた形を置く
    例： for 変数 in くり返すもの:
- 演算子・値の書き方・関数・メソッド：一般形のブロックか、本文の `...` に日本語の置き場所を入れた形を書く
    例： `値 + 値`、`リスト[番号]`、`文字列.split(区切り)`
"""

import argparse
import ast
import builtins
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
COURSE = "aws gcp"   # 中級では "intermediate"、クラウド編では "aws gcp"、上級では "advanced"（このファイルは、どのコースでもこの1行だけが違う）
# 前のコースで、すでに試した書き方・説明した名前・示した一般形（*_known.json）。前のコースの --dump-known で作る。
# 初級にはない。中級には beginner_known.json、クラウド編には intermediate_known.json（初級の分も入っている）を置く
KNOWN = sorted(Path(__file__).resolve().parent.glob("*_known.json"))
CHECKS = ROOT / "2-materials" / "checks"
BUILTIN_NAMES = set(dir(builtins))
# 対話モードで、必ず小さく試してから使うメソッド（組み込みの型のもの）
CORE_METHODS = {m for t in (str, bytes, list, dict, set, tuple, int, float) for m in dir(t) if not m.startswith("_")}

SYNTAX = {
    "While": "while（条件が成り立つあいだくり返す）", "For": "for（くり返し）", "If": "if（条件分岐）",
    "With": "with（使い終わったら自動で片付ける）", "Try": "try / except（エラーを受け止める）",
    "ClassDef": "class（クラスを作る）", "FunctionDef": "def（関数を作る）", "Return": "return（関数から値を返す）",
    "Lambda": "lambda（名前のない小さな関数）", "Global": "global", "Assert": "assert（成り立つはずのことを確かめる）",
    "Raise": "raise（エラーを起こす）", "ListComp": "リスト内包表記 [x for x in ...]",
    "DictComp": "辞書内包表記 {k: v for ...}", "SetComp": "集合の内包表記 {x for x in ...}",
    "GeneratorExp": "ジェネレーター式 (x for x in ...)", "IfExp": "条件式（A if 条件 else B）",
    "Yield": "yield", "NamedExpr": "代入式（:=）", "Break": "break（くり返しを抜ける）",
    "Continue": "continue（次のくり返しへ進む）", "AugAssign": "+= などの計算して入れ直す書き方",
    "Delete": "del（消す）", "Starred": "*（まとめて広げる）", "Slice": "スライス [a:b]",
    "Set": "集合 {a, b}", "Tuple": "タプル (a, b)", "Dict": "辞書 {キー: 値}", "List": "リスト [a, b]",
    "JoinedStr": "f文字列 f\"...{値}...\"", "Match": "match（パターンで分ける）", "Subscript": "添え字 [番号] [キー]",
}
OPS = {"Add": "+", "Sub": "-", "Mult": "*", "MatMult": "@（行列の積）", "Div": "/", "FloorDiv": "//", "Mod": "%", "Pow": "**",
       "LShift": "<<", "RShift": ">>", "BitAnd": "&（ビットのAND）", "BitOr": "|（ビットのOR）", "BitXor": "^",
       "Eq": "==", "NotEq": "!=", "Lt": "<", "LtE": "<=", "Gt": ">", "GtE": ">=", "In": "in", "NotIn": "not in",
       "Is": "is", "IsNot": "is not", "And": "and", "Or": "or", "Not": "not"}



# 一般形のブロック（```python title="一般形"）でしか示せない、文の形
FORM_BLOCK = {
    "if（条件分岐）": r"^\s*if .+:", "for（くり返し）": r"^\s*for .+ in .+:",
    "while（条件が成り立つあいだくり返す）": r"^\s*while .+:", "def（関数を作る）": r"^\s*def .+\(.*\).*:",
    "return（関数から値を返す）": r"^\s*return\b", "with（使い終わったら自動で片付ける）": r"^\s*with .+:",
    "try / except（エラーを受け止める）": r"^\s*except\b", "class（クラスを作る）": r"^\s*class .+:",
    "lambda（名前のない小さな関数）": r"lambda .*:", "raise（エラーを起こす）": r"^\s*raise\b",
    "assert（成り立つはずのことを確かめる）": r"^\s*assert\b", "break（くり返しを抜ける）": r"^\s*break\b",
    "continue（次のくり返しへ進む）": r"^\s*continue\b", "del（消す）": r"^\s*del\b",
    "リスト内包表記 [x for x in ...]": r"\[.+ for .+ in .+\]", "辞書内包表記 {k: v for ...}": r"\{.+:.+ for .+ in .+\}",
    "集合の内包表記 {x for x in ...}": r"\{[^:]+ for .+ in .+\}", "ジェネレーター式 (x for x in ...)": r"\(.+ for .+ in .+\)",
    "条件式（A if 条件 else B）": r".+ if .+ else .+", "デコレーター（@）": r"^\s*@",
    "クラスの継承（class A(B)）": r"^\s*class .+\(.+\):", 'if __name__ == "__main__":': r'__name__ == "__main__"',
    "global": r"^\s*global\b", "yield": r"\byield\b", "match（パターンで分ける）": r"^\s*match .+:",
    "代入式（:=）": r":=", "docstring（関数の説明の文字列）": r'"""', "引数の初期値（def f(x=1)）": r"def .+\(.*=.*\)",
    "型ヒント（x: int、-> str）": r"def .+\(.*:.*\)|->", "*args / **kwargs": r"def .+\(.*\*",
}
# 一般形のブロックか、本文の `...`（日本語の置き場所を入れたもの）で示せる形
FORM_SPAN = {
    "f文字列 f\"...{値}...\"": r'f"[^"]*\{', "f文字列の書式指定 {値:書式}": r"\{[^}]*:[^}]*\}",
    "スライス [a:b]": r"\[[^\]]*:[^\]]*\]", "集合 {a, b}": r"\{[^:}]*,[^:}]*\}", "タプル (a, b)": r"\(.*,.*\)",
    "辞書 {キー: 値}": r"\{.+:.+\}", "リスト [a, b]": r"\[.*\]", "添え字 [番号] [キー]": r"\S\[[^\]:]+\]",
    "+= などの計算して入れ直す書き方": r"[-+*/]=", "比較をつなげる（a < b < c）": r"<=? .+ <=?",
    "複数の変数に分けて入れる（a, b = ...）": r"\S+, *\S+ *=[^=]|for \S+, *\S+ in",
    "キーワード引数（f(x=1)）": r"\(.*\S=[^=]", "*（まとめて広げる）": r"\*", "バイト列 b\"...\"": r'b"',
    "Set": "",
}
OP_FORM = {"演算子 " + v: r"(^|\S )" + re.escape(v.split("（")[0]) + r" \S" for v in OPS.values()}
OP_FORM["演算子 not"] = r"\bnot \S"
FORM_SPAN.update(OP_FORM)
FORM_SPAN.pop("Set")
HAS_JA = re.compile(r"[^\x00-\x7f]")


def form_blocks(text: str) -> list[tuple[int, str]]:
    """一般形のブロック（位置, 中身）"""
    return [(m.start(), m.group(2)) for m in
            re.finditer(r'^([ \t]*)```\w*[^\n]*title="一般形"[^\n]*\n(.*?)^\1```', text, re.S | re.M)]


def prose_spans(text: str) -> list[tuple[int, str]]:
    """コードのブロックの外の `...`（位置, 中身）"""
    out = []
    blocks = [(m.start(), m.end()) for m in re.finditer(r"^```.*?^```", text, re.S | re.M)]
    for m in re.finditer(r"`([^`\n]+)`", text):
        if not any(s <= m.start() < e for s, e in blocks):
            out.append((m.start(), m.group(1)))
    return out


def shows_form(name: str, blocks: list[str], spans: list[str]) -> bool:
    """name の一般形が、ブロックか本文に示されているか。"""
    if name in FORM_BLOCK:
        pat = re.compile(FORM_BLOCK[name], re.M)
        return any(pat.search(b) and HAS_JA.search(b) for b in blocks)
    if name in FORM_SPAN:
        pat = re.compile(FORM_SPAN[name], re.M)
        return any(pat.search(s) and HAS_JA.search(s) for s in blocks + spans)
    if name.startswith("import ") or name.startswith("from "):
        kw = "import" if name.startswith("import ") else "from"
        pat = re.compile(r"(^|\s)" + kw + r" \S")
        return any(pat.search(s) and HAS_JA.search(s) for s in blocks + spans)
    if name.endswith("()"):
        bare = name[1:-2] if name.startswith(".") else name[:-2]
        pat = re.compile(r"(^|[^A-Za-z0-9_])" + re.escape(bare) + r"\(")
        for s in blocks + spans:
            for line in s.splitlines():
                if pat.search(line) and (HAS_JA.search(line) or line.rstrip().endswith(bare + "()")):
                    return True
        return False
    return True



# ターミナルのコマンド：2語目までを1つのコマンドとして扱うもの（git commit など）
TWO_WORDS = {"git", "docker", "pip", "npm", "npx", "kubectl", "gh", "aws", "gcloud", "terraform", "brew", "apt",
             "uv", "zensical", "systemctl", "kind", "helm", "az", "wsl", "ollama", "claude", "minikube", "kubeadm"}
SHELL_WORDS = {"then", "fi", "do", "done", "else", "elif", "if", "for", "while", "case", "esac", "in", "{", "}", "(", ")"}


def shell_commands(block: str, console: bool = False) -> list[str]:
    """bash のブロックから、コマンドの名前（git commit なら2語）を順に取り出す。

    console のブロックでは、$ で始まる行だけがコマンド（ほかは出力や、terraform console などへの入力）。
    <<EOF のようなヒアドキュメントの中身は、コマンドではない。
    """
    out: list[str] = []
    cont = False
    quote = ""
    heredoc = ""
    for line in block.splitlines():
        s = line.strip()
        if heredoc:   # ヒアドキュメントの中
            if s == heredoc:
                heredoc = ""
            continue
        if console and not cont and not quote:
            if not s.startswith("$ "):
                continue
            s = s[2:]
        m = re.search(r"<<-?\s*['\"]?([A-Za-z_]+)['\"]?", s)
        if m:
            heredoc = m.group(1)
        if quote:   # 前の行から続く、引用符の中
            if s.count(quote) % 2 == 1:
                quote = ""
            continue
        was_cont, cont = cont, s.endswith("\\")
        if was_cont or not s or s.startswith("#"):
            continue
        for q in ("'", '"'):
            if s.count(q) % 2 == 1:
                quote = q
        s = re.sub(r"'[^']*'|\"[^\"]*\"", "''", s)   # 引用符の中の | や ; は、区切りではない
        for part in re.split(r"\s*(?:&&|\|\||\||;|\$\()\s*", s):
            w = part.split()
            while w and (re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", w[0]) or w[0] in ("sudo", "time", "!")):
                w = w[1:]
            if not w or w[0] in SHELL_WORDS or w[0].startswith("-") or not re.match(r"^[A-Za-z0-9._/~-]+$", w[0]):
                continue
            if "/" in w[0] and not w[0].startswith(("./", "/")):
                w[0] = w[0].rsplit("/", 1)[1]   # .venv/bin/pip のような場所のパスは、最後の名前（pip）で見る
            if w[0].startswith("./") or w[0].startswith("/"):
                out.append(w[0][:2] if w[0].startswith("./") else "/")   # ファイルのパスで実行する
            elif w[0] in TWO_WORDS and len(w) > 1 and re.match(r"^[a-z][a-z0-9-]*$", w[1]):
                out.append(w[0] + " " + w[1])
            else:
                out.append(w[0])
    return out


def shows_command(cmd: str, texts: list[str]) -> bool:
    """コマンドの一般形（日本語の置き場所を入れた形。`mkdir フォルダ名` など）が示されているか。"""
    for s in texts:
        for full in s.splitlines():
            if not HAS_JA.search(full):   # 日本語の置き場所か、説明のコメントがある行だけを一般形と数える
                continue
            for line in re.split(r"\s*(?:\||&&|\|\|)\s*", full.strip()):   # | の後ろのコマンドも見る
                line = re.sub(r"^sudo\s+", "", line)
                starts = line.startswith(cmd) if cmd in ("./", "/") else (line.startswith(cmd + " ") or line == cmd)
                if starts:
                    return True
    return False



# SQL のキーワード（長いものから先に探す）
SQL_WORDS = ["EXPLAIN QUERY PLAN", "CREATE TABLE", "CREATE INDEX", "DROP TABLE", "INSERT INTO", "DELETE FROM",
             "PRIMARY KEY", "NOT NULL", "IF NOT EXISTS", "ORDER BY", "GROUP BY", "SELECT", "UPDATE", "JOIN",
             "WHERE", "VALUES", "COUNT", "SUM", "AVG", "MAX", "MIN", "LIMIT", "LIKE", "DISTINCT", "HAVING",
             "BEGIN", "COMMIT", "ROLLBACK", "REFERENCES", "AUTOINCREMENT", "CHECK", "DEFAULT", "COALESCE",
             "IF EXISTS"]
SQL_RE = re.compile(r"(?<![A-Za-z_])(" + "|".join(re.escape(w) for w in SQL_WORDS) + r")(?![A-Za-z_])")


def sql_texts(text: str) -> list[tuple[int, str]]:
    """SQL の書かれている所（位置, 中身）：sql のブロックと、Python の文字列の中。"""
    out = []
    for m in re.finditer(r"^```(sql|python|pycon)([^\n]*)\n(.*?)^```", text, re.S | re.M):
        if 'title="一般形"' in m.group(2):
            continue
        body = m.group(3)
        if m.group(1) == "sql":
            body = re.sub(r"--[^\n]*", "", body)
        else:
            body = " ".join(re.findall(r"(\"\"\"[\s\S]*?\"\"\"|\"[^\"\n]*\"|'[^'\n]*')", body))
        out.append((m.start(), body))
    return out


def shows_sql(word: str, texts: list[str]) -> bool:
    """SQL のキーワードの一般形（日本語の置き場所を入れた行）が示されているか。"""
    pat = re.compile(r"(?<![A-Za-z_])" + re.escape(word) + r"(?![A-Za-z_])")
    return any(pat.search(line) and HAS_JA.search(line) for s in texts for line in s.splitlines())


def features(src: str) -> set[str]:
    """Python のソースから、使っている書き方の名前を集める。"""
    tree = ast.parse(src)
    out: set[str] = set()
    for n in ast.walk(tree):
        t = type(n).__name__
        if t in SYNTAX:
            out.add(SYNTAX[t])
        if t == "FormattedValue" and n.format_spec is not None:
            out.add("f文字列の書式指定 {値:書式}")
        if t == "Compare":
            if len(n.ops) > 1:
                out.add("比較をつなげる（a < b < c）")
            out.update("演算子 " + OPS[type(o).__name__] for o in n.ops)
        if t == "BinOp":
            out.add("演算子 " + OPS[type(n.op).__name__])
        if t == "BoolOp":
            out.add("演算子 " + OPS[type(n.op).__name__])
        if t == "UnaryOp" and isinstance(n.op, ast.Not):
            out.add("演算子 not")
        if t in ("FunctionDef", "ClassDef") and n.decorator_list:
            out.add("デコレーター（@）")
        if t == "FunctionDef":
            if n.args.defaults or any(d is not None for d in n.args.kw_defaults):
                out.add("引数の初期値（def f(x=1)）")
            if n.args.vararg or n.args.kwarg:
                out.add("*args / **kwargs")
            if n.returns or any(a.annotation for a in n.args.args + n.args.kwonlyargs):
                out.add("型ヒント（x: int、-> str）")
            if ast.get_docstring(n):
                out.add("docstring（関数の説明の文字列）")
        if t == "ClassDef" and n.bases:
            out.add("クラスの継承（class A(B)）")
        if t == "Import":
            out.update("import " + a.name for a in n.names)
        if t == "ImportFrom":
            out.add(f"from {n.module} import")
        if t == "Assign" and any(isinstance(x, ast.Tuple) for x in n.targets):
            out.add("複数の変数に分けて入れる（a, b = ...）")
        if t == "For" and isinstance(n.target, ast.Tuple):
            out.add("複数の変数に分けて入れる（a, b = ...）")
        if t == "Call":
            f = n.func
            if isinstance(f, ast.Name) and f.id in BUILTIN_NAMES:
                out.add(f.id + "()")
            if isinstance(f, ast.Attribute):
                out.add("." + f.attr + "()")
            if n.keywords:
                out.add("キーワード引数（f(x=1)）")
        if t == "If" and isinstance(n.test, ast.Compare) and isinstance(n.test.left, ast.Name) \
                and n.test.left.id == "__name__":
            out.add('if __name__ == "__main__":')
        if t == "Constant" and isinstance(n.value, bytes):
            out.add("バイト列 b\"...\"")
    # 同じコードの中で自分で作った関数・メソッド（def count(self) など）は、説明のいらない名前
    own = {"." + n.name + "()" for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    return out - own


def must_try(name: str) -> bool:
    """対話モードで試す必要があるもの（True）か、本文の説明でもよいもの（False）か。"""
    if name.startswith("import ") or name.startswith("from "):
        return False
    if name.startswith(".") and name.endswith("()"):
        return name[1:-2] in CORE_METHODS
    return True


def explained_names(prose: str) -> set[str]:
    """本文（コードのブロックの外）の `...` に出てくる名前。"""
    names: set[str] = set()
    for code in re.findall(r"`([^`\n]+)`", prose):
        for n in re.findall(r"[A-Za-z_][A-Za-z0-9_.]*", code):
            names.add(n)
            if n.endswith(".py"):
                names.add(n.rsplit("/", 1)[-1][:-3])   # `engines.py` と書けば、import engines の説明になる
    return names


def is_explained(name: str, names: set[str]) -> bool:
    if name.startswith(".") and name.endswith("()"):
        bare = name[1:-2]
        return bare in names or any(n.endswith("." + bare) for n in names)
    if name.startswith("import "):
        return name[7:] in names
    if name.startswith("from "):
        return name.split()[1] in names
    return False


def pycon_source(block: str) -> str:
    """>>> と ... で始まる行だけを取り出して、Python のソースにする。"""
    lines = []
    for line in block.splitlines():
        if line.startswith(">>> ") or line == ">>>":
            lines.append(line[4:])
        elif line.startswith("... ") or line == "...":
            lines.append(line[4:])
    return "\n".join(lines)


def lesson_files(lessons: Path) -> list[Path]:
    return sorted(lessons.glob("[0-9][0-9]-*/[0-9][0-9]-*.md"))


def solutions() -> dict[str, list[Path]]:
    """レッスンID → 演習の模範解答（.py）"""
    found: dict[str, list[Path]] = {}
    for yml in CHECKS.rglob("exercise.yml"):
        meta = yaml.safe_load(yml.read_text(encoding="utf-8"))
        for name in meta.get("files") or []:
            if name.endswith(".py"):
                found.setdefault(meta["lesson"], []).append(ROOT / meta["solution"] / name)
    return found


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true", help="レッスンごとに、初めて試す書き方を一覧にする")
    ap.add_argument("--dump-known", metavar="JSON", help="このコースで試した書き方と説明した名前を、JSON に書き出す（次のコースの検査で使う）")
    args = ap.parse_args()
    # クラウド編の aws と gcp のように、コースが分かれているときは、それぞれを別々に、前のコースの続きとして調べる
    results = [check_course(name, args) for name in COURSE.split()]
    if args.list:
        return 0
    if any(results):
        return 1
    print("✅ 新しい書き方は、どれも一般形を示し、使う前に小さく試しています")
    return 0


def check_course(course: str, args: argparse.Namespace) -> int:
    lessons = ROOT / "2-materials" / "lessons" / course
    sols = solutions()
    tried: dict[str, str] = {}   # 書き方 → 初めて小さく試したレッスン
    names: set[str] = set()      # これまでの本文の説明に出てきた名前
    problems: list[str] = []
    no_form: list[str] = []      # 一般形を示す前に試している書き方
    seen_blocks: list[str] = []  # これまでのレッスンの一般形のブロック
    seen_spans: list[str] = []   # これまでのレッスンの本文の `...`
    for path in KNOWN:
        import json
        known = json.loads(path.read_text(encoding="utf-8"))
        tried.update({name: "前のコース" for name in known["tried"]})
        names |= set(known["names"])
        seen_blocks += known.get("forms", [])
    cmd_seen: set[str] = set()   # これまでに出てきたコマンド
    sql_seen: set[str] = set()   # これまでに出てきた SQL のキーワード
    no_sql_form: list[str] = []  # 一般形を示す前に使っている SQL のキーワード
    no_cmd_form: list[str] = []  # 一般形を示す前に使っているコマンド
    for page in lesson_files(lessons):
        text = page.read_text(encoding="utf-8")
        lid = re.search(r"^id: (\S+)", text, re.M).group(1)
        rel = page.relative_to(lessons.parent)
        new_here: set[str] = set()
        here_blocks, here_spans = form_blocks(text), prose_spans(text)
        for m in re.finditer(r"^```pycon[^\n]*\n(.*?)^```", text, re.S | re.M):
            try:
                found = features(pycon_source(m.group(1)))
            except SyntaxError as e:
                problems.append(f"{rel}：「小さく試そう」の例が Python として読めません（{e.msg}、{e.lineno}行目）")
                continue
            blocks = seen_blocks + [b for p, b in here_blocks if p < m.start()]
            spans = seen_spans + [s for p, s in here_spans if p < m.start()]
            for name in sorted(found - tried.keys()):
                tried[name] = lid
                new_here.add(name)
                if not shows_form(name, blocks, spans):
                    line = text.count("\n", 0, m.start()) + 1
                    no_form.append(f"{rel}:{line}（{lid}）：{name}")
        for pos, body in sql_texts(text):
            texts = seen_blocks + seen_spans + [s for p, s in here_blocks + here_spans if p < pos]
            for w in SQL_RE.findall(body):
                if w in sql_seen:
                    continue
                sql_seen.add(w)
                if not shows_sql(w, texts):
                    line = text.count("\n", 0, pos) + 1
                    no_sql_form.append(f"{rel}:{line}（{lid}）：{w}")
        for m in re.finditer(r"^([ \t]*)```(?:bash|sh|console)([^\n]*)\n(.*?)^\1```", text, re.S | re.M):
            if 'title="一般形"' in m.group(2):
                continue
            texts = seen_blocks + seen_spans + [s for p, s in here_blocks + here_spans if p < m.start()]
            for cmd in shell_commands(m.group(3), console=m.group(0).lstrip().startswith("```console")):
                if cmd in cmd_seen:
                    continue
                cmd_seen.add(cmd)
                if not shows_command(cmd, texts):
                    line = text.count("\n", 0, m.start()) + 1
                    no_cmd_form.append(f"{rel}:{line}（{lid}）：{cmd}")
        seen_blocks += [b for _, b in here_blocks]
        seen_spans += [s for _, s in here_spans]
        names |= explained_names(re.sub(r"^```.*?^```", "", text, flags=re.S | re.M))
        used: dict[str, str] = {}
        for i, block in enumerate(re.findall(r"^```python(?![^\n]*title=\"一般形\")[^\n]*\n(.*?)^```", text, re.S | re.M), 1):
            try:
                for name in features(block):
                    used.setdefault(name, f"本文の {i} 番目の python のブロック")
            except SyntaxError:
                pass   # 一部だけを抜き出した例は読めないことがある。模範解答の .py で確かめる
        for sol in sols.get(lid, []):
            if sol.exists():
                for name in features(sol.read_text(encoding="utf-8")):
                    used.setdefault(name, f"模範解答 {sol.relative_to(ROOT)}")
        for name, where in sorted(used.items()):
            if name in tried or (not must_try(name) and is_explained(name, names)):
                continue
            if must_try(name):
                problems.append(f"{rel}（{lid}）：{name} を、小さく試す前に使っています（{where}）")
            else:
                problems.append(f"{rel}（{lid}）：{name} を、説明する前に使っています（{where}）")
        if args.list and new_here:
            print(f"{rel}（{lid}）\n    " + "、".join(sorted(new_here)))
    if args.dump_known:
        import json
        forms = sorted(set(seen_blocks) | {s for s in seen_spans if HAS_JA.search(s)})   # 示した一般形
        Path(args.dump_known).write_text(json.dumps({"tried": sorted(tried), "names": sorted(names), "forms": forms},
                                                    ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if args.list:
        return 0
    if no_form:
        problems.append("一般形を示す前に、次の書き方を試しています。例の前に ```python title=\"一般形\" のブロック"
                        "（演算子・関数なら、本文の `値 + 値` `文字列.split(区切り)` のような形でもよい）を置こう")
        problems += ["  " + x for x in no_form]
    if no_sql_form:
        problems.append("一般形を示す前に、次の SQL のキーワードを使っています。前に ```sql title=\"一般形\" のブロック"
                        "（または本文の `SELECT 列名 FROM 表名` のような形）を置こう")
        problems += ["  " + x for x in no_sql_form]
    if no_cmd_form:
        problems.append("一般形を示す前に、次のコマンドを使っています。前に ```bash title=\"一般形\" のブロック"
                        "（または本文の `mkdir フォルダ名` のような形）を置こう")
        problems += ["  " + x for x in no_cmd_form]
    if problems:
        print("説明する前に使っている書き方があります。使う前のところに「小さく試そう」の例（```pycon）を置き、何をする書き方かを説明しよう。\n")
        print("\n".join("- " + p for p in problems))
        print(f"\n合計 {len(problems)} 件（{course}）")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
