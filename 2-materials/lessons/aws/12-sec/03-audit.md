---
id: CA01-SEC-003
title: 記録と検知：CloudTrail・EventBridge・IAM Access Analyzer
level: クラウド
area: セキュリティとコンプライアンス
required: true
time_min: 150
cost: 約1円（証跡の管理イベントの1つ目のコピーは無料。データイベントは10万件で$0.10。Access Analyzerの外部アクセスの分析は無料）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Validating CloudTrail log file integrity"
    url: "https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-validation-intro.html"
  - title: "Events from AWS services delivered via AWS CloudTrail（EventBridge）"
    url: "https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-service-event-cloudtrail.html"
  - title: "Using AWS Identity and Access Management Access Analyzer"
    url: "https://docs.aws.amazon.com/IAM/latest/UserGuide/what-is-access-analyzer.html"
  - title: "AWS CloudTrail pricing"
    url: "https://aws.amazon.com/cloudtrail/pricing/"
  - title: "IAM Access Analyzer pricing"
    url: "https://aws.amazon.com/iam/access-analyzer/pricing/"
  - title: "Amazon GuardDuty pricing"
    url: "https://aws.amazon.com/guardduty/pricing/"
---

# 記録と検知：CloudTrail・EventBridge・IAM Access Analyzer

## このページでできるようになること

- CloudTrailで、だれが、どの写真を見たかを記録し、記録が書き換えられていないかを確かめられる
- 鍵の削除やバケットの公開のような危ない操作を、EventBridgeで数秒のうちに知れる
- 外から使えるようになったリソースを、IAM Access Analyzerで見つけられる
- 記録から、だれが写真を見たかをプログラムで出せる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/12-sec/02-kms/` | 02で作ったもの（写真のバケットと鍵）を使う |
| `aws/12-sec/03-audit/infra/` | 自分で作る（`CA01-SEC-003-H1`） |
| `aws/12-sec/03-audit/who_viewed.py`・`results.yml` | 自分で作る（`CA01-SEC-003-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 約1円。証跡の管理イベントの1つ目のコピーは無料。データイベントは10万件で$0.10。Access Analyzerの外部アクセスの分析は無料 |
| かかる時間 | 書くのに約1時間、確かめるのに約1時間（記録が届くまで10分ほど待つ） |
| 必要なもの | 02の環境（作ったまま）。AWS CLI・Terraform・Python（boto3） |
| 作るもの | 証跡`uitho-aoba-trail`、記録のバケット、EventBridgeのルール2つ、SQSのキュー、Access Analyzer`uitho-aoba-analyzer`。タグ`project=uitho-cloud` |

!!! mydiagram "今回作るアーキテクチャ"

    12章の最初のレッスンで描いた自分の構成図（`aws/12-sec/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の下の段（CloudTrail・記録のバケット・EventBridge）と、IAM Access Analyzer です
    - 図に、どの操作を、何秒で、だれに知らせるかを書きこもう

## 案件の場面

!!! case "だれが見たか、あとから答えられますか"

    **院長 青葉先生：** 患者さんから「私の保険証の写真を、だれが見ましたか」と聞かれたら、答えられますか。
    **委託先 桐生さん：** サーバーのログを探せば……。でも、S3を直接見られたら分かりません。
    **先輩 真壁さん：** 記録はクラウドの側で残そう。それと、鍵を消すとか、バケットを公開するとか、起きたらすぐ知りたい操作を決めておく。

## まずイメージをつかもう

!!! analogy "例えると"

    CloudTrailは、**カルテ庫の入退室の記録簿**です。EventBridgeは、**特定の扉が開いたら鳴るブザー**です。

    - 記録簿には、だれが、いつ、どの棚を開けたかが残る。あとから読み返せる
    - ブザーは、金庫の扉のような「開いたらすぐ知りたい」ところにだけ付ける。全部の扉に付けると、鳴りすぎてだれも気にしなくなる

    **例えが合わないところ：** 紙の記録簿は書き換えられても気づきにくいですが、CloudTrailは、記録のハッシュを1時間ごとにまとめて署名するので、書き換えや削除に気づけます。

```mermaid
flowchart LR
  OP["人・アプリの操作"] --> CT["CloudTrail<br>証跡"]
  CT -- "約10分" --> B["記録のバケット<br>（.json.gz と 1時間ごとのダイジェスト）"]
  CT -- "数秒" --> EB["EventBridge<br>危ない操作のルール"]
  EB --> Q["SQS（通知）"]
  B --> W["who_viewed.py<br>だれが写真を見たか"]
  AA["IAM Access Analyzer"] -. "外から使えるもの" .-> F["検出結果"]
