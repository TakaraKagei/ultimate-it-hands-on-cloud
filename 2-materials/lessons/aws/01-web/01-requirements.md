---
id: CA01-WEB-001
title: 要件と設計：落ちない防災情報サイト
level: クラウド
area: 静的サイトを世界に届ける
required: true
time_min: 120
cost: 無料（クラウドを使わない）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Amazon CloudFront pricing"
    url: "https://aws.amazon.com/cloudfront/pricing/"
  - title: "Amazon CloudFront pay-as-you-go pricing"
    url: "https://aws.amazon.com/cloudfront/pricing/pay-as-you-go/"
  - title: "CloudFront flat-rate pricing plans"
    url: "https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/flat-rate-pricing-plan.html"
  - title: "Restrict access to an Amazon S3 origin"
    url: "https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html"
  - title: "Website endpoints（Amazon S3）"
    url: "https://docs.aws.amazon.com/AmazonS3/latest/userguide/WebsiteEndpoints.html"
---

# 要件と設計：落ちない防災情報サイト

## このページでできるようになること

- アクセスの記録から、月ごとの使用量と、いちばん多い日を数字で出せる
- CDN（コンテンツ配信ネットワーク）とオリジン（配信の元）の役割を説明できる
- 従量課金と定額プランを、要件（予算の決まり方・災害時の量）に合わせて選べる
- 選ばなかった案と、その理由を設計書に書ける

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/01-web/01-requirements/hearing.md` | 最初からある（ヒアリングのメモ） |
| `aws/01-web/01-requirements/pageviews.csv` | 最初からある（1年分の、日ごとのページビュー） |
| `aws/01-web/01-requirements/page_profile.yml`・`pricing.yml` | 最初からある（1ページビューあたりの量、料金） |
| `aws/01-web/01-requirements/estimate.py` | 自分で作る（`CA01-WEB-001-H1`） |
| `aws/01-web/01-requirements/design.yml` | 自分で作る（`CA01-WEB-001-H2`） |

## 案件の場面

!!! case "みなと市 危機管理課からの相談"

    **PM 小野寺さん：** 新しい案件よ。みなと市の防災情報サイト。去年の台風の日に、市役所のサーバーがアクセスに耐えられなくて、2時間見られなくなったんだって。議会でも取り上げられて、三浦課長はかなり困っているみたい。
    **先輩 真壁さん：** ヒアリングのメモと、1年分のアクセスの数字をもらった。いきなり「CloudFrontで作ります」じゃなくて、数字で「なぜこの構成で、いくらかかるか」を説明できるようにしよう。

## まずイメージをつかもう

!!! analogy "例えると"

    CDNは、**新聞の販売店**に似ています。
    - 印刷工場（オリジン）は1か所。全員が工場まで新聞を取りに来たら、工場の前は大行列になる
    - 町ごとに販売店（エッジ）を置き、工場から1回だけ運んでおけば、読む人は近くの店で受け取れる
    - 号外（急ぎの更新）が出たら、販売店にある古い新聞を回収（無効化）して、新しいものに替える

    **例えが合わないところ：** 販売店の新聞は売れたらなくなりますが、CDNのコピーは何人に配ってもなくなりません。その代わり、古いコピーを**いつまで配ってよいか（TTL）**を決めておかないと、更新したのに古い内容が配られ続けます。

```mermaid
flowchart LR
  U1["市民のスマホ"] --> E1["エッジ（東京）"]
  U2["市民のスマホ"] --> E1
  U3["近くの市町村"] --> E2["エッジ（大阪）"]
  E1 -->|"手元にないときだけ"| O[("オリジン<br>S3（非公開）")]
  E2 -->|"手元にないときだけ"| O
