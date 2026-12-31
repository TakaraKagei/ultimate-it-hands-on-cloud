---
id: CG01-DATA-003
title: 毎朝の集計を自動化する：品質チェックと、やり直せる集計
level: クラウド
area: データ分析基盤
required: true
time_min: 240
cost: 1円未満（Cloud Schedulerは請求先アカウントごとに3つまで無料）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Execute jobs on a schedule（Cloud Run）"
    url: "https://cloud.google.com/run/docs/execute/jobs-on-schedule"
  - title: "Cloud Scheduler pricing"
    url: "https://cloud.google.com/scheduler/pricing"
  - title: "Multi-statement transactions（BigQuery）"
    url: "https://cloud.google.com/bigquery/docs/transactions"
---

# 毎朝の集計を自動化する：品質チェックと、やり直せる集計

## このページでできるようになること

- 届いたデータを、集計の前に確かめる処理を書ける（届いていない店、POSと合わない数字、重複）
- 何回動いても同じ結果になる集計（その日を消してから入れる）を、BigQueryのトランザクションで作れる
- Cloud Run ジョブとCloud Schedulerで、毎朝6時に動かせる
- やり直すべき失敗と、人が確かめるべき失敗を分け、失敗に気づく仕組みを付けられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/06-data/03-daily/job/checks.py`・`engines.py`・`main.py` | 自分で作る（`CG01-DATA-003-H1`） |
| `gcp/06-data/03-daily/sql/bq_daily_summary.sql` | 自分で作る（日別の集計の表） |
| `gcp/06-data/03-daily/job/requirements.txt`・`Dockerfile`、`deploy.sh`・`cleanup.sh` | 自分で作る（`CG01-DATA-003-H2`） |

02のレッスン（BigQuery）のデータが、残っている前提です。片付けてしまったときは、もう一度作ってから始めます。

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 1円未満。Cloud Schedulerは請求先アカウントごとに3つまで無料。1回の集計で読むのは数MB |
| かかる時間 | `deploy.sh`は1分ほど（コンテナのビルドを含む） |
| 作るもの | Cloud Run ジョブ、Cloud Scheduler、サービスアカウント2つ |

!!! mydiagram "今回作るアーキテクチャ"

    06章の最初のレッスンで描いた自分の構成図（`gcp/06-data/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の中の**Cloud Scheduler・Cloud Run ジョブ**（毎朝の集計）です
    - 品質の確かめで止まったとき、図のどこまでデータが進むかを書きこもう

## 案件の場面

!!! case "2店が届いていなかった"

    **お客さま 竹内さん：** 先月、2店のCSVが届いていなかったのに気づかず、少ない売上のまま役員会に出してしまいました。毎朝自動にしたら、もっと気づかなくなりませんか？
    **先輩 真壁さん：** 自動にするなら、確かめるのも自動にします。POSは、店ごとの件数と合計を別に送っています。それと合わなければ、集計せずに知らせます。少ない数字を出すより、「まだ出せません」のほうがずっといいです。

## まずイメージをつかもう

!!! analogy "例えると"

    毎朝の集計は、**レジ締め**です。

    - 閉店後、レジの中のお金を数え、レシートの合計と合わせる（POSの`control`と照合）
    - 合わなければ、売上として記帳しない。原因を調べてから記帳する
    - 記帳をやり直すときは、その日のページを消してから書き直す（二重に記帳しない）

    **例えが合わないところ：** お店のレジ締めは、合わなくても翌日の営業は始められます。集計は、合わないまま出すと、役員会の判断を誤らせます。だから「出さない」を選びます。

```mermaid
flowchart TD
  T["毎朝6時（日本時間）<br>Cloud Scheduler"] --> J["ジョブ（前日の分）"]
  J --> C{"確かめる<br>店はそろった？<br>POS と合う？<br>重複は？"}
  C -->|"問題あり"| F["集計しない<br>失敗として終える"]
  F --> A["アラーム → 担当者"]
  C -->|"問題なし"| L["その日を消してから入れる<br>sales・daily_summary"]
```

