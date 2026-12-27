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
