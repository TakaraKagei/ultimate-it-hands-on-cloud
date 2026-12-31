---
id: CG01-SEC-002
title: 暗号の鍵と秘密の値：Cloud KMS・CMEK・Secret Managerのローテーション
level: クラウド
area: セキュリティとコンプライアンス
required: true
time_min: 180
cost: 約5円（鍵の版・秘密の値・Pub/Subを1時間ほど。鍵の版は、破棄されるまでの1日も料金がかかる）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Separation of duties（Cloud KMS）"
    url: "https://cloud.google.com/kms/docs/separation-of-duties"
  - title: "Key version states（Cloud KMS）"
    url: "https://cloud.google.com/kms/docs/key-states"
  - title: "Use customer-managed encryption keys（Cloud Storage）"
    url: "https://cloud.google.com/storage/docs/encryption/using-customer-managed-keys"
  - title: "Public access prevention（Cloud Storage）"
    url: "https://cloud.google.com/storage/docs/public-access-prevention"
  - title: "Create rotation schedules（Secret Manager）"
    url: "https://cloud.google.com/secret-manager/docs/secret-rotation"
  - title: "Cloud KMS pricing"
    url: "https://cloud.google.com/kms/pricing"
  - title: "Secret Manager pricing"
    url: "https://cloud.google.com/secret-manager/pricing"
---

# 暗号の鍵と秘密の値：Cloud KMS・CMEK・Secret Managerのローテーション

## このページでできるようになること

- Cloud KMSで鍵を作り、IAMで「管理する人」と「使うもの」を分けられる
- 写真（Cloud Storage）と秘密の値を、自分で管理する鍵（CMEK）で守れる
- だれが読めて、だれが読めないかを、本物の環境で確かめられる
- 秘密の値を変える時期の知らせを受けて、新しい版に切り替えられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/12-sec/02-kms/verify.py` | 最初からある（確かめるためのプログラム） |
| `gcp/12-sec/02-kms/infra/` | 自分で作る（`CG01-SEC-002-H1`） |
| `gcp/12-sec/02-kms/rotator.py`・`results.yml` | 自分で作る（`CG01-SEC-002-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 約5円。有効な鍵の版は月$0.06（1時間ごと）。無効や破棄の予約中も料金がかかり、破棄されると無料。秘密の値の版は月6つまで無料 |
| かかる時間 | 書くのに約1.5時間、確かめるのに約30分 |
| 必要なもの | gcloud・Terraform・Python（標準ライブラリだけ） |
| 作るもの | キーリングと鍵、バケット、秘密の値、Pub/Subのトピック、サービスアカウント3つ。ラベル`project=uitho-cloud` |

!!! warning "キーリングと鍵は、消せない"

    Cloud KMSのキーリングと鍵は、消しても名前が残ります（料金はかかりません）。消せるのは鍵の**版**で、破棄を予約してから消えるまで待ちます（既定30日、最短24時間）。この教材は最短の1日にし、キーリングの名前にランダムな文字を足して、作り直せるようにしています。