## 仕組みを知ろう

### 1. 何を確かめるか

| 確かめること | 見つけるもの |
|---|---|
| 店の一覧にある店が、全部届いているか | 先月の「2店が届いていない」 |
| 店ごとの件数と合計が、POSの`control`と合うか | 途中で切れたファイル、書き換え |
| 金額 ＝ 数量 × 単価 − 値引き | 計算の誤り、書き換え |
| `sale_id`が重ならないか | 送り直しで、同じ行が2回入った |
| ファイルの日付と、売上の日付が同じか | 違う日のファイルを置いた |

確かめるのは、届いたままの`raw_sales`です。分析用の表へ入れる前に止めます。

### 2. やり直せる集計（冪等）

集計を2回動かしても、1日分だけになるようにします。方法は「その日を消してから入れる」です。

BigQueryでは、`BEGIN TRANSACTION`の中で、`DELETE`してから`INSERT`します。途中で落ちたら、全部が取り消されます。消しただけで止まることはありません。

12月22日を2回集計しても、`sales`の12月22日は16,345行のままでした。

### 3. やり直す失敗と、やり直さない失敗

| 失敗 | 例 | どうするか |
|---|---|---|
| データの問題 | 店が届いていない、合計が合わない | やり直さない。失敗として終え、人が確かめる |
| 一時的な失敗 | 呼び出しの混雑 | Schedulerが、呼び出しをやり直す |

データの問題は、何度動かしても同じです。Cloud Run ジョブは`--max-retries 0`にします。失敗は、ジョブの実行の状態と、ログの`severity: ERROR`で気づきます。

### 4. 毎朝6時に動かす

| 項目 | 内容 |
|---|---|
| 仕組み | Cloud Scheduler → Cloud Run ジョブ |
| 時刻帯 | `--time-zone Asia/Tokyo` |
| 呼び方 | `…/jobs/ジョブ名:run`をPOST（サービスアカウントのOAuth） |

時刻帯を書かないと、UTCの6時（日本時間の15時）に動きます。ジョブは、日付を渡されなければ「日本時間の前日」を集計します。届くのが遅れた日の分は、日付を渡して手で動かします。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>データ品質チェック | データを使う前に、欠け・重複・食い違いがないかを確かめること |
| <span class="term-star">★</span>冪等（べきとう） | 何回動かしても、1回動かしたのと同じ結果になること |
| ☆照合（コントロールトータル） | 別に送られた件数や合計と、届いたデータを突き合わせること |
| ☆Cloud Run ジョブ | リクエストを待たず、最後まで動いて終わる処理を、コンテナで動かす仕組み |

!!! question "考えてみよう　`CG01-DATA-003-Q1`"

    ある朝、S017の店だけCSVが届かず、集計が止まりました。店に確かめると、POSの故障で、届くのは明日の昼だそうです。

    - 39店分だけで、今朝の数字を出すべきですか。だれが、何をもとに決めますか。
    - 出すと決めたとき、仕組みのどこを変えますか。明日S017が届いたら、どうしますか。

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`job/`の3つのファイルで、毎朝、前の日の売上を確かめてから集計するCloud Runのジョブを作ります。

- `checks.py`：お店から届いた件数・金額の控えと、実際のデータを比べて、問題を一覧にする
- `engines.py`の`BigQueryEngine`：BigQueryにクエリを流して、結果を受け取る。前の日のデータを消してから入れ直す
- `main.py`：問題がなければ集計し、あれば止めてログに出す

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | BigQueryのクエリを流し、結果を辞書で受け取る | `BigQueryEngine`の`read_control`・`stores`・`raw_stats`・`load_day` |

**目的：** `BigQueryEngine`は、日付を入れたクエリを流し、結果をお店ごとの辞書のリストにして返します。読みすぎてお金がかからないように、1回に読む量の上限も付けます。

