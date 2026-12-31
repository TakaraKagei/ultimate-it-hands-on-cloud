---
id: CA01-SEC-002
title: 暗号の鍵と秘密の値：KMS・鍵のポリシー・Secrets Managerのローテーション
level: クラウド
area: セキュリティとコンプライアンス
required: true
time_min: 180
cost: 約5円（KMSの鍵・秘密の値・Lambda・S3・DynamoDBを1時間ほど。削除を予約した鍵には料金がかからない）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Default key policy（AWS KMS）"
    url: "https://docs.aws.amazon.com/kms/latest/developerguide/key-policy-default.html"
  - title: "AWS KMS condition keys（kms:ViaService）"
    url: "https://docs.aws.amazon.com/kms/latest/developerguide/conditions-kms.html#conditions-kms-via-service"
  - title: "Reducing the cost of SSE-KMS with Amazon S3 Bucket Keys"
    url: "https://docs.aws.amazon.com/AmazonS3/latest/userguide/bucket-key.html"
  - title: "Rotation by Lambda function（AWS Secrets Manager）"
    url: "https://docs.aws.amazon.com/secretsmanager/latest/userguide/rotate-secrets_lambda.html"
  - title: "AWS KMS pricing"
    url: "https://aws.amazon.com/kms/pricing/"
  - title: "AWS Secrets Manager pricing"
    url: "https://aws.amazon.com/secrets-manager/pricing/"
---

# 暗号の鍵と秘密の値：KMS・鍵のポリシー・Secrets Managerのローテーション

## このページでできるようになること

- 自分で管理する鍵（KMS）を作り、鍵のポリシーで「管理する人」と「使うもの」を分けられる
- 写真（S3）・予約（DynamoDB）・秘密の値を、同じ鍵で守れる
- だれが読めて、だれが読めないかを、本物の環境で確かめられる
- 秘密の値を自動で変え、アプリを止めずに切り替えられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/12-sec/02-kms/verify.py`・`rotate_check.py` | 最初からある（確かめるためのプログラム） |
| `aws/12-sec/02-kms/infra/` | 自分で作る（`CA01-SEC-002-H1`） |
| `aws/12-sec/02-kms/app/app.py`・`rotator.py` | 自分で作る（`CA01-SEC-002-H2`） |
| `aws/12-sec/02-kms/results.yml` | 自分で作る（`CA01-SEC-002-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 約5円。KMSの鍵は月$1（1時間ごとの日割り）、秘密の値は月$0.40（日割り）。削除を予約した鍵には料金がかからない |
| かかる時間 | 書くのに約1.5時間、確かめるのに約30分 |
| 必要なもの | AWS CLI・Terraform・Python（boto3） |
| 作るもの | KMSの鍵と別名`alias/uitho-aoba-data`、S3バケット、DynamoDBのテーブル、秘密の値、Lambda 2つ、IAMロール4つ。タグ`project=uitho-cloud` |

!!! warning "鍵はすぐには消えない"

    KMSの鍵は、消すと決めてから**7〜30日**待って消えます。待つあいだに「まだ使っていた」と気づけば、取り消せます。この教材では最短の7日にしています。待つあいだの鍵には料金がかかりません。

