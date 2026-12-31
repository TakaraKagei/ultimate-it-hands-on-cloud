---
id: CA01-NET-004
title: 社内向けのDNS：プライベートホストゾーンと名前解決の流れ
level: クラウド
area: ネットワーク
required: true
time_min: 120
cost: 約1円（サーバー1台を30分ほど。12時間以内に消したホストゾーンには料金がかからない）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Working with private hosted zones"
    url: "https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/hosted-zones-private.html"
  - title: "Considerations when working with a private hosted zone（重なる名前空間）"
    url: "https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/hosted-zone-private-considerations.html"
  - title: "Amazon DNS server（VPC の DNS）"
    url: "https://docs.aws.amazon.com/vpc/latest/userguide/AmazonDNS-concepts.html"
  - title: "Amazon Route 53 pricing"
    url: "https://aws.amazon.com/route53/pricing/"
---

# 社内向けのDNS：プライベートホストゾーンと名前解決の流れ

## このページでできるようになること

- VPCの中だけで引ける名前（プライベートホストゾーン）を作れる
- VPCの中の名前解決が、どの順で答えを探すかを説明できる
- 公開されている名前と同じゾーンを作ると、何が隠れるかを確かめられる
- 名前を引いた結果を、期待と比べるプログラムを書ける

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/13-net/04-dns/infra/` | 自分で作る（`CA01-NET-004-H1`） |
| `aws/13-net/04-dns/probe/dnsprobe.py` | 自分で作る（`CA01-NET-004-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 約1円。ホストゾーンは月$0.50だが、作ってから12時間以内に消せば料金がかからない |
| かかる時間 | 書くのに約1時間、確かめるのに約20分 |
| 必要なもの | AWS CLI・Terraform・Python |
| 作るもの | VPC、サブネット、サーバー1台、プライベートホストゾーン2つ、レコード3つ。タグ`project=uitho-cloud` |

!!! mydiagram "今回作るアーキテクチャ"

    13章の最初のレッスンで描いた自分の構成図（`aws/13-net/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の Route 53 のプライベートホストゾーンです
    - 図に、名前を引いたときの問い合わせの流れを、番号で書きこもう

## 案件の場面

!!! case "IPアドレスを覚えるのは、もう嫌です"

    **小野寺さん：** 生産管理のAPIのアドレスが変わるたびに、工場の端末の設定を直しています。
    **先輩 真壁さん：** `api.factory.yamabiko.internal`のような名前で呼べば、アドレスが変わっても名前の向き先を変えるだけで済む。社内だけで引ける名前を作ろう。

## まずイメージをつかもう

!!! analogy "例えると"

    DNSは**電話帳**です。

    - 社内の電話帳（プライベートホストゾーン）には、内線の番号が載っている。社外の人は見られない
    - 社内の電話帳にない名前は、街の電話帳（公開のDNS）で調べる
    - ただし、社内の電話帳に「example.com」の章があると、その章に載っていない人は「いない」ことになる。街の電話帳までは見に行かない

    **例えが合わないところ：** 電話帳は印刷し直すまで変わりませんが、DNSの答えは、TTLという時間が過ぎると捨てられ、新しく調べ直されます。

```mermaid
flowchart TB
  Q["サーバー：api.factory.yamabiko.internal は？"] --> R["VPC の DNS<br>（10.16.0.2）"]
  R -->|"関連付けたゾーンに<br>ある名前"| P["プライベートホストゾーン"]
  R -->|"どのゾーンにも<br>ない名前"| PUB["公開の DNS"]
  P --> A["10.16.x.x"]
