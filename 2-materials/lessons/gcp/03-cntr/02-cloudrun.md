---
id: CG01-CNTR-002
title: Cloud Runで作る：Artifact Registry・Secret Manager
level: クラウド
area: コンテナのAPI
required: true
time_min: 180
cost: ほぼ0円（Cloud Run・Cloud Build・Firestoreの無料枠の中。最小インスタンス1つを待たせると、1時間に約2円）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Deploying container images to Cloud Run"
    url: "https://cloud.google.com/run/docs/deploying"
  - title: "Configure secrets for services（Cloud Run）"
    url: "https://cloud.google.com/run/docs/configuring/services/secrets"
  - title: "Rollbacks, gradual rollouts, and traffic migration（Cloud Run）"
    url: "https://cloud.google.com/run/docs/rollouts-rollbacks-traffic-migration"
  - title: "Cloud Run known issues（Reserved URL paths）"
    url: "https://cloud.google.com/run/docs/known-issues"
  - title: "Access change propagation（IAM）"
    url: "https://cloud.google.com/iam/docs/access-change-propagation"
  - title: "Cloud Build pricing"
    url: "https://cloud.google.com/build/pricing"
---

# Cloud Runで作る：Artifact Registry・Secret Manager

## このページでできるようになること

- Cloud Buildでイメージを作り、Artifact Registryに置ける
- 専用のサービスアカウントと、秘密を読む最小の権限で、Cloud Runを動かせる
- 新しい版を、利用者へ届けずに試してから、少しずつ切り替え、戻せる
- コールドスタートの長さを測り、最小インスタンスの設定を数字で決められる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/03-cntr/app/` | 01で作った`Dockerfile`と、アプリ |
| `gcp/03-cntr/02-cloudrun/deploy.sh` | 自分で作る（`CG01-CNTR-002-H1`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | ほぼ0円。Cloud Buildは月2,500分まで無料（e2-standard-2）。Firestoreは1日5万回の読み取りまで無料。最小インスタンス1つを待たせると、1時間に約0.0135ドル |
| かかる時間 | はじめての`deploy.sh`は約2分（ビルド約45秒） |
| 必要な権限 | 練習用のプロジェクトのオーナー |
| 作るもの | Firestoreのデータベース、Artifact Registryのリポジトリ、サービスアカウント、Secret Managerの秘密、Cloud Runのサービス |
| 気をつけること | Cloud Buildは、ソースとログを置くバケットを**自動で作る**（`プロジェクトID_cloudbuild`と`プロジェクト番号-asia-northeast1-cloudbuild-logs`）。片付けで消す |

```bash
gcloud services enable run.googleapis.com artifactregistry.googleapis.com \
  cloudbuild.googleapis.com firestore.googleapis.com secretmanager.googleapis.com
```

!!! tip "コンソールで確かめるとき"

    Cloud Runのコンソールの「リビジョン」タブで、版ごとの設定（環境変数、秘密、サービスアカウント）と、トラフィックの割合を見られます。00章で入れたClaude in Chromeに、画面の読み方を聞きながら進めてもかまいません。

!!! mydiagram "今回作るアーキテクチャ"

    03章の最初のレッスンで描いた自分の構成図（`gcp/03-cntr/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の全部（Artifact Registry・Secret Manager・Cloud Run・Firestore）です
    - サービスアカウントに、どの役割を渡すかを、図の矢印に書きこもう

## 案件の場面

!!! case "まずGoogle Cloudで"

    **先輩 真壁さん：** まずCloud Runで動かそう。手順を`deploy.sh`にまとめておけば、だれがやっても同じになるし、03のCI/CDでもそのまま使える。
    **あなた：** 何度動かしても同じ結果になるように、「なければ作る」で書きます。

## まずイメージをつかもう

!!! analogy "例えると"

    Cloud Runのリビジョンは、<strong>お店の「今日のメニュー表」</strong>です。

    - 新しいメニュー表（リビジョン）を作っても、お客さんに出すかどうかは別に決められる
    - まず店員だけで試食し（タグのURL）、次に1割のお客さんに出し、よければ全員に出す
    - 評判が悪ければ、前のメニュー表に戻す。作り直す必要はない

    **例えが合わないところ：** 前のメニュー表は、データまで昔に戻るわけではありません。データベース（Firestore）の中身は、戻しても新しいままです。

```mermaid
flowchart LR
  SRC["app/<br>Dockerfile"] -->|"gcloud builds submit"| CB["Cloud Build<br>linux/amd64"]
  CB --> AR["Artifact Registry<br>タグの上書き禁止"]
  AR --> R1["リビジョン 1"]
  AR --> R2["リビジョン 2<br>タグ green"]
  U["利用者"] -->|"90%"| R1
  U -->|"10%"| R2
  SM["Secret Manager<br>QR_SECRET:1"] -. "起動のときに渡す" .-> R1
  SA["専用の<br>サービスアカウント"] -.-> R1
  R1 --> FS[("Firestore")]
```