!!! mydiagram "今回作るアーキテクチャ"

    12章の最初のレッスンで描いた自分の構成図（`aws/12-sec/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の上半分（KMS の鍵・S3・DynamoDB・Secrets Manager・ローテーションの関数）です
    - 図の鍵の矢印に、だれが管理し、だれが復号できるかを書きこもう

## 案件の場面

!!! case "暗号化はしてあります、と言えるようにしたい"

    **事務長 森さん：** 保健所の方に「データは暗号化していますか」と聞かれたら、どう答えればよいですか。
    **委託先 桐生さん：** S3はもともと暗号化されているはずです。SMSの会社のAPIキーは、サーバーの設定ファイルに書いてあります。
    **先輩 真壁さん：** 「暗号化している」だけでは足りない。**だれが鍵を使えるか**を決めて、確かめておこう。APIキーも、ファイルから出して、変えても止まらないようにする。

## まずイメージをつかもう

!!! analogy "例えると"

    KMSの鍵は、**病院の薬品庫の鍵**に似ています。

    - 鍵の管理係は、鍵を作り直したり、しまったりできる。でも、薬品庫を開けて薬を出す仕事はしない
    - 薬を出すのは薬剤師だけ。しかも、決まった窓口（S3やDynamoDB）を通したときだけ
    - だれがいつ鍵を使ったかは、すべて記録に残る

    **例えが合わないところ：** 本物の鍵と違い、KMSの鍵そのものはAWSの外に出せません。データを暗号化するのは、鍵から作られた「データキー」で、鍵はそのデータキーを守ります。

```mermaid
flowchart LR
  subgraph USERS["使うもの"]
    APP["アプリのロール"]
    ROT["ローテーションの関数"]
  end
  subgraph SVC["サービス（窓口）"]
    S3["S3<br>保険証の写真"]
    DDB["DynamoDB<br>予約・症状のメモ"]
    SM["Secrets Manager<br>SMSのAPIキー"]
  end
  KEY["KMSの鍵<br>alias/uitho-aoba-data"]
  ADMIN["鍵を管理する人<br>（復号はできない）"]
  APP --> S3 & DDB & SM
  ROT --> SM
  S3 & DDB & SM -- "kms:ViaService" --> KEY
  ADMIN -. "設定だけ" .-> KEY
```

## 仕組みを知ろう

### 1. 鍵のポリシー

KMSの鍵には、**鍵のポリシー**が必ず1つ付きます。IAMのポリシーだけでは、鍵は使えません。鍵のポリシーが「IAMに任せる」と書いているときだけ、IAMのポリシーが効きます。

| 文（Sid） | だれに | 何を |
|---|---|---|
| `AccountRoot` | アカウント（`root`） | `kms:*`。「このアカウントのIAMに任せる」という意味。ないと、だれも鍵を管理できなくなることがある |
| `KeyAdministrators` | 鍵を管理するロール | 設定・無効化・削除の予約。`Encrypt`・`Decrypt`は入れない |
| `KeyUsersThroughServices` | アプリと、ローテーションの関数 | 暗号化・復号。`kms:ViaService`で、S3・DynamoDB・Secrets Managerを通したときだけ |

`AccountRoot`があるので、IAMで管理者の権限を持つ人は、この鍵で復号できます。「管理者でも読めない」ようにしたいときは、`AccountRoot`を外し、鍵のポリシーだけで決めます。ただし、書き間違えると、だれも鍵を使えなくなります。この教材では外しません。

### 2. S3とDynamoDBを、自分の鍵で暗号化する

1. S3：既定の暗号化を`aws:kms`にし、鍵を指定する。**バケットキー**を有効にすると、KMSを呼ぶ回数が減り、費用が下がる
2. バケットポリシーで、2つを断る
    - `DenyNonTLS`：暗号化されていない通信（`http://`）
    - `DenyOtherKeys`：ほかの鍵での書き込み
3. DynamoDB：`server_side_encryption`で鍵を指定する。間違えて消したときのため、PITR（ある時点に戻す機能）も有効にする

### 3. 秘密の値とローテーション

秘密の値（APIキー・パスワード）は、コードや設定ファイルに書かず、Secrets Managerに置きます。アプリは、動くときにその値を読みます。

Secrets Managerは、決めた日数ごとに、**ローテーションの関数**（Lambda）を4回呼びます。

| 段階 | すること |
|---|---|
| `createSecret` | 新しい値を作り、`AWSPENDING`のラベルを付けて置く |
| `setSecret` | 送り先のサービス（SMSの会社）に、新しい値を登録する |
| `testSecret` | 新しい値で使えるかを確かめる |
| `finishSecret` | `AWSCURRENT`のラベルを新しい値に移す。前の値は`AWSPREVIOUS`になる |

アプリは、毎回読むと遅くなり、費用もかかるので、しばらく覚えておきます（キャッシュ）。そのため、切り替えてすぐは、古い値を使うアプリが残ります。**送り先のサービスで、古い値もしばらく使えるようにしておく**ことが要ります。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>鍵のポリシー | KMSの鍵に付く、だれが何をできるかの決まり。IAMより先に見られる |
| <span class="term-star">★</span>ローテーション | 鍵や秘密の値を、決まった間隔で新しくすること |
| ☆データキー | データを実際に暗号化する鍵。KMSの鍵で守られる（エンベロープ暗号化） |
| ☆kms:ViaService | 決まったサービスを通したときだけ、鍵を使えるようにする条件 |
| ☆バケットキー | S3がKMSを呼ぶ回数を減らす仕組み |