```

## 仕組みを知ろう

### 1. VPCの中の名前解決

VPCの中のサーバーは、VPCのDNS（範囲の始まり＋2、ここでは`10.16.0.2`）に名前を聞きます。VPCのDNSは、次の順で答えを探します。

1. その名前を含むゾーンが、VPCに関連付けたプライベートホストゾーンの中にあるか
2. なければ、公開のDNSで調べる

出口のないVPCでも、名前は引けます。このレッスンでも、`aws.amazon.com`は公開のアドレスが返りました。ただし、届くかは別です（02で確かめたとおり、道がなければ届かない）。

### 2. 公開されている名前と、同じゾーンを作ると

`example.com`のプライベートホストゾーンを作り、`api.example.com`だけを登録しました。VPCの中では、こうなりました。

| 名前 | VPCの中 | 手元のPC |
|---|---|---|
| `api.example.com` | `10.16.0.100`（ゾーンの値） | 見つからない |
| `www.example.com` | **見つからない** | 公開のアドレス |

ゾーンがあると、そのゾーンに載っていない名前は「ない」と答えます。公開のDNSには見に行きません。社内の名前に、自社の公開ドメインと同じ名前を使うと、公開しているWebサイトが社内から見えなくなることがあります。社内だけの名前には、`.internal`のような、公開されていない名前を使います。

### 3. 答えは、しばらく覚えられる

DNSの答えには、TTL（覚えておいてよい秒数）があります。このレッスンでは、ゾーンを作る前に引いた答えが、約4分残りました。

- `www.example.com`：公開の答えのTTLは300秒。ゾーンを作ったあとも、5分近く公開のアドレスが返った
- `api.example.com`：レコードを作る前に「ない」と答えられ、その答えもしばらく残った

名前を変える日は、前もってTTLを短くしておきます。社内の名前は、TTLを60秒ほどにしておくと、変えたときにすぐ伝わります。

### 4. 社内から引くには

本社や工場のDNSから、このゾーンを引きたいときは、Route 53 Resolverの受信用エンドポイントを使います。ただし、1つの口で1時間$0.125かかり、2つで月約27,000円です。01の設計どおり、名前が少ないうちは、社内のDNSに手で登録します。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>DNS | 名前からIPアドレスを調べる仕組み |
| <span class="term-star">★</span>TTL | DNSの答えを覚えておいてよい秒数 |
| ☆プライベートホストゾーン | 関連付けたVPCからだけ引ける名前を置く、Route 53のゾーン |
| ☆CNAME | 名前を、別の名前に向けるレコード |
| ☆Route 53 Resolver | VPCの中の名前解決をする仕組み。社内のDNSとつなぐ口（エンドポイント）も作れる |

## 設計で使うTerraformの書き方を小さく試そう

**これから何をするか：** このあと`infra/`の`.tf`ファイルで、VPCの中だけで使う名前（プライベートDNS）と、名前を引き続けるサーバーを作ります。`vpc.tf`のサーバーは、`user_data`に書いたスクリプトで`dnsprobe.py`を置いて動かします。

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 何行もある文字列（ヒアドキュメント） | `vpc.tf`のサーバーの`user_data` |

この設計で初めて使う書き方を、先に手元で試します。クラウドには何も作りません。

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/13-net
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/13-net
```

**目的：** `user_data`のスクリプトは何十行もあります。1行の文字列に`\n`を並べて書くと読めないので、ふつうのスクリプトと同じ見た目で書ける方法を使います。

何行もある文字列は、**ヒアドキュメント**で書きます。`<<-EOT`の次の行から、`EOT`だけの行までが、1つの文字列になります。`-`を付けると、行の頭の字下げをそろえて取り除くので、コードの字下げに合わせて書けます。中では`${ }`も使えます。

```hcl title="一般形"
名前 = <<-EOT
  1行目
  2行目（${式} も使える）
EOT
```

```hcl title="aws/try/13-net/main.tf"
locals {
  name = "uitho"
  script = <<-EOT
    #!/bin/bash
    echo "${local.name} の見張り役を起動します"
  EOT
}
```

```console
$ terraform console
> local.script
<<EOT
#!/bin/bash
echo "uitho の見張り役を起動します"

EOT
> exit
```

設計の`user_data`は、ヒアドキュメントでスクリプトを書きます。スクリプトの中で、さらにシェルのヒアドキュメント（`<<'PY'`）を使っても、Terraformの`EOT`とは別の名前なので、ぶつかりません。

## 自分で書いてみよう　`CA01-NET-004-H1`

**作るファイル：** `aws/13-net/04-dns/infra/`

<!-- design:aws/13-net/04-dns/infra/ -->
**`infra/`の設計**

1. 基本のファイル：
    - `versions.tf`（aws）、`providers.tf`（東京、既定のタグ`lesson = "13-net"`）
    - `backend.tf`（キー`13-net/dns.tfstate`）
    - `variables.tf`：名前の頭`uitho-yama`、`zone`（`yamabiko.internal`）、`shadow_zone`（`example.com`。空なら作らない）
2. `vpc.tf`：
    - 出口のないVPC `10.16.0.0/16`（`enable_dns_support`と`enable_dns_hostnames`を`true`）、サブネット`10.16.0.0/22`
    - セキュリティグループ（規則なし。名前を引くのはVPCのDNSなので要らない）
    - サーバー：t4g.nano、外のIPアドレスなし、IMDSv2。`user_data`で`dnsprobe.py`を動かし、7つの名前を15秒ごとに引く
3. `dns.tf`：
    - ゾーン`var.zone`：`vpc { vpc_id = … }`で、このVPCに関連付ける
    - `api.factory.<ゾーン>`のAレコード（サーバーのアドレス、TTL 60）、`db.factory.<ゾーン>`のCNAME（`api`へ）
    - ゾーン`var.shadow_zone`と、`api.<ゾーン>`のAレコード（`10.16.0.100`）。どちらも`count`で作るか決める
