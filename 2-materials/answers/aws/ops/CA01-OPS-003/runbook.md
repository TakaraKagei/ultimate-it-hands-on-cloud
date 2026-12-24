# ランブック：注文の SLO が速く燃えている（uitho-kodama-checkout-page）

起こすアラーム `uitho-kodama-checkout-page` が鳴ったら、この順に進める。迷ったら、まず戻す。

## 0. このアラームの意味

- 注文（`POST /checkout`）の失敗の割合が、5分と1時間の両方で、予算の14.4倍の速さで燃えている
- このままだと、28日分の予算を約2日で使い切る。お客さまは、いま注文できていない
- 目標：**15分以内に、失敗を止める**（直すのは、止めてからでよい）

## 1. 受け取る（1分）

- [ ] 受け取ったことを、チャットの #kodama-incident に書く（「見ています 名前 時刻」）
- [ ] 時刻を書き留める。ここから先は、何をしたかを時刻と一緒に書いていく

## 2. 影響を確かめる（3分）

ダッシュボード `uitho-kodama` を開く。

- [ ] 注文の5xxの割合は何%か。いつから増えたか
- [ ] 商品の一覧（`GET /products`）も失敗しているか。注文だけか
- [ ] 直前に変えたことはあるか：Lambda の「最終更新」と環境変数 `RELEASE`

```bash
aws lambda get-function-configuration --function-name uitho-kodama-api \
  --query "[LastModified, Environment.Variables.RELEASE]"
```

## 3. 原因を絞り込む（5分）

Logs Insights（ロググループ `/aws/lambda/uitho-kodama-api`、直近30分）で、失敗の内訳を出す。

```text
filter level = "ERROR"
| stats count(*) as n by release, coupon, error
| sort n desc
```

または `python investigate.py 30`。

| 内訳の形 | 考えられること | 次にすること |
|---|---|---|
| 新しい版に偏っている | 新しい版の不具合 | 4へ（前の版に戻す） |
| `PaymentError` が、版やクーポンに関係なく出ている | 決済サービスの障害 | 5へ |
| 失敗がログにない（アクセスログの503だけ） | Lambda まで届いていない（同時実行数の上限） | Lambda の `Throttles` を見る。6へ |

## 4. 前の版に戻す（3分）

**戻すのに、だれの許可も要らない。** 戻してから、原因を調べる。

```bash
aws lambda update-function-configuration --function-name uitho-kodama-api \
  --environment "Variables={RELEASE=前の版,FAULT_RATE=0,SLOW_MS=0}"
```

- [ ] 5分待ち、ダッシュボードで注文の5xxが0に戻ったことを確かめる
- [ ] 起こすアラームが OK に戻ったことを確かめる（短い窓が戻れば止まる。長い窓はしばらく ALARM のままでよい）

## 5. 決済サービスの障害のとき

- [ ] 決済サービスの障害情報のページを見る
- [ ] こちらで直せないときは、木霊さんに連絡し、トップページにお知らせを出すか決める

## 6. それでも分からないとき

- [ ] 遠野さん（電話）に連絡する。15分たっても止まらないときは、木霊さんにも連絡する

## 7. 終わったら

- [ ] #kodama-incident に、止まった時刻と、したことを書く
- [ ] 2営業日以内に、ポストモーテムを書く（だれかを責めず、仕組みを直す）
- [ ] 使った予算を確かめる（`budget.py`）。予算のポリシーに沿って、新しい機能を止めるか決める