!!! mydiagram "今回作るアーキテクチャ"

    12章の最初のレッスンで描いた自分の構成図（`gcp/12-sec/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の上半分（キーリングと鍵・Cloud Storage・Secret Manager・サービスアカウント）です
    - 図の鍵の矢印に、だれが管理し、だれが暗号化・復号できるかを書きこもう

## 案件の場面

!!! case "暗号化はしてあります、と言えるようにしたい"

    **事務長 森さん：** 保健所の方に「データは暗号化していますか」と聞かれたら、どう答えればよいですか。
    **委託先 桐生さん：** Google Cloudは、もともと暗号化されているはずです。SMSの会社のAPIキーは、サーバーの設定ファイルに書いてあります。
    **先輩 真壁さん：** 自分の鍵を使えば、「鍵を止めれば、だれも読めなくなる」と言える。APIキーも、ファイルから出して、変えても止まらないようにしよう。

## まずイメージをつかもう

!!! analogy "例えると"

    Cloud KMSの鍵は、**病院の薬品庫の鍵**に似ています。

    - 鍵の管理係は、鍵を作り直したり、止めたりできる。でも、薬を出す仕事はしない
    - 薬を出すのは、決まった窓口の係（Cloud StorageやSecret Managerのサービスエージェント）だけ
    - 鍵を止めれば、窓口はだれにも薬を出せなくなる

    **例えが合わないところ：** 窓口の係は、棚の前に来た人がだれかを、鍵ではなく、棚の権限（IAM）で確かめます。だれが写真を見られるかは、**鍵ではなくバケットの権限**で決まります。

```mermaid
flowchart LR
  subgraph WHO["人・アプリ"]
    APP["アプリ<br>（読み書き）"]
    VW["受付<br>（見るだけ）"]
  end
  subgraph SVC["サービスエージェント"]
    GCS["Cloud Storage"]
    SM["Secret Manager"]
  end
  KEY["Cloud KMSの鍵<br>patient-data"]
  ADMIN["鍵を管理する人<br>（暗号化はできない）"]
  APP & VW -- "バケットの権限" --> GCS
  APP -- "秘密の値の権限" --> SM
  GCS & SM -- "暗号化・復号" --> KEY
  ADMIN -. "設定だけ" .-> KEY
```

## 仕組みを知ろう

### 1. 鍵の権限を分ける

| だれに | 役割 | できること |
|---|---|---|
| 鍵を管理するサービスアカウント | `roles/cloudkms.admin` | 鍵の設定、版の無効化・破棄。暗号化・復号はできない |
| Cloud StorageとSecret Managerのサービスエージェント | `roles/cloudkms.cryptoKeyEncrypterDecrypter` | 暗号化・復号 |

権限は、プロジェクト全体ではなく、**その鍵**に付けます。サービスエージェントは、Googleが用意する、サービスごとのサービスアカウントです。

### 2. AWSとの違い：だれが写真を読めるか

Cloud Storageでは、復号するのはサービスエージェントです。そのため、**バケットの読み取りの権限があれば、鍵の権限がなくても読めます**。AWSでは、S3の権限があっても、鍵のポリシーに入っていなければ読めませんでした。

Google Cloudで「だれが読めるか」を絞るのは、バケットの権限です。鍵は、次のことに使います。

- 鍵の版を無効にすれば、**だれも**読めなくなる（漏れたときや、契約を終えるとき）
- 鍵の使用が監査ログに残る（03）
- 鍵の場所や、変える間隔を、自分で決められる

### 3. 公開を止める

- **公開アクセスの防止**（`public_access_prevention = "enforced"`）：`allUsers`・`allAuthenticatedUsers`の権限を付けようとすると、412で断られる
- **均一なバケットレベルのアクセス**：オブジェクトごとのACLを使わず、バケットのIAMだけで決める
- 写真を見せるときは、アプリのサービスアカウントで、期限付きの署名付きURLを作る

### 4. Secret Managerのローテーション

Secret Managerは、値を**自分では変えません**。決めた時期に、Pub/Subへ`SECRET_ROTATE`という知らせを送るだけです。知らせを受けて、新しい版を作るのは自分の仕事です。

| 知らせ | いつ |
|---|---|
| `TOPIC_CONFIGURED` | トピックを設定したとき |
| `SECRET_CREATE`・`SECRET_VERSION_ADD` | 秘密の値や、版を作ったとき |
| `SECRET_ROTATE` | 変える時期（`next_rotation_time`）になったとき |

アプリがしばらく値を覚えておく（キャッシュ）ことを考えて、新しい版を作っても、**1つ前の版は有効のまま**にします。それより古い版を無効にします。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>CMEK | 使う側が作って管理する鍵で、サービスのデータを暗号化すること |
| <span class="term-star">★</span>ローテーション | 鍵や秘密の値を、決まった間隔で新しくすること |
| ☆サービスエージェント | サービスがあなたのリソースを扱うために、Googleが用意するサービスアカウント |
| ☆鍵の版 | 鍵の中身。新しい版を作っても、古い版で暗号化したデータは読める |
| ☆公開アクセスの防止 | バケットを`allUsers`などに公開できないようにする設定 |

## 設計で使うTerraformの書き方を小さく試そう

**これから何をするか：** このあと`infra/`の`.tf`ファイルで、自分のKMSの鍵、それで暗号化するバケット、秘密の値（Secret Manager）を作ります。`secrets.tf`の秘密の値は、決めた間隔でローテーション（入れかえ）の知らせが出るようにします。

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | plan したときの日時と、時間を足す（`plantimestamp`・`timeadd`） | `secrets.tf`で、最初のローテーションの日時を決める |

この設計で初めて使う書き方を、先に手元で試します。クラウドには何も作りません。

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/gcp/try/12-sec
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/try/12-sec
```