```

## 仕組みを知ろう

### 1. 管理イベントとデータイベント

| 種類 | 例 | 既定で記録されるか |
|---|---|---|
| 管理イベント | バケットのポリシーを変える、鍵の削除を予約する | 90日はイベント履歴で見られる。長く残すには証跡を作る |
| データイベント | 写真を読む（`GetObject`）、書く | 記録されない。証跡で対象を選ぶ |

データイベントは数が多く、費用もかかります。この教材では、**写真のバケットだけ**を選びます（advanced event selectorの`resources.ARN`）。

### 2. 記録を守る

- 記録のバケットは、パブリックアクセスをブロックし、決めた日数（400日）で消えるようにする
- CloudTrailが書けるのは、この証跡からだけ（`aws:SourceArn`）
- セキュリティの管理者のロール以外は、記録を消せない（`Deny`）
- **ログファイルの検証**を有効にすると、1時間ごとにダイジェストファイルができ、`aws cloudtrail validate-logs`で書き換えを確かめられる

### 3. 危ない操作を、すぐ知る

EventBridgeは、CloudTrailが記録した操作を「AWS API Call via CloudTrail」として受け取り、ルールに合えば知らせます。

| ルール | 操作 | 対象 |
|---|---|---|
| `key-danger` | `DisableKey`・`ScheduleKeyDeletion`・`PutKeyPolicy` | 02の鍵 |
| `bucket-exposed` | `PutBucketPolicy`・`DeleteBucketPolicy`・`PutBucketAcl`・`DeletePublicAccessBlock`など | 写真のバケット |

!!! warning "記録している証跡がないと、届かない"

    この教材で、最初はデータイベントだけを記録する証跡にしていました。すると、バケットのポリシーを変えても、EventBridgeに何も届きませんでした。証跡で**管理イベント**（書き込み）も記録すると、6秒で届きました。EventBridgeのドキュメントにも、記録している証跡が要ると書かれています。

### 4. 外から使えるものを見つける

IAM Access Analyzerの**外部アクセスの分析**は、S3・SQS・KMS・IAMのロールなどのポリシーを読み、アカウントの外から使えるものを見つけます。無料です。

### 必須のレッスンで有効にしないもの

| サービス | 何をするか | 扱い |
|---|---|---|
| GuardDuty | 記録や通信から、乗っ取りなどの怪しい動きを見つける | 任意の[05](05-detect.md)で試す。アカウント全体に効き、30日の無料期間のあと費用がかかる |
| AWS Config | 設定の変化を記録し、決まりに合っているかを見る | 任意の[05](05-detect.md)で試す。記録した項目の数で費用がかかる |
| Security Hub | いくつもの検出結果をまとめて、点数を付ける | この教材では有効にしない。GuardDutyやConfigと組み合わせて使う |

本番のクリニックでは、少なくともGuardDutyは有効にすることを勧めます。費用の見積もりは、無料期間のあいだに画面で確かめられます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>監査ログ | だれが、いつ、何をしたかの記録。あとから説明するために残す |
| <span class="term-star">★</span>証跡（トレイル） | CloudTrailの記録を、S3などに長く残す設定 |
| ☆データイベント | データそのものへの操作（読む・書く）の記録 |
| ☆ログファイルの検証 | 記録が書き換えられていないかを、ハッシュと署名で確かめる仕組み |
| ☆EventBridge | 操作や出来事を受け取り、ルールに合えば知らせる仕組み |

## 設計で使うTerraformの書き方を小さく試そう

**これから何をするか：** このあと`infra/`の`.tf`ファイルで、だれがいつ写真を見たかを記録するCloudTrailを作ります。02の鍵で暗号化された写真を読んだ記録には、鍵がARNかIDのどちらかで書かれます。

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 文字列を分けて、1つを取り出す（`split`・`element`） | 鍵のARNから、鍵のIDを取り出す |

この設計で初めて使う書き方を、先に手元で試します。クラウドには何も作りません。

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/12-sec
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/12-sec
```

