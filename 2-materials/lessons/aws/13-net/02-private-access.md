---
id: CA01-NET-002
title: インターネットを通らずにつなぐ：出口のないVPCとVPCエンドポイント
level: クラウド
area: ネットワーク
required: true
time_min: 150
cost: 約5円（インターフェース型エンドポイントを1時間ほど。ゲートウェイ型エンドポイントは無料）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Gateway endpoints for Amazon S3"
    url: "https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-s3.html"
  - title: "Access an AWS service using an interface VPC endpoint"
    url: "https://docs.aws.amazon.com/vpc/latest/privatelink/create-interface-endpoint.html"
  - title: "Control access to VPC endpoints using endpoint policies"
    url: "https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-access.html"
  - title: "Controlling access from VPC endpoints with bucket policies（aws:SourceVpce）"
    url: "https://docs.aws.amazon.com/AmazonS3/latest/userguide/example-bucket-policies-vpc-endpoint.html"
  - title: "AWS PrivateLink pricing"
    url: "https://aws.amazon.com/privatelink/pricing/"
---

# インターネットを通らずにつなぐ：出口のないVPCとVPCエンドポイント

## このページでできるようになること

- インターネットへの出口がないVPCを作り、本当にどこへも届かないことを確かめられる
- S3にはゲートウェイ型、STSにはインターフェース型のエンドポイントで、道を1本ずつ足せる
- エンドポイントのポリシーとバケットポリシーで、「自分のバケットだけ」「エンドポイントからだけ」に絞れる
- VPCの中から何に届くかを、プログラムで確かめられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/13-net/02-private-access/infra/` | 自分で作る（`CA01-NET-002-H1`） |
| `aws/13-net/02-private-access/probe/probe.py` | 自分で作る（`CA01-NET-002-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 約5円。インターフェース型エンドポイントが1時間$0.014。ゲートウェイ型エンドポイントは無料 |
| かかる時間 | 書くのに約1.5時間、確かめるのに約30分。片付けに20〜40分かかることがある |
| 必要なもの | AWS CLI・Terraform・Python（boto3） |
| 作るもの | VPC、サブネット2つ、ルート表、セキュリティグループ2つ、エンドポイント2つ、S3バケット2つ、Lambda 1つ、IAMロール1つ。タグ`project=uitho-cloud` |

!!! mydiagram "今回作るアーキテクチャ"

    13章の最初のレッスンで描いた自分の構成図（`aws/13-net/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の本番 VPC の中（出口のないサブネットとエンドポイント）です
    - 図の各エンドポイントに、ゲートウェイ型か、インターフェース型かを書きこもう

## 案件の場面

!!! case "本当に、インターネットに出ていないと言えますか"

    **長谷川さん：** 取引先に「インターネットは通していません」と説明したいんです。どうやって確かめればいいですか。
    **先輩 真壁さん：** 出口のないVPCを作って、中から試せばいい。最初は何にも届かない。そこから、要る道だけを1本ずつ足していこう。

## まずイメージをつかもう

!!! analogy "例えると"

    出口のないVPCは、**窓も玄関もない作業場**です。

    - 外の店（インターネット）には行けない
    - 倉庫（S3）にだけ通じる専用の廊下（ゲートウェイ型エンドポイント）を作る。廊下には「自分の棚だけ」という札（エンドポイントのポリシー）を掛ける
    - 受付（STS）は、作業場の中に出張所（インターフェース型エンドポイント）を置いてもらう

    **例えが合わないところ：** 本物の廊下は見ればわかりますが、エンドポイントはルート表の1行や、名前の向き先が変わるだけです。だから、中から試して確かめます。

```mermaid
flowchart LR
  subgraph VPC["本番 VPC 10.16.0.0/16（出口なし）"]
    L["Lambda<br>（確かめ役）"]
    I["STS の口<br>（インターフェース型）"]
  end
  G["ゲートウェイ型<br>エンドポイント"]
  S3D["自分のバケット"]
  S3O["ほかのバケット"]
  NET["インターネット"]
  L -- "ルート表の1行" --> G --> S3D
  G -. "ポリシーで断る" .-> S3O
  L -- "名前が内側を指す" --> I
  L -. "道がない" .-> NET