## 仕組みを知ろう

### 1. Cloud Buildで作る理由

Cloud Runは、`linux/amd64`のイメージが要ります。Apple シリコンのMacで`docker build`すると、ふつうは`arm64`のイメージができます。Cloud Buildで作れば、手元の機械に関係なく`amd64`のイメージができ、そのままArtifact Registryに置かれます。

### 2. 秘密は、番号を指定して渡す

```bash
--set-secrets "QR_SECRET=uitho-qr-secret:1"
```

`:latest`にすると、新しい版の秘密を足した瞬間から、次に起動したインスタンスだけが新しい値を使います。古いインスタンスと新しいインスタンスで、違う秘密を使うことになります。番号で指定すれば、デプロイしたときに何を使うかが決まります。

### 3. IAMの変更は、すぐには効かない

権限を付けた直後は、まだ効いていないことがあります。IAMのドキュメントでは、変更が行き渡るのにふつう2分ほど、長いと7分以上かかるとされています。

### 4. Cloud Runが予約しているURL

Cloud Runのドキュメントには、使えないURLのパスとして「`/_ah/`で始まるもの」と「末尾が`z`の一部のパス」が書かれています。末尾が`z`のパスは避けるよう勧められています。よく使われる`/healthz`も、その1つでした（下の「確かめる」を参照）。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>リビジョン（Revision） | Cloud Runのサービスの、ある時点の設定とイメージの組み合わせ。変更のたびに新しく作られる |
| <span class="term-star">★</span>サービスアカウント | 人ではなく、プログラムが使うアカウント。Cloud Runのサービスは、これの権限で動く |
| ☆最小インスタンス（Min instances） | リクエストがなくても、待たせておくインスタンスの数 |
| ☆同時実行数（Concurrency） | 1つのインスタンスが、同時に受け付けるリクエストの数 |

!!! question "考えてみよう　`CG01-CNTR-002-Q1`"

    `deploy.sh`では、Cloud Runに`--allow-unauthenticated`を付けて、だれでも呼べるようにしています。

    - チェックインのAPIを、だれでも呼べるようにしても大丈夫な理由は何ですか。
    - 履歴のAPI（`GET /members/M0001/checkins`）には、どんな問題がありますか。どう直すべきですか。

## 自分で書いてみよう　`CG01-CNTR-002-H1`

**作るファイル：** `gcp/03-cntr/02-cloudrun/deploy.sh`

<!-- design:gcp/03-cntr/02-cloudrun/deploy.sh -->
**`deploy.sh`の設計**

1. `set -euo pipefail`。`PROJECT_ID`を必ず受け取る。`TAG`はgitのコミット（`git rev-parse --short=12 HEAD`）。
2. `gcloud`を、`--project`と`--quiet`を付けた関数（例：`gc`）で包む。
3. 各手順は「`describe`して、なければ作る」（`describe ... || create ...`）。
    - 0：Firestoreの`(default)`データベース（`--location=asia-northeast1`）
    - 1：Artifact Registryのリポジトリ（`--repository-format docker --immutable-tags`）
    - 2：`gcloud builds submit ../app --tag イメージ`（同じタグがあれば作らない）
    - 3：専用のサービスアカウント。プロジェクトに`roles/datastore.user`
    - 4：秘密を作り、値は`python3 -c "import secrets..."`から`--data-file=-`で渡す。秘密に`roles/secretmanager.secretAccessor`
4. `gcloud run deploy`：
    - `--service-account`・`--set-secrets "QR_SECRET=秘密:番号"`
    - `--set-env-vars`（`STORE=firestore`など）
    - `--cpu 1 --memory 512Mi --concurrency 80 --min-instances 1 --max-instances 5`
    - `--allow-unauthenticated`・`--labels project=uitho-cloud,lesson=03-cntr`
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-CNTR-002-H1
cd gcp/03-cntr/02-cloudrun
PROJECT_ID=自分のプロジェクトID bash deploy.sh
```

### 確かめる

実際に動かした結果です。`deploy.sh`は約100秒で終わりました（Cloud Buildが42秒）。

**つまずき1：`/healthz`が、Googleの404ページを返した**

```text
$ curl -s $URL/healthz
<!DOCTYPE html>
...
  <p>The requested URL <code>/healthz</code> was not found on this server.  <ins>That’s all we know.</ins>
```

アプリまで届いていません。Cloud Runが予約しているパスでした。アプリのヘルスチェックを`/health`に変えました（このコースの`app.py`は、変えたあとのものです）。

**つまずき2：チェックインが503を返した**

```text
$ curl -s -XPOST $URL/checkins -d '{"member_id":"M0001","gym":"nakano","token":"..."}'
{"error": "一時的に使えません"}
$ gcloud logging read 'resource.type="cloud_run_revision" AND jsonPayload.event="store_error"' --limit 1 \
    --format="value(jsonPayload.error,jsonPayload.detail)"