**目的：** 02から受け取るのは鍵のARNだけですが、記録を絞りこむ条件には、IDも書いておきたいものです。ARNの最後の`/`より後ろを取り出して、IDにします。

`split(区切り, 文字列)`は、文字列を区切りで分けたリストにします。`element(リスト, 番号)`は、リストの番号（0から）の要素を返します。設計では、鍵のARNの`/`より後ろ（鍵のID）を取り出し、ARNとIDのどちらで記録されても見つけられるようにします。

```console
$ terraform console
> split("/", "arn:aws:kms:ap-northeast-1:111122223333:key/1234abcd-12ab")
tolist([
  "arn:aws:kms:ap-northeast-1:111122223333:key",
  "1234abcd-12ab",
])
> element(split("/", "arn:aws:kms:ap-northeast-1:111122223333:key/1234abcd-12ab"), 1)
"1234abcd-12ab"
> exit
```

## 自分で書いてみよう　`CA01-SEC-003-H1`

**作るファイル：** `aws/12-sec/03-audit/infra/`

<!-- design:aws/12-sec/03-audit/infra/ -->
**`infra/`の設計**

1. 基本のファイル：02と同じ。`backend.tf`のキーは`12-sec/audit.tfstate`。
2. `variables.tf`：名前の頭、写真のバケットの名前、鍵のARN（どちらも02の出力）、記録を残す日数（400）。
3. `trail.tf`：
    - 記録のバケット：パブリックアクセスのブロック4つ、ライフサイクル（残す日数で消す）
    - バケットポリシー：CloudTrailの`GetBucketAcl`と`PutObject`（`aws:SourceArn`で証跡を絞る）、セキュリティの管理者のロール以外の削除を`Deny`
    - 証跡：ログファイルの検証、東京だけ
    - advanced event selector 2つ：写真のバケットの`AWS::S3::Object`のデータイベント、管理イベントの書き込み（`readOnly`が`false`）