```

## 仕組みを知ろう

### 1. 出口のないVPC

インターネットゲートウェイとNATゲートウェイを作らなければ、VPCから外への道はありません。ルート表には、VPCの中（`local`）の1行だけが残ります。

アプリのセキュリティグループの出口も絞ります。VPCの中の443と、S3のアドレスの一覧（マネージドプレフィックスリスト`com.amazonaws.ap-northeast-1.s3`）の443だけです。道とセキュリティグループの両方で閉じておくと、片方を誤っても外には出ません。

### 2. 2種類のエンドポイント

| | ゲートウェイ型 | インターフェース型（PrivateLink） |
|---|---|---|
| 使えるサービス | S3・DynamoDB | STS・SSM・ECRなど多く |
| 仕組み | ルート表に「S3のアドレスはエンドポイントへ」の行が足される | サブネットに口（ENI）ができ、いつもの名前が内側のアドレスを指す |
| 費用（東京） | 無料 | 1つ・1ゾーンで1時間$0.014と、1GBごとに$0.01 |
| 外のネットワークから | 使えない | VPNや専用線の先からも使える |

インターフェース型で`private_dns_enabled = true`にすると、`sts.ap-northeast-1.amazonaws.com`のような**いつもの名前**のまま、内側のアドレスに届きます。プログラムを変えなくてよいのが利点です。

### 3. 2つのポリシーで絞る

| ポリシー | どこに書くか | 何を止めるか |
|---|---|---|
| エンドポイントのポリシー | エンドポイント | VPCの中から、**ほかのバケット**へ持ち出すこと |
| バケットポリシー（`aws:SourceVpce`） | 自分のバケット | **VPCの外から**、自分のバケットを読み書きすること |

IAMのロールで許していても、エンドポイントのポリシーで許していなければ通りません。逆に、バケットポリシーの`Deny`は、管理者にも効きます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>VPCエンドポイント | インターネットに出ずに、VPCからAWSのサービスを使う入口 |
| ☆ゲートウェイ型エンドポイント | ルート表の1行で、S3・DynamoDBへの道を作るエンドポイント（無料） |
| ☆インターフェース型エンドポイント | サブネットに口を置き、名前を内側のアドレスに向けるエンドポイント（PrivateLink） |
| ☆マネージドプレフィックスリスト | AWSが管理する、サービスのアドレスの一覧。セキュリティグループやルートで使える |

## 自分で書いてみよう　`CA01-NET-002-H1`

**作るファイル：** `aws/13-net/02-private-access/infra/`

<!-- design:aws/13-net/02-private-access/infra/ -->
**`infra/`の設計**

1. 基本のファイル：
    - `versions.tf`（aws・archive・random）、`providers.tf`（東京、既定のタグ`lesson = "13-net"`）
    - `backend.tf`（キー`13-net/private.tfstate`）
    - `variables.tf`：名前の頭`uitho-yama`、`enable_s3_endpoint`と`enable_sts_endpoint`（どちらも既定は`true`）
2. `vpc.tf`：
    - VPC `10.16.0.0/16`（01で決めた範囲）。`enable_dns_support`と`enable_dns_hostnames`を`true`
    - サブネット2つ：`10.16.0.0/22`（1a）と`10.16.4.0/22`（1c）
    - ルート表（行を足さない）と、サブネットとの関連付け
    - アプリのセキュリティグループ：出口はVPCの中の443と、S3のプレフィックスリストの443だけ
3. `endpoints.tf`：
    - S3：ゲートウェイ型。ルート表につなぐ。ポリシーは自分のバケットの`GetObject`・`PutObject`・`ListBucket`だけ
    - STS：インターフェース型。サブネットは1つ（費用のため）。口のセキュリティグループは、VPCの中からの443だけ。プライベートDNSを有効に
    - どちらも`count`で、変数が`false`なら作らない
4. `storage.tf`：
    - 自分のバケットと、ほかのバケット（持ち出し先の例。`hello.txt`を1つ置く）。パブリックアクセスのブロック4つ
    - 自分のバケットのポリシー：`aws:SourceVpce`がエンドポイントと違う`GetObject`・`PutObject`を`Deny`
5. `probe.tf`：
    - Lambdaのロール：`AWSLambdaVPCAccessExecutionRole`と、2つのバケットの読み書き（IAMでは両方を許す）
    - Lambda（Python 3.13、60秒）：2つのサブネットとアプリのセキュリティグループ。環境変数にバケットの名前
6. `outputs.tf`：関数の名前と、2つのバケットの名前。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-NET-002-H1
```

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`probe/probe.py`に、インターネットに出られないサブネットから、S3やDynamoDBに届くかを試すプログラムを書きます。

