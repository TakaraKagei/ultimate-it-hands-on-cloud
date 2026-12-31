---
id: CG01-EVNT-003
title: 複数の手順をつなぐ：Workflowsで、やり直しと補償を設計する
level: クラウド
area: イベント駆動の処理
required: true
time_min: 240
cost: ほぼ0円（試験の数十回の実行なら、1円未満）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Retry steps（Workflows）"
    url: "https://cloud.google.com/workflows/docs/reference/syntax/retrying"
  - title: "Catch errors（Workflows）"
    url: "https://cloud.google.com/workflows/docs/reference/syntax/catching-errors"
  - title: "Invoke Cloud Run from Workflows"
    url: "https://cloud.google.com/workflows/docs/calling-run-functions"
  - title: "Workflows pricing"
    url: "https://cloud.google.com/workflows/pricing"
---

# 複数の手順をつなぐ：Workflowsで、やり直しと補償を設計する

## このページでできるようになること

- いくつもの外のサービスを呼ぶ手順を、やり直しと「補償」（途中までやったことの取り消し）を含めて設計できる
- WorkflowsのYAMLに、`retry`と`try`・`except`で失敗の行き先を書ける
- 二度押しや再実行で、二重に請求しない仕組み（冪等キー）を作れる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/05-evnt/03-workflow/services/` | 最初からある（外のサービスのまねっこ。書き換えない） |
| `gcp/05-evnt/03-workflow/workflow.yaml` | 自分で作る（`CG01-EVNT-003-H1`） |
| `gcp/05-evnt/03-workflow/deploy.sh`・`cleanup.sh` | 自分で作る（`CG01-EVNT-003-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | ほぼ0円。Workflowsは月5,000ステップまで無料 |
| かかる時間 | `deploy.sh`は1分ほど（権限が行き渡るのに数分待つことがある） |
| 作るもの | Cloud Run（まねっこ）、Firestore（呼ばれた記録）、ワークフロー、サービスアカウント2つ |

!!! mydiagram "今回作るアーキテクチャ"

    05章の最初のレッスンで描いた自分の構成図（`gcp/05-evnt/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図の Cloud Run の後ろに、いくつもの手順をつなぐ仕組み（Workflows）を描き足します
    - どの手順が失敗したら、どの手順を取り消すか（補償）を、図に書きこもう

## 案件の場面

!!! case "フォトブックの注文"

    **お客さま 森下さん：** 次は、アルバムを印刷した「フォトブック」を売りたいです。決済の会社と印刷会社、2つの外のサービスを使います。
    **先輩 真壁さん：** お金が動く手順は、「途中で失敗したらどうするか」が要です。カードの枠だけ押さえて、本が届かない、が一番困ります。手順を図にして、失敗の行き先を全部決めましょう。

注文の手順は、次の5つです。

1. 決済の与信（カードの枠を押さえる。まだ請求しない）
2. 本のPDFを作る
3. 印刷会社に入稿する
4. 売上を確定する（請求する）
5. 注文した人に知らせる

## まずイメージをつかもう

!!! analogy "例えると"

    ワークフローは、**旅行の手配の係**です。

    - 飛行機を押さえる → ホテルを押さえる → レンタカーを押さえる、と順に電話する
    - 電話がつながらなければ、少し待ってかけ直す（やり直し）
    - ホテルが満室で断られたら、押さえた飛行機をキャンセルしてから、お客さまに伝える（補償）
    - 同じお客さまの依頼が2回来ても、予約番号で同じ手配だと分かる（冪等キー）

    **例えが合わないところ：** 本物の係は、その場で臨機応変に考えます。ワークフローは、決めておいた失敗の行き先にしか進めません。だから、行き先を全部決めておきます。

```mermaid
flowchart TD
  A["決済の与信"] -->|"成功"| B["本の PDF"]
  A -->|"断られた（402）"| X["失敗：PaymentDeclined"]
  B --> C["入稿"]
  C -->|"成功"| D["売上の確定"]
  C -.->|"一時的な失敗<br>2・4・8秒…でやり直す"| C
  C -->|"断られた・やり直しても失敗"| E["与信の取り消し（補償）"]
  B -->|"失敗"| E
  E --> Y["失敗：PrintFailed"]
  D --> F["知らせる"]