`engines.py`では、PythonからBigQueryにクエリを流します。BigQueryのライブラリ（`google-cloud-bigquery`）は、関数の`requirements.txt`に書いてCloud Runの側で入れるので、手元では表で確かめます。

| 書き方 | すること |
|---|---|
| `bigquery.Client(project=…)` | BigQueryのクライアントを作る |
| `bq.query(SQL, job_config=cfg)` | クエリを流す。ジョブが返る |
| `ジョブ.result()` | 終わるまで待って、行を1つずつ返す（`for`で回せる）。1行は、`r["列の名前"]`で値を取り出せ、`dict(r)`で辞書になる |
| `bigquery.QueryJobConfig(query_parameters=[…], maximum_bytes_billed=…)` | クエリの設定。`maximum_bytes_billed`を超えて読むクエリは、課金なしで止まる |
| `bigquery.ScalarQueryParameter("d", "DATE", day)` | SQLの`@d`に入れる値（名前・種類・値）。値を文字列でSQLにつなげないので、安全 |
| `gcs.bucket(…).blob(…).download_as_text()` | Cloud Storageのオブジェクトを、文字列で読む（05章の`download_as_bytes`の文字列版） |

`result()`が、クエリが終わるまで待ってくれます。自分で`while`を書いて待つ必要はありません。行は、列の名前で値を取り出せます。

```python
cfg = bigquery.QueryJobConfig(query_parameters=[bigquery.ScalarQueryParameter("d", "DATE", "2026-03-01")])
rows = [dict(r) for r in bq.query("SELECT store_id, COUNT(*) AS lines FROM ds.raw_sales WHERE dt = @d GROUP BY store_id", job_config=cfg).result()]
# rows → [{"store_id": "S01", "lines": 120}, {"store_id": "S02", "lines": 98}]
```

BigQueryの結果は、列の種類のまま（数は`int`）返ります。

## 自分で書いてみよう　`CG01-DATA-003-H1`

**作るファイル：** `gcp/06-data/03-daily/job/checks.py`・`engines.py`・`main.py`

<!-- design:gcp/06-data/03-daily/job/main.py -->
**ジョブの設計**

1. `checks.py`（クラウドのサービスを呼ばない）：
    - `parse_control(text)`：`store_id,lines,amount`のCSVを、数にして返す
    - `compare(stats, control, expected_stores)`：問題の文の一覧を返す。空なら集計してよい
2. `engines.py`（`BigQueryEngine`）：
    - `read_control`・`stores`・`raw_stats`・`load_day`を持つ
    - `raw_stats`：店ごとの`lines`・`amount`・`bad_amount`・`ids`・`bad_date`（1回のクエリで）
    - `load_day`：トランザクションの中で、その日を`DELETE`してから`INSERT`（`sales`と`daily_summary`）
    - ジョブに`maximum_bytes_billed`
3. `main.py`：
    - `run(day, engine)`：`control`を読めなければ、または問題があれば、ログ（`severity: ERROR`と問題の一覧）を出して`QualityError`
    - 問題がなければ`load_day`を1回呼び、`{"day", "stores", "lines"}`を返す
    - Cloud Run ジョブの入口（`TARGET_DATE`か引数の日付。`QualityError`なら終了コード1）
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-DATA-003-H1
```

## 自分で書いてみよう　`CG01-DATA-003-H2`

**作るファイル：** `gcp/06-data/03-daily/job/requirements.txt`・`Dockerfile`と、`deploy.sh`・`cleanup.sh`

<!-- design:gcp/06-data/03-daily/deploy.sh -->
**`deploy.sh`の設計**

1. `Dockerfile`：`python:3.13-slim`、`requirements.txt`を入れ、3つのファイルをコピー。`USER nobody`で動かす。
2. `deploy.sh`：
    - 日別の集計の表を作る。サービスアカウント2つ（ジョブ用・Scheduler用）
    - ジョブ用：プロジェクトの`bigquery.jobUser`、`GRANT … ON SCHEMA uitho_sakura`で`dataEditor`、バケットの`objectViewer`
    - `gcloud run jobs deploy --source job --max-retries 0`
    - Scheduler用に、このジョブの`run.invoker`。`gcloud scheduler jobs create http`（`--time-zone Asia/Tokyo`・`…:run`のURI・`--oauth-service-account-email`）
3. `cleanup.sh`：Scheduler、ジョブ、権限、サービスアカウント。ビルドのときに自動で作られたものも。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-DATA-003-H2
cd gcp/06-data/03-daily
PROJECT_ID=自分のプロジェクトID SUFFIX=02の値 bash deploy.sh
gcloud run jobs execute uitho-sakura-daily --region asia-northeast1 --wait \
  --update-env-vars TARGET_DATE=2026-12-22
```

