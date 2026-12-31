---
id: CA01-SEC-005
title: ☆怪しい動きと設定の誤りに気づく：GuardDuty・AWS Config
level: クラウド
area: セキュリティとコンプライアンス
required: false
time_min: 150
cost: 約20円（AWS Config の記録した項目が1つ $0.003、決まりの評価が1回 $0.001。GuardDuty は初めて有効にしてから30日は無料。確かめたらその日のうちに消す）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-25
sources:
  - title: "Understanding GuardDuty finding severity levels"
    url: "https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_findings-severity.html"
  - title: "Generating sample findings in GuardDuty"
    url: "https://docs.aws.amazon.com/guardduty/latest/ug/sample_findings.html"
  - title: "Processing GuardDuty findings with Amazon EventBridge"
    url: "https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_findings_eventbridge.html"
  - title: "restricted-ssh（AWS Config managed rule）"
    url: "https://docs.aws.amazon.com/config/latest/developerguide/restricted-ssh.html"
  - title: "s3-bucket-versioning-enabled（AWS Config managed rule）"
    url: "https://docs.aws.amazon.com/config/latest/developerguide/s3-bucket-versioning-enabled.html"
  - title: "s3-bucket-public-read-prohibited（AWS Config managed rule）"
    url: "https://docs.aws.amazon.com/config/latest/developerguide/s3-bucket-public-read-prohibited.html"
  - title: "Amazon GuardDuty pricing"
    url: "https://aws.amazon.com/guardduty/pricing/"
  - title: "AWS Config pricing"
    url: "https://aws.amazon.com/config/pricing/"
---

# ☆怪しい動きと設定の誤りに気づく：GuardDuty・AWS Config

このレッスンは**任意**です。03では「すぐ知りたい操作」を自分で選びました。ここでは、AWSが用意した見張り役を使います。GuardDutyは怪しい動きを、AWS Configは決まりに合わない設定を見つけます。

## このページでできるようになること

- GuardDutyを有効にし、試し用の検出結果（サンプル）で、知らせが届くかを確かめられる
- 重大度の区分を知り、High以上だけをすぐ知らせる仕組みを作れる
- AWS Configで、決めた種類の設定だけを記録し、AWSが用意した決まりと比べられる
- 見つかったものを危ない順に並べ、1件ごとにまずすることを決められる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/12-sec/05-detect/infra/` | 自分で作る（`CA01-SEC-005-H1`） |
| `aws/12-sec/05-detect/read_alerts.py` | 用意したもの。通知のキューに届いたものを読む |
| `aws/12-sec/data/detect/` | 練習用の検出結果と、決まりの評価の結果 |
| `aws/12-sec/05-detect/triage.py`・`results.yml` | 自分で作る（`CA01-SEC-005-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 約20円。Configの記録した項目が1つ$0.003、決まりの評価が1回$0.001（東京）。GuardDutyは初めて有効にしてから30日は無料 |
| かかる時間 | 書くのに約1時間、確かめるのに約1時間（決まりの評価に2〜3分ずつ待つ） |
| 必要なもの | AWS CLI・Terraform・Python（boto3）。01〜04の環境は要らない |
| 作るもの | GuardDutyの検出器、Configの記録・配信チャネル・決まり3つ、記録のバケット、EventBridgeのルール2つ、SQSのキュー。タグ`project=uitho-cloud` |

!!! warning "アカウント全体に効きます"

    GuardDutyとConfigは、リージョンに1つずつの設定です。学習用のアカウントで試し、確かめたらその日のうちに消します。

    会社のアカウントなどで、すでに使っていることがあります。次の2つが空でないときは、Terraformで作りません。H2の`--live`で、検出結果を読むだけにします。

    ```bash title="一般形"
    aws guardduty list-detectors                     # GuardDuty の検出器の一覧（使っていれば1つ）
    aws configservice describe-configuration-recorders   # Config の記録の設定
    ```

    ```bash
    aws guardduty list-detectors --query DetectorIds
    aws configservice describe-configuration-recorders --query "ConfigurationRecorders[].name"
    ```

