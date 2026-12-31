---
id: CG01-DATA-004
title: データの権限を設計する：承認済みビュー・会員キー・自分の店だけ
level: クラウド
area: データ分析基盤
required: true
time_min: 180
cost: 無料枠の中
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Authorized views（BigQuery）"
    url: "https://cloud.google.com/bigquery/docs/authorized-views"
  - title: "Introduction to row-level security（BigQuery）"
    url: "https://cloud.google.com/bigquery/docs/row-level-security-intro"
  - title: "JOBS view（BigQuery INFORMATION_SCHEMA）"
    url: "https://cloud.google.com/bigquery/docs/information-schema-jobs"
---

# データの権限を設計する：承認済みビュー・会員キー・自分の店だけ

## このページでできるようになること

- 見る人ごとにデータセットを分け、承認済みビューで「元の表は見せずに、ビューだけ見せる」を作れる
- 会員番号の代わりに、秘密の文字を混ぜたハッシュ（会員キー）を見せる設計ができる
- 対応表と`SESSION_USER()`で、店長に自分の店の行だけを見せられる
- だれが、どの表を読んだか（断られたかも）を、記録で確かめられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/06-data/04-access/sql/bq_tables.sql`・`bq_views.sql` | 自分で作る（`CG01-DATA-004-H1`） |
| `gcp/06-data/04-access/grant.sh`・`authorize_views.py`・`cleanup.sh` | 自分で作る（`CG01-DATA-004-H2`） |

02・03のレッスンのデータ（BigQueryの`uitho_sakura`と、日別の集計）が、残っている前提です。

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 無料枠の中 |
| かかる時間 | 1時間ほど（試しに使う「見る人」のサービスアカウントを作り、なりすまして確かめる） |
| 作るもの | データセット2つ、ビュー2つ、表2つ、試験用のサービスアカウント2つ |

!!! mydiagram "今回作るアーキテクチャ"

    06章の最初のレッスンで描いた自分の構成図（`gcp/06-data/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図の「承認済みビュー」の中身を作り、見てよい範囲を決めます
    - 図の各矢印に、だれがどの列・どの行を見られるかを書きこもう

## 案件の場面

!!! case "会員番号を共有フォルダに置いてしまった"

    **お客さま 竹内さん：** 前に、会員番号の入った表を、全員が見られる共有フォルダに置いてしまいました。今度は、仕組みで防ぎたいです。
    **先輩 真壁さん：** 見る人ごとに「窓」を作りましょう。元の表には、会員番号を見てよい2人しか入れません。分析担当には会員番号の代わりのキーを、店長には自分の店だけを、窓から見せます。

## まずイメージをつかもう

!!! analogy "例えると"

    承認済みビューは、**金庫室の受付の窓口**です。

    - 金庫室（元のデータセット）には、許された2人しか入れない
    - 窓口の係（ビュー）は、金庫室に入る許可を持っている。客の代わりに中から取ってきて、見せてよい部分だけを渡す
    - 窓口は客ごとに分ける。店長の窓口では、名札（`SESSION_USER()`）を見て、その店の書類だけを渡す

    **例えが合わないところ：** 本物の窓口の係は、客の顔を見て臨機応変に判断します。ビューは、書いたSQLのとおりにしか動きません。ビューのSQLに抜けがあれば、そのまま見えてしまいます。

```mermaid
flowchart LR
  subgraph raw["uitho_sakura（2人だけ）"]
    S[("sales<br>会員番号あり")]
    D[("daily_summary")]
    M[("store_managers<br>secrets")]
  end
  subgraph an["uitho_sakura_analytics"]
    V1["ビュー sales<br>会員キー"]
  end
  subgraph st["uitho_sakura_store"]
    V2["ビュー daily_summary<br>自分の店だけ"]
  end
  S --> V1
  M --> V1
  D --> V2
  M --> V2
  A["分析担当（3人）"] --> V1
  K["店長（40人）"] --> V2
```

## 仕組みを知ろう

### 1. 承認済みビュー

ふつうのビューは、見る人が元の表の権限も持っていないと読めません。承認済みビューは、ビューそのものに元のデータセットを読む許可を与えます。見る人には、ビューのデータセットの閲覧（`bigquery.dataViewer`）と、クエリを流す権限（プロジェクトの`bigquery.jobUser`）だけを付けます。元のデータセットの権限は付けません。