```

## 仕組みを知ろう

### 1. 静的なサイトは、サーバーを持たずに配れる

R7によると、ページはHTMLとPDFだけで、ログインやフォームはありません。こういう**静的なサイト**は、ファイルを置く場所（S3）と、配る仕組み（CloudFront）だけで作れます。サーバー（EC2）がないので、OSの更新や夜間の対応が要りません（R11）。

### 2. オリジンは非公開にする

S3には「ウェブサイト機能」もありますが、AWSのドキュメントにあるとおり、HTTPSに対応せず、バケットを公開する必要があります。そこで、S3は非公開のままにし、**OAC（Origin Access Control）**でCloudFrontからだけ読めるようにします。以前のOAIという方式は、AWSが「legacy, not recommended」としています。

### 3. キャッシュの長さ（TTL）を、ファイルの種類で分ける

| ファイル | 変わる頻度 | TTLの考え方 |
|---|---|---|
| HTML（避難所の状況など） | 急に変わる（R4：5分以内） | 短く（例：60秒） |
| CSS・画像 | ほとんど変わらない | 長く（例：1年）。変えるときはファイル名を変える |

急ぎの更新は、CloudFrontの**無効化（invalidation）**で、エッジのコピーをすぐに消せます。

### 4. 料金の形を選ぶ

CloudFrontには、2つの料金の形があります（2026年12月時点）。

| | 従量課金（pay-as-you-go） | 定額プラン（flat-rate） |
|---|---|---|
| 払い方 | 使った量だけ。毎月、転送1TB・リクエスト1,000万までは無料 | 月ごとの定額（Free 0ドル、Pro 15ドル、Business 200ドル） |
| 枠を超えたら | 超えた分を払う（上限なし） | 追加の請求はない。超え続けると、配信が調整されることがある |
| 含まれるもの | CDNだけ（WAFは別料金） | WAF・DDoSの守り・ログなども含まれる |

定額プランのドキュメントによると、最初の急な増加は、枠の3倍までなら、その月の配信に影響しません。それより多い月や、超え続ける場合は、配信の速さなどを調整されることがあります。

!!! info "現場では"

    - 自治体や学校のように**予算が年度で決まっている**お客さまは、「平均で安い」より「上限が決まっている」ことを重く見ることが多いです
    - 見積もりは、平均の月だけでなく、**いちばん多い月**と、**それを超えたとき**の両方で出します

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>CDN（Content Delivery Network） | 世界中のエッジにコンテンツのコピーを置き、近くから配る仕組み。AWSではCloudFront |
| <span class="term-star">★</span>オリジン（Origin） | CDNが、コピーを取りに行く配信の元。S3のバケットや、ロードバランサーなど |
| <span class="term-star">★</span>TTL（Time To Live） | キャッシュしたコピーを、配ってよい時間 |
| <span class="term-star">★</span>無効化（Invalidation） | CDNのエッジにあるコピーを、TTLを待たずに消すこと |
| ☆OAC（Origin Access Control） | CloudFrontだけが、非公開のS3を読めるようにする仕組み |

!!! question "考えてみよう　`CA01-WEB-001-Q1`"

    HTMLのTTLを60秒にすると、R4（5分以内）は満たせます。では、TTLを0秒（キャッシュしない）にすると、どうなりますか。

    - 災害のとき、オリジン（S3）へのリクエストと、表示の速さはどう変わりますか。
    - 1万人が同じページを同じ1分間に開いたとき、TTL 60秒と0秒で、オリジンへのリクエストはおよそ何回になりますか（エッジは1つと考えてよい）。

## 自分で書いてみよう　`CA01-WEB-001-H1`

アクセスの記録から、月ごとの使用量と、CloudFrontの費用を見積もるプログラムを書きます。

```mermaid
flowchart LR
  A["pageviews.csv<br>365日分"] --> B["monthly_usage<br>月ごとのPV・リクエスト・GB"]
  P["page_profile.yml"] --> B
  B --> C["payg_usd<br>従量課金の費用"]
  B --> D["plan_ratio<br>定額プランの枠の何倍か"]
  R["pricing.yml"] --> C
  R --> D
```

**作るファイル：** `aws/01-web/01-requirements/estimate.py`

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/01-web/01-requirements
touch estimate.py
```

<!-- design:aws/01-web/01-requirements/estimate.py -->
**`estimate.py`の設計**

1. `load_pageviews(path)`：CSV（`date,pageviews`）を読み、`(日付の文字列, ページビューの整数)`のリストを返す。
2. `monthly_usage(rows, profile)`：月（`"YYYY-MM"`）ごとに、`views`・`requests`・`transfer_gb`を持つ辞書を返す。
    - リクエスト数 = ページビュー × `requests_per_view`
    - 転送量（GB）= ページビュー × `kb_per_view` ÷ 1,000,000
