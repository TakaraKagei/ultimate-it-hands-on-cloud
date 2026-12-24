"""CG01-CAP-002-H1 のチェック内容（予約の API）。保存先は、テストの中の偽物（FakeStore）で確かめる。"""

import importlib.util
import sys

from helpers import TARGET


def load():
    path = TARGET / "src" / "main.py"
    assert path.exists(), "src/main.py を作ろう"
    spec = importlib.util.spec_from_file_location("cap_main_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["cap_main_under_test"] = mod
    spec.loader.exec_module(mod)
    return mod


class FakeStore:
    """FirestoreStore と同じ形（slots・reserve・get・cancel）の、メモリの上の保存先。"""

    def __init__(self, capacity=2):
        self.slots_ = {("2028-04-03", a): [capacity, 0] for a in ("north", "south", "east", "west", "center")}
        self.res = {}

    def slots(self, date):
        return [{"area": a, "remaining": c - r} for (d, a), (c, r) in self.slots_.items() if d == date]

    def reserve(self, res):
        key = (res["date"], res["area"])
        if key not in self.slots_:
            return "closed"
        c, r = self.slots_[key]
        if r >= c:
            return "full"
        self.slots_[key][1] += 1
        self.res[res["id"]] = dict(res)
        return "ok"

    def get(self, rid):
        return self.res.get(rid)

    def cancel(self, rid, hashed):
        r = self.res.get(rid)
        if not r:
            return "not_found"
        if r["code_hash"] != hashed:
            return "forbidden"
        if r["status"] != "active":
            return "already"
        r["status"] = "cancelled"
        self.slots_[(r["date"], r["area"])][1] -= 1
        return "ok"


def test_1_本文を確かめる():
    m = load()
    assert m.validate({"date": "2028-04-03", "area": "north", "items": 3}) is None
    for bad in ({"date": "4/3", "area": "north", "items": 1}, {"date": "2028-04-03", "area": "x", "items": 1},
                {"date": "2028-04-03", "area": "north", "items": 6}, {"date": "2028-04-03", "area": "north", "items": True}, []):
        assert m.validate(bad), f"{bad} はだめ"
    assert m.code_hash("abc") != "abc" and len(m.code_hash("abc")) == 64, "取り消しの番号は sha256 のハッシュで保存"


def test_2_予約と枠():
    m = load()
    s = FakeStore(capacity=2)
    st, body = m.route("POST", "/reservations", {}, {"date": "2028-04-03", "area": "north", "items": 1}, s)
    assert st == 201 and body["id"] and body["cancel_code"], "201 で受付番号と取り消しの番号"
    m.route("POST", "/reservations", {}, {"date": "2028-04-03", "area": "north", "items": 1}, s)
    assert m.route("POST", "/reservations", {}, {"date": "2028-04-03", "area": "north", "items": 1}, s)[0] == 409, "満杯は 409"
    assert m.route("POST", "/reservations", {}, {"date": "2028-05-01", "area": "north", "items": 1}, s)[0] == 409, "枠のない日は 409"
    st, body = m.route("GET", "/slots", {"date": "2028-04-03"}, None, s)
    rem = {x["area"]: x["remaining"] for x in body["slots"]}
    assert st == 200 and rem["north"] == 0 and rem["south"] == 2
    assert m.route("GET", "/slots", {"date": "x"}, None, s)[0] == 400


def test_3_見る・取り消す():
    m = load()
    s = FakeStore()
    _, made = m.route("POST", "/reservations", {}, {"date": "2028-04-03", "area": "east", "items": 2}, s)
    st, body = m.route("GET", f"/reservations/{made['id']}", {}, None, s)
    assert st == 200 and body == {"id": made["id"], "date": "2028-04-03", "area": "east", "items": 2, "status": "active"}, \
        "見せるのは id・date・area・items・status だけ"
    assert m.route("DELETE", f"/reservations/{made['id']}", {}, {"cancel_code": "wrong"}, s)[0] == 403
    assert m.route("DELETE", f"/reservations/{made['id']}", {}, {"cancel_code": made["cancel_code"]}, s)[0] == 200
    assert m.route("DELETE", f"/reservations/{made['id']}", {}, {"cancel_code": made["cancel_code"]}, s)[0] == 409
    assert m.route("GET", "/reservations/RNOPE", {}, None, s)[0] == 404


def test_4_混んでいるときと個人の情報():
    m = load()

    class Busy(FakeStore):
        def reserve(self, res):
            return "busy"

    assert m.route("POST", "/reservations", {}, {"date": "2028-04-03", "area": "west", "items": 1}, Busy())[0] == 503, \
        "取り合いでやり直しても通らないときは 503（送り直してもらう）"
    s = FakeStore()
    m.route("POST", "/reservations", {}, {"date": "2028-04-03", "area": "west", "items": 1, "name": "あおば 花子"}, s)
    saved = next(iter(s.res.values()))
    assert "name" not in saved and "cancel_code" not in saved, "名前や取り消しの番号そのものは保存しない"
    assert "google-cloud-firestore" in (TARGET / "src" / "requirements.txt").read_text(), "requirements.txt に Firestore のライブラリ"
