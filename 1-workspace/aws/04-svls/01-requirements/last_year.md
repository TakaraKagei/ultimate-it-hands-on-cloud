# 去年の受付で起きたこと（委託先の報告書より抜粋・架空）

## 起きたこと

- 1月15日 10:00:00 に受付を開始。10:03 ごろから応答が遅くなり、10:05〜10:20 は多くの人が「つながらない」状態だった
- ハーフの申し込みが 2,012 件になった（定員 2,000）。10km は 1,000 件ちょうど
- 同じ会員の申し込みが 37 組あった（ほとんどが、送信ボタンを2回押したもの）
- 超えた12人には、事務局が電話でお詫びし、参加を認めた

## 受付の処理（委託先のコードを読みやすくしたもの）

```python
def apply(member_id, category, form):
    count = db.query("SELECT COUNT(*) FROM entries WHERE category = %s", category)
    if count >= CAPACITY[category]:
        return {"status": "full"}
    db.execute(
        "INSERT INTO entries (member_id, category, name, birthday, emergency) VALUES (%s, %s, %s, %s, %s)",
        member_id, category, form["name"], form["birthday"], form["emergency"],
    )
    return {"status": "ok"}
```

## 委託先の説明

- 「アクセスが想定の10倍だったため、サーバーの処理が追いつかなかった」
- 「定員を超えたのは、同時に多くの申し込みがあったため」