3. `payg_usd(month, payg)`：従量課金の1か月の費用（米ドル）。転送量とリクエスト数から、それぞれ無料枠を引き、超えた分に単価を掛ける。リクエストの単価は1万件あたり。
4. `plan_ratio(month, plan)`：定額プランの枠に対する割合。リクエストと転送量の割合の、大きいほうを返す。
5. `main(pv_path, profile_path, pricing_path)`：月ごとの表と、いちばん多い日を表示する。

**書き方のヒント：** CSVは`csv.DictReader`、YAMLは`yaml.safe_load`で読めます。月は、日付の文字列の先頭7文字です。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-WEB-001-H1
```

合格したら、本物の資料で見積もります。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/01-web/01-requirements
python estimate.py pageviews.csv page_profile.yml pricing.yml
```

```text
月               PV       リクエスト      GB     従量$   free枠    pro枠
2025-12     98,951     791,608    59.4    0.00    0.79    0.08
...
2026-07    593,600   4,748,800   356.2    0.00    4.75    0.47
2026-08     97,168     777,344    58.3    0.00    0.78    0.08
2026-09    650,950   5,207,600   390.6    0.00    5.21    0.52
...
いちばん多い日：2026-07-14 305,527 PV（ふつうの日の約95倍）
```

従量課金は、台風の月でも無料枠に収まります。無料プランは、台風の月に枠の約5倍です。Proプランは、いちばん多い月でも枠の約半分です。

## 自分で書いてみよう　`CA01-WEB-001-H2`

見積もりと要件から、設計を決めます。

**作るファイル：** `aws/01-web/01-requirements/design.yml`

<!-- design:aws/01-web/01-requirements/design.yml -->
**`design.yml`の設計**

1. `origin`：`service`（`s3`）、`public`（公開するか）、`access`（CloudFrontから読む方式）。
2. `cdn`：`service`（`cloudfront`）、`pricing`（`payg`・`free`・`pro`・`business`のどれか）、`reason`（選んだ理由。見積もりの数字と、要件の番号を使う）。
3. `https`：`viewer_protocol_policy`。
4. `cache`：`html_ttl_seconds`・`assets_ttl_seconds`（秒）と、`urgent_update`（急ぎの更新の届け方：`invalidation`か`short_ttl`）。
5. `logging`：`enabled`と`retention_days`。
6. `operations`：`servers_to_manage`（管理するサーバーの台数）、`budget_alert`（予算の知らせを付けるか）。
7. `rejected`：選ばなかった案（`ec2_web_server`と`s3_website_public`）を、`option`と`reason`の組で書く。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-WEB-001-H2
```

!!! question "考えてみよう　`CA01-WEB-001-Q2`"

    来年、去年の5倍の台風（1日150万ページビューが2日続く）が来たとします。

    - 従量課金のままだと、その月の費用はおよそいくらになりますか。`estimate.py`の関数と`pricing.yml`を使って計算してみましょう。
    - Proプランなら、その月はどうなりますか。三浦課長には、従量課金とProプランの違いを、どう説明しますか。

## Claudeと答え合わせしよう

```text
CA01-WEB-001-H2
design.yml を見て、要件に対して足りないことや、やりすぎていることがないか見てください。
```

!!! essential "ここが大事"

    - 静的なサイトは、サーバーを持たずに、ストレージとCDNで配れる
    - オリジンは非公開にし、CDNからだけ読めるようにする（OAC）
    - TTLは、ファイルの変わり方で分ける。急ぎの更新は無効化で届ける
    - 料金は、平均の月・いちばん多い月・それを超えたとき、の3つで比べる
    - お客さまの予算の決まり方（年度で固定か）も、設計の判断材料になる

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| 転送量が1,000倍ずれる | KB → GB は1,000,000で割る（このコースでは1GB = 1,000,000KBで計算する） |
| 従量課金の費用がマイナスになる | 無料枠を引いた結果が0未満なら、0にする（`max`） |
| リクエストの費用が大きすぎる | 単価は1万件あたり。件数を10,000で割ってから掛ける |

!!! next "次のレベル"

    次のレッスンでは、この設計をAWSのコンソールで組み立て、本物のURLで、キャッシュとOACの動きを確かめます。
