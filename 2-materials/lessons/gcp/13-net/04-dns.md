---
id: CG01-NET-004
title: 社内向けのDNS：Cloud DNSの限定公開ゾーンと名前解決の流れ
level: クラウド
area: ネットワーク
required: true
time_min: 120
cost: 約1円（サーバー1台を30分ほど。ゾーンは月 $0.20 を時間で割って課金）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Create a private zone（Cloud DNS）"
    url: "https://cloud.google.com/dns/docs/zones"
  - title: "Name resolution order（VPC）"
    url: "https://cloud.google.com/dns/docs/vpc-name-res-order"
  - title: "DNS server policies（受信のサーバーポリシー）"
    url: "https://cloud.google.com/dns/docs/server-policies-overview"
  - title: "Cloud DNS pricing"
    url: "https://cloud.google.com/dns/pricing"
---

# 社内向けのDNS：Cloud DNSの限定公開ゾーンと名前解決の流れ

## このページでできるようになること

- VPCの中だけで引ける名前（限定公開ゾーン）を作れる
- VPCの中の名前解決が、どの順で答えを探すかを説明できる
- 公開されている名前と同じゾーンを作ると、何が隠れるかを確かめられる
- 名前を引いた結果を、期待と比べるプログラムを書ける

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/13-net/04-dns/infra/` | 自分で作る（`CG01-NET-004-H1`） |
| `gcp/13-net/04-dns/probe/dnsprobe.py` | 自分で作る（`CG01-NET-004-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 約1円。ゾーンは月$0.20（時間で割って課金）、サーバーはe2-microを30分ほど |
| かかる時間 | 書くのに約1時間、確かめるのに約20分 |
| 必要なもの | gcloud・Terraform・Python |
| 作るもの | VPC、サブネット、サーバー1台、限定公開ゾーン2つ、レコード3つ。ラベル`project=uitho-cloud` |

!!! mydiagram "今回作るアーキテクチャ"

    13章の最初のレッスンで描いた自分の構成図（`gcp/13-net/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の Cloud DNS の限定公開ゾーンです
    - 図に、名前を引いたときの問い合わせの流れを、番号で書きこもう

## 案件の場面

!!! case "IPアドレスを覚えるのは、もう嫌です"

    **小野寺さん：** 生産管理のAPIのアドレスが変わるたびに、工場の端末の設定を直しています。
    **先輩 真壁さん：** `api.factory.yamabiko.internal`のような名前で呼べば、アドレスが変わっても名前の向き先を変えるだけで済む。社内だけで引ける名前を作ろう。

## まずイメージをつかもう

!!! analogy "例えると"

    DNSは**電話帳**です。

    - 社内の電話帳（限定公開ゾーン）には、内線の番号が載っている。社外の人は見られない
    - 社内の電話帳にない名前は、街の電話帳（公開のDNS）で調べる
    - ただし、社内の電話帳に「example.com」の章があると、その章に載っていない人は「いない」ことになる。街の電話帳までは見に行かない

    **例えが合わないところ：** 電話帳は印刷し直すまで変わりませんが、DNSの答えは、TTLという時間が過ぎると捨てられ、新しく調べ直されます。

```mermaid
flowchart TB
  Q["サーバー：api.factory.yamabiko.internal は？"] --> M["メタデータサーバー<br>（169.254.169.254）"]
  M -->|"この VPC に見える<br>限定公開ゾーンにある名前"| P["限定公開ゾーン"]
  M -->|"どのゾーンにも<br>ない名前"| PUB["公開の DNS"]
  P --> A["10.16.0.2"]
