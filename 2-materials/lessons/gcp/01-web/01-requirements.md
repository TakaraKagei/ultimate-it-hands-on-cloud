---
id: CG01-WEB-001
title: 要件と設計：落ちない防災情報サイト
level: クラウド
area: 静的サイトを世界に届ける
required: true
time_min: 150
cost: 無料（クラウドを使わない）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Cloud CDN pricing"
    url: "https://cloud.google.com/cdn/pricing"
  - title: "Network pricing: Cloud Load Balancing"
    url: "https://cloud.google.com/vpc/network-pricing"
  - title: "Set up a backend bucket（Cloud CDN）"
    url: "https://cloud.google.com/cdn/docs/setting-up-cdn-with-bucket"
  - title: "Using cache modes（Cloud CDN）"
    url: "https://cloud.google.com/cdn/docs/caching"
---

# 要件と設計：落ちない防災情報サイト

## このページでできるようになること

- 要件から構成図を描き、AIのレビューを手がかりに直せる
- アクセスの記録から、月ごとの使用量と、いちばん多い日を数字で出せる
- CDN（コンテンツ配信ネットワーク）とオリジン（配信の元）の役割を説明できる
- 使った量の費用と、待っているだけでかかる費用を分けて見積もれる
- 見積もりが予算に収まらないとき、数字を添えてお客さまに相談できる
- 選ばなかった案と、その理由を設計書に書ける

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/01-web/01-requirements/hearing.md` | 最初からある（ヒアリングのメモ） |
| `gcp/01-web/01-requirements/pageviews.csv` | 最初からある（1年分の、日ごとのページビュー） |
| `gcp/01-web/01-requirements/page_profile.yml`・`pricing.yml` | 最初からある（1ページビューあたりの量、料金） |
| `gcp/01-web/01-requirements/estimate.py` | 自分で作る（`CG01-WEB-001-H1`） |
| `gcp/01-web/01-requirements/design.yml` | 自分で作る（`CG01-WEB-001-H2`） |
| `gcp/01-web/01-requirements/architecture.drawio` | 自分で描く（`CG01-WEB-001-D1`） |

## 案件の場面

!!! case "みなと市 危機管理課からの相談"

    **PM 小野寺さん：** 新しい案件よ。みなと市の防災情報サイト。去年の台風の日に、市役所のサーバーがアクセスに耐えられなくて、2時間見られなくなったんだって。議会でも取り上げられて、三浦課長はかなり困っているみたい。
    **先輩 真壁さん：** ヒアリングのメモと、1年分のアクセスの数字をもらった。いきなり「Cloud CDNで作ります」じゃなくて、数字で「なぜこの構成で、いくらかかるか」を説明できるようにしよう。

## まず想像で構成図を描こう　`CG01-WEB-001-D1`

仕組みを学ぶ前に、頭の中にある構成を、図にしてみます。まちがえてかまいません。描いた図はClaudeにレビューしてもらって直し、**この章で作るアーキテクチャ**として、章の最後まで使います。

**作るファイル：** `gcp/01-web/01-requirements/architecture.drawio`

### 道具：draw.io

| 項目 | やり方 |
|---|---|
| 開く | ブラウザで`app.diagrams.net`を開く。登録しなくても使える。公式のデスクトップ版もある |
| Google Cloudのアイコン | 左下の「その他の図形」で「Google」と検索し、「Google Cloud Platform 2026」をオンにする。四角に名前を書くだけでもよい |
| 名前 | 図形には、役割が分かる名前を付ける（例：「Cloud Storage（サイト）」） |
| 矢印 | 矢印の両端を、図形が青く光るところで離して、図形につなぐ |
| 保存 | 「ファイル」→「名前を付けて保存」。フォーマットは`.drawio`、場所は「ダウンロード」。保存したファイルを、上の場所に移す |

!!! info "AIは、構成図をどう読んでいるか"

    `.drawio`のファイルの中身は、文字（XML）です。図形の名前と、矢印が「どこから、どこへ」つながっているかが書かれています。このファイルを渡すと、Claudeはこの文字を読んでレビューします。

    - 矢印の端を図形につないでいないと、見た目はつながっていても、AIには何と何の矢印か分かりません
    - アイコンだけで名前がないと、「サイト用か、ログ用か」が伝わりません

    AIに見えている形は、次のコマンドで確かめられます。

    ```bash
    cd 1-workspace
    python diagram.py gcp/01-web/01-requirements/architecture.drawio
    ```

### 描くもの

描き方は2つから選べます。何も見ずに描きたい人は、1つめのタブだけを読もう。

=== "要件から描く"

    `hearing.md`の要件（R1〜R11）を満たす、防災情報サイトのGoogle Cloudの構成図を描こう。次の3つの流れが、図から読み取れるようにします。

    - 市民のスマホに、ページが届くまで
    - 市の職員が、ページを更新するまで
    - アクセスの記録（ログ）と、使いすぎに気づく仕組み

=== "文章を図に直す"

    次の文章を、図に直そう。太字が図形、「〜に」「〜から」が矢印です。

    1. 市民のスマホは、HTTPSで**外部アプリケーションロードバランサー**につなぐ。HTTPで来たら、HTTPSに転送する
    2. ロードバランサーでは**Cloud CDN**を有効にする。手元にコピーがあれば返し、なければ**Cloud Storageのバケット**に取りに行く
    3. バケットは公開しない。ロードバランサーからだけ読める
    4. **市の職員**は、HTMLとPDFを、バケットに置く。急ぐときは、Cloud CDNのコピーを消す（無効化）
    5. ロードバランサーのアクセスの記録を、90日残せる**ログバケット**に送る
    6. **予算アラート**は、使いすぎを、職員にメールで知らせる

### 確かめる

```bash
cd 1-workspace
python check.py CG01-WEB-001-D1
```

チェックが見るのは、骨組み（だれが、何を通って、どこにつながるか）だけです。選んだ理由や、足りない部品は、Claudeに見てもらいます。

### Claudeにレビューしてもらう

```text
CG01-WEB-001-D1
architecture.drawio をレビューしてください。hearing.md の要件に合わないところや、足りない部品を教えてください。答えは言わずに、ヒントからお願いします。
```

言われたことは、すぐに直さないで、要件のどの番号に関係するかを確かめてから直そう。

!!! mydiagram "これが、この章で作るアーキテクチャ"

    レビューで直した図が、この章で作るアーキテクチャです。このあとのレッスンでは、最初にこの図を開き、「今回作るのは図のどこか」を確かめてから進めます。

    このレッスンの残りを読み終えたら、もう一度図を見直そう。教材の図とちがうところは、どちらが要件に合うかを考えて、図を直してかまいません。

## まずイメージをつかもう

!!! analogy "例えると"

    CDNは、**新聞の販売店**に似ています。

    - 印刷工場（オリジン）は1か所。全員が工場まで新聞を取りに来たら、工場の前は大行列になる
    - 町ごとに販売店（エッジ）を置き、工場から1回だけ運んでおけば、読む人は近くの店で受け取れる
    - 号外（急ぎの更新）が出たら、販売店にある古い新聞を回収（無効化）して、新しいものに替える

    **例えが合わないところ：** 販売店の新聞は売れたらなくなりますが、CDNのコピーは何人に配ってもなくなりません。その代わり、古いコピーを**いつまで配ってよいか**（TTL）を決めておかないと、更新したのに古い内容が配られ続けます。

```mermaid
flowchart LR
  U1["市民のスマホ"] --> E1["エッジ（東京）"]
  U2["市民のスマホ"] --> E1
  U3["近くの市町村"] --> E2["エッジ（大阪）"]
  E1 -->|"手元にないときだけ"| O[("オリジン<br>Cloud Storage（非公開）")]
  E2 -->|"手元にないときだけ"| O
