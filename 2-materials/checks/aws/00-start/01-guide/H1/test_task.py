"""CA01-START-001-H1 のチェック内容（キックオフのメモの要件を、種類ごとに分ける）。"""

from helpers import load_yaml

ALL = {f"R{i}" for i in range(1, 12)}
CATEGORIES = {"performance", "availability", "security", "cost", "operations"}


def data():
    return load_yaml("requirements.yml")


def placed():
    """R番号 → 置いた場所（functional / non_functional.<種類> / constraints）。"""
    d = data()
    where = {}

    def put(items, label):
        for r in items or []:
            assert r in ALL, f"{label} に、メモにない番号 {r} があります"
            assert r not in where, f"{r} が、{where.get(r)} と {label} の2か所にあります。1つに決めよう"
            where[r] = label

    put(d.get("functional"), "functional")
    nf = d.get("non_functional") or {}
    assert isinstance(nf, dict), "non_functional は、performance・availability などの種類ごとに分けて書こう"
    for kind, items in nf.items():
        assert kind in CATEGORIES, f"non_functional の種類 {kind} は、{sorted(CATEGORIES)} のどれかにしよう"
        put(items, f"non_functional.{kind}")
    put(d.get("constraints"), "constraints")
    return where


def test_1_すべての要件を1か所ずつに置く():
    where = placed()
    missing = sorted(ALL - set(where), key=lambda r: int(r[1:]))
    assert not missing, f"どこにも置いていない要件があります：{missing}"


def test_2_機能と機能以外を分ける():
    where = placed()
    assert where["R1"] == where["R2"] == "functional", "R1（見られる）と R2（追加・更新できる）は、「何ができるか」なので functional"
    for r in ("R3", "R4", "R5", "R6", "R7", "R9", "R11"):
        assert where[r].startswith("non_functional"), f"{r} は「何ができるか」ではなく「どのくらい・どのように」なので non_functional に置こう"


def test_3_機能以外の要件の種類を見分ける():
    where = placed()
    want = {"R3": "performance", "R5": "performance", "R4": "availability", "R7": "security", "R6": "cost", "R9": "operations"}
    for r, kind in want.items():
        assert where[r] == f"non_functional.{kind}", f"{r} は non_functional.{kind} に置こう（今は {where[r]}）"
    assert where["R11"] in ("non_functional.operations", "non_functional.security"), "R11（変更の記録）は、運用（operations）か、セキュリティ（security）の監査として置こう"


def test_4_制約を見分ける():
    where = placed()
    assert where["R10"] == "constraints", "R10（公開日）は、変えられない条件なので constraints"
    assert where["R8"] == "constraints", "R8（個人情報は扱わない）は、範囲を決める条件なので constraints"


def test_5_あいまいな要件を質問にする():
    qs = data().get("open_questions") or []
    assert isinstance(qs, list) and qs, "open_questions に、お客さまに確かめることを書こう"
    ids = set()
    for q in qs:
        assert isinstance(q, dict) and q.get("id") and q.get("question"), "open_questions は、id と question の組で書こう"
        assert len(str(q["question"])) >= 15, f"{q['id']} の質問を、お客さまが答えられるくらい具体的にしよう"
        ids.add(q["id"])
    for r, why in (("R3", "「50倍」はふだん何人の50倍か"), ("R4", "「少しくらい」は何分・何時間か"), ("R5", "「なるべく速く」は何秒か")):
        assert r in ids, f"{r} は数字で決まっていない。{why}を確かめる質問を書こう"
