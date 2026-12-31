---
id: CG01-CAP-002
title: 構成を作る：40件を超えない予約APIを、Cloud Run functions・Firestore・Terraformで
level: クラウド
area: 総合プロジェクト
required: true
time_min: 180
cost: 約1円（関数とFirestoreを数十回。関数のビルド、Artifact Registryに置くイメージを数時間）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-25
sources:
  - title: "Transactions and batched writes（Firestore）"
    url: "https://docs.cloud.google.com/firestore/native/docs/manage-data/transactions"
  - title: "Manage databases（named databases）"
    url: "https://cloud.google.com/firestore/docs/manage-databases"
  - title: "Firestore point-in-time recovery（PITR）"
    url: "https://cloud.google.com/firestore/docs/pitr"
  - title: "google_cloudfunctions2_function（Terraform）"
    url: "https://registry.terraform.io/providers/hashicorp/google/latest/docs/resources/cloudfunctions2_function"
  - title: "Configure log buckets"
    url: "https://cloud.google.com/logging/docs/buckets"
  - title: "Create uptime checks"
    url: "https://cloud.google.com/monitoring/uptime-checks"
---

# 構成を作る：40件を超えない予約APIを、Cloud Run functions・Firestore・Terraformで

## このページでできるようになること

- 「枠の数が40未満のときだけ書く」を、Firestoreのトランザクションで作れる
- 混んでトランザクションが通らないとき、やり直すか、503で送り直してもらうかを決められる
- 関数・データベース・ログ・監視を、Terraformでまとめて作れる
- 作ったAPIを、正しいときと間違ったときの両方で確かめられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/16-cap/02-build/ops/seed_slots.py` | 最初からある（翌週の枠を入れるスクリプト） |
| `gcp/16-cap/02-build/src/main.py`・`requirements.txt` | 自分で作る（`CG01-CAP-002-H1`） |
| `gcp/16-cap/02-build/infra/` | 自分で作る（`CG01-CAP-002-H2`） |

!!! mydiagram "今回作るアーキテクチャ"

    16章の最初のレッスンで描いた自分の構成図（`gcp/16-cap/01-proposal/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の全部（Cloud Run functions・Firestore・ログ・アラート）を、Terraform で
    - 図の「トランザクションで書く」矢印で、どの2つの文書を、どの条件で書くかを書きこもう

## 案件の場面

!!! case "41件目を、どう止めるか"

    **森さん：** 9時ちょうどに、何百人も同時に押しますよね。本当に40件で止まりますか。
    **真壁さん：** 「数えてから書く」を2回に分けると、その間に別の人が書いて41件になる。数えることと書くことを、1つのトランザクションにしよう。
    **真壁さん：** トランザクションの中で枠を読み、40未満なら数を増やして予約を作る。途中でだれかが同じ枠を変えたら、Firestoreが最初からやり直させる。

## まずイメージをつかもう

!!! analogy "例えると"

    トランザクションは、**整理券の機械**に似ています。

    - ボタンを押すと、券が残っていれば1枚出て、残りが1つ減る（予約と、数を増やすことが一緒）
    - 残りが0なら、ボタンを押しても何も出ない（409）
    - 2人が同時に押しても、どちらかがやり直しになり、数がずれない

    **例えが合わないところ：** 大勢が同時に押すと、やり直しが何回も続いて、あきらめることがあります（503）。そのときは、少し待ってから押し直します。

```mermaid
flowchart LR
  C["市民の画面"] --> FN["Cloud Run functions<br>main.py<br>1台80件・最大10台"]
  FN -->|"トランザクション<br>reserved < capacity"| DB[("Firestore<br>uitho-aoba")]
  FN --> LOG["ログのバケット<br>365日"]
  FN --> MON["アラート<br>5xx・p95・外からの確認"]
```

## 仕組みを知ろう

### 1. 文書の形

このシステム専用の、名前付きのデータベース`uitho-aoba`を作ります。

| コレクション | 文書のID | 中身 |
|---|---|---|
| `slots` | `2028-04-03_north` | `date`・`area`・`capacity`（40）・`reserved` |
| `reservations` | `R3F2A…` | `date`・`area`・`items`・`status`・`code_hash`・`created_at` |

