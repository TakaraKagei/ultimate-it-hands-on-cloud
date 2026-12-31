---
id: CG01-NET-003
title: ☆AWSとGoogle CloudをVPNでつなぐ：サイト間VPN・BGP・2本のトンネル
level: クラウド
area: ネットワーク
required: false
time_min: 180
cost: 約50円（VPN を1時間ほど。AWS の VPN 接続が1時間 $0.048、Google Cloud の HA VPN のトンネルが2本で1時間 $0.15）
clouds: [gcp, aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Create HA VPN connections between Google Cloud and AWS"
    url: "https://cloud.google.com/network-connectivity/docs/vpn/tutorials/create-ha-vpn-connections-google-cloud-aws"
  - title: "AWS Site-to-Site VPN tunnel options"
    url: "https://docs.aws.amazon.com/vpn/latest/s2svpn/VPNTunnels.html"
  - title: "Route propagation（Virtual private gateway）"
    url: "https://docs.aws.amazon.com/vpn/latest/s2svpn/VPNRoutingTypes.html"
  - title: "Cloud Router overview"
    url: "https://cloud.google.com/network-connectivity/docs/router/concepts/overview"
  - title: "AWS Site-to-Site VPN pricing"
    url: "https://aws.amazon.com/vpn/pricing/"
  - title: "Cloud VPN pricing"
    url: "https://cloud.google.com/network-connectivity/docs/vpn/pricing"
---

# ☆AWSとGoogle CloudをVPNでつなぐ：サイト間VPN・BGP・2本のトンネル

このレッスンは、Google CloudとAWSの**両方のアカウント**を使います。片方しかないときは、読んで仕組みをつかみ、`CG01-NET-003-H2`（手元のデータで動くプログラム）だけ進めます。

## このページでできるようになること

- 2つのクラウドの範囲を、重ならないように01の計画から決められる
- AWSのサイト間VPNとGoogle CloudのHA VPNを、BGPで道を教え合うようにつなげる
- 1本のトンネルが切れたとき、もう1本に切り替わるまでの時間を測れる
- トンネルとBGPの状態を、プログラムでまとめられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/13-net/03-vpn/peer/peer.py` | 最初からある（相手のサーバーを試し続けるプログラム） |
| `gcp/13-net/data/vpn/` | 最初からある（トンネルとBGPの状態の例） |
| `gcp/13-net/03-vpn/infra/` | 自分で作る（`CG01-NET-003-H1`） |
| `gcp/13-net/03-vpn/status.py` | 自分で作る（`CG01-NET-003-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 約50円。VPNの両側とサーバー2台を1時間ほど。**確かめたら、すぐ消す** |
| かかる時間 | 書くのに約2時間、作るのに約7分、確かめるのに約20分 |
| 必要なもの | AWS CLI・gcloud・Terraform・Python |
| 作るもの | AWS：VPC、仮想プライベートゲートウェイ、カスタマーゲートウェイ、VPN接続、サーバー1台。Google Cloud：VPC、HA VPNゲートウェイ、外部VPNゲートウェイ、Cloud Router、トンネル2本、サーバー1台 |

!!! mydiagram "今回作るアーキテクチャ"

    13章の最初のレッスンで描いた自分の構成図（`gcp/13-net/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図の Partner Interconnect の代わりに、AWS と Google Cloud をサイト間 VPN でつないで試します
    - 図に、2本のトンネルと、BGP で交換するルートを書きこもう

## 案件の場面

!!! case "クラウドを2つ使うことになった"

    **長谷川さん：** 生産管理はGoogle Cloudですが、取引先がAWSで部品の需要の予測を作っていて、データをやりとりしたいそうです。
    **先輩 真壁さん：** クラウドどうしもVPNでつなげる。ただ、範囲が重ならないことと、トンネルが1本切れても止まらないことを確かめよう。

## まずイメージをつかもう

!!! analogy "例えると"

    VPNは、**2つの会社の間に引いた、鍵付きの専用の土管**です。

    - 土管は2本引いておく。1本が詰まっても、もう1本で届く
    - BGPは、土管の両端にいる**案内係**。「うちの住所は`10.16.0.0/22`です」と教え合い、土管が詰まったら、案内を取り下げる

    **例えが合わないところ：** 本物の土管は地面に埋めますが、VPNはインターネットの上に、暗号化した通り道を作ります。中身は読まれませんが、道そのものはインターネットを通ります。

```mermaid
flowchart LR
  subgraph AWS["AWS 10.21.0.0/16"]
    EA["サーバー"] --- VGW["仮想プライベート<br>ゲートウェイ<br>ASN 64512"]
  end
  subgraph GC["Google Cloud 10.16.0.0/22"]
    HA["HA VPN<br>ゲートウェイ"] --- CR["Cloud Router<br>ASN 65010"]
    CR --- EG["サーバー"]
  end
  VGW == "トンネル1（BGP）" ==> HA
  VGW == "トンネル2（BGP）" ==> HA
```

## 仕組みを知ろう

### 1. 範囲を重ねない

01の計画では、Google Cloudの本番は`10.16.0.0/22`でした。AWSには、`cidr_plan.py`が「次に使える」と出した`10.21.0.0/16`を使います。重なっていると、BGPで教わった道と自分の道がぶつかり、つながりません。

### 2. 両側の部品

| 役割 | AWS | Google Cloud |
|---|---|---|
| VPNの入口 | 仮想プライベートゲートウェイ（VGW） | HA VPNゲートウェイ（外のアドレスが2つ） |
| 相手を表すもの | カスタマーゲートウェイ（相手のアドレスとASN） | 外部VPNゲートウェイ（AWSの2本のトンネルのアドレス） |
| BGPで話すもの | VGW | Cloud Router |
| 教わった道の使い方 | ルート表への伝播（propagation） | VPCに自動で入る |

AWSのVPN接続は、1つで2本のトンネルを用意します。トンネルの事前共有鍵と、BGPで使う内側のアドレス（`169.254.x.x/30`）はAWSが決めます。Terraformでは、その値をそのままGoogle Cloudの側に渡します。

### 3. どこまで冗長にするか

| 作り | トンネル | 1時間の費用 | 止まりにくさ |
|---|---|---|---|
| このレッスン | AWSの接続1つ＝2本、Google Cloudの口は1つ | $0.048＋$0.15 | トンネル1本の故障に耐える |
| 本番の推奨 | AWSの接続2つ＝4本、Google Cloudの口は2つ | $0.096＋$0.30 | Google Cloudの口1つの故障にも耐える（HA VPNの99.99%の条件） |

このレッスンは費用を抑えた作りです。本番では、Google CloudのHA VPNの2つの口それぞれに、AWSのカスタマーゲートウェイとVPN接続を作ります。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>サイト間VPN | 2つのネットワークの間に、暗号化した通り道（トンネル）を作る仕組み |
| <span class="term-star">★</span>BGP | ネットワークどうしが、自分の範囲を教え合い、道を決める決まり |
| ☆ASN | BGPで、それぞれのネットワークを見分ける番号。プライベートな番号は64512〜65534 |
| ☆ルートの伝播 | BGPで教わった道を、AWSのルート表に自動で入れること |
| ☆Cloud Router | Google CloudでBGPを話し、道を教え合う仕組み |

## 設計で使うTerraformの書き方を小さく試そう

**これから何をするか：** このあと`infra/`の`.tf`ファイルで、AWSとGoogle CloudをVPNでつなぎ、両方にサーバーを1台ずつ置きます。

- `providers.tf`：Google CloudとAWSの2つのプロバイダーを書く
- `aws.tf`・`gcp.tf`：それぞれのネットワークとサーバーを作る。サーバーのアドレスは、先に決めておく
- `startup.sh.tftpl`：相手のアドレスを入れた起動スクリプト。2つのクラウドで使い回す
- `vpn.tf`：2つのクラウドのVPNの口と、トンネル2本を作る

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | AWSのプロバイダーの書き方 | `providers.tf`のAWSのプロバイダー |
| 2 | cidrsubnet と cidrhost | `aws.tf`と`gcp.tf`で、サブネットと2台のサーバーのアドレスを決める |
| 3 | templatefile：ファイルの中の ${名前} を置きかえる | `aws.tf`と`gcp.tf`で、`startup.sh.tftpl`に相手のアドレスを入れる |

この設計で初めて使う書き方を、先に手元で試します。クラウドには何も作りません。

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/gcp/try/13-net
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/try/13-net
```

この演習は、AWSとGoogle Cloudの両方に作ります。そのため、AWSのプロバイダーも使います。

### 1. AWSのプロバイダーの書き方

**目的：** この演習では、1つの`terraform apply`で、Google CloudとAWSの両方に作ります。AWSのプロバイダーは、Google Cloudのものと書き方が少しちがうので、先に確かめます。

AWSのプロバイダーでは、全部に付ける印を`default_tags`という**ブロック**に書きます（Google Cloudの`default_labels`は`=`を付ける引数でした）。

```hcl title="一般形"
provider "aws" {
  引数 = 値
  ブロックの名前 {              # 中のブロック（= を付けない）
    マップの引数 = {            # マップを入れる引数（= を付ける）
      キー = 値
    }
  }
}
```

```hcl
provider "aws" {
  region = "ap-northeast-1"
  default_tags {             # ブロック（= を付けない）
    tags = {                 # マップを入れる引数（= を付ける）
      project = "uitho-cloud"
    }
  }
}
```

### 2. cidrsubnet と cidrhost

**目的：** 2台のサーバーは、お互いのアドレスを知る必要があります。作ってから調べるのではなく、範囲から計算して先に決めておきます。

`cidrsubnet(範囲, 足すビット数, 番号)`は、大きなIPアドレスの範囲を、小さく区切った何番目かを返します。`cidrhost(範囲, 番号)`は、範囲の中の何番目のアドレスかを返します。

```console
$ terraform console
> cidrsubnet("10.20.0.0/16", 8, 0)
"10.20.0.0/24"
> cidrsubnet("10.20.0.0/16", 8, 1)
"10.20.1.0/24"
> cidrhost("10.20.0.0/24", 10)
"10.20.0.10"
> exit
```

### 3. templatefile：ファイルの中の ${名前} を置きかえる

**目的：** 2台のサーバーは、同じ起動スクリプトで同じプログラムを動かします。ちがうのは相手のアドレスだけなので、そこだけを置きかえて使い回します。

`templatefile(パス, { 名前 = 値 })`は、ファイルの中の`${名前}`を値に置きかえた文字列を返します。`path.module`は、この`.tf`があるフォルダです。設計では、相手のアドレスを入れた起動スクリプトを、両方のクラウドのサーバーで使い回します。

```text title="gcp/try/13-net/hello.tftpl"
ping -c 3 ${peer_ip}
```

```console
$ terraform console
> templatefile("${path.module}/hello.tftpl", { peer_ip = "10.20.0.10" })
<<EOT
ping -c 3 10.20.0.10

EOT
> exit
```

## 自分で書いてみよう　`CG01-NET-003-H1`

**作るファイル：** `gcp/13-net/03-vpn/infra/`

<!-- design:aws/13-net/03-vpn/infra/ -->
**`infra/`の設計**

1. 基本のファイル：
    - `versions.tf`（aws・google）、`providers.tf`（AWSは東京、Google Cloudは`asia-northeast1`。どちらにも`project`・`lesson`の印）
    - `backend.tf`（Cloud Storage、接頭辞`13-net/vpn`）
    - `variables.tf`：`gcp_project_id`、範囲（`aws_cidr`＝`10.21.0.0/16`、`gcp_cidr`＝`10.16.0.0/22`）
    - BGPの番号：`aws_asn`（64512）、`gcp_asn`（65010）
2. `aws.tf`：
    - VPC、サブネット（`cidrsubnet(var.aws_cidr, 8, 0)`）、ルート表と、VGWからの伝播
    - セキュリティグループ：Google Cloudの範囲からの8080とICMPだけ。出口はGoogle Cloudの範囲の8080だけ
    - 2台のサーバーのアドレスは`cidrhost(…, 10)`で決めておく（お互いを知る必要があり、作る順の輪をなくす）
    - サーバー：t4g.nano、Amazon Linux 2023、外のIPアドレスなし、IMDSv2。`user_data`で`peer.py`を動かす
3. `gcp.tf`：
    - カスタムモードのVPCとサブネット
    - ファイアウォール：AWSの範囲からの8080とICMPだけ
    - サーバー：e2-micro、`access_config`なし、決めたアドレス。`startup-script`で`peer.py`を動かす
4. `startup.sh.tftpl`：`peer.py`を`/opt/peer/`に書き、`systemd-run`で動かす（2つのクラウドで同じもの）。
5. `vpn.tf`：
    - AWS：VGW（`amazon_side_asn`）、カスタマーゲートウェイ（Google CloudのHA VPNの1つ目の口）、VPN接続（BGP、IKEv2）
    - Google Cloud：HA VPNゲートウェイ、外部VPNゲートウェイ（`TWO_IPS_REDUNDANCY`、AWSの2本の外側のアドレス）、Cloud Router（`gcp_asn`）
    - トンネル2本：どちらもHA VPNの口0から、AWSのトンネル1・2へ
    - トンネルごとに、Cloud Routerの口（`…_cgw_inside_address/30`）と、BGPの相手（`…_vgw_inside_address`、`aws_asn`）
6. `outputs.tf`：2台のサーバー、VPN接続のID、Cloud Routerの名前。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-NET-003-H1
```

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと、2台のサーバーで動く`peer.py`を書きます。相手のサーバーから呼ばれたら、自分のサーバーの名前と今の時刻を返し、VPNを通ってどちらに届いたかを分かるようにします。

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | ホストの名前と、今の時刻 | `peer.py`の返事に、サーバーの名前と時刻を入れる |

書く前に、新しく使う書き方を、手元で小さく試します。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### ホストの名前と、今の時刻

**目的：** Google CloudとAWSの2台が同じ`peer.py`を動かすので、返事だけではどちらが答えたか分かりません。返事にサーバーの名前と時刻を入れて、どちらのサーバーが、いつ答えたかを区別します。

`socket.gethostname()`は、このコンピュータ（サーバー）の名前を返します。どのサーバーが答えたかを返事に入れると、相手の側で区別できます。`time.gmtime()`は今の世界標準時（UTC）、`time.strftime("%H:%M:%S", 時刻)`は、時刻を決まった形の文字列にします。

```pycon
>>> import socket, time
>>> type(socket.gethostname()).__name__
'str'
>>> time.strftime("%H:%M:%S", time.gmtime(0))
'00:00:00'
>>> time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(1800000000))
'2027-01-15 08:00:00'
```

`time.gmtime(秒)`に数を渡すと、1970年1月1日からその秒数たった時刻になります（渡さなければ今）。ここでは、結果が毎回同じになるように数を渡しています。

試し終わったら、`exit()`で対話モードを終わります。

## 状態をまとめるプログラム　`CG01-NET-003-H2`

**作るファイル：** `gcp/13-net/03-vpn/status.py`

`data/vpn/`に、実際に取った状態（アドレスは置き換えてある）があります。先にこれを使って作り、あとから本物の状態に使います。

<!-- design:aws/13-net/03-vpn/status.py -->
**`status.py`の設計**

1. `aws_tunnels(vpn)`：`describe-vpn-connections`の`VgwTelemetry`から、トンネルごとの`{status, routes}`。`routes`は`AcceptedRouteCount`。
2. `aws_propagated(rt)`：`describe-route-tables`の`Routes`のうち、`Origin`が`EnableVgwRoutePropagation`で`active`の宛先。
3. `gcp_peers(router)`：`gcloud compute routers get-status`の`bgpPeerStatus`から、`{name, state, learned}`。
4. `gcp_learned(router)`：`bestRoutesForRouter`のうち、`routeType`が`BGP`の宛先。
5. `report(vpn, rt, router, aws_cidr, gcp_cidr)`：
    - `aws_tunnels_up`（UPで道を1つ以上教わったトンネルの数）、`gcp_sessions_up`（Establishedで道を教わった相手の数）
    - `aws_knows_gcp`・`gcp_knows_aws`：相手の範囲を教わっているか
    - `ok`（両方が相手を知っている）、`redundant`（`ok`で、トンネルもBGPの相手も2つ以上）
6. `main`：AWS CLIとgcloudで状態を取り、`report`を出す。終了コードは、冗長なら0、通じるが1本なら2、通じないなら1。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-NET-003-H2
```