```

## 仕組みを知ろう

### 1. 3種類の失敗

| 失敗 | 例 | どうするか |
|---|---|---|
| 一時的 | 印刷会社が混んでいる（503） | 間隔を広げながらやり直す |
| 断られた（まだ何も押さえていない） | カードが使えない（402） | そのまま失敗で終える |
| 断られた（途中まで進んでいる） | 入稿を断られた（422）、やり直しても失敗 | 押さえたもの（与信）を取り消してから、失敗で終える |

3つ目の「取り消し」を、補償（compensation）と呼びます。データベースの取引のように、全部を一度に巻き戻すことはできません。外のサービスには、取り消しの操作を呼んで、1つずつ戻します。

### 2. 二重に請求しない

ワークフローは、一時的な失敗でやり直します。もし、決済の会社では処理が終わっていたのに、返事だけが届かなかったら？　やり直すと、2回請求するおそれがあります。そこで、呼ぶたびに**冪等キー**を渡します。相手は、同じキーの2回目には、1回目の結果を返します。

冪等キーは、注文のID（`order.order_id`）と操作の名前から作ります。Workflowsの実行には、自分で決める名前がありません。実行IDは実行ごとに変わるので、キーには使えません。

### 3. Workflowsの書き方

外を呼ぶ部分を、サブワークフロー（`service`）にまとめます。`try`の中で`http.post`を呼び、`retry`でやり直しを決めます。

```yaml
retry:
  predicate: ${http.default_retry_predicate}   # 429・502・503・504・つながらない
  max_retries: 4
  backoff: {initial_delay: 2, max_delay: 20, multiplier: 2}
```

`http.default_retry_predicate`は、402や422をやり直しません。断られたことは`except`で受け、`e.code`で見分けます。

### 4. 呼び先は非公開にする

まねっこのCloud Runは、`--no-allow-unauthenticated`で非公開にします。ワークフローは、専用のサービスアカウントで動きます。そのアカウントにだけ`run.invoker`を付け、`http.post`に`auth: type: OIDC`を書くと、IDトークンを付けて呼べます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>ワークフロー | いくつもの手順の順番と、失敗したときの行き先を決めたもの |
| <span class="term-star">★</span>補償（compensation） | 途中まで進んだ手順を、取り消しの操作で1つずつ戻すこと |
| ☆冪等キー | 同じ依頼の2回目だと相手に分かるように渡す、決まった文字列 |
| ☆Saga（サーガ） | 補償を組み合わせて、複数のサービスにまたがる手順の整合をとるやり方 |

!!! question "考えてみよう　`CG01-EVNT-003-Q1`"

    いまの設計では、入稿の後に売上を確定します。

    - 売上の確定を、与信の直後（入稿の前）に行うと、何が困りますか。
    - 逆に、売上の確定が何度やり直しても失敗したら、どうしますか。本はもう印刷会社に入稿されています。

## 自分で書いてみよう　`CG01-EVNT-003-H1`

**作るファイル：** `gcp/05-evnt/03-workflow/workflow.yaml`

<!-- design:gcp/05-evnt/03-workflow/workflow.yaml -->
**`workflow.yaml`の設計**

1. `main`：
    - `init`で`order`と、呼び先のURL（`sys.get_env("SERVICES_URL")`）
    - `reserve_payment`を`try`で呼び、`except`で`e.code == 402`なら`PaymentDeclined`を`raise`
    - `render_book`と`submit_print`を1つの`try`にまとめ、`except`で`cancel_payment`を呼んでから`PrintFailed`を`raise`
    - `capture_payment`・`notify`を呼び、結果を返す
2. `service`（サブワークフロー）：
    - `http.post`、`auth: type: OIDC`、`timeout`
    - `body`に`action`・`order`・`idempotency_key`（`order.order_id + "#" + action`）
    - `retry`：`http.default_retry_predicate`・`max_retries`・`backoff`
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-EVNT-003-H1
```

## 自分で書いてみよう　`CG01-EVNT-003-H2`

**作るファイル：** `gcp/05-evnt/03-workflow/deploy.sh`と`cleanup.sh`

<!-- design:gcp/05-evnt/03-workflow/deploy.sh -->
**`deploy.sh`・`cleanup.sh`の設計**