## 自分で書いてみよう　`CA01-SEC-002-H1`

**作るファイル：** `aws/12-sec/02-kms/infra/`

<!-- design:aws/12-sec/02-kms/infra/ -->
**`infra/`の設計**

1. 基本のファイル：
    - `versions.tf`（aws・archive・random）、`providers.tf`（東京、既定のタグ）
    - `backend.tf`（キー`12-sec/kms.tfstate`）
    - `variables.tf`：名前の頭`uitho-aoba`、鍵の削除までの日数（7）、秘密の値を変える間隔（30日）
2. `kms.tf`：
    - ロール2つ：鍵を管理するロール、鍵を使えない読み手のロール（S3の`GetObject`と`ListBucket`だけ持つ）。どちらも自分が引き受けられるように
    - 鍵：自動ローテーション（365日）、削除までの日数、鍵のポリシーは「仕組みを知ろう」の3つの文
    - 別名`alias/uitho-aoba-data`
3. `storage.tf`：
    - S3バケット（名前にランダムな文字を足す）：パブリックアクセスのブロック4つ、オブジェクトの所有者は`BucketOwnerEnforced`
    - 既定の暗号化：`aws:kms`、自分の鍵、バケットキー
    - バケットポリシー：`DenyNonTLS`と`DenyOtherKeys`（`StringNotEqualsIfExists`で、鍵のARNと違うものを断る）
    - DynamoDBのテーブル`uitho-aoba-reservations`：自分の鍵で暗号化、PITR
4. `secrets.tf`：
    - 秘密の値`uitho-aoba/sms-api-key`：自分の鍵、`recovery_window_in_days = 0`（教材だけ）
    - 最初の版：仮の値。`lifecycle`の`ignore_changes`で、変わった値をTerraformが戻さないように
    - ローテーション：関数と、間隔（日数）
5. `lambda.tf`：
    - アプリのロール：テーブル・`photos/*`・秘密の値だけ。ログの基本の権限
    - ローテーションの関数のロール：その秘密の値の読み書きだけ
    - ロググループ2つ（7日）、Lambda 2つ（Python 3.13）、Secrets Managerが関数を呼べる許可