PermissionDenied  403 Missing or insufficient permissions.
```

権限は付いていました。付けてから約3〜4分後に、同じリクエストが成功しました。IAMの変更が行き渡るのを待っていたのです。

```text
{"member_id": "M0001", "gym": "nakano", "checked_at": "2026-12-23T05:38:45+09:00"} 201
```

**新しい版を、少しずつ出す**

`/health`に直した版（v2）を、トラフィックを流さずにデプロイし、タグのURLで試しました。

```bash
gcloud run deploy uitho-checkin --region asia-northeast1 --image イメージ:v2 \
  --update-env-vars APP_VERSION=v2 --no-traffic --tag green
gcloud run services update-traffic uitho-checkin --region asia-northeast1 --to-tags green=10
gcloud run services update-traffic uitho-checkin --region asia-northeast1 --to-latest
gcloud run services update-traffic uitho-checkin --region asia-northeast1 --to-revisions uitho-checkin-00001-xxx=100
```

| 操作 | 結果 |
|---|---|
| `--no-traffic --tag green` | 本番のURLはv1のまま。タグのURLだけがv2を返した |
| `--to-tags green=10` | 40回呼んで、v2に届いたのは3回 |
| `--to-latest`（全部をv2へ） | 10秒で終わった |
| `--to-revisions`で戻す | 7秒で終わった。作り直しは要らない |

**コールドスタートを測る**

最小インスタンスを0にして、17分ほど何も呼ばずに置いてから、続けて3回呼びました。

```text
$ for i in 1 2 3; do curl -s -o /dev/null -w "%{http_code} %{time_starttransfer}s\n" "$URL/members/M0001/checkins?month=2026-12"; done
200 3.852458s
200 0.093543s
200 0.079429s
```

最初の1回だけ3.85秒かかりました。R2（入口で1秒以内）を守るには、最小インスタンスを1にします。

!!! question "考えてみよう　`CG01-CNTR-002-Q2`"

    最小インスタンスを1にすると、1つのインスタンスがずっと待っています。

    - 夜中（0:00〜6:00）は、ほぼ使われません。この時間だけ最小インスタンスを0にするには、どうすればよいですか。
    - そのとき、R2はどうなりますか。お客さまに何を確かめるべきですか。

## Claudeと答え合わせしよう

```text
CG01-CNTR-002-H1
deploy.sh を見て、2回目以降に動かしたときに困ることや、権限が強すぎるところを指摘してください。
```

!!! essential "ここが大事"

    - イメージのタグも、秘密のバージョンも、番号で固定する。何を動かしているかが分かる
    - Cloud Runは専用のサービスアカウントで動かし、権限はその秘密だけ・Firestoreの読み書きだけにする
    - 新しい版は、トラフィックを流さずに試し、少しずつ切り替え、すぐ戻せる
    - 権限を付けた直後は、効くまで数分かかることがある

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `/healthz`が404（Googleのページ） | Cloud Runが予約しているパス。`/health`など、末尾が`z`でないパスにする |
| デプロイ直後に403や503 | 権限を付けた直後なら、数分待つ。ログ（`jsonPayload.event="store_error"`）で原因を見る |
| `gcloud builds submit`で権限のエラー | Cloud BuildのAPIが有効か。組織のポリシーで、ビルドに使うサービスアカウントが変わっていることがある |
| Firestoreの作成で`location_id must be specified` | `--location=asia-northeast1`の形で書く |

## 片付け

```bash title="一般形"
gcloud artifacts repositories delete リポジトリ名 --location リージョン   # イメージの置き場を消す
gcloud secrets delete 秘密の名前                                  # 秘密を消す
gcloud iam service-accounts delete サービスアカウントのメール       # サービスアカウントを消す
```

```bash
P=自分のプロジェクトID
gcloud run services delete uitho-checkin --region asia-northeast1
gcloud artifacts repositories delete uitho-checkin --location asia-northeast1
gcloud secrets delete uitho-qr-secret
gcloud projects remove-iam-policy-binding $P --role roles/datastore.user --condition None \
  --member serviceAccount:uitho-checkin-run@$P.iam.gserviceaccount.com
gcloud iam service-accounts delete uitho-checkin-run@$P.iam.gserviceaccount.com
gcloud storage rm -r gs://${P}_cloudbuild
gcloud storage ls     # cloudbuild-logs のバケットも残っていたら消す
```

Firestoreの`(default)`データベースは、無料枠の中で、次の章でも使います。残しておいてかまいません。

!!! next "次のレベル"

    次のレッスンでは、GitHub Actionsから、試験・イメージのビルド・Cloud Runへのリリースを自動にし、問題があれば自動で前の版に戻せるようにします。