!!! mydiagram "今回作るアーキテクチャ"

    12章の最初のレッスンで描いた自分の構成図（`aws/12-sec/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図に、怪しい動きと設定の誤りに気づく仕組み（GuardDuty・AWS Config）を描き足します
    - 設計で「今回しない」とした検知を、どんな条件なら入れるかを、図の横に書こう

## 案件の場面

!!! case "記録はあるけれど、だれが読むのですか"

    **院長 青葉先生：** 記録が残るのは分かりました。でも、毎日だれかが記録を読むのですか。うちにそんな人はいません。
    **先輩 真壁さん：** 読むのは機械に任せましょう。怪しい動きはGuardDuty、設定の誤りはConfigが見張ります。
    **事務長 森さん：** 費用はどれくらいですか。月に3,000円くらいまで、と決めています。
    **先輩 真壁さん：** GuardDutyは30日の無料期間に、月の見積もりを画面で見られます。Configは、記録する種類を絞って抑えます。

## まずイメージをつかもう

!!! analogy "例えると"

    GuardDutyは、**防犯カメラの映像を見ている警備会社**です。AWS Configは、**戸締まりの点検表**です。

    - 警備会社は、カメラ（記録）を見て「夜中に裏口から入った人がいる」と知らせる。止めるのは、知らせを受けた人
    - 点検表は「窓の鍵がかかっているか」を、決まりの表と比べて、合わないところに印を付ける
    - 知らせが多すぎると、だれも見なくなる。急ぐものだけを電話で知らせ、ほかは朝にまとめて読む

    **例えが合わないところ：** 警備会社と違い、GuardDutyは現場に駆けつけません。見つけるだけです。止める手順は、自分で決めておきます。

```mermaid
flowchart LR
  subgraph IN["GuardDutyが自分で読む記録"]
    CT["CloudTrailの<br>管理イベント"]
    FL["VPCフローログ"]
    DNS["DNSの記録"]
  end
  CT & FL & DNS --> GD["GuardDuty<br>怪しい動き"]
  CH["設定の変化<br>（バケット・セキュリティグループ）"] --> CF["AWS Config<br>記録と決まり"]
  GD -- "重大度7以上" --> EB["EventBridge"]
  CF -- "NON_COMPLIANT" --> EB
  EB --> Q["SQS（通知）"]
  GD & CF --> T["triage.py<br>危ない順に並べる"]