### 確かめる

実際に動かした結果です。12月23日の分は、`make_sales.py --days 357`で作り、わざと壊して置きました。

| 試したこと | 結果 |
|---|---|
| 12月22日をもう一度集計（すでに入っている） | 成功・35秒。`sales`の12月22日は16,345行のまま |
| 12月23日：S017のCSVを置かずに実行 | 失敗・20秒。ログに`S017: 売上の CSV が届いていない` |
| S017を置いてから、もう一度実行 | 成功・37秒。日別の集計は40店・17,769行・25,852,723円（POSの合計と一致） |
| `gcloud scheduler jobs run`で、Schedulerから動かす | 日付なしで起動し、前日（12月22日）を集計して成功 |

S017がないときのログには、問題の一覧が出ます。12月23日のS005の1行の金額を1,000円増やし、別の1行を2回入れたときは、次のように3件の問題が出ます。

```text
{"severity": "ERROR", "message": "2026-12-23: 届いたデータに問題があるので、集計しない",
 "issues": ["S005: 件数・合計が POS と合わない（届いた 512件・744022円、POS 511件・741780円）",
            "S005: 金額 ≠ 数量×単価−値引き の行が 1件", "S005: 同じ sale_id の行がある（1件）"]}
```

!!! question "考えてみよう　`CG01-DATA-003-Q2`"

    いまの品質チェックは、POSが送る`control`と比べています。

    - POSの不具合で、売上のCSVと`control`の両方が同じように間違っていたら、このチェックで気づけますか。
    - 「いつもと違う」ことに気づくには、ほかにどんなチェックが考えられますか（前の週の同じ曜日、店の大きさ、など）。誤って止めすぎないためには、何に気をつけますか。

## Claudeと答え合わせしよう

```text
CG01-DATA-003-H1
engines.py の BigQueryEngine.load_day で、INSERT の途中でジョブが止まったら、表はどうなるか。次の朝のジョブで直るか、一緒にたどってください。
```

!!! essential "ここが大事"

    - 自動にするなら、確かめるのも自動に。POSの件数と合計と照合し、合わなければ集計しない
    - 集計は「その日を消してから入れる」。何回動いても1日分。トランザクションでまとめる
    - データの問題はやり直さない。失敗として終え、人に知らせる
    - Schedulerの時刻帯は`Asia/Tokyo`と書く。書かないとUTC

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| Cloud Run ジョブで`Access Denied`（BigQuery） | ジョブのサービスアカウントに、プロジェクトの`bigquery.jobUser`と、データセットの`dataEditor`があるか |
| Schedulerから起動されない | Scheduler用のサービスアカウントに、ジョブの`run.invoker`があるか。URIが`…/jobs/ジョブ名:run`か |
| 同じ日の行が2倍になる | `INSERT`の前に、その日を`DELETE`しているか |
| 15時に動いた | 時刻帯を書いたか（書かないとUTCの6時） |

## 片付け

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/06-data/03-daily
PROJECT_ID=自分のプロジェクトID bash cleanup.sh
```

04のレッスンを続けてやらないなら、02の片付けもします。

!!! next "次のレッスン"

    次のレッスンでは、店長は自分の店だけ、会員番号は2人だけ、という権限を作ります。BigQueryの承認済みビューで、見てよい行と列を分けます。