```

## 仕組みを知ろう

### 1. VPCの中の名前解決

Google Cloudのサーバーは、メタデータサーバー（`169.254.169.254`）に名前を聞きます。メタデータサーバーは、おおまかに次の順で答えを探します。

1. レスポンスポリシー（答えを書き換える決まり）
2. このVPCに見える限定公開ゾーン・転送ゾーン・ピアリングゾーン
3. サーバーの内部の名前（`…c.<プロジェクト>.internal`）
4. 公開のDNS

外のIPアドレスを持たないサーバーでも、名前は引けます。このレッスンでも、`cloud.google.com`は公開のアドレスが返りました。届くかは別です（02で確かめたとおり）。

### 2. 公開されている名前と、同じゾーンを作ると

`example.com`の限定公開ゾーンを作り、`api.example.com`だけを登録しました。VPCの中では、こうなりました。

| 名前 | VPCの中 | 手元のPC |
|---|---|---|
| `api.example.com` | `10.16.0.100`（ゾーンの値） | 見つからない |
| `www.example.com` | **見つからない** | 公開のアドレス |

ゾーンがあると、そのゾーンに載っていない名前は「ない」と答えます。公開のDNSには見に行きません。社内の名前に、自社の公開ドメインと同じ名前を使うと、公開しているWebサイトが社内から見えなくなることがあります。社内だけの名前には、`.internal`のような、公開されていない名前を使います。

### 3. 答えは、しばらく覚えられる

DNSの答えには、TTL（覚えておいてよい秒数）があります。このレッスンでは、`api`のレコードを`gcloud`で別のアドレスに変えました。15秒ごとの次の試し（13秒後）で、新しいアドレスが返りました。`api`に向けたCNAMEの`db`も、一緒に変わりました。

TTLは「最大でこのくらい古い答えが残る」時間です。名前を変える日は、前もってTTLを短くしておきます。社内の名前は、TTLを60秒ほどにしておきます。

### 4. 社内から引くには

本社や工場のDNSから、このゾーンを引きたいときは、Cloud DNSの受信のサーバーポリシーで、VPCの中に受け口を作ります。社内のDNSから、そこへ転送します。料金は、使う前に料金のページで確かめます。01の設計どおり、名前が少ないうちは、社内のDNSに手で登録します。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>DNS | 名前からIPアドレスを調べる仕組み |
| <span class="term-star">★</span>TTL | DNSの答えを覚えておいてよい秒数 |
| ☆限定公開ゾーン | 選んだVPCからだけ引ける名前を置く、Cloud DNSのゾーン |
| ☆CNAME | 名前を、別の名前に向けるレコード |
| ☆メタデータサーバー | サーバーの設定や認証情報を返し、名前解決もするGoogle Cloudの仕組み（`169.254.169.254`） |

## 設計で使うTerraformの書き方を小さく試そう

**これから何をするか：** このあと`infra/`の`.tf`ファイルで、VPCの中だけで使う名前（限定公開のDNSゾーン）と、名前を引き続けるVMを作ります。`dns.tf`では、変数`shadow_zone`が空でなければ、`example.com`のような外の名前を中で上書きするゾーンも作ります。

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 作るかどうかを決める（`count`と条件式） | `dns.tf`で、`shadow_zone`のゾーンとAレコードを作るか決める |

この設計で初めて使う書き方を、先に手元で試します。クラウドには何も作りません。

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/gcp/try/13-net
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/try/13-net
```

**目的：** 外の名前を上書きするゾーンは、試したいときだけ作ります。変数が空なら0個、空でなければ1個作るようにして、同じコードで両方を切りかえます。

`count = 数`を書くと、同じリソースをその数だけ作ります。`0`にすると、作りません。`条件 ? Aのとき : Bのとき`（条件式。Pythonの`A if 条件 else B`）と組み合わせると、「変数が空でなければ作る」ができます。

```hcl title="一般形"
resource "種類" "名前" {
  count = 条件 ? 1 : 0           # 条件が成り立つときだけ作る
  引数  = count.index を使った式  # count.index は 0 から
}
# 指すとき：種類.名前[番号]　全部の属性のリスト：種類.名前[*].属性
```

```hcl title="gcp/try/13-net/main.tf"
variable "shadow_zone" {
  type    = string
  default = ""
}

resource "terraform_data" "shadow" {
  count = var.shadow_zone == "" ? 0 : 1
  input = "${var.shadow_zone} のゾーンを作る"
}
```

`terraform init`のあと、変数を渡さないときと、渡したときで比べます。

```text
$ terraform plan
No changes. Your infrastructure matches the configuration.

Terraform has compared your real infrastructure against your configuration
and found no differences, so no changes are needed.
```

```text
$ terraform plan -var shadow_zone=example.com
Terraform will perform the following actions:

  # terraform_data.shadow[0] will be created
  + resource "terraform_data" "shadow" {
      + id     = (known after apply)
      + input  = "example.com のゾーンを作る"
      + output = (known after apply)
    }

Plan: 1 to add, 0 to change, 0 to destroy.
```

`count`で作ったものは、`種類.名前[0]`のように、番号を付けて指します。

## 自分で書いてみよう　`CG01-NET-004-H1`

**作るファイル：** `gcp/13-net/04-dns/infra/`

<!-- design:gcp/13-net/04-dns/infra/ -->
**`infra/`の設計**

1. 基本のファイル：
    - `versions.tf`（google）、`providers.tf`（東京、ゾーン`asia-northeast1-a`、既定のラベル`lesson = "13-net"`）
    - `backend.tf`（接頭辞`13-net/dns`）
    - `variables.tf`：`project_id`、名前の頭`uitho-yama`、`zone`（`yamabiko.internal`）、`shadow_zone`（`example.com`。空なら作らない）
2. `vpc.tf`：
    - カスタムモードのVPC、サブネット`10.16.0.0/22`
    - サーバー：e2-micro、`access_config`なし。メタデータに`dnsprobe.py`の中身を置き、`startup-script`で7つの名前を15秒ごとに引く
3. `dns.tf`：
    - ゾーン`var.zone`：`visibility = "private"`、`private_visibility_config`でこのVPCを選ぶ。名前の最後に`.`
    - `api.factory.<ゾーン>.`のAレコード（サーバーのアドレス、TTL 60）、`db.factory.<ゾーン>.`のCNAME（`api`へ）
    - ゾーン`var.shadow_zone`と、`api.<ゾーン>.`のAレコード（`10.16.0.100`）。どちらも`count`で作るか決める