```

## 仕組みを知ろう

### 1. GuardDuty：記録を読んで、怪しい動きを見つける

GuardDutyは、CloudTrailの管理イベント・VPCフローログ・DNSの記録を、自分で読みます。03のような証跡や、フローログの設定は要りません。

見つけたものを**検出結果**（finding）と呼びます。たとえば次のようなものです。

| 種類（Typeの頭） | 例 |
|---|---|
| `UnauthorizedAccess:IAMUser/…` | サーバーのロールの鍵が、AWSの外で使われた |
| `CryptoCurrency:EC2/…` | サーバーが、暗号資産の採掘に関係する名前を引いた |
| `Recon:EC2/…` | サーバーの開いているポートを、外から探られた |
| `Policy:IAMUser/RootCredentialUsage` | ルートユーザーで操作した |

GuardDutyは見つけるだけで、止めません。知らせる先と、知らせを受けたときの手順を、自分で決めます。

検出器を作るだけで、いくつもの保護が有効になりました。たとえば、S3のデータイベント・EKSの監査ログ・Lambdaの通信です。料金は、読んだ記録の量や、見張るサーバーの数などで決まります。使っていないサービスの分は、ほとんどかかりません。

### 2. 重大度とサンプル

検出結果には、1.0〜10.0の**重大度**が付きます。

| 区分 | 重大度 | このクリニックでの扱い |
|---|---|---|
| Critical | 9.0〜10.0 | すぐ知らせる。夜中でも対応する |
| High | 7.0〜8.9 | すぐ知らせる。夜中でも対応する |
| Medium | 4.0〜6.9 | 朝にまとめて読む |
| Low | 1.0〜3.9 | 週に1回まとめて読む |

本物の攻撃を待たずに知らせを試すため、**サンプルの検出結果**を作れます。サンプルには、`Service.AdditionalInfo.Value`に`"sample": true`の印が付きます。並べるときは、本物と分けます。

新しい検出結果は、ほぼすぐにEventBridgeに送られます。同じ検出結果がまた起きたときの更新は、決めた間隔（15分・1時間・6時間）でまとめて送られます。

### 3. AWS Config：設定を記録し、決まりと比べる

Configは、リソースの設定が変わるたびに**記録した項目**（configuration item）を残します。そのうえで、**決まり**（Config rule）と比べ、合わないものを`NON_COMPLIANT`にします。

AWSが用意した決まりを、このレッスンでは3つ使います。

| 決まり（識別子） | 見ること | 評価のきっかけ |
|---|---|---|
| `INCOMING_SSH_DISABLED` | セキュリティグループで、SSH（22番）を`0.0.0.0/0`や`::/0`に開けていないか | 設定の変化と、定期 |
| `S3_BUCKET_PUBLIC_READ_PROHIBITED` | バケットを、だれでも読めるようにしていないか | 設定の変化と、定期 |
| `S3_BUCKET_VERSIONING_ENABLED` | バケットのバージョニングが有効か | 設定の変化 |

記録は、決めた種類の**アカウントのすべてのリソース**が対象です。このシステムのバケットだけでなく、ほかのバケットも評価されます。

### 4. 費用

| サービス | 料金（東京） | このレッスン |
|---|---|---|
| GuardDuty | 初めて有効にしてから30日は無料。そのあとは読んだ記録の量で、CloudTrailの管理イベントが100万件で$4.72など | 無料期間のうちに消す |
| Config | 記録した項目が1つ$0.003（毎日まとめて記録するときは$0.012）。決まりの評価が1回$0.001（最初の10万回） | 記録する種類を2つに絞り、約20円 |

すべての種類を記録すると、記録した項目の数が増えます。本番でも、守りたい種類から始めます。

### Security Hub は有効にしない

Security Hubは、GuardDutyやConfigの結果をまとめて、点数を付けます。このレッスンでは使いません。まとめる前に、1つずつの結果を読めるようにすることが先です。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>脅威の検出 | 記録や通信から、乗っ取りや不正な利用の兆しを見つけること |
| ☆検出結果（finding） | GuardDutyが見つけたもの。種類と重大度が付く |
| ☆重大度 | 検出結果の急ぎ具合。1.0〜10.0で、Low・Medium・High・Criticalに分ける |
| ☆AWS Config | リソースの設定の変化を記録し、決まりに合っているかを見るサービス |
| ☆記録した項目 | Configが残す、ある時点のリソースの設定。数で費用がかかる |
| ☆準拠（コンプライアンス） | 決まりに合っているか。合っていれば`COMPLIANT`、合わなければ`NON_COMPLIANT` |

## 自分で書いてみよう　`CA01-SEC-005-H1`

**作るファイル：** `aws/12-sec/05-detect/infra/`

<!-- design:aws/12-sec/05-detect/infra/ -->
**`infra/`の設計**

1. 基本のファイル：03と同じ。`backend.tf`のキーは`12-sec/detect.tfstate`。バケットの名前に乱数を使うので、`random`のプロバイダーも使う。
2. `variables.tf`：名前の頭、すぐ知らせる重大度（7）、記録する種類（`AWS::S3::Bucket`と`AWS::EC2::SecurityGroup`）。
3. `guardduty.tf`：検出器。更新を送る間隔は15分（`FIFTEEN_MINUTES`）。
4. `config.tf`：
    - 記録のバケット：名前に乱数、パブリックアクセスのブロック4つ
    - バケットポリシー：Configの`GetBucketAcl`・`ListBucket`と`PutObject`。`AWS:SourceAccount`で自分のアカウントに絞る
    - Configのロール：`AWS_ConfigRole`を付ける
    - 記録：`all_supported = false`、`recording_strategy`は`INCLUSION_BY_RESOURCE_TYPES`、グローバルなリソースは記録しない
    - 配信チャネルと、記録の開始（`is_enabled = true`）
    - 決まり3つ：`INCOMING_SSH_DISABLED`・`S3_BUCKET_PUBLIC_READ_PROHIBITED`・`S3_BUCKET_VERSIONING_ENABLED`
5. `alerts.tf`：
    - SQSのキュー`uitho-aoba-detect-alerts`と、EventBridgeが送れるキューのポリシー
    - ルール2つ：GuardDutyの重大度7以上（`numeric`の比較）、Configの`NON_COMPLIANT`（決まりの名前の頭で絞る）
    - ルールの送り先をキューに
6. `outputs.tf`：検出器のID、キューのURL、決まりの名前。
<!-- /design -->

EventBridgeのルールで、数の大小を比べるときは`numeric`を使います。

```hcl
detail = { severity = [{ numeric = [">=", var.alert_min_severity] }] }
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-SEC-005-H1
cd aws/12-sec/05-detect/infra
terraform init -backend-config="bucket=状態を置くバケット"
terraform apply                      # 19個。約1分
```

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`triage.py`に、GuardDutyの検出とConfigの評価を集めて、重大度の高い順に並べるプログラムを書きます。練習用のファイルからも、`--live`で自分のアカウントからも読めるようにします。

- `guardduty_items`・`config_items`：検出と評価を、同じ形の行にする
- `triage`：まとめて、重大度の高い順に並べる
- `--live`のとき：GuardDutyとConfigを呼んで、検出と評価を読む

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 50個ずつに分ける | `--live`で、検出の番号を50個ずつ`get_findings`に渡す |
| 2 | GuardDutyとConfigの呼び出し | `--live`で、検出と評価を読む |

`triage.py`の`--live`（自分のアカウントから読む）で使う書き方を、先に確かめます。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 1. 50個ずつに分ける

**目的：** 検出の番号は、全部でいくつあるか分かりません。`get_findings`は一度に50個までなので、番号のリストを50個ずつに分けて渡します。

`get_findings`は、一度に50個までしか受け取りません。`range(0, 長さ, 50)`で0・50・100…と進み、`ids[i:i + 50]`（スライス）で50個ずつ取り出します。最後は、残りの数だけになります。

```pycon
>>> ids = [f"f{n}" for n in range(120)]
>>> [len(ids[i:i + 50]) for i in range(0, len(ids), 50)]
[50, 50, 20]
```

ページを回して1つのリストにするときは、for式の中に`for`を2つ並べます（左の`for`が外側）。

```pycon
>>> pages = [{"FindingIds": ["f1", "f2"]}, {"FindingIds": ["f3"]}]
>>> [i for page in pages for i in page["FindingIds"]]
['f1', 'f2', 'f3']
```

### 2. GuardDutyとConfigの呼び出し

**目的：** `--live`では、練習用のファイルの代わりに、GuardDutyとConfigから読みます。どの呼び出しで、何が返るかを先に見ておきます。

| 呼び出し | 返ってくるもの |
|---|---|
| `guardduty.list_detectors()` | `["DetectorIds"]`：検出器の番号のリスト（リージョンに1つ） |
| `guardduty.get_paginator("list_findings").paginate(DetectorId=…)` | ページごとに`["FindingIds"]`：検出の番号のリスト |
| `guardduty.get_findings(DetectorId, FindingIds=[…50個まで])` | `["Findings"]`：検出の中身。`"Type"`・`"Severity"`・`"Resource"`など（`--findings`で読むファイルと同じ形） |
| `config.get_paginator("describe_config_rules").paginate()` | ページごとに`["ConfigRules"]`：ルールの一覧。`"ConfigRuleName"` |
| `config.get_compliance_details_by_config_rule(ConfigRuleName, ComplianceTypes=["NON_COMPLIANT"])` | `["EvaluationResults"]`：守れていないリソース。名前や種類は`["EvaluationResultIdentifier"]["EvaluationResultQualifier"]`の中 |

Configの返事は、`--config`で読むファイルより深い形です。`live`の中で、ファイルと同じ形の辞書に直してから`triage`に渡すと、`triage`は1つの形だけを扱えば済みます。

試し終わったら、`exit()`で対話モードを終わります。

## 確かめて、並べよう　`CA01-SEC-005-H2`

### サンプルで、知らせを確かめる

重大度8のものと、重大度2のものを1つずつ作ります。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/12-sec/05-detect
D=$(terraform -chdir=infra output -raw detector_id)
Q=$(terraform -chdir=infra output -raw alerts_queue_url)
aws guardduty create-sample-findings --detector-id $D \
  --finding-types "Backdoor:EC2/C&CActivity.B!DNS" "Recon:EC2/PortProbeUnprotectedPort"
python read_alerts.py $Q 60
```