```

## 仕組みを知ろう

### 1. 静的なサイトは、サーバーを持たずに配れる

R7によると、ページはHTMLとPDFだけで、ログインやフォームはありません。こういう**静的なサイト**は、ファイルを置く場所（Cloud Storage）と、配る仕組み（Cloud CDN）だけで作れます。サーバー（Compute Engine）がないので、OSの更新や夜間の対応が要りません（R11）。

### 2. オリジンは非公開にする

Cloud Storageのバケットは、`allUsers`に読み取りを許せば、そのまま公開できます。ただし、だれでも配信の元を直接読めてしまいます（R9）。そこで、バケットは非公開のままにし、**外部アプリケーションロードバランサー**の後ろに置きます。ロードバランサーのサービスアカウントにだけ、読み取りの役割を渡します。Cloud CDNは、このロードバランサーの「バックエンドバケット」で有効にします。

```mermaid
flowchart LR
  U["市民"] --> LB["外部アプリケーション<br>ロードバランサー<br>（転送ルール・証明書）"] --> CDN["Cloud CDN<br>（エッジのキャッシュ）"] --> B[("バックエンドバケット<br>Cloud Storage・非公開")]
```

### 3. キャッシュの長さ（TTL）を、ファイルの種類で分ける

| ファイル | 変わる頻度 | TTLの考え方 |
|---|---|---|
| HTML（避難所の状況など） | 急に変わる（R4：5分以内） | 短く（例：60秒） |
| CSS・画像 | ほとんど変わらない | 長くしたいが、1つのバックエンドバケットのTTLは1つ |

非公開のバケットから返る応答には、「キャッシュしない」印が付きます。そこで、**キャッシュモード**を`FORCE_CACHE_ALL`（すべてキャッシュする）にします。このモードでは、すべてのファイルに同じTTLが効きます。CSSを長くしたいなら、バケットを分けます。

急ぎの更新は、Cloud CDNの**キャッシュの無効化**（invalidation）で、エッジのコピーをすぐに消せます。

### 4. 料金は「使った量」と「待っているだけ」に分ける

| 種類 | 何にかかるか | 単価（2026年12月時点） |
|---|---|---|
| 使った量 | キャッシュからの転送（アジア太平洋） | 1GiBあたり0.09ドル |
| 使った量 | キャッシュにないとき、配信元から取りに行く量 | 1GiBあたり0.02ドル |
| 使った量 | キャッシュの検索（リクエスト） | 1万件あたり0.0075ドル |
| 待っているだけ | ロードバランサーのグローバル転送ルール（5つまで） | 1時間あたり0.025ドル |

Cloud CDNには、無料枠がありません。また、転送ルールは、だれも見に来なくても、置いておくだけで1か月に約18ドルかかります。料金のページの単位は**GiB**（2の30乗バイト）なので、GBから直して計算します。

!!! info "現場では"

    - 自治体や学校のように**予算が年度で決まっている**お客さまは、「平均で安い」より「上限が決まっている」ことを重く見ることが多いです
    - 見積もりは、平均の月だけでなく、**いちばん多い月**と、**それを超えたとき**の両方で出します
    - 見積もりが予算に収まらないときは、構成を勝手に削らず、数字を見せて相談します

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>CDN（Content Delivery Network） | 世界中のエッジにコンテンツのコピーを置き、近くから配る仕組み。Google CloudはCloud CDN |
| <span class="term-star">★</span>オリジン（Origin） | CDNが、コピーを取りに行く配信の元。Cloud Storageのバケットや、VM・Cloud Runのサービスなど |
| <span class="term-star">★</span>TTL（Time To Live） | キャッシュしたコピーを、配ってよい時間 |
| <span class="term-star">★</span>無効化（Invalidation） | CDNのエッジにあるコピーを、TTLを待たずに消すこと |
| ☆バックエンドバケット（Backend bucket） | ロードバランサーの後ろに置く、Cloud Storageのバケット。ここでCloud CDNを有効にする |
| ☆転送ルール（Forwarding rule） | ロードバランサーの、IPアドレスとポートの受け口。置いておくだけで時間の料金がかかる |

!!! question "考えてみよう　`CG01-WEB-001-Q1`"

    HTMLのTTLを60秒にすると、R4（5分以内）は満たせます。では、TTLを0秒（キャッシュしない）にすると、どうなりますか。

    - 災害のとき、オリジン（Cloud Storage）へのリクエストと、表示の速さはどう変わりますか。
    - 1万人が同じページを同じ1分間に開いたとき、TTL 60秒と0秒で、オリジンへのリクエストはおよそ何回になりますか（エッジは1つと考えてよい）。

## 自分で書いてみよう　`CG01-WEB-001-H1`

アクセスの記録から、月ごとの使用量と、Cloud CDNの費用を見積もるプログラムを書きます。

```mermaid
flowchart LR
  A["pageviews.csv<br>365日分"] --> B["monthly_usage<br>月ごとのPV・リクエスト・GB"]
  P["page_profile.yml"] --> B
  B --> C["cdn_usd<br>使った量の費用"]
  R["pricing.yml"] --> C
  R --> D["fixed_usd<br>待っているだけの費用"]
