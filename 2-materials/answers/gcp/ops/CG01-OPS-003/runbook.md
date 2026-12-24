# ランブック：注文の SLO が速く燃えている（uitho-kodama 注文の SLO が速く燃えている）

燃え方のアラート `uitho-kodama 注文の SLO が速く燃えている` の通知が来たら、この順に進める。迷ったら、まず戻す。

## 0. このアラームの意味

- 注文（`POST /checkout`）の失敗の割合が、5分と1時間の両方で、予算の14.4倍の速さで燃えている
- このままだと、28日分の予算を約2日で使い切る。お客さまは、いま注文できていない
- 目標：**15分以内に、失敗を止める**（直すのは、止めてからでよい）

## 1. 受け取る（1分）

- [ ] 受け取ったことを、チャットの #kodama-incident に書く（「見ています 名前 時刻」）
- [ ] 時刻を書き留める。ここから先は、何をしたかを時刻と一緒に書いていく

## 2. 影響を確かめる（3分）

Cloud Monitoring のダッシュボード `uitho-kodama` を開く。

- [ ] 注文の5xxの割合は何%か。いつから増えたか
- [ ] 商品の一覧（`GET /products`）も失敗しているか。注文だけか
- [ ] 直前に変えたことはあるか：Cloud Run のリビジョンの一覧と、どのリビジョンに通信が向いているか

```bash
gcloud run revisions list --service uitho-kodama-api --region asia-northeast1 --limit 3
gcloud run services describe uitho-kodama-api --region asia-northeast1 --format="yaml(status.traffic)"
```

## 3. 原因を絞り込む（5分）

ログ エクスプローラ（直近30分）で、アプリの失敗のログを絞り込み、`jsonPayload.release`・`coupon`・`error` ごとに数える。

```text
resource.type="cloud_run_revision"
resource.labels.service_name="uitho-kodama-api"
severity>=ERROR
jsonPayload.error:*
```

または `python investigate.py 30`。

| 内訳の形 | 考えられること | 次にすること |
|---|---|---|
| 新しい版に偏っている | 新しい版の不具合 | 4へ（前の版に戻す） |
| `PaymentError` が、版やクーポンに関係なく出ている | 決済サービスの障害 | 5へ |
| アプリのログに失敗がない（リクエストのログの5xxだけ） | アプリまで届いていない（台数の上限・起動の失敗） | Cloud Run の台数と、リクエストのログの中身を見る。6へ |

## 4. 前のリビジョンに戻す（3分）

**戻すのに、だれの許可も要らない。** 戻してから、原因を調べる。

```bash
gcloud run services update-traffic uitho-kodama-api --region asia-northeast1 \
  --to-revisions=前のリビジョン=100
```

- [ ] 5分待ち、ダッシュボードで注文の5xxが0に戻ったことを確かめる
- [ ] アラートが閉じたことを確かめる（5分の窓が戻れば閉じる。1時間の窓はしばらく高いままでよい）
- [ ] 通信を前のリビジョンに固定したので、直した版を出すときは `--to-latest` で戻す

## 5. 決済サービスの障害のとき

- [ ] 決済サービスの障害情報のページを見る
- [ ] こちらで直せないときは、木霊さんに連絡し、トップページにお知らせを出すか決める

## 6. それでも分からないとき

- [ ] 遠野さん（電話）に連絡する。15分たっても止まらないときは、木霊さんにも連絡する

## 7. 終わったら

- [ ] #kodama-incident に、止まった時刻と、したことを書く
- [ ] 2営業日以内に、ポストモーテムを書く（だれかを責めず、仕組みを直す）
- [ ] 使った予算を確かめる（`budget.py`）。予算のポリシーに沿って、新しい機能を止めるか決める