**目的：** ローテーションの知らせが本当に届くかを、演習の中で確かめたいものです。最初の知らせを、作ってからすぐ（10分後）に出すように、日時を計算します。

`plantimestamp()`は、`plan`したときの日時を返す関数です。`timeadd(日時, "長さ")`は、日時に長さ（`"600s"`は600秒、`"24h"`は24時間）を足します。設計では、秘密の最初のローテーションを「`plan`してから10分後」にします。

```console
$ terraform console
> timeadd("2026-12-31T00:00:00Z", "600s")
"2026-12-31T00:10:00Z"
> timeadd("2026-12-31T00:00:00Z", "24h")
"2027-01-01T00:00:00Z"
> exit
```

`plantimestamp()`は、`plan`のたびに値が変わります。そのままだと、毎回「変わった」と出てしまいます。そこで設計では、`lifecycle { ignore_changes = [rotation[0].next_rotation_time] }`と書きます。最初に作ったあとは、この値を見なくなります（`ignore_changes`は11章で使いました）。

## 自分で書いてみよう　`CG01-SEC-002-H1`

**作るファイル：** `gcp/12-sec/02-kms/infra/`

<!-- design:gcp/12-sec/02-kms/infra/ -->
**`infra/`の設計**

1. 基本のファイル：
    - `versions.tf`（google・google-beta・random）、`providers.tf`（東京、既定のラベル）
    - `backend.tf`（プレフィックス`12-sec/kms`）
    - `variables.tf`：プロジェクト、名前の頭`uitho-aoba`、鍵の版を作る間隔（90日）、破棄までの時間（1日）、秘密の値を変える間隔（30日）
2. `kms.tf`：
    - キーリング（名前にランダムな文字）と鍵`patient-data`：`rotation_period`、`destroy_scheduled_duration`
    - 鍵を管理するサービスアカウントに、鍵の`roles/cloudkms.admin`
    - 次の2つのサービスエージェントに、鍵の`cryptoKeyEncrypterDecrypter`
        - Cloud Storage：`google_storage_project_service_account`
        - Secret Manager：google-betaの`google_project_service_identity`
3. `storage.tf`：
    - バケット：均一なバケットレベルのアクセス、公開アクセスの防止、`default_kms_key_name`。鍵の権限のあとに作る（`depends_on`）
    - アプリのサービスアカウントに`roles/storage.objectUser`、受付のサービスアカウントに`roles/storage.objectViewer`
    - 確かめるために、自分が3つのサービスアカウントになりすませるように（`roles/iam.serviceAccountTokenCreator`）
4. `secrets.tf`：
    - Pub/Subのトピックとサブスクリプション。Secret Managerのサービスエージェントに`roles/pubsub.publisher`
    - 秘密の値：自分の鍵（`customer_managed_encryption`）、`topics`、`rotation`（間隔と、最初の時刻＝10分後）
    - 最初の版。値と時刻は、`ignore_changes`でTerraformが戻さないように
    - アプリに`roles/secretmanager.secretAccessor`