承認は、元のデータセットのアクセスの一覧に、ビューを足して行います。コンソールでは、元のデータセットの「共有」→「ビューを承認」です。このレッスンでは、`bq show`で一覧を取り出し、ビューを足して`bq update`で戻す小さなスクリプトにしました。

### 2. 会員キー

会員番号をそのままハッシュにすると、会員番号は「M＋7桁」なので、1,000万通りを試せば戻せます。秘密の文字（salt）を混ぜてからハッシュにします。saltは元のデータセットの表に置き、分析担当には見せません。同じ会員は同じキーになるので、「11月に2日以上来た会員」は数えられます。

### 3. 店長に自分の店だけ

| 方法 | 書き方 | 向いているとき |
|---|---|---|
| 行レベルのセキュリティ | `CREATE ROW ACCESS POLICY … GRANT TO (…) FILTER USING (store_id = 'S001')`を店ごとに | 人数が少なく、条件が単純 |
| 対応表とビュー | 対応表（だれ・どの店）と`SESSION_USER()`で絞るビュー | 人が入れ替わる。40店を1つのビューで |

店長は異動します。対応表なら、表の1行を直すだけです。このレッスンでは、対応表とビューにしました。

### 4. だれが見たかを残す

BigQueryでは、`INFORMATION_SCHEMA.JOBS_BY_PROJECT`で、だれが、どの表を読むクエリを流したかが分かります。断られたクエリも、`accessDenied`として残ります。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>承認済みビュー | 元のデータセットを読む許可を与えたビュー。見る人は、元の表の権限なしにビューを読める |
| <span class="term-star">★</span>仮名化 | 個人を直接表す値を、別の値に置き換えること。元の値と結びつける情報（salt）は別に守る |
| ☆salt | ハッシュの前に混ぜる秘密の文字。総当たりで元の値に戻すことを防ぐ |
| ☆行レベルのセキュリティ | 見る人によって、表の中の見える行を変える仕組み |

!!! question "考えてみよう　`CG01-DATA-004-Q1`"

    分析担当の1人が、会員キーごとの買い上げを見ていて「この会員キーの人に、お礼のクーポンを送りたい」と言いました。

    - 分析担当は、会員キーから会員番号に戻せますか。戻せるのはだれですか。
    - この依頼に、どう応えますか。会員番号を見てよい2人と、どう役割を分けますか。

## 自分で書いてみよう　`CG01-DATA-004-H1`

**作るファイル：** `gcp/06-data/04-access/sql/bq_tables.sql`・`sql/bq_views.sql`

<!-- design:gcp/06-data/04-access/sql/bq_views.sql -->
**BigQueryの権限の設計**

1. `bq_tables.sql`：
    - 元のデータセットに、対応表`store_managers`（`principal`・`store_id`）と、`secrets`（`salt`）
    - `salt`は、まだなければ1行だけ入れる（`GENERATE_UUID()`のハッシュ）
