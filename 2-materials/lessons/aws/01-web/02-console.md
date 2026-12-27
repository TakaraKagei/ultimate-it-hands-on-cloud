---
id: CA01-WEB-002
title: コンソールで作る：非公開のS3とCloudFront
level: クラウド
area: 静的サイトを世界に届ける
required: true
time_min: 120
cost: ほぼ0円（S3に数KB。CloudFrontは無料枠の中）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Get started with a CloudFront standard distribution"
    url: "https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/GettingStarted.SimpleDistribution.html"
  - title: "Restrict access to an Amazon S3 origin"
    url: "https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html"
  - title: "Specify a default root object（CloudFront）"
    url: "https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/DefaultRootObject.html"
  - title: "GetObject（Amazon S3 API Reference）"
    url: "https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObject.html"
---

# コンソールで作る：非公開のS3とCloudFront

## このページでできるようになること

- 非公開のS3を、OACでCloudFrontからだけ読めるようにできる
- ファイルの種類ごとに、キャッシュの長さ（キャッシュポリシー）を分けられる
- 無効化とTTLで、更新が届くまでの時間を確かめられる
- 設計どおりに配られているかを、外から確かめるスクリプトを書ける

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/01-web/site/` | 最初からある（みなと市のサイト：`index.html`・`shelters.html`・`css/`・`maps/`） |
| `aws/01-web/02-console/verify.sh` | 自分で作る（`CA01-WEB-002-H1`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | ほぼ0円。S3に数KBのファイル。CloudFrontの転送とリクエストは、毎月の無料枠（転送1TB・リクエスト1,000万）の中 |
| かかる時間 | ディストリビューションの作成に約4分、無効にするのに約3分（実際に作ったときの時間） |
| 必要な権限 | S3とCloudFrontを作れる人 |
| 作るもの | S3のバケット1つ、CloudFrontのディストリビューション1つ、OAC、キャッシュポリシー1つ |
| 印 | 名前の頭に`uitho-`、タグ`project=uitho-cloud` |

!!! mydiagram "今回作るアーキテクチャ"

    01で描いた自分の構成図（`aws/01-web/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の中の**S3のバケット（サイト）とCloudFront**、そのあいだの**OAC**です
    - 作り終えたら、図と、コンソールで作ったものを見比べよう。図にないものを作っていたら、図に描き足そう

## 案件の場面

!!! case "設計の合意のあと"

    **先輩 真壁さん：** 三浦課長に、設計と見積もりを説明して、了解をもらった。まずはコンソールで1回作ってみよう。画面で作ると、CloudFrontが裏で何を作っているか（OAC、バケットポリシー）が見えるから。
    作ったら、「HTTPSで見られる」「S3に直接はつながらない」「キャッシュから返る」を、外から確かめるスクリプトも書いてね。納品のときの試験にそのまま使うから。

## まずイメージをつかもう

!!! analogy "例えると"

    OACは、**倉庫の通用口に付けた、配送会社専用の鍵**です。

    - 倉庫（S3）の正面の入口は閉めたまま（パブリックアクセスをブロック）
    - 配送会社（CloudFront）だけが、専用の鍵（署名付きのリクエスト）で通用口から入れる
    - 倉庫の掲示（バケットポリシー）に「この配送会社の、この便（ディストリビューション）だけ入れてよい」と書く

    **例えが合わないところ：** 本物の鍵は盗まれると使われますが、OACの「鍵」は、CloudFrontがリクエストのたびに作る署名です。バケットポリシーで、どのディストリビューションからか（`AWS:SourceArn`）まで確かめます。

```mermaid
sequenceDiagram
  participant U as 市民のスマホ
  participant E as CloudFront（エッジ）
  participant S as S3（非公開）
  U->>E: GET /shelters.html（HTTPS）
  alt エッジにコピーがある
    E-->>U: 200（x-cache: Hit）
  else ない・TTLが切れた
    E->>S: 署名付きで GET（OAC）
    S-->>E: 200（バケットポリシーで許可）
    E-->>U: 200（x-cache: Miss）
  end
  U->>S: 直接 GET
  S-->>U: 403 Access Denied
```

## 仕組みを知ろう

### 1. CloudFrontのディストリビューションの部品

| 部品 | 役目 | このレッスンでの設定 |
|---|---|---|
| オリジン | コピーを取りに行く先 | S3のバケット（OAC付き） |
| ビヘイビア | パスごとの決まり（どのオリジン、キャッシュの長さ、HTTPS） | 既定（`*`）はHTML用、`/css/*`はCSS用 |
| キャッシュポリシー | TTLと、キャッシュのキー（何が違えば別のコピーか） | HTML用に自分で作る。CSSはAWSの`CachingOptimized` |
| デフォルトルートオブジェクト | `/`で返すファイル | `index.html` |