4. `outputs.tf`：サーバーのIDと、ゾーンのID。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-NET-004-H1
```

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`probe/dnsprobe.py`に、名前を引いて、思ったアドレスが返るかを確かめるプログラムを書きます。

- `resolve`：名前を引いて、IPv4のアドレスを返す
- `compare`：結果と、期待したアドレスを比べる
- `main`：名前を引いて結果を1行で出し、終了コードを返す

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | やめるときのメッセージ（`raise SystemExit`） | `main`の返した数を終了コードにする |

`dnsprobe.py`を書く前に、新しく使う書き方を、手元で小さく試します。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### やめるときのメッセージ：raise SystemExit

**目的：** `dnsprobe.py`は、確かめに失敗したら、0以外の終了コードで終わります。そうすると、呼んだシェルやスクリプトが、成功か失敗かを判断できます。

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

## 名前を引くプログラム　`CA01-NET-004-H2`

**作るファイル：** `aws/13-net/04-dns/probe/dnsprobe.py`

<!-- design:aws/13-net/04-dns/probe/dnsprobe.py -->
**`dnsprobe.py`の設計**

1. `resolve(name, lookup=socket.getaddrinfo)`：IPv4のアドレスを、重ならないように並べて返す。
    - 名前がない（`EAI_NONAME`・`EAI_NODATA`）なら`"NXDOMAIN"`、それ以外の失敗は`"ERROR"`
2. `compare(results, expected)`：結果と期待を比べ、違うものを`[(名前, 期待, 結果)]`で返す。
    - 期待の値：アドレスのリスト、`"NXDOMAIN"`、または`"PUBLIC"`（`10.`で始まらないアドレスが1つ以上）
3. `main`：名前を引いて`DNS {JSON}`の1行を出す。`--console`なら、そこにも書く。`--loop`なら15秒ごと。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-NET-004-H2
```

## 使って確かめよう

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/13-net/04-dns/infra
terraform init -backend-config="bucket=状態を置くバケット"
terraform apply      # 約90秒・9個（ゾーンは64秒）
```

1〜2分待って、サーバーのコンソールの出力を読みます。

```bash
aws ec2 get-console-output --instance-id $(terraform output -raw instance) --latest --output text | grep "DNS {" | tail -1
```

```text
DNS {"api.factory.yamabiko.internal": ["10.16.x.x"], "db.factory.yamabiko.internal": ["10.16.x.x"], "nothing.yamabiko.internal": "NXDOMAIN", "api.example.com": ["10.16.0.100"], "www.example.com": "NXDOMAIN", "example.com": "NXDOMAIN", "aws.amazon.com": [...]}
```

- `db`はCNAMEで`api`をたどり、同じアドレスになりました
- `www.example.com`は、公開されているのに「ない」になりました
- 手元のPCでは、`api.factory.yamabiko.internal`と`api.example.com`は見つからず、`www.example.com`は公開のアドレスでした

!!! warning "最初の数分は、古い答えが出た"

    作った直後の出力では、`www.example.com`が公開のアドレスで、`api.example.com`は「ない」でした。サーバーが、ゾーンを作る前に引いた答えを覚えていたからです（Amazon Linux 2023は、サーバーの中でも答えを覚える）。約4分後に、上の結果になりました。

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| VPCの中でも名前が見つからない | ゾーンにVPCを関連付けたか。VPCの`enable_dns_support`と`enable_dns_hostnames` |
| 変えたはずの答えが返る | TTLが過ぎるのを待つ。「ない」という答えも覚えられる |
| 自社のWebサイトが社内から見えない | 公開のドメインと同じ名前のプライベートホストゾーンを作っていないか |
| `get-console-output`に出ない | 起動から1〜2分待つ。`--latest`を付ける |

!!! question "考えてみよう　`CA01-NET-004-Q1`"

    やまびこ製作所は、公開のWebサイトに`yamabiko.co.jp`を使っています。

    - 社内の名前を`factory.yamabiko.co.jp`にするなら、どんな作りにしますか。
    - `yamabiko.co.jp`のプライベートホストゾーンを作ると、何が困りますか。

!!! question "考えてみよう　`CA01-NET-004-Q2`"

    生産管理のAPIを、新しいサーバーに移します。名前の向き先を変える日の手順を考えてください。

    - 何日前に、何をしておきますか（TTL）。
    - 古いサーバーは、いつ止めますか。

## Claudeと答え合わせしよう

```text
CA01-NET-004-H1
infra/dns.tf を見て、本社と工場の端末からもこの名前を引けるようにするには、何を足す必要があるか、費用と一緒に考えてください。
```

!!! essential "ここが大事"

    - 社内だけの名前は、VPCに関連付けたプライベートホストゾーンに置く
    - ゾーンがあると、そのゾーンに載っていない名前は「ない」になる。公開のDNSには見に行かない
    - 答えはTTLのあいだ覚えられる。「ない」という答えも覚えられる
    - 社内の名前には、公開されていない名前（`.internal`など）を使う

## 片付け

```bash title="一般形"
aws route53 list-hosted-zones [--query '取り出す式']   # ホストゾーンの一覧
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/13-net/04-dns/infra
terraform destroy
aws route53 list-hosted-zones --query "HostedZones[?Config.PrivateZone].Name"   # 空なら消えた
```

これで13章は終わりです。02〜04で作ったものが残っていないか、タグ`project=uitho-cloud`で確かめます。

!!! next "次の章"

    次は、バックアップと災害対策です。RPOとRTOを決め、別のリージョンで戻す訓練をします。
