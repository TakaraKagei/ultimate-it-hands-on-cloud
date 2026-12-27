---
id: CG01-CNTR-001
title: 要件と設計：Dockerfileのレビューと動かす場所
level: クラウド
area: コンテナのAPI
required: true
time_min: 180
cost: 無料（手元のDockerを使う）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Dockerfile reference"
    url: "https://docs.docker.com/reference/dockerfile/"
  - title: "Building best practices（Docker Docs）"
    url: "https://docs.docker.com/build/building/best-practices/"
  - title: "Container runtime contract（Cloud Run）"
    url: "https://cloud.google.com/run/docs/container-contract"
  - title: "Cloud Run pricing"
    url: "https://cloud.google.com/run/pricing"
  - title: "Firestore pricing（Free quota）"
    url: "https://cloud.google.com/firestore/pricing"
---

# 要件と設計：Dockerfileのレビューと動かす場所

## このページでできるようになること

- 要件から構成図を描き、AIのレビューを手がかりに直せる
- 受け取ったDockerfileの問題点を、理由と一緒に指摘して直せる
- Cloud Run・Cloud Run functions・Kubernetes（GKE）・仮想マシンを、要件と費用で比べて選べる
- 費用の大きな部分がどこか（コンテナか、ネットワークか）を、数字で見つけられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/03-cntr/01-requirements/hearing.md` | 最初からある（ヒアリングのメモ） |
| `gcp/03-cntr/01-requirements/Dockerfile.draft` | 最初からある（委託先のDockerfile） |
| `gcp/03-cntr/01-requirements/pricing.yml` | 最初からある（料金） |
| `gcp/03-cntr/app/` | 最初からある（`app.py`・`requirements.txt`・`make_token.py`） |
| `gcp/03-cntr/app/Dockerfile`・`.dockerignore` | 自分で作る（`CG01-CNTR-001-H1`） |
| `gcp/03-cntr/01-requirements/design.yml` | 自分で作る（`CG01-CNTR-001-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 無料。手元のDocker（中級で入れたもの）でイメージを作る |
| かかる時間 | イメージの作成に1分ほど（はじめはベースイメージの取得に時間がかかる） |
| 気をつけること | `Dockerfile.draft`の`QR_SECRET`は、練習用の偽の値です |
| `gcp/03-cntr/01-requirements/architecture.drawio` | 自分で描く（`CG01-CNTR-001-D1`） |

## 案件の場面

!!! case "委託先からの引き継ぎ"

    **お客さま 早瀬さん：** 委託先からDockerfileをもらいました。「動くことは動く」そうです。これをクラウドに載せればいいですか？
    **先輩 真壁さん：** 載せる前に、中身を見せてください。イメージに何が入っているかで、安全さも費用も変わります。

## まず想像で構成図を描こう　`CG01-CNTR-001-D1`

仕組みを学ぶ前に、頭の中にある構成を、図にしてみます。まちがえてかまいません。描いた図はClaudeにレビューしてもらって直し、**この章で作るアーキテクチャ**として、章の最後まで使います。

**作るファイル：** `gcp/03-cntr/01-requirements/architecture.drawio`

!!! tip "draw.ioの使い方"

    使い方は、01章の「[まず想像で構成図を描こう](../01-web/01-requirements.md)」にまとめてあります。アイコンは、左下の「その他の図形」で「Google」と検索し、「Google Cloud Platform 2026」をオンにします。図形には役割の分かる名前を付け、矢印の両端を図形につなぎます。AIに見えている形は、`python diagram.py gcp/03-cntr/01-requirements/architecture.drawio`で確かめられます。

### 描くもの

描き方は2つから選べます。何も見ずに描きたい人は、1つめのタブだけを読もう。

