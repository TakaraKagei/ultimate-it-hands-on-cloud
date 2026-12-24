"""CA01-GENAI-003-H2 のチェック内容（答え方の決まりとガードレール）。"""

import json
import os
import sys
import types

from helpers import load, read, use_prior


def g():
    try:
        return json.loads(read("guardrail.json"))
    except json.JSONDecodeError as e:
        raise AssertionError(f"guardrail.json の {e.lineno}行目に、JSON の書き方の誤りがあります") from None


def test_1_日本語で判定できる段階():
    d = g()
    assert d["topicPolicyConfig"]["tierConfig"]["tierName"] == "STANDARD", "日本語の答えない話題には STANDARD が要る"
    assert d["contentPolicyConfig"]["tierConfig"]["tierName"] == "STANDARD", "日本語のプロンプト攻撃の判定も STANDARD"
    assert d.get("crossRegionConfig", {}).get("guardrailProfileIdentifier") == "apac.guardrail.v1:0", \
        "STANDARD には、リージョンをまたぐガードレールのプロファイル（東京からは apac）が要る"


def test_2_止めるもの():
    d = g()
    names = [t["name"] for t in d["topicPolicyConfig"]["topicsConfig"]]
    assert "staff-personal-info" in names, "ほかの職員の個人情報を、答えない話題にしよう"
    assert "client-tax-advice" not in names, "顧客の税金の話題は、言葉が近いだけで止めてしまった。プロンプトに任せよう"
    pa = [f for f in d["contentPolicyConfig"]["filtersConfig"] if f["type"] == "PROMPT_ATTACK"]
    assert pa and pa[0]["inputStrength"] == "HIGH", "プロンプト攻撃の判定を、入力に HIGH で付けよう"
    rx = d.get("sensitiveInformationPolicyConfig", {}).get("regexesConfig") or []
    assert any(r.get("outputEnabled") and "\\d{4}" in r["pattern"] for r in rx), "答えに電話番号が出たら止める（正規表現）"
    assert any(t["value"] == "uitho-cloud" for t in d.get("tags", [])), "タグ project=uitho-cloud"


def test_3_版を使う():
    s = read("setup_guardrail.sh")
    assert "create-guardrail-version" in s, "アプリからは、番号の付いた版を使おう（下書きは書き換わる）"


def test_4_質問だけを判定させる():
    sys.modules["boto3"] = types.ModuleType("boto3")
    sys.modules["boto3"].client = lambda *a, **k: None
    os.environ.setdefault("VECTOR_BUCKET", "test")
    use_prior(("02-bedrock", "CA01-GENAI-002"), ("01-requirements", "CA01-GENAI-001"))
    try:
        m = load("qa")
    finally:
        del sys.modules["boto3"]
    hits = [{"id": "02_zaitaku#2", "effective": "2025-10-01", "text": "在宅勤務規程 第2条（日数）\n週3日まで。"}]
    system, messages = m.build_prompt("6月は週何日？", hits, guarded=True)
    content = messages[0]["content"]
    guarded = [c for c in content if "guardContent" in c]
    assert guarded and guarded[0]["guardContent"]["text"]["text"] == "6月は週何日？", "質問だけを guardContent で囲もう"
    plain = " ".join(c.get("text", "") for c in content)
    assert "在宅勤務規程 第2条" in plain and "02_zaitaku#2" not in plain, "規程は名前と条で渡し、id は渡さない"
    s2, m2 = m.build_prompt("6月は週何日？", hits, guarded=False)
    assert not any("guardContent" in c for c in m2[0]["content"]), "ガードレールなしのときは、guardContent を使わない"
    assert "税" in system[0]["text"], "ガードレールありでも、顧客の税金の相談の決まりはプロンプトに残す"