4. `detect.tf`：
    - SQSのキュー`uitho-aoba-security-alerts`と、EventBridgeが送れるキューのポリシー
    - EventBridgeのルール2つ（`key-danger`・`bucket-exposed`）。このシステムの鍵とバケットに対する操作だけに絞る
    - ルールの送り先をキューに
    - Access Analyzer（`type = "ACCOUNT"`）
    - 出力：記録のバケット、キューのURL
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-SEC-003-H1
cd aws/12-sec/03-audit/infra
cat > terraform.tfvars <<EOF
photos_bucket = "$(terraform -chdir=../../02-kms/infra output -raw bucket)"
key_arn       = "$(terraform -chdir=../../02-kms/infra output -raw key_arn)"
EOF
terraform init -backend-config="bucket=状態を置くバケット"
terraform apply                      # 13個
```

`terraform.tfvars`は、`.gitignore`でGitの管理から外してあります。

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`who_viewed.py`に、CloudTrailの記録を読んで、だれがどの写真を見たかを並べるプログラムを書きます。

- `load`：記録のバケットから、決めた時間のうちの`.json.gz`のファイルを全部読む
- `who`・`views`：記録から、だれが写真を読んだかを取り出し、時刻の順に並べる
- `summary`：だれが、何枚の写真を、何回見たかをまとめる

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 縮めたものを戻す：gzip | `load`で、記録のファイルを読む |
| 2 | たくさんのファイルを順に読む | `load`で、記録のバケットのファイルを全部たどる |

`who_viewed.py`を書く前に、記録のファイルの読み方を、手元で小さく試します。CloudTrailの記録は、S3に`.json.gz`（JSONを**gzip**で縮めたもの）で置かれます。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 1. 縮めたものを戻す：gzip

**目的：** CloudTrailの記録は、JSONを縮めた`.json.gz`で置かれます。`load`は、縮めたものを戻してから、JSONとして読みます。

`gzip.compress(バイト列)`で縮め、`gzip.decompress(バイト列)`で元に戻します。`json.loads`は、戻したバイト列をそのまま読めます。

```pycon
>>> import gzip, json
>>> raw = json.dumps({"Records": [{"eventName": "GetObject"}] * 100}).encode()
>>> packed = gzip.compress(raw)
>>> len(raw), len(packed)
(2813, 84)
>>> json.loads(gzip.decompress(packed))["Records"][0]
{'eventName': 'GetObject'}
```

同じ形のくり返しが多いJSONは、とても小さくなります。

### 2. たくさんのファイルを順に読む

**目的：** 記録のファイルは、5分ごとのように細かく分かれて、たくさんあります。`load`は、1000個を超えても全部の名前と時刻を読み、決めた時間のものだけを選びます。

`list_objects_v2`は、一度に最大1000個までしか返しません。`s3.get_paginator("list_objects_v2").paginate(Bucket=…, Prefix=…)`を使います。ページを`for`で回すと、全部を読めます（06章のAthenaと同じ形です）。1ページの`"Contents"`が、ファイルの一覧です（ないページでは`"Contents"`がないので、`page.get("Contents", [])`で読みます）。1つずつ`"Key"`（名前）と`"LastModified"`（置いた時刻）を持ちます。

```pycon
>>> from moto import mock_aws
>>> mock = mock_aws()
>>> mock.start()
>>> import boto3
>>> s3 = boto3.client("s3", region_name="ap-northeast-1")
>>> r = s3.create_bucket(Bucket="uitho-trail", CreateBucketConfiguration={"LocationConstraint": "ap-northeast-1"})
>>> for n in range(3):
...     r = s3.put_object(Bucket="uitho-trail", Key=f"AWSLogs/log{n}.json.gz", Body=packed)
...
>>> keys = []
>>> for page in s3.get_paginator("list_objects_v2").paginate(Bucket="uitho-trail", Prefix="AWSLogs/"):
...     for o in page.get("Contents", []):
...         keys.append(o["Key"])
...
>>> keys
['AWSLogs/log0.json.gz', 'AWSLogs/log1.json.gz', 'AWSLogs/log2.json.gz']
>>> type(o["LastModified"]).__name__, o["LastModified"].tzinfo is not None
('datetime', True)
>>> mock.stop()
```

`LastModified`は、時間帯の付いた日時です。比べる相手も、`datetime.now(timezone.utc)`のように時間帯を付けて作ります（時間帯のない日時と比べると、エラーになります）。

試し終わったら、`exit()`で対話モードを終わります。

## 記録を読んで確かめよう　`CA01-SEC-003-H2`

### 危ない操作を起こす

バケットのポリシーと鍵のポリシーを、**中身を変えずに**入れ直します。操作としては記録されるので、ルールが動きます。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/12-sec
BK=$(terraform -chdir=02-kms/infra output -raw bucket)
KA=$(terraform -chdir=02-kms/infra output -raw key_arn)
Q=$(terraform -chdir=03-audit/infra output -raw alerts_queue)
aws s3api get-bucket-policy --bucket $BK --query Policy --output text > /tmp/bp.json
aws s3api put-bucket-policy --bucket $BK --policy file:///tmp/bp.json
aws kms get-key-policy --key-id $KA --policy-name default --query Policy --output text > /tmp/kp.json
aws kms put-key-policy --key-id $KA --policy-name default --policy file:///tmp/kp.json
python3 - "$Q" <<'PY'
import json, sys, boto3
sqs = boto3.client("sqs")
for m in sqs.receive_message(QueueUrl=sys.argv[1], MaxNumberOfMessages=10, WaitTimeSeconds=20).get("Messages", []):
    e = json.loads(m["Body"])
    print(e["time"], e["detail"]["eventName"])
    sqs.delete_message(QueueUrl=sys.argv[1], ReceiptHandle=m["ReceiptHandle"])
PY
```

```text
2026-12-24T11:06:19Z PutBucketPolicy
2026-12-24T11:06:19Z PutKeyPolicy
```

操作から6秒ほどで、キューに届きました。本番では、キューの代わりにSNSでメールやチャットに送ります。

### だれが写真を見たか