4. `outputs.tf`：サーバーの名前と、ゾーンの名前。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-NET-004-H1
```

## 名前を引くプログラム　`CG01-NET-004-H2`

**作るファイル：** `gcp/13-net/04-dns/probe/dnsprobe.py`

<!-- design:gcp/13-net/04-dns/probe/dnsprobe.py -->
**`dnsprobe.py`の設計**

1. `resolve(name, lookup=socket.getaddrinfo)`：IPv4のアドレスを、重ならないように並べて返す。
    - 名前がない（`EAI_NONAME`・`EAI_NODATA`）なら`"NXDOMAIN"`、それ以外の失敗は`"ERROR"`
2. `compare(results, expected)`：結果と期待を比べ、違うものを`[(名前, 期待, 結果)]`で返す。
    - 期待の値：アドレスのリスト、`"NXDOMAIN"`、または`"PUBLIC"`（`10.`で始まらないアドレスが1つ以上）
3. `main`：名前を引いて`DNS {JSON}`の1行を出す。`--console`なら、そこにも書く。`--loop`なら15秒ごと。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-NET-004-H2
```

## 使って確かめよう

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/13-net/04-dns/infra
export GOOGLE_OAUTH_ACCESS_TOKEN=$(gcloud auth print-access-token)
terraform init -backend-config="bucket=状態を置くバケット"
terraform apply -var project_id=$(gcloud config get-value project)   # 約1分・8個
```

1分ほど待って、シリアルポートを読みます。

```bash
gcloud compute instances get-serial-port-output uitho-yama-dns-probe --zone asia-northeast1-a | grep "^DNS" | tail -1
```

```text
DNS {"api.factory.yamabiko.internal": ["10.16.0.2"], "db.factory.yamabiko.internal": ["10.16.0.2"], "nothing.yamabiko.internal": "NXDOMAIN", "api.example.com": ["10.16.0.100"], "www.example.com": "NXDOMAIN", "example.com": "NXDOMAIN", "cloud.google.com": [...]}
```

- サーバーのアドレスは`10.16.0.2`でした。サブネットの最初の2つ（`.0`と`.1`）は予約されているので、最初に使えるのは`.2`です
- `db`はCNAMEで`api`をたどり、同じアドレスになりました
- `www.example.com`は、公開されているのに「ない」になりました
- 手元のPCでは、`api.factory.yamabiko.internal`と`api.example.com`は見つからず、`www.example.com`は公開のアドレスでした

### レコードを変える

```bash title="一般形"
gcloud dns record-sets update 名前. --zone ゾーン名 --type 種類 --ttl 秒 --rrdatas 値   # レコードを変える
```

```bash
gcloud dns record-sets update api.factory.yamabiko.internal. --zone uitho-yama-internal \
  --type A --ttl 60 --rrdatas 10.16.0.50
```

変えてから13秒後の試しで、`api`も`db`も`10.16.0.50`になりました。

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| VPCの中でも名前が見つからない | `private_visibility_config`でVPCを選んだか。名前の最後の`.` |
| 変えたはずの答えが返る | TTLが過ぎるのを待つ。「ない」という答えも覚えられる |
| 自社のWebサイトが社内から見えない | 公開のドメインと同じ名前の限定公開ゾーンを作っていないか |
| シリアルポートに出ない | 起動から1分ほど待つ。`startup-script`で`dnsprobe.py`を取り出せたか |

!!! question "考えてみよう　`CG01-NET-004-Q1`"

    やまびこ製作所は、公開のWebサイトに`yamabiko.co.jp`を使っています。

    - 社内の名前を`factory.yamabiko.co.jp`にするなら、どんな作りにしますか。
    - `yamabiko.co.jp`の限定公開ゾーンを作ると、何が困りますか。

!!! question "考えてみよう　`CG01-NET-004-Q2`"

    生産管理のAPIを、新しいサーバーに移します。名前の向き先を変える日の手順を考えてください。

    - 何日前に、何をしておきますか（TTL）。
    - 古いサーバーは、いつ止めますか。

## Claudeと答え合わせしよう

```text
CG01-NET-004-H1
infra/dns.tf を見て、本社と工場の端末からもこの名前を引けるようにするには、何を足す必要があるか、一緒に考えてください。
```

!!! essential "ここが大事"

    - 社内だけの名前は、VPCを選んだ限定公開ゾーンに置く
    - ゾーンがあると、そのゾーンに載っていない名前は「ない」になる。公開のDNSには見に行かない
    - 答えはTTLのあいだ覚えられる。名前を変える前にTTLを短くしておく
    - 社内の名前には、公開されていない名前（`.internal`など）を使う

## 片付け

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/13-net/04-dns/infra
terraform destroy -var project_id=$(gcloud config get-value project)
gcloud dns managed-zones list --filter="name~uitho-yama"   # 空なら消えた
```

これで13章は終わりです。02〜04で作ったものが残っていないか、ラベル`project=uitho-cloud`で確かめます。

!!! next "次の章"

    次は、バックアップと災害対策です。RPOとRTOを決め、別のリージョンで戻す訓練をします。
