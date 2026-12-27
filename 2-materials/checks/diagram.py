"""draw.io の構成図（.drawio）を読む共通部品。

draw.io のファイルの中身は XML です。図形も矢印も `mxCell` という部品で書かれ、
矢印には「どの図形から（source）、どの図形へ（target）」が入ります。
Claude も、構成図を画像ではなく、この XML を文字として読んでいます。

単独で動かすと、図形とつながりを、AIが読むのと同じように文字で表示します：
    python 2-materials/checks/diagram.py 1-workspace/aws/01-web/01-requirements/architecture.drawio
"""

from __future__ import annotations

import base64
import html
import os
import re
import sys
import urllib.parse
import xml.etree.ElementTree as ET
import zlib
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

ICON_KEYS = ("shape", "resIcon", "prIcon", "grIcon")
GENERIC = {"resourceicon", "producticon", "hexicon", "group", "rectangle", "ellipse", "text", "label"}  # 形だけで、種類を表さない名前


@dataclass
class Diagram:
    nodes: dict[str, str] = field(default_factory=dict)    # 図形のID → 名前（文字と、アイコンの種類）
    labels: dict[str, str] = field(default_factory=dict)   # 図形のID → 表示されている文字だけ
    edges: list[tuple[str, str, str]] = field(default_factory=list)  # （から、へ、矢印の文字）
    loose: list[str] = field(default_factory=list)          # 端が図形につながっていない矢印


def _text(value: str) -> str:
    """図形の文字から HTML の飾りを取り、空白をそろえる。"""
    value = re.sub(r"<br\s*/?>|</div>|</p>", " ", value or "", flags=re.I)
    value = html.unescape(re.sub(r"<[^>]+>", "", value))
    return re.sub(r"\s+", " ", value).strip()


def _icons(style: str) -> str:
    """スタイルから、アイコンの種類（例：mxgraph.aws4.cloudfront）だけを取り出す。"""
    found = []
    for part in (style or "").split(";"):
        key, _, val = part.partition("=")
        if key in ICON_KEYS and val:
            name = val.rsplit(".", 1)[-1]
            if name.lower() not in GENERIC:
                found.append(name.replace("_", " "))
    return " ".join(f"[{x}]" for x in found)


def _models(root: ET.Element):
    """ページごとの mxGraphModel を返す。圧縮されたページは、ほどいてから返す。"""
    if root.tag == "mxGraphModel":
        yield root
        return
    for page in root.iter("diagram"):
        model = page.find("mxGraphModel")
        if model is not None:
            yield model
        elif (page.text or "").strip():
            raw = zlib.decompress(base64.b64decode(page.text.strip()), -15)
            yield ET.fromstring(urllib.parse.unquote(raw.decode("utf-8")))


def parse(path: Path) -> Diagram:
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as e:
        raise AssertionError(f"{path.name} を構成図として読めません（draw.io で .drawio の形式で保存しよう）：{e}") from None
    d = Diagram()
    edge_cells, label_parts = {}, {}
    for model in _models(root):
        for el in model.iter():
            if el.tag in ("object", "UserObject"):
                cell, cid, value = el.find("mxCell"), el.get("id"), el.get("label", "")
            elif el.tag == "mxCell":
                cell, cid, value = el, el.get("id"), el.get("value", "")
            else:
                continue
            if cell is None:
                continue
            if cell.get("edge") == "1":
                edge_cells[cid] = (cell.get("source"), cell.get("target"), _text(value))
            elif cell.get("vertex") == "1":
                style = cell.get("style", "")
                if "edgeLabel" in style:   # 矢印の上の文字は、矢印の名前に足す
                    label_parts.setdefault(cell.get("parent"), []).append(_text(value))
                    continue
                d.labels[cid] = _text(value)
                d.nodes[cid] = " ".join(x for x in (_text(value), _icons(style)) if x)
    for cid, (src, tgt, label) in edge_cells.items():
        label = " ".join(x for x in [label, *label_parts.get(cid, [])] if x)
        if src in d.nodes and tgt in d.nodes:
            d.edges.append((src, tgt, label))
        else:
            d.loose.append(label or cid)
    return d


def load(name: str = "architecture.drawio") -> Diagram:
    """動作確認で使う。作業フォルダの構成図を読む。"""
    path = Path(os.environ.get("UITHO_TARGET", ".")) / name
    assert path.exists(), f"{name} がありません。draw.io で描いて、.drawio の形式でこのフォルダに保存しよう"
    return parse(path)


def _match(text: str, word: str) -> bool:
    text, word = text.lower(), word.lower()
    if word.isascii():   # 短い英字（s3・lb など）は、単語の一部に当たらないようにする
        return re.search(rf"(?<![a-z0-9]){re.escape(word)}(?![a-z0-9])", text) is not None
    return word in text