5. `outputs.tf`：バケット・鍵・秘密の値・サブスクリプション・3つのサービスアカウント。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-SEC-002-H1
cd gcp/12-sec/02-kms/infra
gcloud services enable cloudkms.googleapis.com secretmanager.googleapis.com pubsub.googleapis.com
export GOOGLE_OAUTH_ACCESS_TOKEN=$(gcloud auth print-access-token)
terraform init -backend-config="bucket=状態を置くバケット"
terraform apply -var "project_id=$(gcloud config get-value project)"    # 22個
```

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`rotator.py`に、秘密の値のローテーションの知らせを受けて、新しい版を作り、古い版を無効にするプログラムを書きます。

- `plan`：知らせの種類と、いまある版の一覧から、何をするかを決める
- `Gcloud`：`gcloud secrets versions`を動かして、版の一覧を読む・足す・無効にする
- `main`：知らせを1つずつ受けて処理する

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | gcloudの出力を、組のリストにする | `Gcloud.versions`で、版の番号と状態を読む |
| 2 | やめるときのメッセージ（`raise SystemExit`） | `main`の終了コード |

`rotator.py`を書く前に、新しく使う書き方を、手元で小さく試します。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 1. gcloudの出力を、組のリストにする

**目的：** `Gcloud.versions`は、`gcloud`が出した版の一覧の文字を、`(番号, 状態)`の組のリストにして、`plan`に渡します。

`gcloud … --format="value(…)"`は、値をタブ（`\t`）で区切って、1行ずつ出します。`文字列.splitlines()`で行のリストにし、`.split("\t")`で分けて、`tuple()`で組にします。`.upper()`は英字を大文字にします（`enabled`も`ENABLED`も同じに扱うため）。

```pycon
>>> rows = "3\tenabled\n2\tENABLED\n1\tDISABLED\n"
>>> versions = [tuple(line.split("\t")) for line in rows.splitlines() if line]
>>> versions
[('3', 'enabled'), ('2', 'ENABLED'), ('1', 'DISABLED')]
>>> enabled = sorted((int(n) for n, s in versions if s.upper() == "ENABLED"), reverse=True)
>>> enabled
[3, 2]
>>> enabled[1:]
[2]
```

`sorted(…, reverse=True)`は、大きい順に並べます。`enabled[1:]`は、1番目から最後まで（先頭の1つを除いたもの）です。

### やめるときのメッセージ：raise SystemExit

**目的：** `rotator.py`は、うまくいかなかったときに、0以外の終了コードで終わります。そうすると、呼んだ側が失敗に気づけます。

`raise SystemExit(値)`は、プログラムを終わらせます。値が文字列なら、画面（エラーの出力）に出して、終了コード1で終わります。値が数なら、その数が終了コードになります（`raise SystemExit(main())`は、`main()`の返した数を終了コードにする書き方です）。`sys.exit(値)`と同じです。別のプログラムとして動かして、終了コードを確かめます。

```pycon
>>> import subprocess, sys
>>> r = subprocess.run([sys.executable, "-c", "raise SystemExit('バックアップがない')"], capture_output=True, text=True)
>>> r.returncode, r.stderr
(1, 'バックアップがない\n')
>>> r = subprocess.run([sys.executable, "-c", "raise SystemExit(2)"])
>>> r.returncode
2
```

**プログラムを終わらせる**：`raise SystemExit(値)`は、プログラムをそこで終わらせます。値が数なら、それが終了コードになります（`raise SystemExit(main())`は、`main()`の返した数で終わる）。値が文字なら、その文を標準エラーに出して、終了コード1で終わります。対話モードでそのまま起こすと対話モードも終わるので、`except`で受け止めて中身を見ます。

```python title="一般形"
raise SystemExit(終了コード)   # その数の終了コードで終わる（0 は成功）
raise SystemExit("説明の文")   # 文を出して、終了コード 1 で終わる
```

```pycon
>>> try:
...     raise SystemExit("つなげなかった")
... except SystemExit as e:
...     print("終わる理由：", e.code)
...
終わる理由： つなげなかった
>>> try:
...     raise SystemExit(1)
... except SystemExit as e:
...     print("終了コード：", e.code)
...
終了コード： 1
```

試し終わったら、`exit()`で対話モードを終わります。

## 使って確かめよう　`CG01-SEC-002-H2`

なりすましの権限は、付けてから効くまで20秒ほどかかりました。少し待ってから動かします。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/12-sec/02-kms
python verify.py
```