=== "要件から描く"

    `hearing.md`の要件を満たす、Google Cloudの構成図を描こう。次の流れが、図から読み取れるようにします。

    - 入口のタブレットと会員アプリから、チェックインの記録が保存されるまで
    - QR の検証に使う秘密の値が、アプリに渡るまで
    - 作ったコンテナのイメージが、置き場所を通って動き出すまで

=== "文章を図に直す"

    次の文章を、図に直そう。太字が図形、「〜に」「〜から」が矢印です。

    1. 会員アプリと**入口のタブレット**は、HTTPSで**Cloud Run**のサービスにつなぐ
    2. Cloud Runは、待たせないように最小1つのインスタンスを動かしておき、混んだら最大5つまで増やす
    3. Cloud Runは、チェックインと履歴を**Firestore**に書き、読む
    4. QRの検証に使う秘密の値は、**Secret Manager**に置く。Cloud Runを動かすときに、環境変数として渡す
    5. **開発者**は、コンテナのイメージを**Artifact Registry**に置く。Cloud Runは、そこからイメージを取ってくる
    6. Cloud Runは、1行1件のJSONのログを**Cloud Logging**に書く。90日残す

### 確かめる

```bash
cd 1-workspace
python check.py CG01-CNTR-001-D1
```

チェックが見るのは、骨組み（だれが、何を通って、どこにつながるか）だけです。選んだ理由や、足りない部品は、Claudeに見てもらいます。

### Claudeにレビューしてもらう

```text
CG01-CNTR-001-D1
architecture.drawio をレビューしてください。hearing.md の要件に合わないところや、足りない部品を教えてください。答えは言わずに、ヒントからお願いします。
```

言われたことは、すぐに直さないで、要件のどれに関係するかを確かめてから直そう。

!!! mydiagram "これが、この章で作るアーキテクチャ"

    レビューで直した図が、この章で作るアーキテクチャです。このあとのレッスンでは、最初にこの図を開き、「今回作るのは図のどこか」を確かめてから進めます。

    このレッスンの残りを読み終えたら、もう一度図を見直そう。教材の図とちがうところは、どちらが要件に合うかを考えて、図を直してかまいません。

## まずイメージをつかもう

!!! analogy "例えると"

    コンテナのイメージは、**お弁当**です。

    - Dockerfileは、お弁当の作り方
    - ベースイメージは、お弁当箱とごはん。「いつものお店の、今日のごはん（latest）」だと、日によって中身が変わる
    - 秘密の値をイメージに入れるのは、お弁当箱のふたに家の鍵を貼っておくようなもの。だれが開けても見える

    **例えが合わないところ：** お弁当は食べたらなくなりますが、イメージは何度でも同じものを配れます。だから、一度入れたものは、すべての配り先に広がります。

```mermaid
flowchart LR
  D["Dockerfile"] --> B["docker build"] --> I["イメージ<br>（レイヤーの重なり）"]
  I --> AR["Artifact Registry"] --> CR["Cloud Run"]
  S["秘密の値<br>（Secret Manager）"] -. "動かすときに渡す" .-> CR
```

## 仕組みを知ろう

### 1. 受け取ったDockerfileを試す

`Dockerfile.draft`と、直したDockerfile（模範解答）で、実際にイメージを作って比べました。

| 項目 | `Dockerfile.draft` | 直したもの |
|---|---|---|
| ベースイメージ | `python:latest` | `python:3.13.18-slim-trixie@sha256:...`（ダイジェストで固定） |
| イメージの大きさ | **1.97GB** | **298MB** |
| 動かす利用者 | `uid=0(root)` | `uid=10001(app)` |
| 中に入っているファイル | `Dockerfile`・`app.py`・`make_token.py`・`requirements.txt` | `app.py`だけ |
| 秘密の値 | `docker history`で見える | 入っていない |

`ENV`に書いた値は、イメージの記録に残ります。実際に、次のコマンドで秘密の値が読めました。

```text
$ docker history --no-trunc uitho-checkin:draft --format '{{.CreatedBy}}' | grep -o "QR_SECRET=[0-9a-f]*"
QR_SECRET=4f9c2a7e1b8d6f3a0c5e9b2d7a4f1c8e
```