6. `outputs.tf`：バケット・テーブル・鍵のARN・秘密の値のARN・アプリの関数・2つのロールのARN。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-SEC-002-H1
```

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと、病院の予約のアプリ`app.py`と、秘密の値を入れかえる`rotator.py`を書きます。データは自分で作ったKMSの鍵で暗号化します。

- `app.py`の`handler`：予約を書く・写真を置く・写真を見る期限付きのURLを返す・秘密の値（SMSの鍵）の版を返す
- `app.py`の`sms_key`：秘密の値を、5分のあいだ覚えておく
- `rotator.py`：Secrets Managerから呼ばれ、新しい値を作り、確かめてから、いま使う版を新しい版に移す

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 重ならない番号：uuid | `handler`の`reserve`で、予約のIDを作る |
| 2 | 秘密の値を読む | `sms_key`で、いまの版の値を読む |
| 3 | 版とラベル | `rotator.py`で、新しい版を作り、`AWSCURRENT`を移す |
| 4 | 期限付きのURL：generate_presigned_url | `handler`の`photo_url` |

`app.py`と`rotator.py`を書く前に、Secrets ManagerとS3の呼び出しを、手元で小さく試します。04章と同じく**moto**（AWSのまね）を使います。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 1. 重ならない番号：uuid

**目的：** 予約のIDは、同時にいくつ予約が入っても重なってはいけません。`reserve`は、ほぼ重ならないランダムな番号を使います。

`uuid.uuid4()`は、ほぼ重ならない、ランダムな番号（UUID）を作ります。`str()`で、36文字の文字列にします。予約の番号のように、だれが同時に作っても重なってほしくないものに使います。

```pycon
>>> import uuid
>>> rid = str(uuid.uuid4())
>>> len(rid), rid.count("-")
(36, 4)
```

### 2. 秘密の値を読む

**目的：** SMSの鍵は、コードへ書かずに、Secrets Managerへ置きます。`sms_key`は、いま使う版の値と、その版の番号を読みます。

`get_secret_value(SecretId=…)`は、いまの版（`AWSCURRENT`）の値を返します。`"SecretString"`が値の文字列（ここではJSON）、`"VersionId"`が版の番号です。

```python title="一般形"
sm = boto3.client("secretsmanager")
sm.create_secret(Name="名前", SecretString="値")["ARN"]          # 秘密を作る
sm.get_secret_value(SecretId=秘密のARN)["SecretString"]         # 今の版（AWSCURRENT）の値を読む
```

```pycon
>>> from moto import mock_aws
>>> mock = mock_aws()
>>> mock.start()
>>> import boto3, json
>>> sm = boto3.client("secretsmanager", region_name="ap-northeast-1")
>>> arn = sm.create_secret(Name="uitho-aoba/sms-api-key", SecretString=json.dumps({"api_key": "sk-first"}))["ARN"]
>>> r = sm.get_secret_value(SecretId=arn)
>>> json.loads(r["SecretString"])["api_key"]
'sk-first'
>>> first = r["VersionId"]
```

### 3. 版とラベル

**目的：** `rotator.py`は、新しい値を「準備中」の版として置き、確かめてから「いま使う」に切りかえます。古い値もしばらく残るので、入れかえの途中でアプリが止まりません。

1つの秘密の値は、いくつもの**版**を持ちます。版には`AWSCURRENT`（いま使う）・`AWSPENDING`（準備中）・`AWSPREVIOUS`（1つ前）の**ラベル**が付きます。`describe_secret`の`"VersionIdsToStages"`は、「版の番号 → ラベルのリスト」の辞書です。

`put_secret_value(…, ClientRequestToken=版の番号, VersionStages=["AWSPENDING"])`で、新しい版を準備中として置きます。`update_secret_version_stage`で、`AWSCURRENT`のラベルを新しい版に移します。

```python title="一般形"
sm.put_secret_value(SecretId=秘密のARN, SecretString="値", ClientRequestToken=版の番号, VersionStages=["AWSPENDING"])
sm.describe_secret(SecretId=秘密のARN)["VersionIdsToStages"]     # 版の番号 → ラベルのリスト
sm.update_secret_version_stage(SecretId=秘密のARN, VersionStage="AWSCURRENT", MoveToVersionId=新しい版, RemoveFromVersionId=古い版)
```

```pycon
>>> token = str(uuid.uuid4())
>>> r = sm.put_secret_value(SecretId=arn, ClientRequestToken=token, SecretString=json.dumps({"api_key": "sk-second"}), VersionStages=["AWSPENDING"])
>>> stages = sm.describe_secret(SecretId=arn)["VersionIdsToStages"]
>>> stages[first], stages[token]
(['AWSCURRENT'], ['AWSPENDING'])
>>> current = next(v for v, s in stages.items() if "AWSCURRENT" in s)
>>> current == first
True
>>> r = sm.update_secret_version_stage(SecretId=arn, VersionStage="AWSCURRENT", MoveToVersionId=token, RemoveFromVersionId=current)
>>> json.loads(sm.get_secret_value(SecretId=arn, VersionStage="AWSCURRENT")["SecretString"])["api_key"]
'sk-second'
>>> sorted(sm.describe_secret(SecretId=arn)["VersionIdsToStages"][first])
['AWSPREVIOUS']
```

`next(式 for … if 条件)`は、条件に合う最初の1つを取り出します（中のfor式を、最初の1つで止める書き方）。`AWSCURRENT`の値が新しくなり、前の版には`AWSPREVIOUS`が付きました（`VersionStage`を書かずに読んだときも、`AWSCURRENT`の版が返ります）。

ないものを読むと、`sm.exceptions.ResourceNotFoundException`が起きます。クライアントは、そのサービスのエラーを`クライアント.exceptions.名前`で持っているので、`except`にそのまま書けます。

```pycon
>>> try:
...     sm.get_secret_value(SecretId=arn, VersionId=str(uuid.uuid4()), VersionStage="AWSPENDING")
... except sm.exceptions.ResourceNotFoundException:
...     print("まだない")
...
まだない
```

### 4. 期限付きのURL：generate_presigned_url

**目的：** 患者さんの写真は、バケットを公開せずに見せたいものです。`photo_url`は、5分だけ使えるURLを作って返します。

`generate_presigned_url("get_object", Params={…}, ExpiresIn=秒)`は、その秒数だけ使える**署名付きURL**を作ります。`Params`には、`Bucket`と`Key`を渡します。URLの中に署名が入っているので、AWSの鍵を持たない人も、期限まではそのURLで読めます。URLを作るだけなら、AWSへの通信はありません。

`boto3.client(…, config=Config(…))`の`Config`（`botocore.config`）で、クライアントの細かい設定を渡します。`signature_version="s3v4"`は署名の方式、`s3={"addressing_style": "virtual"}`は、URLを`バケット名.s3.…`の形にする指定です。

```pycon
>>> from botocore.config import Config
>>> s3 = boto3.client("s3", region_name="ap-northeast-1", endpoint_url="https://s3.ap-northeast-1.amazonaws.com", config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}))
>>> url = s3.generate_presigned_url("get_object", Params={"Bucket": "uitho-aoba-photos", "Key": "photos/r1.txt"}, ExpiresIn=300)
>>> url.split("?")[0]
'https://uitho-aoba-photos.s3.ap-northeast-1.amazonaws.com/photos/r1.txt'
>>> "X-Amz-Expires=300" in url
True
>>> mock.stop()
```

試し終わったら、`exit()`で対話モードを終わります。

## 使って確かめよう　`CA01-SEC-002-H2`

**作るファイル：** `aws/12-sec/02-kms/app/app.py`・`rotator.py`・`results.yml`

<!-- design:aws/12-sec/02-kms/app/app.py -->
**`app/app.py`の設計**

1. S3のクライアントは、**リージョンの入口**（`https://s3.ap-northeast-1.amazonaws.com`）と署名の版`s3v4`で作る。
2. `sms_key(now)`：秘密の値を`CACHE_SECS`（既定300秒）のあいだ覚えておく。`(値, 版, 覚えた値か)`を返す。
3. `handler(event, context)`：`event["action"]`で分ける。
    - `reserve`：名前と症状のメモをテーブルに書き、IDを返す
    - `upload_photo`：`photos/ID.txt`に置き、キーを返す
    - `photo_url`：期限付きの署名付きURL（既定300秒）を返す
    - `sms_key`：**値は返さない**。版・覚えた値か・`sk-`で始まるかだけを返す