```text
app_upload: OK
object_kms_key_is_ours: True
signed_url_get: 200
expired_signed_url_get: 400
anonymous_get: 403
make_public: NG: ERROR: … HTTPError 412: The member bindings allUsers and allAuthenticatedUsers are not allowed since pub…
viewer_get: OK
me_get: OK
viewer_secret: NG:   reason: IAM_PERMISSION_DENIED
app_secret: OK
key_admin_describe: OK
key_admin_encrypt: NG:   reason: IAM_PERMISSION_DENIED
me_encrypt: OK
after_disable_app_get: NG: ERROR: (gcloud.storage.cat) HTTPError 400: Cloud KMS key is disabled, destroyed, or scheduled to be destroyed. (60s)
after_enable_app_get: OK (1s)
```

結果の読み方です。

- 受付（`viewer`）は、鍵の権限がなくても写真を読めました。読めるかどうかは、バケットの権限で決まります
- 鍵を管理するサービスアカウントは、鍵の設定は見られますが、暗号化はできません
- 期限切れの署名付きURLは400でした（AWSでは403）
- 鍵の主な版を無効にすると、60秒以内に、アプリも読めなくなりました。有効に戻すと、すぐ読めました

### 変える時期の知らせを受ける

<!-- design:gcp/12-sec/02-kms/rotator.py -->
**`rotator.py`の設計**

1. `plan(event_type, versions)`：何をするかを決める。`versions`は`[(番号, 状態)]`。
    - `SECRET_ROTATE`のときだけ、新しい版を作る
    - いま有効な版のうち、新しいもの1つだけを残し、それより古いものを無効にする（新しい版と合わせて2つが有効になる）
    - 状態は、大文字でも小文字でも扱えるように（gcloudは`enabled`と小文字で出した）
2. `Gcloud(secret)`：`versions()`・`add(value)`・`disable(番号)`を、`gcloud secrets versions`で行う。
3. `handle(attributes, client)`：知らせ1つを処理して、したことを返す。新しい値は`{"api_key": "sk-…"}`。
4. `main`：サブスクリプションから知らせを受け（`--auto-ack`）、1つずつ`handle`する。
<!-- /design -->

作ってから10分後に、`SECRET_ROTATE`が届きます。

```bash
gcloud pubsub subscriptions pull uitho-aoba-secret-rotate --limit=10 \
  --format="value(message.publishTime,message.attributes.eventType)"
python rotator.py uitho-aoba-secret-rotate
gcloud secrets versions list uitho-aoba-sms-api-key --format="value(name.basename(),state)"
```

```text
2026-12-24T11:38:58.594Z {'eventType': 'TOPIC_CONFIGURED'}
2026-12-24T11:38:59.928Z {'event': 'SECRET_CREATE', 'added': None, 'disabled': []}
2026-12-24T11:39:01.623Z {'event': 'SECRET_VERSION_ADD', 'added': None, 'disabled': []}
2026-12-24T11:48:45.196Z {'event': 'SECRET_ROTATE', 'added': '2', 'disabled': []}
2  enabled
1  enabled
```

`SECRET_ROTATE`は、決めた時刻の1秒後に届きました。次は30日後なので、2回目は`handle`を直接呼んで試します。

```bash
python -c "
import rotator
print(rotator.handle({'eventType': 'SECRET_ROTATE'}, rotator.Gcloud('uitho-aoba-sms-api-key')))"
gcloud secrets versions access 1 --secret=uitho-aoba-sms-api-key
```