空きを見るときは、`slots`を`date`で絞り込みます。5地区の文書を読むので、読み取りは5回です。

### 2. 予約のトランザクション

Pythonのライブラリでは、`@firestore.transactional`を付けた関数の中で読み書きします。

| 順番 | すること |
|---|---|
| 1 | 枠の文書を、トランザクションの中で読む。ないなら`closed`、`reserved >= capacity`なら`full` |
| 2 | 枠の`reserved`を`Increment(1)`で1増やす |
| 3 | 予約の文書を`create`で作る（同じIDがあれば失敗する） |

読んでから書くまでの間に、別のトランザクションが同じ枠を変えると、コミットが失敗します。ライブラリは、関数を最初から自動でやり直します。

### 3. やり直しが尽きたとき

レッスン03の試験で、同じ枠に同時に送ると503が出ました。ログには`ValueError`がありました。ライブラリの決まりでは、やり直しは5回までです。5回で通らないと、`Failed to commit transaction in 5 attempts.`という`ValueError`になります。

そこで、次のようにしました。

- トランザクションの前に、枠をふつうに読む。いっぱいなら、書かずに409を返す
- `ValueError`になったら、0〜0.05×2^回数秒のどこかを乱数で待ち、外側でもう一度（最大6回）
- それでも通らなければ、503を返す。利用者は送り直せる

### 4. 費用といたずらへの備え

| 設定 | 値 | 理由 |
|---|---|---|
| 1台の同時実行 | 80件 | 既定は1件。1件ずつだと、山で台数がすぐ増える |
| 最大の台数 | 10台 | 80件×10台で十分。いたずらで費用が増えすぎない |
| 関数のサービスアカウント | 専用。`roles/datastore.user`を、このデータベースだけに（条件付き） | ほかのデータベースは読めない |
| ログ | 専用のログのバケット（365日）とシンク | `_Default`のバケットは30日。RFPの「記録を1年」 |
| データベースの削除の保護 | 教材では無効 | 確かめたら消すため。本番では有効にする |

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| ☆トランザクション | 読みと書きをまとめ、途中で変わったらやり直す仕組み |
| ☆名前付きのデータベース | `(default)`のほかに作る、名前の付いたFirestoreのデータベース |
| ☆ログのバケット | ログを置く場所。保存する日数を決められる |
| ☆指数バックオフ | やり直すたびに、待つ時間を長くするやり方 |

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`src/main.py`に、ごみの回収の予約を受け付けるAPIを書きます。

- `new_ids`：受付番号と、取り消しの番号を作る
- `route`：メソッドとパスで、枠を見る・予約する・取り消すに分ける
- `FirestoreStore`：Firestoreに予約を書き、枠の数を一緒に変える。ぶつかったら、少し待ってやり直す

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 予約番号と、待ち時間のばらつき | `new_ids`で番号を作り、`FirestoreStore`でやり直す前の待ち時間を決める |

書く前に、新しく使う書き方を、手元で小さく試します。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 予約番号と、待ち時間のばらつき

**目的：** 取り消しの番号は、ほかの人に当てられると、勝手に予約を取り消されてしまいます。`new_ids`は、推測されにくい乱数で番号を作ります。また、ぶつかった人たちが同時にやり直さないように、待ち時間をばらつかせます。

`secrets`は、推測されにくい乱数を作る標準ライブラリです（`random`は、パスワードや番号には使いません）。`secrets.token_hex(5)`は、5バイトの乱数を、16進数の10文字にします。`secrets.token_urlsafe(9)`は、URLで使える12文字を作ります。`.upper()`は、文字列の英字を大文字にします。

`random.uniform(最小, 最大)`は、最小以上・最大以下の小数です。やり直す前に待つ時間を、`random.uniform(0, 上限)`でばらつかせると、ぶつかった人たちが同時にやり直して、また同時にぶつかるのを防げます。

```python title="一般形"
secrets.token_hex(バイト数)   # 推測できない、16進数の文字（バイト数の2倍の長さ）
```