<!-- /design -->

<!-- design:aws/12-sec/02-kms/app/rotator.py -->
**`app/rotator.py`の設計**

1. `describe_secret`で版とラベルを見る。その版がもう`AWSCURRENT`なら、何もしない（何度呼ばれてもよいように）。
2. `createSecret`：`AWSPENDING`の版がなければ、`sk-`で始まる新しい値を作って置く。
3. `setSecret`：送り先に登録した、とする（本物のサービスなら、ここでAPIを呼ぶ）。
4. `testSecret`：新しい値が`sk-`で始まるかを確かめる。
5. `finishSecret`：`update_secret_version_stage`で、`AWSCURRENT`を新しい版に移す。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/12-sec/02-kms/infra
terraform init -backend-config="bucket=状態を置くバケット"
terraform apply                      # 約50秒・26個
cd ..
python verify.py
```

```text
presigned_get: 200
anonymous_get: 403
expired_presigned_get: 403
object_encryption: ['aws:kms', True, True]
table_encryption: ['KMS', True]
put_without_tls: InvalidArgument: Requests specifying Server Side Encryption with AWS KMS managed keys require HTTPS.
list_without_tls: AccessDenied: User: arn:aws:iam::111122223333:user/you is not authorized to perform: s3:ListBucket on resource: …
put_with_other_key: AccessDenied: …
me_admin_get: OK
no_key_reader_list: OK
no_key_reader_get: AccessDenied: … not authorized to perform: kms:Decrypt …
key_admin_describe: OK
key_admin_encrypt: AccessDeniedException: …
```

結果の読み方です。

- 鍵を使えない読み手は、S3の一覧は見られますが、写真の中身は読めません。S3の権限だけでは足りず、鍵の権限も要ります
- 鍵を管理するロールは、鍵の設定は見られますが、暗号化はできません
- `http://`での書き込みは、バケットポリシーより先に、S3自身が断りました（KMSで暗号化する書き込みはHTTPSが必須）。一覧の取得は、バケットポリシーの`DenyNonTLS`で断られました
- 自分（管理者）は読めました。`AccountRoot`の文で、IAMに任せているからです