### 2. 直すときの考え方

| 問題 | 起きること | 直し方 |
|---|---|---|
| `latest`・タグなし | 作るたびに中身が変わる。昨日動いたものが今日動かない | バージョンとダイジェストで固定する |
| 秘密を`ENV`に書く | イメージを取得できる人全員に、秘密が見える | 動かすときに、秘密の置き場所から渡す |
| rootで動かす | アプリが乗っ取られたとき、コンテナの中で何でもできる | `useradd`で利用者を作り、`USER`で切り替える |
| `COPY . /app` | `.git`や`.env`まで入る | 要るファイルだけをコピーし、`.dockerignore`を書く |
| `vim`・`curl`を入れる | 大きくなる。攻撃に使える道具が増える | 動かすのに要らないものは入れない |
| シェル形式の`CMD` | `sh -c`の子プロセスになり、止める合図（SIGTERM）がアプリに届かない | exec形式`["python", "app.py"]`にする |

**マルチステージビルド**にすると、ライブラリを入れる段と、動かす段を分けられます。動かす段には、入れ終わったライブラリ（`/venv`）とアプリだけをコピーします。

### 3. 動かす場所を選ぶ

| 選択肢 | よいところ | 気になるところ |
|---|---|---|
| Cloud Run | リクエストがないときは0台にできる。OSの面倒がない | 0台からの起動（コールドスタート）に時間がかかる |
| Cloud Run functions | 関数を書くだけで動く | 関数の形に作り替える必要がある。コンテナのまま持ち運びにくい（R5） |
| Kubernetes（GKE） | 何でもできる。大きなシステムに向く | クラスターの更新や設定の面倒が大きい。2人では重い |
| 仮想マシン | 慣れている | OSの更新が要る（R6に合わない） |

### 4. 費用の大きな部分を見つける

`pricing.yml`の料金で、月の費用を出しました（1か月730時間、1ドル155円）。

| 項目 | 計算 | 月額 |
|---|---|---|
| 最小インスタンス1つの待ち時間（1 vCPU・0.5GiB） | (0.0000025＋0.5×0.0000025)×730×3,600 | 9.9ドル |
| リクエストの処理 | 無料枠（月18万vCPU秒・36万GiB秒・200万リクエスト）に収まる | 0ドル |
| 合計 |  | **約1,600円** |

Cloud Runは、リクエストがないときに0台にもできます。ただ、0台からの最初の返事は、起動（コールドスタート）を待つぶん遅くなります。R2（入口で1秒以内）のために、1台だけ待たせておく費用を払う、という判断です。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>コンテナイメージ（Container image） | アプリと、動かすのに要るものをまとめたもの。どこでも同じように動く |
| <span class="term-star">★</span>マルチステージビルド | 1つのDockerfileで段を分け、最後の段に要るものだけを残す作り方 |
| ☆ダイジェスト（Digest） | イメージの中身から計算した値（`sha256:...`）。中身が同じなら同じ値になる |
| ☆コールドスタート | 動いているインスタンスがないときに、起動から始めるため、最初の返事が遅くなること |

!!! question "考えてみよう　`CG01-CNTR-001-Q1`"

    R5には「来年、システムを置く場所を見直すかもしれない。特定のサービスに縛られすぎない作りにしたい」とあります。

    - `app.py`は、置き場所のコードをどう分けていますか（`STORE`という環境変数に注目）。置き場所を変えるとき、どこを直せば済みますか。
    - 「縛られない」ことを重視しすぎると、どんな損がありますか。どこまでで止めるのがよいですか。

## 自分で書いてみよう　`CG01-CNTR-001-H1`

**作るファイル：** `gcp/03-cntr/app/Dockerfile`と`gcp/03-cntr/app/.dockerignore`

