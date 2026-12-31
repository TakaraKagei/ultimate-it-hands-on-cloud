---
id: CG01-WEB-002
title: コンソールで作る：非公開のCloud StorageとCloud CDN
level: クラウド
area: 静的サイトを世界に届ける
required: true
time_min: 150
cost: 約4円／時間（転送ルール。作ってから消すまで1時間なら数円）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Set up a classic Application Load Balancer with Cloud Storage buckets"
    url: "https://cloud.google.com/load-balancing/docs/https/ext-load-balancer-backend-buckets"
  - title: "Cloud CDN overview"
    url: "https://cloud.google.com/cdn/docs/overview"
  - title: "Caching overview（Cloud CDN）"
    url: "https://cloud.google.com/cdn/docs/caching"
  - title: "Invalidate cached content（Cloud CDN）"
    url: "https://cloud.google.com/cdn/docs/invalidating-cached-content"
  - title: "Serve stale content（Cloud CDN）"
    url: "https://cloud.google.com/cdn/docs/serving-stale-content"
---

# コンソールで作る：非公開のCloud StorageとCloud CDN

## このページでできるようになること

- 非公開のCloud Storageを、ロードバランサーのサービスアカウントだけに読ませて配れる
- 外部アプリケーションロードバランサーの部品を、画面で1つずつ組み立てられる
- 無効化とTTLで、更新が届くまでの時間を確かめられる
- 設計どおりに配られているかを、外から確かめるスクリプトを書ける

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/01-web/site/` | 最初からある（みなと市のサイト：`index.html`・`shelters.html`・`404.html`・`css/`・`maps/`） |
| `gcp/01-web/02-console/verify.sh` | 自分で作る（`CG01-WEB-002-H1`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | グローバル転送ルールが、5つまで合わせて0.025ドル／時間（約4円）。Cloud Storageは数KB。Cloud CDNの転送も数KB |
| かかる時間 | 作るのは20分ほど。作ってから配り始めるまでに約2分かかった（実際に作ったときの時間） |
| 必要な権限 | 練習用プロジェクトの編集者。Compute EngineのAPIを有効にする |
| 作るもの | バケット1つ、バックエンドバケット1つ、URLマップ2つ、プロキシ2つ、転送ルール2つ、静的IPアドレス1つ、証明書1つ |
| 印 | 名前の頭に`uitho-`、バケットにラベル`project=uitho-cloud` |
| 気をつけること | **転送ルールは、置いておくだけで時間の料金がかかる**。確かめたら、その日のうちに消す |

!!! mydiagram "今回作るアーキテクチャ"

    01で描いた自分の構成図（`gcp/01-web/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の中の**バケットとロードバランサー**（Cloud CDN）です。ロードバランサーは、実物ではいくつもの部品に分かれます
    - 作り終えたら、図と、コンソールで作ったものを見比べよう。図の1つの図形が、実物のどの部品になったかを書きこもう

## 案件の場面

!!! case "設計の合意のあと"

    **先輩 真壁さん：** 三浦課長に、設計と見積もりを説明して、了解をもらった。まずはコンソールで1回作ってみよう。Google CloudのCDNは、ロードバランサーの部品を自分で組み立てるから、画面で1つずつ作ると、それぞれの役目がよく分かる。
    作ったら、「HTTPSで見られる」「バケットに直接はつながらない」「キャッシュから返る」を、外から確かめるスクリプトも書いてね。納品のときの試験にそのまま使うから。

## まずイメージをつかもう

!!! analogy "例えると"

    Google CloudのCDNは、**自分で組み立てる配送センター**です。

    - 転送ルール：センターの住所と受付の窓口（IPアドレスとポート443・80）
    - プロキシ：窓口で、荷物の封を開ける係（HTTPSの証明書）
    - URLマップ：行き先の仕分け表（どのパスを、どの棚へ）
    - バックエンドバケット：倉庫の棚（Cloud Storage）。Cloud CDNを付けると、全国に写しを置ける
    - 倉庫の鍵：ロードバランサーの係（`https-lb`のサービスアカウント）だけが持つ。正面の入口（公開のURL）は閉めたまま

    **例えが合わないところ：** 部品は多いですが、どれも設定だけで、サーバーはありません。組み立てるのは「流れ」で、建物ではありません。