```pycon
>>> import secrets, random
>>> code = "R" + secrets.token_hex(5).upper()
>>> len(code), code[0]
(11, 'R')
>>> len(secrets.token_urlsafe(9))
12
>>> "abc-12".upper()
'ABC-12'
>>> random.seed(1)
>>> [round(random.uniform(0, 0.05 * 2 ** a), 3) for a in range(4)]
[0.007, 0.085, 0.153, 0.102]
```

`0.05 * 2 ** a`は、やり直すたびに上限が2倍になる（0.05、0.1、0.2、0.4秒）待ち方です。

試し終わったら、`exit()`で対話モードを終わります。

## 予約のプログラム　`CG01-CAP-002-H1`

**作るファイル：** `gcp/16-cap/02-build/src/main.py`と`requirements.txt`

<!-- design:gcp/16-cap/02-build/src/main.py -->
**`main.py`の設計**

1. どのクラウドでも同じところ（`route`まで）と、Firestoreに保存するところ（`FirestoreStore`）に分ける。
2. `validate(body)`：`date`は日付、`area`は5地区、`items`は1〜5の整数（`True`はだめ）。よければ`None`、だめなら理由。
3. `new_ids()`：受付番号（`R`と10桁の16進）と、取り消しの番号（推測できない乱数）。`code_hash(code)`：sha256。
4. `route(method, path, query, body, store)`：`(状態コード, 返す辞書)`を返す。
    - `GET /slots`：日付がおかしければ400
    - `POST /reservations`：201で受付番号と取り消しの番号。満杯と受け付けていないは409、混んでいるときは503
    - `GET /reservations/{id}`：見せるのは`id`・`date`・`area`・`items`・`status`だけ。ないときは404
    - `DELETE /reservations/{id}`：番号が違えば403、取り消し済みは409、できたら200
    - ないルートは404
5. 名前や取り消しの番号そのものは保存しない。
6. `FirestoreStore`：`slots`・`reserve`・`get`・`cancel`。予約と取り消しはトランザクションで、枠の数を一緒に変える。
7. `entry(request)`：関数の入口。保存先はインスタンスごとに1つだけ作り、JSONで返す。
<!-- /design -->

`requirements.txt`には、`functions-framework`と`google-cloud-firestore`を書きます。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-CAP-002-H1
```

チェックは、テストの中の偽物の保存先で`route`を確かめます。本物のFirestoreは使いません。

## 構成のコード　`CG01-CAP-002-H2`

**作るファイル：** `gcp/16-cap/02-build/infra/`の中

<!-- design:gcp/16-cap/02-build/infra/ -->
**`infra/`の設計**

1. 3つのファイルで、使う道具と置き場所を決める。
    - `versions.tf`：google ~> 8、archive、random
    - `providers.tf`：`default_labels`で`project`・`lesson`・`system`
    - `backend.tf`：GCS。prefixは`16-cap/gcp`
2. `variables.tf`：`project_id`・`region`・`name`・`max_instances`（10）・`log_retention_days`（365）。
3. `services.tf`：使うAPIを有効にする。`disable_on_destroy = false`。
4. `firestore.tf`：名前付きのデータベース。ネイティブモード・PITR。
5. `function.tf`：コードのバケットとzip、専用のサービスアカウントと条件付きのロール、関数、`allUsers`の`roles/run.invoker`。
6. `logging.tf`：ログのバケット（365日）と、このサービスのログだけを送るシンク。
7. `monitor.tf`：アラートのポリシー（5xx・p95が1秒）と、外からの確認とそのポリシー。
8. `outputs.tf`：`url`（run.appのURL）・`database`・`function`。
<!-- /design -->

```bash
python check.py CG01-CAP-002-H2
```

## 使って確かめよう：作って、呼んでみる

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/16-cap/02-build/infra
PJ=$(gcloud config get-value project)
SB=$(gcloud storage buckets list --format="value(name)" | grep uitho-tfstate)
export GOOGLE_OAUTH_ACCESS_TOKEN=$(gcloud auth print-access-token)
terraform init -backend-config="bucket=$SB"
terraform apply -var project_id=$PJ
```

最初は、149秒たったところで失敗しました。