<!-- design:gcp/03-cntr/app/Dockerfile -->
**`Dockerfile`の設計**

1. 1段目（`AS build`）：
    - ベースは`python:3.13.x-slim`のダイジェスト付き
    - `python -m venv /venv`を作り、`requirements.txt`だけをコピーして`pip install`（キャッシュを残さない）
2. 2段目：
    - 同じベースイメージ
    - `PYTHONDONTWRITEBYTECODE=1`・`PYTHONUNBUFFERED=1`・`PATH`に`/venv/bin`
    - `useradd`でUID 10001の利用者を作る
    - 1段目から`/venv`を、手元から`app.py`だけをコピー
    - `USER 10001`・`EXPOSE 8080`・exec形式の`CMD`
3. `.dockerignore`：`.git`・`.env`・`__pycache__/`・`.venv/`・`Dockerfile*`・`make_token.py`。
<!-- /design -->

ダイジェストは、Docker Hubの`python`イメージのタグのページで調べられます。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/03-cntr/app
docker build -t uitho-checkin:dev .
docker image ls uitho-checkin:dev
docker run --rm uitho-checkin:dev id
QR_SECRET=$(python3 -c "import secrets;print(secrets.token_hex(32))")
docker run --rm -e QR_SECRET=$QR_SECRET -p 8080:8080 uitho-checkin:dev
```

別のターミナルで、`curl localhost:8080/health`が`{"status": "ok", ...}`を返せば動いています。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-CNTR-001-H1
```

委託先の`Dockerfile.draft`をそのまま`Dockerfile`にしてチェックすると、5つすべてが❌になります。

## 自分で書いてみよう　`CG01-CNTR-001-H2`

**作るファイル：** `gcp/03-cntr/01-requirements/design.yml`

<!-- design:gcp/03-cntr/01-requirements/design.yml -->
**`design.yml`の設計**

1. `platform`：
    - `service`（`cloud_run`）と`reason`
    - `rejected`に、採らなかった案を2つ以上（Kubernetesを含める）
2. `image`：
    - `registry`（`artifact_registry`）・`tag`（latest以外）・`immutable_tags`
    - `base_image_pinned_by_digest`・`multi_stage`・`non_root`・`scan_on_push`
    - `architecture`（Cloud Runは`amd64`）
3. `portability`：`store_selected_by_env`・`config_from_env`（R5）。
4. `secrets.qr_secret`：`store`（`secret_manager`）・`injected_as`・`in_image: false`・`rotation`。
5. `runtime`：`min_instances`・`max_instances`・`concurrency`・`cpu`・`memory`・`ingress`。
6. `data`・`identity`（専用の`service_account`と`roles`）・`logging`。
7. `cost`：`monthly_jpy`・`within_budget`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-CNTR-001-H2
```

!!! question "考えてみよう　`CG01-CNTR-001-Q2`"

    模範解答の設計では、Cloud Runを`allow_unauthenticated: true`（だれでも呼べる）にし、チェックインはQRコードの署名で確かめています。

    - だれでも呼べることで、どんな危険がありますか（費用・データ・負荷の面から）。署名で防げること、防げないことを分けてください。
    - 守りを足すとしたら、何を、どの順で足しますか（例：`max_instances`、Cloud Armor、APIの入口）。

## Claudeと答え合わせしよう

```text
CG01-CNTR-001-H1
Dockerfile と .dockerignore を見て、まだ残っている問題や、もっと小さく・安全にできるところを指摘してください。
```

!!! essential "ここが大事"

    - イメージに入れたものは、配り先すべてに広がる。秘密は入れず、動かすときに渡す
    - ベースイメージは、バージョンとダイジェストで固定する。rootで動かさない
    - 1台を待たせておく費用と、コールドスタートの遅さを、要件（R2）の数字で比べて決める

!!! next "次のレベル"

    次のレッスンでは、このイメージをCloud Buildで作り、Artifact Registryに置いて、Cloud Runで動かします。