```text
{'event': 'SECRET_ROTATE', 'added': '3', 'disabled': ['1']}
ERROR: (gcloud.secrets.versions.access) FAILED_PRECONDITION: Secret Version [...] is in DISABLED state.
```

本番では、知らせをCloud Run functionsなどで受け、送り先のサービス（SMSの会社）にも新しいキーを登録します。

結果を`results.yml`にまとめます。

<!-- design:gcp/12-sec/02-kms/results.yml -->
**`results.yml`の設計**

1. `encryption`：オブジェクトが自分の鍵か、鍵を使うもの。
2. `access`：`verify.py`の結果（`viewer_get`・`key_admin_encrypt`・`anonymous_get`・`make_public`など）。
3. `key_disable`：無効にしてから読めなくなるまでの秒数、戻してから読めるまでの秒数。
4. `rotation`：鍵の設定、秘密の値の知らせ（`notice`）、1回目と2回目のあとの版の状態。
5. `gotchas`：つまずいたこと。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-SEC-002-H2
```

!!! question "考えてみよう　`CG01-SEC-002-Q1`"

    桐生さんは「CMEKにしたので、受付の人は鍵の権限がないから写真を読めませんね」と言いました。

    - 本当ですか。`verify.py`の結果を使って説明してください。
    - では、CMEKにする意味は何ですか。このクリニックにとって、費用に見合いますか。

!!! question "考えてみよう　`CG01-SEC-002-Q2`"

    SMSの会社は「APIキーは同時に1つしか有効にできません」と言っています。

    - `rotator.py`のまま動かすと、何が起きますか。
    - アプリと`rotator.py`を、どう変えれば止まらずに済みますか。

## Claudeと答え合わせしよう

```text
CG01-SEC-002-H2
results.yml を見て、森さんが保健所に「だれが患者さんのデータを読めるか」を説明できるか、一緒に確かめてください。
```

!!! essential "ここが大事"

    - 鍵の権限は、管理する人と、使うもの（サービスエージェント）に分け、その鍵に付ける
    - Google Cloudでは、だれが読めるかはバケットの権限で決まる。鍵は「止めれば、だれも読めない」ために使う
    - 公開アクセスの防止と、均一なバケットレベルのアクセスで、公開を止める
    - Secret Managerは知らせるだけ。新しい版を作り、1つ前の版を残すのは自分の仕事

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| バケットを作るときに、鍵の権限のエラー | サービスエージェントに鍵の権限を付けてから作っているか（`depends_on`） |
| なりすましで`IAM_PERMISSION_DENIED` | 権限を付けた直後なら、少し待つ |
| `sign-url`で「リージョンを調べられない」 | `--region=asia-northeast1`を付ける |
| `rotator.py`が何もしない | 版の状態を、大文字と小文字の両方で扱っているか |
| 作り直すと、キーリングが「すでにある」 | キーリングは消せない。名前にランダムな文字を足す |

## 片付け

03でも、このバケットと鍵を使います。続けて03に進むときは、03の最後に消します。ここで終えるときは、次のように消します。

```bash title="一般形"
gcloud kms keys versions list --key=鍵の名前 --keyring=キーリング --location=リージョン   # 鍵の版の一覧
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/12-sec/02-kms/infra
export GOOGLE_OAUTH_ACCESS_TOKEN=$(gcloud auth print-access-token)
terraform destroy -var "project_id=$(gcloud config get-value project)"
gcloud kms keys versions list --key=patient-data --keyring=キーリング --location=asia-northeast1 \
  --format="value(name.basename(),state)"     # DESTROY_SCHEDULED なら、1日後に消える
```

!!! next "次のレッスン"

    次は、記録と検知です。データアクセスの監査ログで「だれが、どの写真を見たか」を残し、鍵の無効化やバケットの権限の変更を、すぐ知らせます。