1. `deploy.sh`：
    - `set -euo pipefail`。`PROJECT_ID`は必ず指定させる。ラベル`project=uitho-cloud`
    - サービスアカウント2つ（まねっこ用・ワークフロー用）。権限の付与は、行き渡るまで待ってやり直す
    - まねっこのアカウントに`datastore.user`。まねっこを非公開のCloud Runで出す（`--source services --function http`）
    - ワークフローのアカウントにだけ`run.invoker`
    - `gcloud workflows deploy --set-env-vars SERVICES_URL=...`
2. `cleanup.sh`：ワークフロー、サービス、サービスアカウント、自動で作られたもの（`cloud-run-source-deploy`のリポジトリなど）。
<!-- /design -->

```bash title="一般形"
gcloud workflows run ワークフロー名 --location リージョン --data='入力のJSON'   # ワークフローを1回動かす
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-EVNT-003-H2
cd gcp/05-evnt/03-workflow
PROJECT_ID=自分のプロジェクトID bash deploy.sh
gcloud workflows run uitho-book-order --location asia-northeast1 \
  --data '{"order":{"order_id":"o0001","scenario":{"print":"rejected"}}}'
```

### 確かめる

実際に動かした結果です。5つの注文で流しました。

| 注文のシナリオ | 結果 | 通った手順 |
|---|---|---|
| ふつう | 成功・10秒 | 与信 → PDF → 入稿 → 確定 → 通知 |
| 印刷会社が2回だけ混む | 成功・14秒 | やり直して、最後まで |
| 印刷会社がずっと混む | 失敗・46秒 | 入稿をあきらめ、**与信を取り消して**PrintFailed |
| 入稿を断られる | 失敗・6秒 | やり直さずに、**与信を取り消して**PrintFailed |
| カードが使えない | 失敗・3秒 | 何もせずにPaymentDeclined |

「ずっと混む」が長いのは、やり直しの間隔のためです。`backoff`で、2・4・8・16秒と、間隔を広げながら待ちます。

**二度押し**

| 試したこと | 結果 |
|---|---|
| Workflowsで、同じ注文を2回実行する | 2回とも成功。外のサービスは5つの操作を2回ずつ呼ばれたが、結果の記録は5つ。2回目は1回目の結果が返り、二重に請求されなかった |

Workflowsには、実行の重なりを止める仕組みがありません。冪等キーを注文のIDから作っていたので、二重の請求を防げました。

**つまずき**

作ったばかりのサービスアカウントに権限を付けると、「存在しない」と言われました。数十秒待つと通ります。`deploy.sh`では、待ってやり直すようにしています。ワークフローの最初の実行も、`run.invoker`が行き渡るまで、`IAM permission denied`（`AuthError`）で失敗しました。約2分後には通りました。

!!! question "考えてみよう　`CG01-EVNT-003-Q2`"

    Workflowsには、同じ注文の実行が重なるのを止める仕組みがありません。この案件では、冪等キーで二重の請求を防ぎました。

    - 同じ注文の実行が、同時に2つ走ると、何が起きますか。冪等キーだけで、困ることはありませんか（取り消しと確定が同時に起きる、など）。
    - 同じ注文の実行を1つにするには、どんな方法がありますか。

## Claudeと答え合わせしよう

```text
CG01-EVNT-003-H1
workflow.yaml を見て、お金だけ押さえたまま終わる道や、二重に請求する道が残っていないか、一緒にたどってください。
```

!!! essential "ここが大事"

    - 失敗を3つに分ける：やり直す、そのまま終える、補償してから終える
    - 補償は、外のサービスの「取り消し」を呼んで1つずつ戻す。取り消しは確実に成功させる
    - やり直しがある限り、冪等キーで二重の請求を防ぐ。キーは、再実行しても変わらないものから作る

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| Workflowsで`AuthError` | ワークフローのサービスアカウントに`run.invoker`があるか。付けた直後なら数分待つ |
| Workflowsで402をやり直している | 独自の`predicate`で、402を`true`にしていないか |

## 片付け

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/05-evnt/03-workflow
PROJECT_ID=自分のプロジェクトID bash cleanup.sh
```

Firestoreの`book_calls`のドキュメントも消します。

!!! next "次の章"

    06章では、さくら書店チェーンの売上データを集めて分析する、データ分析基盤を作ります。