```text
+  4秒  GuardDuty  Backdoor:EC2/C&CActivity.B!DNS  重大度 8
1 件
```

重大度2の`Recon`は届きません。どちらも、検出結果としては残っています。

この教材を作ったときは、有効にして約1分で作ったサンプルが届きませんでした。数分おいて作り直すと、4〜8秒で届きました。

Configの`NON_COMPLIANT`も届くことがあります。アカウントにある、ほかのバケットが評価されたものです。

### 決まりに合わないものを作って、直す

SSHを`0.0.0.0/0`に開けたセキュリティグループを作ります。サーバーは作らないので、費用はかかりません。

```bash
VPC=$(aws ec2 describe-vpcs --filters Name=isDefault,Values=true --query "Vpcs[0].VpcId" --output text)
SG=$(aws ec2 create-security-group --group-name uitho-aoba-ssh-test --description "uitho test" --vpc-id $VPC \
  --tag-specifications 'ResourceType=security-group,Tags=[{Key=project,Value=uitho-cloud}]' \
  --query GroupId --output text)
aws ec2 authorize-security-group-ingress --group-id $SG --protocol tcp --port 22 --cidr 0.0.0.0/0
python read_alerts.py $Q 300
```

```text
+155秒  Config     uitho-aoba-restricted-ssh  AWS::EC2::SecurityGroup  NON_COMPLIANT
```