```

**作るファイル：** `gcp/01-web/01-requirements/estimate.py`

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/01-web/01-requirements
touch estimate.py
```

<!-- design:gcp/01-web/01-requirements/estimate.py -->
**`estimate.py`の設計**

1. `load_pageviews(path)`：CSV（`date,pageviews`）を読み、`(日付の文字列, ページビューの整数)`のリストを返す。
2. `monthly_usage(rows, profile)`：月（`"YYYY-MM"`）ごとに、`views`・`requests`・`transfer_gb`を持つ辞書を返す。
    - リクエスト数 = ページビュー × `requests_per_view`
    - 転送量（GB）= ページビュー × `kb_per_view` ÷ 1,000,000
3. `cdn_usd(month, pricing, hit_ratio)`：Cloud CDNの、1か月の使った量の費用（米ドル）。
    - 転送量をGiBに直す（GB × `gib_per_gb`）
    - 転送：GiB × `egress_usd_per_gib`
    - 取りに行く量：GiB × （1 − `hit_ratio`）× `cache_fill_usd_per_gib`
    - リクエスト：件数 ÷ 10,000 × `lookup_usd_per_10k`
    - この3つを足す
4. `fixed_usd(pricing)`：待っているだけでかかる、1か月の費用。転送ルールの時間単価 × `hours_per_month`。
5. `main(pv_path, profile_path, pricing_path, hit_ratio="0.9")`：月ごとの表（円の合計も）と、いちばん多い日を表示する。