02の`verify.py`をもう一度動かして、写真を読みます。約10分後に、記録のバケットに届きます。

<!-- design:aws/12-sec/03-audit/who_viewed.py -->
**`who_viewed.py`の設計**

1. `who(identity)`：`userIdentity`から、読める名前を作る。
    - ロール（`AssumedRole`）は`role:ロール名/セッション名`、利用者（`IAMUser`）は`user:名前`
    - 署名のないアクセス（`accountId`が`anonymous`）は`anonymous`
2. `views(records)`：S3の`GetObject`だけを取り出し、時刻の順に並べる。`time`・`who`・`key`・`ok`（`errorCode`がないか）・`error`。
3. `summary(views)`：だれが、何枚の写真を、何回見たか。断られた回数も。
4. `load(bucket, hours)`：記録のバケットから、指定した時間のうちの`.json.gz`を読み、`Records`をつなげる。
5. `main`：1件ずつと、まとめを出す。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/12-sec/03-audit
python who_viewed.py $(terraform -chdir=infra output -raw trail_bucket) 2
```

```text
2026-12-24T11:08:11Z  OK           role:uitho-aoba-app/uitho-aoba-app           photos/….txt
2026-12-24T11:08:11Z  AccessDenied anonymous                                    photos/….txt
2026-12-24T11:08:18Z  AccessDenied role:uitho-aoba-no-key-reader/uitho-check    photos/….txt
2026-12-24T11:08:18Z  OK           user:you                                     photos/….txt
role:uitho-aoba-app/uitho-aoba-app: 写真 1 枚、見た 1 回、断られた 0 回
anonymous: 写真 1 枚、見た 0 回、断られた 1 回
role:uitho-aoba-no-key-reader/uitho-check: 写真 1 枚、見た 0 回、断られた 1 回
user:you: 写真 1 枚、見た 1 回、断られた 0 回
```

署名付きURLで見たときは、URLを作ったアプリのロールとして記録されます。だれに見せたかを答えるには、アプリの側でも「だれにURLを渡したか」を残す必要があります。期限切れの署名付きURL（403）は、記録に出ませんでした。

### 記録が書き換えられていないか

```bash title="一般形"
aws cloudtrail describe-trails --trail-name-list 証跡の名前 [--query '取り出す式']   # 証跡の設定
aws cloudtrail validate-logs --trail-arn 証跡のARN --start-time 時刻   # 記録が書き換えられていないか確かめる
```

```bash
ARN=$(aws cloudtrail describe-trails --trail-name-list uitho-aoba-trail --query "trailList[0].TrailARN" --output text)
aws cloudtrail validate-logs --trail-arn $ARN --start-time $(date -u -v-2H +%Y-%m-%dT%H:%M:%SZ)
```

```text
1/1 digest files valid
```

ダイジェストファイルは1時間ごとにできます。作ってすぐは「見つからない」と出るので、1時間ほどあとに試します。

### 外から使えるものを見つける

わざと、だれでも送れるSQSのキューを作り、Access Analyzerが見つけるまでの時間を測ります。

```bash title="一般形"
aws sqs create-queue --queue-name キュー名 [--tags 名前=値]       # キューを作る
aws sqs set-queue-attributes --queue-url キューのURL --attributes file://ファイル   # 設定を変える
```

```bash
ACCT=$(aws sts get-caller-identity --query Account --output text)
QU=$(aws sqs create-queue --queue-name uitho-aoba-leaky --tags project=uitho-cloud --query QueueUrl --output text)
python3 -c "
import json,sys
p={'Version':'2012-10-17','Statement':[{'Effect':'Allow','Principal':'*','Action':'sqs:SendMessage',
   'Resource':'arn:aws:sqs:ap-northeast-1:'+sys.argv[1]+':uitho-aoba-leaky'}]}
print(json.dumps({'Policy':json.dumps(p)}))" "$ACCT" > /tmp/q.json
aws sqs set-queue-attributes --queue-url $QU --attributes file:///tmp/q.json
AN=$(aws accessanalyzer list-analyzers --query "analyzers[?name=='uitho-aoba-analyzer'].arn" --output text)
aws accessanalyzer list-findings-v2 --analyzer-arn $AN \
  --filter '{"resourceType":{"eq":["AWS::SQS::Queue"]}}' --query "findings[].[status,findingType]" --output text