```mermaid
flowchart LR
  U["市民"] -->|"443"| FR1["転送ルール<br>HTTPS"]
  U -->|"80"| FR2["転送ルール<br>HTTP"]
  FR2 --> P2["HTTPプロキシ"] --> M2["URLマップ<br>HTTPSへ301"]
  FR1 --> P1["HTTPSプロキシ<br>証明書"] --> M1["URLマップ"] --> BB["バックエンドバケット<br>Cloud CDN"]
  BB -->|"https-lbの<br>サービスアカウント"| GCS[("Cloud Storage<br>非公開")]
```

## 仕組みを知ろう

### 1. 非公開のバケットを、ロードバランサーだけに読ませる

Cloud CDNのドキュメントには、バケットを公開する（`allUsers`に読み取りを許す）手順と、非公開のまま読ませる手順の両方があります。この案件の設計は「配信元は非公開」なので、非公開にします。

非公開にするには、`service-<プロジェクト番号>@https-lb.iam.gserviceaccount.com`に、読み取りの役割（Storage Object Viewer）だけを渡します。このサービスアカウントは、プロジェクトに最初のバックエンドバケットを作ったあとで使えるようになります。

### 2. 非公開のバケットの応答は、そのままではキャッシュされない

非公開のバケットから返る応答には、キャッシュしない印（`Cache-Control: no-cache`など）が付いています。実際の記録でも、`RESPONSE_CACHE_CONTROL_NO_CACHE`と出ていました。そこで、キャッシュのモードを「すべての静的コンテンツを強制的にキャッシュ」（`FORCE_CACHE_ALL`）にします。このモードでは、決めたTTL（60秒）が、すべてのファイルに効きます。

### 3. HEADだけでは、キャッシュに入らない

`curl -I`は、中身を受け取らないHEADというリクエストです。作った直後に`curl -I`を何回送っても、記録は`response_sent_by_backend`（毎回バケットから取った）のままでした。GETで1回取ると、その後はHEADでもキャッシュから返りました。確かめるスクリプトでは、GETで取り、ヘッダーだけを表示します（`curl -o /dev/null -D -`）。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>ロードバランサー（Load balancer） | 入口で受けたリクエストを、後ろの置き場所や複数のサーバーに振り分ける仕組み |
| <span class="term-star">★</span>Cloud CDN | ロードバランサーの後ろの中身を、Googleの拠点にコピーして、近くから返す仕組み |
| ☆バックエンドバケット（Backend bucket） | ロードバランサーの後ろに、Cloud Storageのバケットをつなぐ設定 |
| ☆無効化（Invalidation） | CDNの拠点にあるコピーを、TTLを待たずに捨てさせること |

## 手を動かそう

画面の名前や並びは変わることがあります。見つからないときは、Claude in Chrome（00章）で画面を見てもらいましょう。迷ったときの助けとして、同じものを作る`gcloud`のコマンドも載せます。どれも、本物で作ったときのコマンドです。

### 1. Cloud Storageにサイトを置く

1. Cloud Storageの「バケット」で「作成」を選ぶ。名前は`uitho-minato-site-`に英数字を足したもの
2. ロケーションは「Region」の`asia-northeast1`（東京）、ストレージクラスは「Standard」
3. 「公開アクセスの防止を適用する」はオン、アクセス制御は「均一」のまま。ラベルに`project` = `uitho-cloud`を足して作成する
4. 作ったバケットに、`1-workspace/gcp/01-web/site/`の中身（`index.html`・`shelters.html`・`404.html`・`css`・`maps`）をアップロードする