## 使って確かめよう

### 1. 作る

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/13-net/03-vpn/infra
export GOOGLE_OAUTH_ACCESS_TOKEN=$(gcloud auth print-access-token)
terraform init -backend-config="bucket=状態を置くバケット"
terraform apply -var gcp_project_id=$(gcloud config get-value project)   # 約7分・26個
```

いちばん時間がかかったのは、AWSのVPN接続（4分47秒）でした。`terraform output`にも、Cloud Storageの状態を読むため`GOOGLE_OAUTH_ACCESS_TOKEN`が要ります。

### 2. 道を教え合えたか

```bash
cd ..
python status.py --vpn-connection $(terraform -chdir=infra output -raw vpn_connection) \
  --route-table uitho-yama-vpn-aws --router uitho-yama-vpn \
  --aws-cidr 10.21.0.0/16 --gcp-cidr 10.16.0.0/22
```

```text
aws_tunnels_up: 2
gcp_sessions_up: 2
aws_knows_gcp: True
gcp_knows_aws: True
ok: True
redundant: True
```

作り終わった直後は、AWSのトンネルの片方が`DOWN`で、約1分半後に2本とも`UP`になりました。AWSのルート表には、伝播で`10.16.0.0/22`が入りました。Cloud Routerは、`10.21.0.0/16`を教わりました（`asPaths`は`64512`）。

### 3. サーバーどうしが届くか

```bash title="一般形"
aws ec2 get-console-output --instance-id サーバーのID --latest --output text   # サーバーの画面の出力（起動のログ）を読む
```

```bash
gcloud compute instances get-serial-port-output uitho-yama-vpn-peer --zone asia-northeast1-a | grep "^PEER" | tail -3
aws ec2 get-console-output --instance-id $(terraform -chdir=infra output -raw aws_instance) --latest --output text | grep PEER | tail -3
```

```text
PEER {"from": "gcp", "t": "13:57:42", "result": "aws", "ms": 9}
PEER {"from": "aws", "t": "13:57:21", "result": "gcp", "ms": 10}
```

東京どうしで、片道の呼び出しは約10ミリ秒でした。

### 4. トンネルを1本切る

Google Cloudの側で、トンネル1を消します。

```bash
gcloud compute vpn-tunnels delete uitho-yama-vpn-t1 --region asia-northeast1 --quiet
```

```text
PEER {"from": "gcp", "t": "13:58:22", "result": "aws", "ms": 9}
PEER {"from": "gcp", "t": "13:58:32", "result": "TIMEOUT", "ms": 3004}
PEER {"from": "gcp", "t": "13:58:45", "result": "TIMEOUT", "ms": 3004}
PEER {"from": "gcp", "t": "13:58:58", "result": "aws", "ms": 9}
```

消してから約30秒、届きませんでした。そのあと、トンネル2に切り替わりました。BGPが「トンネル1の先にはもう届かない」と気づくまでの時間です。AWSのコンソールの表示（`VgwTelemetry`）がトンネル1を`DOWN`にしたのは、さらに約1分半後でした。

`terraform apply`をもう一度実行すると、トンネル1が17秒で戻り、1分後には2本とも`UP`でした。

!!! note "止まる時間を、要件と比べる"

    約30秒は、工場のデータ（1秒に200件）にとって、6,000件が届かない時間です。送る側で貯めて送り直す仕組み（01の`backup`）がないと、データが消えます。

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| トンネルが`DOWN`のまま | 事前共有鍵とIKEのバージョンが両側で同じか。数分待つ |
| BGPが`Established`にならない | Cloud Routerの口の範囲（`cgw_inside`の`/30`）と、相手のアドレス（`vgw_inside`）が入れ替わっていないか。ASN |
| トンネルはUPなのに届かない | AWSのルート表の伝播。セキュリティグループとファイアウォールの許す範囲 |
| `Cycle`のエラー | 2台のサーバーがお互いのアドレスを参照している。決まったアドレス（`cidrhost`）にする |
| 範囲を変えて`apply`すると、止まる・失敗する | VGWが古いVPCに付いたままで、VPCを消せない。サブネットをサーバーが使っている。範囲は`destroy`してから作り直す |

!!! question "考えてみよう　`CG01-NET-003-Q1`"

    このレッスンの作りでは、Google CloudのHA VPNの口を1つしか使っていません。

    - その口に故障が起きたら、何が起きますか。
    - 本番の推奨の作り（4本）にすると、月の費用はいくら増えますか。

!!! question "考えてみよう　`CG01-NET-003-Q2`"

    トンネルを切ってから、届くまで約30秒かかりました。

    - この時間を短くするには、BGPのどの設定を変えますか（ヒント：BFD）。
    - 短くしすぎると、どんな困ることがありますか。

## Claudeと答え合わせしよう

```text
CG01-NET-003-H1
infra/vpn.tf を見て、トンネル2本のうち片方が切れても止まらない理由を、BGP の動きで説明してください。
```

!!! essential "ここが大事"

    - 2つのクラウドの範囲は、01の計画から重ならないように取る
    - 両側の値（事前共有鍵・内側のアドレス・ASN）を、TerraformでそのままAWSから渡す
    - トンネルは2本以上。切れたときの止まる時間を測り、要件と比べる
    - VPNは時間で課金される。確かめたら、すぐ消す

## 片付け

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/13-net/03-vpn/infra
terraform destroy -var gcp_project_id=$(gcloud config get-value project)
aws ec2 describe-vpn-connections --filters Name=tag:Name,Values=uitho-yama-vpn-gcp --query "VpnConnections[?State!='deleted']"   # 空なら消えた
gcloud compute vpn-tunnels list --filter="name~uitho-yama"                                                                       # 空なら消えた
```

!!! next "次のレッスン"

    次は、社内向けのDNSです。VPCの中だけで引ける名前を作り、名前がどの順で調べられるかを確かめます。