def find(d: Diagram, *words: str) -> set[str]:
    """名前に、words のどれかを含む図形のIDを返す。"""
    return {cid for cid, text in d.nodes.items() if any(_match(text, w) for w in words)}


def linked(d: Diagram, a: set[str], b: set[str]) -> bool:
    """a と b のあいだに、直接の矢印があるか（向きは問わない）。"""
    return any((s in a and t in b) or (s in b and t in a) for s, t, _ in d.edges)


def reach(d: Diagram, a: set[str], b: set[str], avoid: set[str] = frozenset()) -> bool:
    """avoid を通らずに、矢印をたどって a から b に行けるか（向きは問わない）。"""
    nbr: dict[str, set[str]] = {}
    for s, t, _ in d.edges:
        nbr.setdefault(s, set()).add(t)
        nbr.setdefault(t, set()).add(s)
    seen, todo = set(a), deque(a)
    while todo:
        cur = todo.popleft()
        if cur in b:
            return True
        for nxt in nbr.get(cur, ()):
            if nxt not in seen and (nxt not in avoid or nxt in b):
                seen.add(nxt)
                todo.append(nxt)
    return False


class Spec:
    """構成図のチェックの中身（spec.yml）。D1 の test_task.py が使う。

    parts:   図形の種類。words のどれかを名前に含む図形。within の種類にも入る図形だけに絞り、exclude の種類の図形は除く
    links:   つながっていてほしい2つ。direct: true なら直接の矢印、ほかは avoid を通らない道
    never:   直接つないではいけない2つ
    mention: 図のどこか（図形か矢印の文字）に書いてほしい言葉
    absent:  使わない部品（図形の名前に含まれていたら不合格）
    """

    def __init__(self, test_file: str):
        import yaml
        self.spec = yaml.safe_load(Path(test_file).with_name("spec.yml").read_text(encoding="utf-8"))

    def _sets(self, d: Diagram) -> dict[str, set[str]]:
        parts = self.spec["parts"]
        raw = {k: find(d, *v["words"]) for k, v in parts.items()}
        found = dict(raw)
        for k, v in parts.items():
            for other in v.get("within", []):
                found[k] = found[k] & raw[other]
        for k, v in parts.items():
            for other in v.get("exclude", []):
                found[k] = found[k] - found[other]
        return found

    def readable(self) -> None:
        d = load()
        need_nodes, need_edges = len(self.spec["parts"]), len(self.spec.get("links", []))
        assert len(d.nodes) >= need_nodes, f"図形が {len(d.nodes)} 個です。要件に出てくる部品を、少なくとも {need_nodes} 個描こう"
        hint = "端が図形につながっていない矢印があります。矢印の端を、図形が青く光るところで離そう" if d.loose else "図形と図形を矢印でつなごう"
        assert len(d.edges) >= need_edges, f"図形どうしをつなぐ矢印が {len(d.edges)} 本です。{hint}"

    def parts(self) -> None:
        sets = self._sets(load())
        for k, v in self.spec["parts"].items():
            assert sets[k], v["msg"]

    def links(self) -> None:
        d = load()
        sets = self._sets(d)
        for link in self.spec.get("links", []):
            a, b = sets[link["a"]], sets[link["b"]]
            if link.get("direct"):
                ok = linked(d, a, b)
            else:
                avoid = set().union(*(sets[k] for k in link.get("avoid", []))) if link.get("avoid") else set()
                ok = reach(d, a, b, avoid=avoid)
            assert ok, link["msg"]

    def never(self) -> None:
        d = load()
        sets = self._sets(d)
        for rule in self.spec.get("never", []):
            assert not linked(d, sets[rule["a"]], sets[rule["b"]]), rule["msg"]

    def fits(self) -> None:
        d = load()
        texts = list(d.nodes.values()) + [label for _, _, label in d.edges]
        for rule in self.spec.get("mention", []):
            assert any(_match(t, w) for t in texts for w in rule["words"]), rule["msg"]
        for rule in self.spec.get("absent", []):
            assert not find(d, *rule["words"]), rule["msg"]


def describe(d: Diagram) -> str:
    name = lambda cid: d.nodes.get(cid) or f"（名前なし {cid}）"  # noqa: E731
    lines = [f"図形 {len(d.nodes)} 個"]
    lines += [f"  - {name(cid)}" for cid in d.nodes]
    lines.append(f"矢印 {len(d.edges)} 本")
    lines += [f"  - {name(s)} → {name(t)}" + (f"（{label}）" if label else "") for s, t, label in d.edges]
    if d.loose:
        lines.append(f"端が図形につながっていない矢印 {len(d.loose)} 本（AIには、何と何をつなぐ矢印か分かりません）")
    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("使い方：python diagram.py 構成図.drawio")
    print(describe(parse(Path(sys.argv[1]))))