- `attempt`：1回試して、`"OK"`か、断られた理由か、`"TIMEOUT"`を返す
- `within`：`attempt`を、決めた秒数までだけ待つ

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 時間を区切って試す（`concurrent.futures`） | `within`で、5秒を過ぎたら`"TIMEOUT"`にする |

書く前に、新しく使う書き方を、手元で小さく試します。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 時間を区切って試す：concurrent.futures

**目的：** 道がないところへの通信は、エラーで止まらず、長いあいだ待ち続けることがあります。`within`は、別の流れで試し、5秒で答えがなければ「届かない」と判断します。

`ThreadPoolExecutor(max_workers=数)`は、スレッド（別の流れ）をいくつか用意しておき、関数を渡すと、空いているスレッドで動かしてくれる仕組みです。`.submit(関数, 引数)`で渡すと、すぐに**フューチャー**（あとで結果が入る箱）が返ります。`.result(timeout=秒)`で結果を待ち、その秒数までに終わらなければ`TimeoutError`になります。

つながらない相手を試すとき、何十秒も待たずに「時間切れ」と分かるように使います。

```pycon
>>> import time
>>> from concurrent.futures import ThreadPoolExecutor
>>> from concurrent.futures import TimeoutError as FutureTimeout
>>> pool = ThreadPoolExecutor(max_workers=2)
>>> def slow(sec):
...     time.sleep(sec)
...     return f"{sec}秒で終わった"
...
>>> pool.submit(slow, 0.1).result(timeout=1)
'0.1秒で終わった'
>>> try:
...     pool.submit(slow, 3).result(timeout=0.5)
... except FutureTimeout:
...     print("時間切れ")
...
時間切れ
```

`import … as 名前`で、別の名前を付けて読み込みます（組み込みの`TimeoutError`と区別しやすくするため）。時間切れになっても、スレッドの中の関数は動き続けます（待つのをやめるだけです）。

試し終わったら、`exit()`で対話モードを終わります。

## 中から試すプログラム　`CA01-NET-002-H2`

**作るファイル：** `aws/13-net/02-private-access/probe/probe.py`

<!-- design:aws/13-net/02-private-access/probe/probe.py -->
**`probe.py`の設計**

1. `attempt(fn)`：`fn()`を試し、`"OK"`、`ClientError`ならエラーの種類（`AccessDenied`など）、つながらなければ`"TIMEOUT"`を返す。
    - つながらない例外：`ConnectTimeoutError`・`EndpointConnectionError`・`ReadTimeoutError`・`OSError`
2. `within(fn, seconds=5)`：`attempt(fn)`を別のスレッドで動かし、`seconds`秒を過ぎたら`"TIMEOUT"`。
3. `probe(s3, sts, data_bucket, outside_bucket, fetch, seconds=5)`：順に試して辞書を返す。
    - `s3_put_own`・`s3_get_own`・`s3_get_outside`・`sts`・`internet`
4. `handler(event, context)`：S3とSTSのクライアント（つなぐ・読むは3秒、試すのは1回だけ）を作り、`probe`を呼ぶ。
    - STSは、リージョンの入口`https://sts.ap-northeast-1.amazonaws.com`を指定する
    - `sts_address`：`socket.gethostbyname`で、STSの名前が指すアドレスも返す
<!-- /design -->

!!! warning "全部を待つと、時間切れになる"

    S3の名前は8つのアドレスを返しました。1つ3秒ずつ待つと、S3だけで24秒かかり、Lambdaの時間（30秒）を超えました。1回の試しを5秒で打ち切る`within`を作ったのは、このためです。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-NET-002-H2
```

## 使って確かめよう

### 1. 道のない状態

まず、エンドポイントを作らずに作ります。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/13-net/02-private-access/infra
terraform init -backend-config="bucket=状態を置くバケット"
terraform apply -var enable_s3_endpoint=false -var enable_sts_endpoint=false   # 21個
aws lambda invoke --function-name uitho-yama-probe out.json && cat out.json
```

```text
{"s3_put_own": "TIMEOUT", "s3_get_own": "TIMEOUT", "s3_get_outside": "TIMEOUT", "sts": "TIMEOUT", "internet": "TIMEOUT", ...}
```