**書き方のヒント：** CSVは`csv.DictReader`、YAMLは`yaml.safe_load`で読めます。月は、日付の文字列の先頭7文字です。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-WEB-001-H1
```

合格したら、本物の資料で見積もります。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/01-web/01-requirements
python estimate.py pageviews.csv page_profile.yml pricing.yml
```

```text
月               PV       リクエスト      GB    CDN$     固定$      合計円
2025-12     98,951     791,608    59.4    5.68   18.25    3,709
...
2026-07    593,600   4,748,800   356.2   34.08   18.25    8,111
2026-08     97,168     777,344    58.3    5.58   18.25    3,693
2026-09    650,950   5,207,600   390.6   37.37   18.25    8,621
...
いちばん多い日：2026-07-14 305,527 PV（ふつうの日の約95倍）
```

ふつうの月でも約3,700円で、R6（月3,000円）を超えます。そのうち約2,800円は、待っているだけでかかる転送ルールです。台風の月は約8,600円になります。

## 自分で書いてみよう　`CG01-WEB-001-H2`

見積もりと要件から、設計を決めます。

**作るファイル：** `gcp/01-web/01-requirements/design.yml`

<!-- design:gcp/01-web/01-requirements/design.yml -->
**`design.yml`の設計**

1. `origin`：`service`（`gcs`）、`public`（公開するか）、`access`（読ませる相手。`lb_service_account`）。
2. `cdn`：`service`（`cloud_cdn`）、`cache_mode`、`reason`（選んだ理由。見積もりの数字と、要件の番号を使う）。
3. `https`：`http_to_https_redirect`（HTTPで来たらHTTPSに転送するか）。
4. `cache`：`html_ttl_seconds`（秒）と、`urgent_update`（急ぎの更新の届け方：`invalidation`か`short_ttl`）。
5. `logging`：`enabled`・`retention_days`・`destination`（記録の置き場所。ふつうの置き場所は30日で消える）。
6. `operations`：`servers_to_manage`（管理するサーバーの台数）、`budget_alert`（予算の知らせを付けるか）。
7. `cost`：`normal_month_jpy`・`peak_month_jpy`（見積もりの円）、`fits_budget`（R6に収まるか）。
    - `action`（収まらないときの動き）、`question`（お客さまへの質問）
8. `rejected`：選ばなかった案（`compute_engine_web_server`と`public_bucket`）を、`option`と`reason`の組で書く。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-WEB-001-H2
```

!!! question "考えてみよう　`CG01-WEB-001-Q2`"

    来年、去年の5倍の台風（1日150万ページビューが2日続く）が来たとします。

    - その月の費用はおよそいくらになりますか。`estimate.py`の関数と`pricing.yml`を使って計算してみましょう。
    - Cloud CDNには、費用の上限がありません。三浦課長に、どんな仕組み（知らせ・守り）を合わせて提案しますか。

## Claudeと答え合わせしよう

```text
CG01-WEB-001-H2
design.yml を見て、要件に対して足りないことや、やりすぎていることがないか見てください。
```

!!! essential "ここが大事"

    - 静的なサイトは、サーバーを持たずに、ストレージとCDNで配れる
    - オリジンは非公開にし、ロードバランサーのサービスアカウントにだけ読ませる
    - TTLは、ファイルの変わり方で分ける。急ぎの更新は無効化で届ける
    - 費用は、使った量と、待っているだけでかかる分（転送ルール）に分けて見積もる
    - 予算に収まらないときは、勝手に削らず、数字を添えてお客さまに相談する

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| 転送量が1,000倍ずれる | KB → GB は1,000,000で割る（このコースでは1GB = 1,000,000KBで計算する） |
| 費用が少しずれる | 料金はGiB単位。GBに`gib_per_gb`を掛けてから単価を掛ける |
| リクエストの費用が大きすぎる | 単価は1万件あたり。件数を10,000で割ってから掛ける |
| 取りに行く量が0になる | `1 - hit_ratio`を掛ける。ヒット率が1.0（100%）のときだけ0 |

!!! next "次のレベル"

    次のレッスンでは、この設計をGoogle Cloudのコンソールで組み立て、本物のIPアドレスで、キャッシュと非公開のバケットの動きを確かめます。