```text
Error creating UptimeCheckConfig: googleapi: Error 400: A host name should not contain '/'.
```

外からの確認には、ホスト名だけを渡します。関数の`url`（cloudfunctions.netのURL）は、後ろに関数の名前が付きます。そこで、Cloud Runのサービスの`uri`（run.appのURL）を使うように直しました。もう一度`apply`すると、残りの2つが11秒でできました。

枠を入れます。手元から動かすので、`GOOGLE_OAUTH_ACCESS_TOKEN`のトークンを使います。2回目は、すでにある枠を上書きしません。

```bash
U=$(terraform output -raw url)
python ../ops/seed_slots.py --project $PJ --database uitho-aoba --start 2028-04-03
python ../ops/seed_slots.py --project $PJ --database uitho-aoba --start 2028-04-03
```

```text
枠を 25 個入れました（5日 × 5地区のうち）
枠を 0 個入れました（5日 × 5地区のうち）
```

正しいときと、間違ったときを試します。

```bash
curl -s "$U/slots?date=2028-04-03"
R=$(curl -s -X POST "$U/reservations" -H 'content-type: application/json' \
  -d '{"date":"2028-04-03","area":"north","items":2}'); echo $R
ID=$(echo $R | python -c "import sys,json;print(json.load(sys.stdin)['id'])")
CODE=$(echo $R | python -c "import sys,json;print(json.load(sys.stdin)['cancel_code'])")
H='content-type: application/json'
curl -s -X DELETE "$U/reservations/$ID" -H "$H" -d '{"cancel_code":"wrong"}' -w " %{http_code}\n"
curl -s -X DELETE "$U/reservations/$ID" -H "$H" -d "{\"cancel_code\":\"$CODE\"}" -w " %{http_code}\n"
curl -s -X DELETE "$U/reservations/$ID" -H "$H" -d "{\"cancel_code\":\"$CODE\"}" -w " %{http_code}\n"
```

```text
{"date": "2028-04-03", "slots": [{"area": "north", "remaining": 40}, ...]}
{"id": "R…", "cancel_code": "…", "date": "2028-04-03", "area": "north"}
{"result": "forbidden"} 403
{"result": "ok"} 200
{"result": "already"} 409
```

関数は、本文をJSONとして読むので、`content-type: application/json`を付けます。

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `A host name should not contain '/'` | 外からの確認に、run.appのURLのホスト名を渡したか |
| `seed_slots.py`で`DefaultCredentialsError` | `GOOGLE_OAUTH_ACCESS_TOKEN`を入れたか |
| どの日でも409 | 枠を入れたか。`--database`の名前が合っているか |
| 関数が500で、ログに`PermissionDenied` | サービスアカウントの条件の、データベースの名前が合っているか |
| 予約が503 | 同じ枠が混んでいる。レッスン03で扱う |

!!! question "考えてみよう　`CG01-CAP-002-Q1`"

    「先に数を読んで、40未満なら予約を書く」を、トランザクションを使わずに2回の操作で作ると、何が起きますか。

!!! question "考えてみよう　`CG01-CAP-002-Q2`"

    取り消しの番号を、そのままデータベースに保存しない理由は何でしょうか。データベースを読める人が困ることを考えてください。

## Claudeと答え合わせしよう

```text
CG01-CAP-002-H1
main.py の reserve で、やり直しの回数と待ち時間をどう決めたか、一緒に見てください。
```

!!! essential "ここが大事"

    - 「数えてから書く」は、トランザクションで1つにする
    - ライブラリのやり直しには回数の上限がある。尽きたら少し待ってやり直し、続いたら503
    - 関数には専用のサービスアカウントと、このデータベースだけの権限を付ける
    - ログは、保存の日数を決めた専用のバケットに送る
    - 構成は全部コードにし、ラベルで印を付ける

## 片付け

レッスン03で、このAPIに負荷をかけます。続けて進めるなら、そのまま残します。今日はここまでにするなら、消します。

```bash
terraform destroy -var project_id=$PJ
```

!!! next "次のレッスン"

    次は、負荷試験と障害の試験です。100件を同時に送ってもちょうど40件になるか、設定を壊したら気づけるかを確かめます。