どこにも届きません。ルート表には`10.16.0.0/16 local`の1行だけです。

### 2. S3への道を足す

```bash
terraform apply -var enable_sts_endpoint=false
aws lambda invoke --function-name uitho-yama-probe out.json && cat out.json
```

```text
{"s3_put_own": "OK", "s3_get_own": "OK", "s3_get_outside": "AccessDenied", "sts": "TIMEOUT", "internet": "TIMEOUT", ...}
```

- 自分のバケットには届きました。ルート表に`pl-…`（S3のアドレスの一覧）→`vpce-…`の行が増えています
- ほかのバケットは`AccessDenied`です。IAMでは許していますが、エンドポイントのポリシーが通しません
- 手元のPCから自分のバケットを読むと、管理者でも`AccessDenied`（`explicit deny in a resource-based policy`）でした。ほかのバケットは読めました

### 3. STSへの道を足す

```bash
terraform apply      # STS のエンドポイントは約53秒でできた
aws lambda invoke --function-name uitho-yama-probe out.json && cat out.json
```

```text
{"s3_put_own": "OK", "s3_get_own": "OK", "s3_get_outside": "AccessDenied", "sts": "OK", "internet": "TIMEOUT", "sts_address": "10.16.x.x"}
```

STSの名前が、VPCの中のアドレスを指すようになりました。エンドポイントを消すと、名前は公開のアドレスに戻り、STSは再び`TIMEOUT`になりました。インターネットには、最後まで届きません。

!!! note "できた直後は、まだ届かなかった"

    エンドポイントが`available`になった直後に試すと、STSは`TIMEOUT`でした。約1分後に試すと`OK`になりました。名前の向き先が切り替わるまで、少し待ちます。

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| Lambdaが`Task timed out` | 1回の試しを打ち切っているか（`within`）。botocoreの`retries`は`total_max_attempts`で回数を決める |
| エンドポイントを足してもS3が`TIMEOUT` | エンドポイントをルート表につないだか。セキュリティグループの出口に、S3のプレフィックスリストがあるか |
| STSが`TIMEOUT`のまま | VPCの`enable_dns_hostnames`、プライベートDNS、口のセキュリティグループの443。1分ほど待つ |
| 手元から自分のバケットを読めない | 正しい動きです。バケットポリシーで、エンドポイントの外からの読み書きを断っている |

!!! question "考えてみよう　`CA01-NET-002-Q1`"

    エンドポイントのポリシーを書かない（既定の「すべて許す」のまま）と、何が起きますか。

    - Lambdaが乗っ取られたとき、データをどこへ持ち出せますか。
    - 工場から閉域網で入ってくる人にも、同じ心配はありますか。

!!! question "考えてみよう　`CA01-NET-002-Q2`"

    インターフェース型エンドポイントは、1つのサービス・1つのゾーンごとに料金がかかります。

    - SSM・ECR・CloudWatch Logsなど10個のサービスを2つのゾーンで使うと、月にいくらですか。
    - NATゲートウェイ1つと比べて、どちらを選びますか。費用のほかに、何を比べますか。

## Claudeと答え合わせしよう

```text
CA01-NET-002-H1
infra/ を見て、長谷川さんが取引先に「インターネットは通していません」と説明するとき、根拠になる設定を一緒に挙げてください。
```

!!! essential "ここが大事"

    - 出口（インターネットゲートウェイ・NATゲートウェイ）を作らなければ、VPCからどこへも届かない
    - 要るサービスにだけ、エンドポイントで道を1本ずつ足す
    - エンドポイントのポリシーで持ち出しを、バケットポリシーで外からの読み書きを止める
    - 設定を読むだけでなく、中から試して確かめる

## 片付け

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/13-net/02-private-access/infra
terraform destroy
aws ec2 describe-vpcs --filters Name=tag:Name,Values=uitho-yama-prod --query "Vpcs[].VpcId"   # 空なら消えた
```

LambdaがVPCの中に作った口（ENI）は、関数を消してから外れるまで時間がかかります。この教材では、サブネットとセキュリティグループが消えるまで、20分以上待ちました。止まって見えても、そのまま待ちます。

!!! next "次のレッスン"

    次は、AWSとGoogle CloudをVPNでつなぎます。2つのクラウドの間に、BGPで道を教え合うトンネルを張ります。