### 秘密の値を変える

```bash
python rotate_check.py
```

```text
app_before True True True
rotated_secs 1.1
app_after uses_old_cached True
previous_is_old_version True
```

切り替えは約1秒で終わりました。アプリは、覚えた古い値を、最大5分使い続けました。覚えている時間のうちに2回変えると、アプリの使う版は、ラベルのない（一覧にない）版になりました。**変える間隔は、覚えておく時間より十分長くします。**

!!! note "作った直後にも1回変わる"

    Terraformでローテーションを設定すると、作った直後に1回ローテーションが動きました。最初の版の仮の値は、すぐに新しい値に置き換わります。

結果を`results.yml`にまとめます。

<!-- design:aws/12-sec/02-kms/results.yml -->
**`results.yml`の設計**

1. `encryption`：`object`（`sse`・`key_is_ours`・`bucket_key`）、`table`（`sse_type`・`key_is_ours`）。
2. `access`：`verify.py`の結果（`presigned_get`・`anonymous_get`・`no_key_reader_get`・`key_admin_encrypt`など）。
3. `rotation`：鍵（`enabled`・`period_days`）、秘密の値（切り替えの秒数、`previous_kept`、アプリが覚えておく秒数）。
4. `gotchas`：つまずいたこと。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-SEC-002-H2
```

!!! question "考えてみよう　`CA01-SEC-002-Q1`"

    桐生さんは「鍵のポリシーから`AccountRoot`を外せば、AWSの管理者でも患者さんのデータを読めなくなりますね」と言いました。

    - そうすると、何が良くなり、何が危なくなりますか。
    - このクリニックでは、外すべきだと思いますか。理由も書いてください。

!!! question "考えてみよう　`CA01-SEC-002-Q2`"

    SMSの会社は「APIキーは同時に1つしか有効にできません」と言っています。

    - このまま30日ごとに変えると、何が起きますか。
    - アプリと、ローテーションの関数を、どう変えれば止まらずに済みますか。

## Claudeと答え合わせしよう

```text
CA01-SEC-002-H2
results.yml を見て、森さんが保健所に「だれが患者さんのデータを読めるか」を説明できるか、一緒に確かめてください。
```

!!! essential "ここが大事"

    - 暗号化は「しているか」より「だれが鍵を使えるか」。鍵のポリシーで決める
    - 鍵を管理する人と、使うものを分ける。使うものは、サービスを通したときだけ
    - S3の権限があっても、鍵の権限がなければ読めない
    - 秘密の値はコードに書かない。変える間隔は、アプリが覚えておく時間より長く

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| 署名付きURLが400（`region 'ap-northeast-1' is wrong; expecting 'us-east-1'`） | S3のクライアントに、リージョンの入口（`endpoint_url`）を指定したか |
| アプリが`kms:Decrypt`で断られる | 鍵のポリシーの`KeyUsersThroughServices`に、アプリのロールが入っているか。`kms:ViaService`のリージョン |
| ローテーションの確かめが終わらない | `AWSPENDING`は、終わっても新しい版に残る。`AWSCURRENT`が変わるのを待つ |
| `terraform apply`で、秘密の値が元に戻る | 最初の版に`ignore_changes = [secret_string]`を付けたか |

## 片付け

03でも、このバケットと鍵を使います。続けて03に進むときは、03の最後に消します。ここで終えるときは、次のように消します。

```bash title="一般形"
aws kms list-aliases [--query '取り出す式']   # 鍵の別名の一覧
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/12-sec/02-kms/infra
terraform destroy
aws kms list-aliases --query "Aliases[?starts_with(AliasName,'alias/uitho-aoba')]"   # 空なら消えた
```

鍵は「削除の予約中」（`PendingDeletion`）になり、7日後に消えます。

!!! next "次のレッスン"

    次は、記録と検知です。CloudTrailで「だれが、どの写真を見たか」を残し、鍵の削除やバケットの公開のような危ない操作を、数秒で知らせます。