2. `bq_views.sql`：
    - データセット`uitho_sakura_analytics`と`uitho_sakura_store`（東京）
    - `uitho_sakura_analytics.sales`：会員番号の代わりに`member_key`（`TO_HEX(SHA256(CONCAT(salt, member_id)))`）。`SELECT *`にしない
    - `uitho_sakura_store.daily_summary`：対応表と結合し、`principal = SESSION_USER()`で絞る
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-DATA-004-H1
```

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`authorize_views.py`に、分析する人がビューだけを通して、元の表を読めるようにする（ビューを承認する）プログラムを書きます。`bq`コマンドで、元のデータセットのアクセスの一覧を読み、ビューを足して書き戻します。

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | コマンドを動かす：subprocess | `bq show`でアクセスの一覧を読み、`bq update`で書き戻す |
| 2 | 一時的なファイル：tempfile | `bq update --source`に渡す設定のファイルを作る |
| 3 | すでにあれば足さない | アクセスの一覧に、同じビューを2回足さない |

`authorize_views.py`は、Pythonから`bq`コマンドを動かします。書く前に、その書き方を、手元で小さく試します。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 1. コマンドを動かす：subprocess

**目的：** `authorize_views.py`は、Pythonの中から`bq`コマンドを動かして、結果のJSONを受け取ります。

`subprocess`は、Pythonから別のコマンドを動かす標準ライブラリです。コマンドは、空白で分けた**リスト**にして渡します（`["bq", "show", …]`）。1つの文字列で渡すより、空白や記号の入った値を、そのまま安全に渡せます。

| 書き方 | すること |
|---|---|
| `subprocess.check_output([…])` | コマンドを動かし、画面に出た文字をバイト列で返す |
| `subprocess.check_call([…])` | コマンドを動かす。出た文字は、そのまま画面に出る |

どちらも、コマンドが失敗する（終了コードが0でない）と、`subprocess.CalledProcessError`が起きて、そこで止まります。失敗したまま、気づかずに先へ進むことがありません。

```pycon
>>> import json, subprocess, sys
>>> out = subprocess.check_output([sys.executable, "-c", "import json; print(json.dumps({'access': [{'role': 'READER'}]}))"])
>>> out
b'{"access": [{"role": "READER"}]}\n'
>>> json.loads(out)["access"]
[{'role': 'READER'}]
>>> try:
...     subprocess.check_call([sys.executable, "-c", "raise SystemExit(3)"])
... except subprocess.CalledProcessError as e:
...     print("失敗", e.returncode)
...
失敗 3
```

ここでは`bq`の代わりに、`sys.executable`（いま動いているPythonの場所）で、小さなPythonを動かしました。`json.loads`は、バイト列のままでも読めます。

### 2. 一時的なファイル：tempfile

**目的：** `bq update`は、新しい設定をファイルで受け取ります。そのためのファイルを、一時的に作ります。

`bq update --source ファイル`は、ファイルで設定を受け取ります。`tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)`は、名前の付いた一時的なファイルを作ります。置き場所は、OSの一時フォルダです。`.name`がファイルの場所です。`delete=False`は、閉じても消さない指定で、`with`を出たあと、別のコマンドに渡せます。`json.dump(値, ファイル)`は、値をJSONにしてファイルに書きます（`json.dumps`は文字列を返す、`json.dump`はファイルに書く）。

```python title="一般形"
with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:   # 名前の付いた一時的なファイル
    f.write(中身)
os.remove(f.name)                                                         # ファイルを消す
```

```pycon
>>> import tempfile, os
>>> with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
...     json.dump({"access": [{"role": "READER"}]}, f)
...
>>> f.name.endswith(".json")
True
>>> open(f.name).read()
'{"access": [{"role": "READER"}]}'
>>> os.remove(f.name)
```

`os.remove(パス)`は、ファイルを消します。

### 3. すでにあれば足さない

**目的：** `grant.sh`を何回動かしても、アクセスの一覧に同じビューが何個も並ばないようにします。

辞書のリストでも、`in`で「同じ中身のものがあるか」を調べられます。2回動かしても、1回だけ入ります。

```pycon
>>> access = [{"role": "READER"}]
>>> entry = {"view": {"datasetId": "shop_views", "tableId": "store_sales"}}
>>> for _ in range(2):
...     if entry not in access:
...         access.append(entry)
...
>>> len(access)
2
```

試し終わったら、`exit()`で対話モードを終わります。

## 自分で書いてみよう　`CG01-DATA-004-H2`

**作るファイル：** `gcp/06-data/04-access/grant.sh`・`authorize_views.py`・`cleanup.sh`

<!-- design:gcp/06-data/04-access/grant.sh -->
**権限の付け方の設計**

1. `authorize_views.py`：元のデータセットのアクセスの一覧に、`{"view": {…}}`を足して`bq update`。すでにあれば足さない。
2. `grant.sh`：表とビューを作り、承認し、`GRANT … ON SCHEMA`でビューのデータセットの`dataViewer`と、プロジェクトの`jobUser`を付ける。
3. `cleanup.sh`：ビューのデータセット2つ、付けた権限、対応表と`secrets`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-DATA-004-H2
```

試験用に、「見る人」のサービスアカウントを2つ作り、なりすまして確かめます（自分のアカウントに、そのサービスアカウントの`iam.serviceAccountTokenCreator`を付けます）。

```bash
cd gcp/06-data/04-access
P=自分のプロジェクトID
gcloud iam service-accounts create uitho-sakura-analyst
gcloud iam service-accounts create uitho-sakura-s001
for sa in uitho-sakura-analyst uitho-sakura-s001; do
  gcloud iam service-accounts add-iam-policy-binding $sa@$P.iam.gserviceaccount.com \
    --member "user:$(gcloud config get account)" --role roles/iam.serviceAccountTokenCreator
done
PROJECT_ID=$P ANALYSTS=serviceAccount:uitho-sakura-analyst@$P.iam.gserviceaccount.com \
  STORE_MANAGERS=serviceAccount:uitho-sakura-s001@$P.iam.gserviceaccount.com bash grant.sh
bq query --use_legacy_sql=false \
  "INSERT INTO uitho_sakura.store_managers VALUES ('uitho-sakura-s001@$P.iam.gserviceaccount.com', 'S001')"
```