AWSのドキュメントによると、デフォルトルートオブジェクトは、トップ（`/`）にだけ効きます。`/news/`のような下のフォルダでは、`index.html`を返しません。

### 2. ないページは、なぜ403になるのか

S3のAPIのドキュメントによると、ないファイルを読もうとしたとき、`s3:ListBucket`の権限がないと403、あると404を返します。OACのバケットポリシーは`s3:GetObject`だけを許すので、ないページは403になります。中身の一覧を知られないための動きです。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>ディストリビューション（Distribution） | CloudFrontの配信の設定の単位。ドメイン名（`d....cloudfront.net`）が1つ付く |
| <span class="term-star">★</span>キャッシュポリシー（Cache policy） | TTLと、キャッシュのキー（URLのほかに、ヘッダーやクエリを含めるか）を決める設定 |
| ☆ビヘイビア（Cache behavior） | パスのパターンごとに、オリジン・キャッシュポリシー・HTTPSの扱いを決める設定 |

## 手を動かそう

### 1. S3にサイトを置く

1. S3のコンソールで「バケットを作成」を選ぶ。名前は`uitho-minato-site-`に英数字を足したもの、リージョンは東京（ap-northeast-1）
2. 「パブリックアクセスをすべてブロック」はオンのまま（初めからオン）。タグに`project` = `uitho-cloud`を足して作成する
3. 作ったバケットを開き、「アップロード」で、`1-workspace/aws/01-web/site/`の中身（`index.html`・`shelters.html`・`css`・`maps`）を置く

### 2. CloudFrontのディストリビューションを作る

AWSの入門のドキュメントの手順に沿って作ります。画面の名前は変わることがあるので、見つからないときはClaude in Chromeで画面を見てもらいましょう。

1. CloudFrontのコンソールで「Create distribution（ディストリビューションを作成）」を選び、名前を`uitho-minato`にする。料金プランを選ぶ画面が出たら、練習ではFreeプランか従量課金を選ぶ
2. 「Single website or app」を選ぶ
3. オリジンの種類で「Amazon S3」を選び、「Browse S3」で手順1のバケットを選ぶ
4. 「Use recommended origin settings（おすすめのオリジンの設定）」を選ぶ。これで、OACが作られる
5. セキュリティの保護（WAF）は、練習では有効にしない。最後に作成する。バケットポリシーは、CloudFrontが自動で書き換える
6. 作ったディストリビューションの「一般」で、デフォルトルートオブジェクトが`index.html`かを確かめ、違えば設定する。タグに`project` = `uitho-cloud`を足す

### 3. キャッシュの長さを分ける

1. 「ポリシー」→「キャッシュ」→「キャッシュポリシーを作成」で、`uitho-html-60s`を作る。最小TTL 0、デフォルトTTL 60、最大TTL 300。Gzipとbrotliの圧縮をオンにする
2. ディストリビューションの「ビヘイビア」で、既定（`Default (*)`）を編集する。ビューワープロトコルポリシーを「Redirect HTTP to HTTPS」、キャッシュポリシーを`uitho-html-60s`にする
3. 「ビヘイビアを作成」で、パスのパターン`/css/*`を作る。オリジンは同じS3、「Redirect HTTP to HTTPS」、キャッシュポリシーは`CachingOptimized`にする

```mermaid
flowchart LR
  R["リクエスト"] --> M{"パスは？"}
  M -->|"/css/*"| C["CachingOptimized<br>長くキャッシュ"]
  M -->|"それ以外"| H["uitho-html-60s<br>60秒・最大300秒"]
  C --> O[("S3<br>OACで読む")]
  H --> O
```

### 4. 動きを見る

ステータスが「デプロイ中」から日時に変わったら、ドメイン名（`d....cloudfront.net`）で開きます。実際に作ったときの結果です（ドメインとバケット名は伏せています）。

```text
$ curl -sI https://d111111abcdef8.cloudfront.net/shelters.html   # 1回目、2回目
x-cache: Miss from cloudfront    x-amz-cf-pop: KIX56-P4
$ curl -sI https://d111111abcdef8.cloudfront.net/shelters.html   # 3回目以降
x-cache: Hit from cloudfront     x-amz-cf-pop: KIX56-P4    age: 1
$ curl -sI http://d111111abcdef8.cloudfront.net/shelters.html
HTTP/1.1 301 Moved Permanently
Location: https://d111111abcdef8.cloudfront.net/shelters.html
$ curl -sI https://uitho-minato-site-xxxxxx.s3.ap-northeast-1.amazonaws.com/index.html
HTTP/1.1 403 Forbidden
$ curl -sI https://d111111abcdef8.cloudfront.net/nothing.html
HTTP/2 403
x-cache: Error from cloudfront
```

最初の2回が`Miss`だったのは、1つのエッジ（`KIX56`は大阪）の中に、キャッシュを持つサーバーが何台もあるためと考えられます。