```bash
B=uitho-minato-site-$(openssl rand -hex 3)
gcloud storage buckets create gs://$B --location=asia-northeast1 \
  --uniform-bucket-level-access --public-access-prevention --default-storage-class=STANDARD
gcloud storage buckets update gs://$B --update-labels=project=uitho-cloud
gcloud storage cp -r ~/ultimate-it-hands-on-cloud/1-workspace/gcp/01-web/site/* gs://$B/
```

### 2. 練習用の証明書を作る

本番では、市のドメインで「Googleマネージドの証明書」を使います。練習ではドメインがないので、自分で署名した証明書を作り、アップロードします。

```bash
mkdir -p ~/uitho-cert && cd ~/uitho-cert
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj "/CN=bousai.minato.example" \
  -keyout key.pem -out cert.pem
```

`key.pem`は秘密鍵です。リポジトリの外（ここでは`~/uitho-cert`）に置き、片付けで消します。

### 3. ロードバランサーを作る

1. 「ネットワーク サービス」→「ロード バランシング」で「ロードバランサを作成」を選ぶ
2. 「アプリケーション ロードバランサ（HTTP/HTTPS）」→「インターネット接続（外部）」→「グローバル」を選ぶ。種類は「グローバル外部アプリケーション ロードバランサ」。名前は`uitho-minato`
3. **バックエンドの構成**：「バックエンド バケットを作成」を選ぶ
    - 名前`uitho-minato-bb`、手順1のバケットを選ぶ
    - 「Cloud CDN を有効にする」をオン。キャッシュモードは「すべての静的コンテンツを強制的にキャッシュ」、TTL（クライアントとデフォルト）は60秒
4. **フロントエンドの構成**：
    - プロトコル「HTTPS」、IPアドレスは「IPアドレスを作成」で`uitho-minato-ip`（静的）
    - 証明書は「新しい証明書を作成」→「証明書をアップロード」で、手順2の`cert.pem`と`key.pem`を選ぶ
    - 「HTTP から HTTPS へのリダイレクトを有効にする」をオン（ポート80の転送ルールと、転送用のURLマップが作られる。この項目が見つからなければ、下のコマンドで作る）
5. 作成する

作ったあと、バケットの「権限」で、`service-<プロジェクト番号>@https-lb.iam.gserviceaccount.com`に「Storage オブジェクト閲覧者」を付けます。プロジェクト番号は、コンソールのトップの「プロジェクト情報」で分かります。

```bash title="一般形"
gcloud projects describe プロジェクトID --format='value(項目)'   # プロジェクトの情報から、1つの項目を取り出す
gcloud compute 種類 create 名前 [--global] [オプション]           # ロードバランサの部品を作る
```

```bash
N=uitho-minato
NUM=$(gcloud projects describe "$(gcloud config get project)" --format='value(projectNumber)')
gcloud compute backend-buckets create $N-bb --gcs-bucket-name=$B --enable-cdn \
  --cache-mode=FORCE_CACHE_ALL --default-ttl=60 --client-ttl=60 --compression-mode=AUTOMATIC
gcloud storage buckets add-iam-policy-binding gs://$B --role=roles/storage.objectViewer \
  --member="serviceAccount:service-$NUM@https-lb.iam.gserviceaccount.com"
gcloud compute url-maps create $N-https --default-backend-bucket=$N-bb
gcloud compute ssl-certificates create $N-cert --certificate=cert.pem --private-key=key.pem --global
gcloud compute addresses create $N-ip --global
gcloud compute target-https-proxies create $N-https-proxy --url-map=$N-https --ssl-certificates=$N-cert
gcloud compute forwarding-rules create $N-https --global --load-balancing-scheme=EXTERNAL_MANAGED \
  --address=$N-ip --target-https-proxy=$N-https-proxy --ports=443
```

HTTPからHTTPSへの転送は、転送だけをするURLマップを作り、ポート80の転送ルールにつなぎます。