直して、`COMPLIANT`に戻るのを確かめます。この教材を作ったときは、約2分で戻りました。

```bash
aws ec2 revoke-security-group-ingress --group-id $SG --protocol tcp --port 22 --cidr 0.0.0.0/0
aws configservice get-compliance-details-by-resource --resource-type AWS::EC2::SecurityGroup \
  --resource-id $SG --query "EvaluationResults[].ComplianceType"      # 2分ほどおいて
aws ec2 delete-security-group --group-id $SG
```

### 危ない順に並べる

**作るファイル：** `aws/12-sec/05-detect/triage.py`・`results.yml`

<!-- design:aws/12-sec/05-detect/triage.py -->
**`triage.py`の設計**

1. `level(severity)`：重大度の数から区分の名前（Low 1.0〜3.9、Medium 4.0〜6.9、High 7.0〜8.9、Critical 9.0〜10.0）。
2. `is_sample(finding)`：`Service.AdditionalInfo.Value`は、JSONが入った文字列。読んで`sample`が真ならサンプル。
3. `guardduty_items(findings, include_sample=False)`：サンプルを除く。種類・リソースの種類・重大度・区分・回数・まずすることの辞書にする。まずすることは、種類の頭で決める。
4. `config_items(evaluations)`：`NON_COMPLIANT`だけ。決まりごとに重大度とすることを決める（SSHとだれでも読めるバケットは8、バージョニングは4）。
5. `triage(findings, evaluations, include_sample=False)`：まとめて、重大度の高い順に並べる。
6. 動かし方：`--findings`と`--config`で練習用のファイル、`--live`で自分のアカウント（読むだけ）。High以上が1つでもあれば、終了コード1。
<!-- /design -->