### 5. 更新が届くまでを確かめる

`shelters.html`の「版1」を「版2」に変えてS3に置き、CloudFrontの「無効化」→「無効化を作成」で`/shelters.html`を指定しました。そのあと「版3」に変えて、今度は無効化せずに待ちました。

```text
== S3を版2にした直後          → 3回とも 版1（エッジのコピーが返る）
== 無効化が終わった（22秒）     → 3回とも 版2
== 版3をS3に置いた直後          → 3回とも 版2
== 65秒待った（TTL 60秒）       → 3回とも 版3
```

!!! question "考えてみよう　`CA01-WEB-002-Q1`"

    ないページを開くと、404ではなく403が返りました。

    - 市民が古いリンクを開いたとき、403の画面だと、どんな困ることがありますか。
    - S3に`s3:ListBucket`も許して404にする方法と、CloudFrontの「エラーページ」で403を404のページに替える方法では、どちらがよいと思いますか。理由も考えてください。

## 自分で書いてみよう　`CA01-WEB-002-H1`

設計どおりに配られているかを、外から確かめるスクリプトを書きます。

**作るファイル：** `aws/01-web/02-console/verify.sh`

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/aws/01-web/02-console
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/01-web/02-console
touch verify.sh && chmod +x verify.sh
```

<!-- design:aws/01-web/02-console/verify.sh -->
**`verify.sh`の設計**

1. ドメインとバケット名は、環境変数`DOMAIN`・`BUCKET`で受け取る（ファイルに書かない）。
2. `https://$DOMAIN/`の状態コードが200か（`curl -s -o /dev/null -w '%{http_code}'`）。
3. `http://$DOMAIN/shelters.html`が、301で`https://`に転送されるか（`%{redirect_url}`）。
4. `https://$BUCKET.s3.ap-northeast-1.amazonaws.com/index.html`が403か。
5. `curl -sI`を何回か繰り返し、`x-cache: Hit`が出るか（最初の数回は`Miss`のことがある）。
6. `/css/style.v1.css`の`Content-Type`が`text/css`か。
7. 確かめるごとに`OK`か`NG`を表示し、1つでも`NG`なら、0以外の終了コードで終わる。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-WEB-002-H1
```

合格したら、本物で実行します。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/01-web/02-console
DOMAIN=自分のドメイン.cloudfront.net BUCKET=自分のバケット名 ./verify.sh
```

```text
OK  HTTPS でトップページが見られる（200）
OK  HTTP は HTTPS に転送される（301 https://d111111abcdef8.cloudfront.net/shelters.html）
OK  S3 に直接つなぐと拒否される（403）
OK  キャッシュから返る（x-cache: Hit）
OK  CSS の Content-Type が正しい（content-type: text/css）
```

!!! question "考えてみよう　`CA01-WEB-002-Q2`"

    コンソールで作ると、CloudFrontがバケットポリシーを自動で書き換えてくれました。

    - あとから別の人が「S3の設定を整理しよう」と、バケットポリシーを消したら、何が起きますか（実際に消すと、CloudFront経由でも403になりました）。
    - コンソールで作ったものを、別の環境（本番）にもう1つ同じように作るとき、困ることは何ですか。

## Claudeと答え合わせしよう

```text
CA01-WEB-002-H1
verify.sh と実行結果を見て、納品の試験として足りない確かめ方がないか見てください。
```

!!! essential "ここが大事"

    - S3は非公開のまま、OACとバケットポリシー（`AWS:SourceArn`）でCloudFrontからだけ読ませる
    - ビヘイビアで、パスごとにキャッシュの長さを分ける
    - 急ぎの更新は無効化、ふだんはTTLで届く。どちらも本物で時間を測って確かめる
    - 作ったら、外から確かめるスクリプトで試験する。納品の試験にもなる

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| CloudFrontで403（`AccessDenied`） | バケットポリシーに、このディストリビューションのARNが入っているか。ファイルの名前と場所が合っているか |
| トップページが403 | デフォルトルートオブジェクトに`index.html`を設定したか |
| 更新したのに古いまま | TTLが切れるのを待つか、無効化する。ブラウザのキャッシュも疑う |
| `curl`がつながらない（000） | ディストリビューションが、まだデプロイ中ではないか |

## 片付け

1. CloudFrontのディストリビューションを選び、「無効にする」。ステータスが変わるまで待つ（約3分）
2. 「削除」する。続けて、OAC（「セキュリティ」→「オリジンアクセス」）と、キャッシュポリシー`uitho-html-60s`を削除する
3. S3のバケットを「空にする」→「削除」する
4. 00章の`leftovers.sh`で、状態ファイルのバケットと予算だけが残っていることを確かめる

!!! next "次のレベル"

    次のレッスンでは、同じ構成をTerraformで書きます。セキュリティヘッダーやエラーページも足して、何度でも同じものを作れるようにします。