```bash
cat > redirect.yaml <<YAML
name: $N-redirect
defaultUrlRedirect:
  httpsRedirect: true
  redirectResponseCode: MOVED_PERMANENTLY_DEFAULT
YAML
gcloud compute url-maps import $N-redirect --source=redirect.yaml --global --quiet
gcloud compute target-http-proxies create $N-http-proxy --url-map=$N-redirect
gcloud compute forwarding-rules create $N-http --global --load-balancing-scheme=EXTERNAL_MANAGED \
  --address=$N-ip --target-http-proxy=$N-http-proxy --ports=80
gcloud compute addresses describe $N-ip --global --format='value(address)'
```

### 4. 動きを見る

作ったIPアドレスで開きます。配り始めるまでに約2分かかりました。最初は`000`（つながらない）、次に`502`、そのあと`200`になりました。自己署名の証明書なので、`curl`には`-k`を付けます。実際の結果です（IPアドレスとバケット名は伏せています）。

```text
$ curl -sk -o /dev/null -D - https://203.0.113.20/shelters.html   # GET。2回目から age が付く
HTTP/2 200
cache-control: public,max-age=60
age: 2
via: 1.1 google
$ curl -sI http://203.0.113.20/shelters.html
HTTP/1.1 301 Moved Permanently
Location: https://203.0.113.20:443/shelters.html
$ curl -sI https://storage.googleapis.com/uitho-minato-site-xxxxxx/index.html
HTTP/2 403
$ curl -sk https://203.0.113.20/nothing.html
<?xml version="1.0" encoding="UTF-8"?>
<Error><Code>NoSuchKey</Code><Message>The specified key does not exist.</Message></Error>
```

`age`は、キャッシュに入ってからの秒数です。キャッシュから返ったことが分かります。

### 5. 更新が届くまでを確かめる

`shelters.html`の「版1」を「版2」に変えてバケットに置き、URLマップの「キャッシュの無効化」で`/shelters.html`を指定しました。そのあと「版3」に変えて、今度は無効化せずに待ちました。

```bash
gcloud compute url-maps invalidate-cdn-cache $N-https --path=/shelters.html --global
```

```text
== 版2を置いた直後          → 3回とも 版1（拠点のコピーが返る）
== 無効化したあと（2秒）     → 3回とも 版2
== 版3を置いた直後          → 3回とも 版2
== 65秒待った（TTL 60秒）   → 版2・版2・版3
== そのすぐあと             → 3回とも 版3
```

TTLが切れた直後に、古いコピーが2回返りました。バックエンドバケットの`serve_while_stale`（既定で86,400秒）の働きと考えられます。これは、取り直しが終わるまで、古いコピーを返し続ける設定です。ドキュメントで動きを確かめ、急ぎの更新には無効化を使います。

!!! question "考えてみよう　`CG01-WEB-002-Q1`"

    ないページを開くと、Cloud StorageのXMLのエラー（`NoSuchKey`）がそのまま見えました。

    - 市民が古いリンクを開いたとき、この画面だと、どんな困ることがありますか。
    - 用意してある`404.html`を返すには、どこを設定すればよいと思いますか（バケットの設定・バックエンドバケット・URLマップのどれか）。

## 自分で書いてみよう　`CG01-WEB-002-H1`

設計どおりに配られているかを、外から確かめるスクリプトを書きます。