```

```text
ACTIVE  ExternalAccess
```

ポリシーを付けてから約2.6分で見つかりました。ポリシーを外すと（`--attributes '{"Policy":""}'`）、約2分で`RESOLVED`になりました。確かめたら、キューを消します（`aws sqs delete-queue --queue-url $QU`）。

!!! note "zshでは `$ACCT:` に気をつける"

    zshでは、`"$ACCT:uitho"`の`:u`が「大文字にする」という意味に読まれ、ARNが壊れました。`${ACCT}`と書くか、上のようにプログラムに渡します。

### 鍵をだれが使ったか

```bash
aws cloudtrail lookup-events --lookup-attributes AttributeKey=EventName,AttributeValue=Decrypt \
  --max-results 20 --query "Events[].CloudTrailEvent" --output text | head -c 1500
```

鍵の使用（`Decrypt`）は、読み取りの管理イベントです。証跡では書き込みだけを選びましたが、90日ぶんのイベント履歴で見られます。暗号化コンテキストに、どのテーブル・バケット・秘密の値のためかが入るので、「鍵を使えない読み手が3回断られた」ことも分かりました。

結果を`results.yml`にまとめます。

<!-- design:aws/12-sec/03-audit/results.yml -->
**`results.yml`の設計**

1. `trail`：記録するもの、`log_file_validation`、`validate_logs`の結果、届くまでの分数。
2. `who_viewed`：`who_viewed.py`のまとめ（`who`・`ok`・`denied`）のリスト。
3. `detection`：最初に届かなかったことと直し方、届くまでの秒数（`latency_seconds`）、届いた操作（`matched`）。
4. `access_analyzer`：見つかるまでの秒数（`finding_seconds`）、`RESOLVED`までの秒数（`resolved_seconds`）。
5. `not_enabled_in_this_course`：有効にしなかったものと理由。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-SEC-003-H2
```

!!! question "考えてみよう　`CA01-SEC-003-Q1`"

    桐生さんは「念のため、すべてのバケットの、すべての読み書きを記録しましょう」と言いました。

    - そうすると、何が困りますか（費用だけでなく）。
    - このクリニックでは、何を記録し、何を記録しないことにしますか。

!!! question "考えてみよう　`CA01-SEC-003-Q2`"

    夜中の2時に、`ScheduleKeyDeletion`の通知が届きました。

    - 最初の30分で、何をしますか。順に書いてください。
    - 鍵の削除が7日待つことは、ここでどう役に立ちますか。

## Claudeと答え合わせしよう

```text
CA01-SEC-003-H2
results.yml を見て、患者さんに「だれが写真を見たか」を答えるときに、足りない記録がないか一緒に確かめてください。
```

!!! essential "ここが大事"

    - 記録はクラウドの側で残す。データイベントは、守るデータだけを選ぶ
    - 記録は消せないように守り、書き換えをダイジェストで確かめる
    - すぐ知りたい操作は少なく選び、EventBridgeで数秒で知らせる。記録している証跡が要る
    - 外から使えるものは、Access Analyzerで見つける（無料）

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| EventBridgeに何も届かない | 管理イベントを記録している証跡があるか。ルールのバケット名・鍵のIDが合っているか |
| `who_viewed.py`が何も出さない | 記録が届くまで約10分待ったか。さかのぼる時間 |
| `validate-logs`が「見つからない」 | ダイジェストは1時間ごと。作ってすぐは、まだない |
| Access Analyzerがいつまでも見つけない | ポリシーのARNが正しいか（zshの`:u`など）。`get-queue-attributes`で確かめる |

## 片付け

03と02の両方を、この順に消します。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/12-sec
terraform -chdir=03-audit/infra destroy
terraform -chdir=02-kms/infra destroy
aws cloudtrail describe-trails --query "trailList[?starts_with(Name,'uitho')].Name"   # 空なら消えた
aws accessanalyzer list-analyzers --query "analyzers[].name"
```

!!! next "次のレッスン"

    次は、Terraformのレビューです。委託先が書いた危ない設定を、作る前（`terraform plan`）に見つけ、直します。
