"""CG01-EVNT-002-H1 のチェック内容（Cloud Run の画像処理を、まねっこの Cloud Storage と Firestore で確かめる）。"""

import importlib.util
import io
import re
import sys
import types
import uuid

from PIL import Image

from helpers import TARGET, read


class AlreadyExists(Exception):
    pass


class NotFound(Exception):
    pass


class FakeBlob:
    def __init__(self, store, name):
        self.store, self.name, self.cache_control = store, name, None

    def download_as_bytes(self):
        if self.name not in self.store:
            raise NotFound(self.name)
        return self.store[self.name]["data"]

    def upload_from_string(self, data, content_type=None):
        if self.store.get("__fail__"):
            raise RuntimeError("書き込みに失敗（一時的）")
        self.store[self.name] = {"data": data, "type": content_type}


class FakeGCS:
    def __init__(self):
        self.buckets = {}

    def bucket(self, name):
        store = self.buckets.setdefault(name, {})
        return types.SimpleNamespace(blob=lambda n: FakeBlob(store, n))


class FakeDB:
    def __init__(self):
        self.docs = {}

    def collection(self, col):
        def document(doc_id):
            def create(data):
                if (col, doc_id) in self.docs:
                    raise AlreadyExists(doc_id)
                self.docs[(col, doc_id)] = data
            return types.SimpleNamespace(create=create)
        return types.SimpleNamespace(document=document)


def load():
    path = TARGET / "src" / "main.py"
    assert path.exists(), "src/main.py を作ろう"
    # google のライブラリがなくても読み込めるように、まねっこを入れておく
    exc = types.ModuleType("google.api_core.exceptions")
    exc.AlreadyExists, exc.NotFound = AlreadyExists, NotFound
    for n in ("NotFound", "Aborted", "ServiceUnavailable", "DeadlineExceeded", "TooManyRequests"):
        setattr(exc, n, getattr(exc, n, type(n, (Exception,), {})))
    fs = types.ModuleType("google.cloud.firestore")
    fs.Client, fs.SERVER_TIMESTAMP = (lambda *a, **k: FakeDB()), "SERVER_TIMESTAMP"
    st = types.ModuleType("google.cloud.storage")
    st.Client = lambda *a, **k: FakeGCS()
    ff = types.ModuleType("functions_framework")
    ff.cloud_event = ff.http = lambda f: f
    google = types.ModuleType("google")
    cloud = types.ModuleType("google.cloud")
    api_core = types.ModuleType("google.api_core")
    cloud.firestore, cloud.storage, api_core.exceptions = fs, st, exc
    google.cloud, google.api_core = cloud, api_core
    sys.modules.update({"google": google, "google.cloud": cloud, "google.cloud.firestore": fs, "google.cloud.storage": st,
                        "google.api_core": api_core, "google.api_core.exceptions": exc, "functions_framework": ff})
    spec = importlib.util.spec_from_file_location("main_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.gcs, mod.db = FakeGCS(), FakeDB()
    mod.PUBLIC_BUCKET = "pub"
    return mod


def photo():
    img = Image.new("RGB", (2000, 1500), (200, 120, 40))
    exif = Image.Exif()
    exif.get_ifd(0x8769)[36867] = "2026:08:15 19:30:00"
    exif.get_ifd(0x8825).update({1: "N", 2: (35.0, 40.0, 12.0)})
    buf = io.BytesIO()
    img.save(buf, "JPEG", exif=exif)
    return buf.getvalue()


def put(mod, data):
    pid = uuid.uuid4().hex
    mod.gcs.bucket("up").blob(f"uploads/{pid}.jpg").upload_from_string(data)
    return pid, f"uploads/{pid}.jpg"


def event(name, size=1000):
    return types.SimpleNamespace(data={"bucket": "up", "name": name, "size": str(size)})


def test_1_二つの大きさを作りExifを捨てる():
    mod = load()
    pid, key = put(mod, photo())
    mod.resize(event(key))
    out = mod.gcs.buckets["pub"]
    for name, size in (("thumb", 320), ("display", 1280)):
        obj = out.get(f"{name}/{pid}.jpg")
        assert obj, f"{name}/{pid}.jpg に書き出そう（写真のIDで決まる場所）"
        img = Image.open(io.BytesIO(obj["data"]))
        assert max(img.size) == size and len(img.getexif()) == 0, f"{name} は長い辺 {size}px、Exif なし"
        assert obj["type"] == "image/jpeg", "content_type を image/jpeg に"
    doc = mod.db.docs.get(("photos", pid))
    assert doc and doc["status"] == "done" and str(doc.get("taken_at", "")).startswith("2026-08-15T19:30"), \
        "photos/{photo_id} に、status と taken_at を残そう"


def test_2_二回届いても一つ():
    mod = load()
    pid, key = put(mod, photo())
    assert mod.process("up", key, 1000) == "done"
    assert mod.process("up", key, 1000) == "duplicate", "2回目は Firestore の create が AlreadyExists になる。duplicate として正常に終えよう"


def test_3_壊れた画像は正常に終える():
    mod = load()
    pid, key = put(mod, b"\xff\xd8\xff\xe0 broken")
    try:
        mod.resize(event(key))
    except Exception as e:
        raise AssertionError(f"壊れた画像で例外を出すと 500 になり、Pub/Sub が5回やり直す。記録して正常に終えよう（{type(e).__name__}）")
    doc = mod.db.docs.get(("photos", pid))
    assert doc and doc["status"] == "failed" and doc.get("reason"), "status を failed にして、理由を残そう"
    big_pid, big_key = put(mod, photo())
    mod.resize(event(big_key, size=50 * 1024 * 1024))
    assert mod.db.docs.get(("photos", big_pid), {}).get("status") == "failed", "大きすぎる原本（イベントの size）も failed に"


def test_4_一時的な失敗は例外で返す():
    mod = load()
    _, key = put(mod, photo())
    mod.gcs.buckets.setdefault("pub", {})["__fail__"] = True
    raised = False
    try:
        mod.resize(event(key))
    except Exception:
        raised = True
    assert raised, "書き込みの失敗など一時的な失敗は、例外を外に出して 500 にし、Pub/Sub にやり直してもらおう"


def test_5_依存を固定する():
    req = read("src/requirements.txt")
    for pkg in ("functions-framework", "google-cloud-storage", "google-cloud-firestore", "pillow"):
        assert re.search(rf"^{pkg}==\d", req, re.M | re.I), f"requirements.txt に {pkg}==バージョン を書こう"