**作るファイル：** `gcp/01-web/02-console/verify.sh`

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/gcp/01-web/02-console
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/01-web/02-console
touch verify.sh && chmod +x verify.sh
```

<!-- design:gcp/01-web/02-console/verify.sh -->
**`verify.sh`の設計**

1. IPアドレスとバケット名は、環境変数`IP`・`BUCKET`で受け取る（ファイルに書かない）。
2. `https://$IP/`の状態コードが200か（`curl -sk -o /dev/null -w '%{http_code}'`）。
3. `http://$IP/shelters.html`が、301で`https://`に転送されるか（`%{redirect_url}`）。
4. `https://storage.googleapis.com/$BUCKET/index.html`が403か。
5. GETで何回か取り、`age`ヘッダーが出るか（HEADだけではキャッシュに入らない）。
6. `/css/style.v1.css`の`Content-Type`が`text/css`か。
7. 確かめるごとに`OK`か`NG`を表示し、1つでも`NG`なら、0以外の終了コードで終わる。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-WEB-002-H1
```

合格したら、本物で実行します。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/01-web/02-console
IP=自分のIPアドレス BUCKET=自分のバケット名 ./verify.sh
```

```text
OK  HTTPS でトップページが見られる（200）
OK  HTTP は HTTPS に転送される（301 https://203.0.113.20:443/shelters.html）
OK  Cloud Storage に直接つなぐと拒否される（403）
OK  キャッシュから返る（age ヘッダーがある）
OK  CSS の Content-Type が正しい（content-type: text/css）
```

最初に書いたスクリプトは、`curl -I`（HEAD）でキャッシュを確かめていて、何回試しても`NG`でした。原因は、仕組みを知ろうの3で見たとおりです。

!!! question "考えてみよう　`CG01-WEB-002-Q2`"

    コンソールで作ると、IPアドレス・証明書・URLマップ・プロキシ・転送ルールが、ばらばらの部品として作られました。

    - 片付けのとき、どの順番で消せばよいですか。逆の順番で消そうとすると、何が起きると思いますか。
    - 本番用にもう1組作るとき、コンソールの手順では何が困りますか。

## Claudeと答え合わせしよう

```text
CG01-WEB-002-H1
verify.sh と実行結果を見て、納品の試験として足りない確かめ方がないか見てください。
```

!!! essential "ここが大事"

    - バケットは非公開のまま、`https-lb`のサービスアカウントにだけ読み取りを渡す
    - 非公開のバケットの応答は、`FORCE_CACHE_ALL`にしないとキャッシュされない
    - キャッシュの確かめは、GETで取ってから。HEADだけではキャッシュに入らない
    - 急ぎの更新は無効化。TTLが切れた直後は、古いコピーが返ることもある。どちらも本物で測る
    - 転送ルールは、置いておくだけで料金がかかる。確かめたら消す

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `curl`が`000`、次に`502` | 作った直後は、配り始めるまで数分かかる。2〜3分待つ |
| ロードバランサーで403 | `https-lb`のサービスアカウントに、バケットの読み取りを付けたか |
| `age`が出ない | `curl -I`（HEAD）だけで確かめていないか。キャッシュモードが`FORCE_CACHE_ALL`か |
| HTTPが転送されない | ポート80の転送ルールが、転送用のURLマップにつながっているか |

## 片付け

上の部品から順に消します。使われている部品は、使っている側を消すまで消せません。

```bash
N=uitho-minato
gcloud compute forwarding-rules delete $N-https $N-http --global --quiet
gcloud compute target-https-proxies delete $N-https-proxy --global --quiet
gcloud compute target-http-proxies delete $N-http-proxy --global --quiet
gcloud compute url-maps delete $N-https $N-redirect --global --quiet
gcloud compute ssl-certificates delete $N-cert --global --quiet
gcloud compute addresses delete $N-ip --global --quiet
gcloud compute backend-buckets delete $N-bb --quiet
gcloud storage rm -r gs://$B
rm -rf ~/uitho-cert
gcloud compute forwarding-rules list; gcloud compute addresses list
```

最後のコマンドで、転送ルールと静的IPアドレスが残っていないことを確かめます。実際に消したときは、全部で45秒ほどでした。

!!! next "次のレッスン"

    次は、同じ構成をTerraformで書きます。セキュリティヘッダー、404のページ、90日のアクセスの記録も足して、何度でも同じものを作れるようにします。