なりすましてクエリを流すには、REST APIを使うのが確実です。`gcloud auth print-access-token --impersonate-service-account=…`でトークンをもらいます。そのトークンで、`bigquery/v2/projects/…/queries`にPOSTします。

### 確かめる

実際に試した結果です。

**分析担当のサービスアカウント**

| クエリ | 結果 |
|---|---|
| 元の表`uitho_sakura.sales` | `Access Denied` |
| ビュー：11月3日の行数・会員キーのある行・会員キーの種類 | 11,340行・4,774・4,603 |
| ビューから`member_id`を選ぶ | `Unrecognized name: member_id` |
| `uitho_sakura.secrets` | `Access Denied` |
| ビュー：11月に2日以上来た会員 | 56,867人のうち47,297人 |
| 店長のビュー | `Access Denied` |

**S001の店長のサービスアカウント**

| クエリ | 結果 |
|---|---|
| 店長のビュー：店ごとの行数 | S001だけ・16行（2日 × 8ジャンル） |
| 分析担当のビュー | `Access Denied` |
| 元の`daily_summary` | `Access Denied` |

`INFORMATION_SCHEMA.JOBS_BY_PROJECT`には、断られたクエリも`accessDenied`として残りました。ビュー経由のクエリでは、読んだ表として、元の表（`uitho_sakura.sales`・`uitho_sakura.secrets`）が記録されました。

!!! question "考えてみよう　`CG01-DATA-004-Q2`"

    来年、店長が自分の店の「会員の買い上げ上位10人」を見たい、と言い出しました。

    - いまの`uitho_sakura_store`に、何を足せば応えられますか。会員番号・会員キーのどちらを見せますか。
    - 行レベルのセキュリティ（`ROW ACCESS POLICY`）で作るとしたら、対応表とビューと比べて、何が変わりますか。

## Claudeと答え合わせしよう

```text
CG01-DATA-004-H1
bq_views.sql と grant.sh を見て、新しく来た店長（まだ対応表にいない人）が店長のビューを読んだら、何が見えるか一緒にたどってください。
```

!!! essential "ここが大事"

    - 元の表には、見てよい人だけ。ほかの人には、承認済みビューのデータセットだけを見せる
    - 会員番号は、saltを混ぜたハッシュ（会員キー）に置き換える。saltは見せない
    - 人が入れ替わる権限は、対応表と`SESSION_USER()`で。表の1行を直すだけにする
    - 行・列ごとの権限は、ビューで作れる。ビューのSQLの抜けは、そのまま見えてしまうので、確かめる
    - だれが見たか・断られたかを、記録で確かめられるようにする

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| ビューを読むと`Access Denied` | ビューを、元のデータセットで承認したか。見る人に`jobUser`があるか |
| 店長のビューが0行 | 対応表の`principal`が、`SESSION_USER()`と同じ文字か（サービスアカウントはメールアドレス） |

## 片付け

06章で作ったものを、すべて消します。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/06-data
P=自分のプロジェクトID
(cd 04-access && PROJECT_ID=$P ANALYSTS=serviceAccount:uitho-sakura-analyst@$P.iam.gserviceaccount.com \
  STORE_MANAGERS=serviceAccount:uitho-sakura-s001@$P.iam.gserviceaccount.com bash cleanup.sh)
for sa in uitho-sakura-analyst uitho-sakura-s001; do
  gcloud iam service-accounts delete $sa@$P.iam.gserviceaccount.com --quiet
done
(cd 03-daily && PROJECT_ID=$P bash cleanup.sh)
(cd 02-bigquery && PROJECT_ID=$P SUFFIX=02の値 bash cleanup.sh)
bq ls; gcloud storage ls
```

最後の2つのコマンドで、`uitho_sakura`のデータセットと、`uitho-sakura`のバケットが残っていないことを確かめます。

!!! next "次の章"

    07章では、ひなた農園の温室のセンサーから届く大量のデータを、流れのまま処理する仕組み（ストリーミング）を作ります。