**`results.yml`：** 作った数とかかった秒数、無料期間の日数、知らせが届くまでの秒数と届いた区分、消した数。SSHを開けてから`NON_COMPLIANT`が届くまでと、直して`COMPLIANT`に戻るまでの秒数も書く。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-SEC-005-H2
cd aws/12-sec/05-detect
python triage.py --findings ../data/detect/guardduty_findings.json --config ../data/detect/config_compliance.json
```

```text
High      8.0 config    restricted-ssh                                          SSH の 0.0.0.0/0 を消し、Session Manager で入る
High      8.0 config    s3-bucket-public-read                                   バケットのポリシーと ACL を直し、パブリックアクセスのブロックを有効にする
High      8.0 guardduty Discovery:S3/MaliciousIPCaller                          そのバケットのデータイベント（03 の証跡）で、何が読まれたか確かめる
High      8.0 guardduty UnauthorizedAccess:IAMUser/InstanceCredentialExfiltrati そのアクセスキーを無効にし、だれの鍵か確かめる
Medium    4.0 config    s3-bucket-versioning-enabled                            バージョニングを有効にする（消しても前の版に戻せる）
（略）
9 件
```

自分のアカウントでも動かします。サンプルは、`--include-sample`を付けたときだけ並びます。

```bash
python triage.py --live
python triage.py --live --include-sample
```

!!! question "考えてみよう　`CA01-SEC-005-Q1`"

    事務長の森さんが言いました。「30日たっても何も見つからなければ、GuardDutyは止めてもいいですよね」

    - 何も見つからないことは、何を意味し、何を意味しませんか。
    - 続けるかどうかを、何を見て決めますか。

!!! question "考えてみよう　`CA01-SEC-005-Q2`"

    委託先の桐生さんが言いました。「決まりに合わないものは、Lambdaで全部、自動で直しましょう」

    - 自動で直してよいものと、直してはいけないものを、1つずつ挙げてください。
    - それぞれの理由を書いてください。

## Claudeと答え合わせしよう

```text
CA01-SEC-005-H2
triage.py の並べ方を見て、このクリニックで夜中でも知らせるべきものが、上に来ているか一緒に確かめてください。
```

!!! essential "ここが大事"

    - GuardDutyは、記録を自分で読み、怪しい動きを見つける。止めはしないので、知らせる先と手順を決める
    - すぐ知らせるのは重大度7以上だけ。サンプルで、知らせが届くかを確かめる
    - Configは、決めた種類の設定を記録し、決まりと比べる。記録する種類を絞ると、費用を抑えられる
    - 見つかったものは危ない順に並べ、1件ごとにまずすることを決めておく

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `terraform apply`で、検出器がすでにあると言われる | このアカウントとリージョンで、すでにGuardDutyを使っている。消さずに、H2の`--live`で読むだけにする |
| Configの記録がすでにあると言われる | Configの記録は、リージョンに1つ。すでにあるものは消さない |
| サンプルを作っても、キューに届かない | 有効にした直後か。数分おいて作り直す。ルールの`numeric`の比較と、キューのポリシー |
| ほかのバケットの`NON_COMPLIANT`まで届く | 記録は、その種類のアカウントのすべてのリソースが対象。見るものを絞るのは、並べるときにする |
| 既定のVPCがない | セキュリティグループを作るときは、ほかの章で作ったVPCのIDを使う |
| `triage.py`でサンプルを除けない | `AdditionalInfo.Value`は文字列。`json.loads`で読んでから`sample`を見る |

## 片付け

本番のクリニックでは、消さずに使い続けます。教材では、確かめたらその日のうちに消します。検出器を消すと、検出結果も消えます。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/12-sec/05-detect
terraform -chdir=infra destroy                                                   # 19個
aws guardduty list-detectors --query DetectorIds                                 # [] なら消えた
aws configservice describe-configuration-recorders --query "ConfigurationRecorders[].name"
aws ec2 describe-security-groups --filters Name=group-name,Values=uitho-aoba-ssh-test \
  --query "SecurityGroups[].GroupId"                                             # [] なら消えた
```

!!! next "次の章"

    次の章は、ネットワークの設計です。VPCの分け方、プライベートな接続、出口の管理を、同じように要件から組み立てます。
