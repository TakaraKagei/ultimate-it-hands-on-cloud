"""届いた売上の CSV を、集計の前に確かめる（クラウドに依存しない部分）。"""

import csv
import io


def parse_control(text):
    """POS が送る照合用の CSV（store_id,lines,amount）を読む。"""
    return [{"store_id": r["store_id"], "lines": int(r["lines"]), "amount": int(r["amount"])}
            for r in csv.DictReader(io.StringIO(text))]


def compare(stats, control, expected_stores):
    """問題の一覧を返す。空なら、集計してよい。

    stats: 店ごとの集計（store_id・lines・amount・bad_amount・ids・bad_date）
    control: POS が送った店ごとの件数と合計
    expected_stores: 店の一覧にある店（休業中の店は含めない）
    """
    issues = []
    got = {r["store_id"]: r for r in stats}
    ctl = {r["store_id"]: r for r in control}
    for s in sorted(expected_stores):
        if s not in ctl:
            issues.append(f"{s}: 照合用の件数（control）が届いていない")
        if s not in got:
            issues.append(f"{s}: 売上の CSV が届いていない")
    for s, r in sorted(got.items()):
        if s not in expected_stores:
            issues.append(f"{s}: 店の一覧にない店の売上がある")
        lines, amount = int(r["lines"]), int(r["amount"])
        c = ctl.get(s)
        if c and (lines != c["lines"] or amount != c["amount"]):
            issues.append(f"{s}: 件数・合計が POS と合わない（届いた {lines}件・{amount}円、POS {c['lines']}件・{c['amount']}円）")
        if int(r["bad_amount"]):
            issues.append(f"{s}: 金額 ≠ 数量×単価−値引き の行が {r['bad_amount']}件")
        if int(r["ids"]) != lines:
            issues.append(f"{s}: 同じ sale_id の行がある（{lines - int(r['ids'])}件）")
        if int(r["bad_date"]):
            issues.append(f"{s}: ファイルの日付と違う日の売上が {r['bad_date']}件")
    return issues
