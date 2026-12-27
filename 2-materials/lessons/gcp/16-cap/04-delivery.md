---
id: CG01-CAP-004
title: 納品して引き継ぐ：要件ごとの証拠、残っていること、片付けの確かめ
level: クラウド
area: 総合プロジェクト
required: true
time_min: 120
cost: 0円（消すことと、一覧を読むことだけ）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-25
sources:
  - title: "Search for resources（Cloud Asset Inventory）"
    url: "https://cloud.google.com/asset-inventory/docs/searching-resources"
  - title: "Cloud Asset Inventory pricing（no charge）"
    url: "https://cloud.google.com/asset-inventory/pricing"
  - title: "Configure log buckets（deleting a bucket）"
    url: "https://cloud.google.com/logging/docs/buckets"
  - title: "Artifact Registry（gcf-artifacts for Cloud Run functions）"
    url: "https://cloud.google.com/functions/docs/building"
---

# 納品して引き継ぐ：要件ごとの証拠、残っていること、片付けの確かめ

## このページでできるようになること

- RFPの「納めてほしいもの」を、ファイルと結びつけられる
- 要件ごとに、何で確かめたか（証拠）をそろえられる
- まだ終わっていないことを、隠さずに書ける
- 引き継ぐもの・渡してはいけないものを決められる
- 片付けのあと、何も残っていないことをプログラムで確かめられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/16-cap/01-proposal/`〜`03-test/` | これまでに作ったもの |
| `gcp/16-cap/04-delivery/delivery.yml` | 自分で作る（`CG01-CAP-004-H1`） |
| `gcp/16-cap/04-delivery/leftovers.py` | 自分で作る（`CG01-CAP-004-H2`） |

!!! mydiagram "今回作るアーキテクチャ"

    16章の最初のレッスンで描いた自分の構成図（`gcp/16-cap/01-proposal/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図と、要件ごとの証拠をそろえて、市に引き継ぎます
    - 図の各図形に、どの要件（応答・止まってよい時間・記録・費用）の証拠がどこにあるかを書きこもう

## 案件の場面

!!! case "全部できました、と言う前に"

    **森さん：** 来週、課長に報告します。「全部できました」と言っていいですか。
    **真壁さん：** 要件ごとに、何で確かめたかを並べましょう。まだ確かめられないもの、たとえば1か月の止まった時間は、そう書きます。
    **真壁さん：** 「できました」より「ここまで確かめました、これが残っています」のほうが、あとで信頼されます。

## まずイメージをつかもう

!!! analogy "例えると"

    納品は、**家の引き渡し**に似ています。

    - 図面どおりにできたかを、部屋ごとに施主と見て回る（要件ごとの証拠）
    - まだ付いていないもの（カーテンレールなど）を書いて渡す（残っていること）
    - 鍵は渡すが、工事の人の合鍵は残さない（渡してはいけないもの）

    **例えが合わないところ：** この教材では、引き渡したあとに家を壊します。確かめたら全部消し、費用がかからないようにします。

```mermaid
flowchart LR
  RFP["RFPの<br>納めるもの1〜5"] --> D["delivery.yml"]
  T["試験の結果<br>runbook.yml"] --> D
  D --> H["引き継ぎ"]
  H --> X["terraform destroy"]
  X --> L["leftovers.py<br>残りが0件か"]
```

## 仕組みを知ろう

### 1. 要件ごとの証拠

| 要件 | 証拠の例 | ok |
|---|---|---|
| 枠の40件を超えない | rushで、201が40件・409が60件 | true |
| 95%が1秒以内 | peakで、p95 179ms | true |
| 前の日に戻せる | cloneで10分前に戻し、件数がその時点と合う | true |
| 止まってよいのは月3.6時間 | まだ測れない。稼働後に毎月確かめる | false |

`ok: false`があってもかまいません。何をいつ確かめるかを書いておけば、お客さまは安心できます。

### 2. 渡すもの、渡さないもの

| 渡す | 渡さない |
|---|---|
| Gitのリポジトリ（コードと手順書） | サービスアカウントのキー |
| Terraformの状態を置く場所 | 個人のパスワード |
| アラートのポリシーの名前 | 作った人だけが知っている手順 |

権限は、鍵を渡すのではなく、市のGoogleグループにIAMのロールを付けます。作った人が抜けても、市が自分で権限を管理できます。

### 3. 片付けの確かめ

`terraform destroy`のあと、本当に何も残っていないかを確かめます。Cloud Asset Inventoryの`search-all-resources`を使うと、プロジェクトの中のいろいろな種類を一度に探せます。料金はかかりません。

| 探し方 | 見つかるもの | 気をつけること |
|---|---|---|
| ラベル（`labels.lesson=16-cap`） | 関数・データベース・バケットなど | サービスアカウント・シンク・アラートのポリシーには付かない |
| 名前（`name:uitho-aoba`）・表示名 | ラベルの付かないものも | 似た名前のほかのものも見つかる |

実際に消したあと、次のものが見つかりました。

| 見つかったもの | わけ | どうしたか |
|---|---|---|
| cloneで作ったデータベース | Terraformの外で作った | 先に`gcloud`で消した |
| Artifact Registryの`gcf-artifacts` | 関数のビルドが、自動で作ったイメージの置き場 | 作られた時刻を確かめて消した |
| ログのバケット | 消すと`DELETE_REQUESTED`になり、7日後に消える | 待つ（その間は使えない） |
| 前の章で消したシークレットのバージョン | Asset Inventoryへの反映が遅れていた | `gcloud secrets list`で0件を確かめた |
| KMSのキーリング（前の章） | キーリングとキーは消せない | 消せない種類として数えない |

Asset Inventoryは便利です。ただし、反映の遅れることがあります。見つかったら、そのサービスの一覧でも確かめます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| ☆受け入れ（検収） | お客さまが、要件どおりにできたかを確かめて受け取ること |
| ☆残課題 | 納品の時点で、まだ終わっていないこと |
| ☆引き継ぎ | 作った人から、運用する人へ、知識と権限を渡すこと |

## 納品の点検　`CG01-CAP-004-H1`

**作るファイル：** `gcp/16-cap/04-delivery/delivery.yml`

<!-- design:gcp/16-cap/04-delivery/delivery.yml -->
**`delivery.yml`の設計**

1. `deliverables`：RFPの1〜5。それぞれ`rfp`・`what`・`files`。
2. `acceptance`：要件ごとに`req`・`evidence`・`ok`。40件・1秒・1年・5,000円を入れる。まだ測れないものは`ok: false`。
3. `open_items`：まだ終わっていないこと。
4. `handover`：`give`・`never_give`（サービスアカウントのキー・パスワード）・`walkthrough`。
5. `cleanup`：`order`（`terraform destroy`→cloneしたデータベースを消す→`leftovers.py`で0件→翌日に費用を見る）・`keep`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-CAP-004-H1
```

## 残りを探すプログラム　`CG01-CAP-004-H2`

**作るファイル：** `gcp/16-cap/04-delivery/leftovers.py`

<!-- design:gcp/16-cap/04-delivery/leftovers.py -->
**`leftovers.py`の設計**

1. `queries(label, name)`：探す条件の一覧。ラベル・名前・表示名。
2. `search(project, query, run)`：`gcloud asset search-all-resources`で1つの条件を探し、`(種類, 名前)`のリストにする。
    - 探す範囲は`--scope=projects/<id>`
    - `run`は差し替えられるようにする（テストで偽物を渡す）
3. `short(name)`：名前の最後の2つだけにする。プロジェクトの部分は出さない。
4. `find(project, label, name, run)`：全部の条件で探し、重なりと消せない種類（KMS）を除いて、種類ごとにまとめる。
5. `main`：`--project`・`--label lesson=16-cap`・`--name uitho-aoba`。結果をJSONで出し、何か残っていれば終了コード1。
<!-- /design -->

```bash
python check.py CG01-CAP-004-H2
```

チェックは、gcloudの代わりの偽物の関数で確かめます。Cloud Asset APIは、`gcloud services enable cloudasset.googleapis.com`で有効にしてから使います（料金はかかりません）。

## 使って確かめよう：消して、確かめる

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/16-cap
gcloud firestore databases delete --database=uitho-aoba-restore
terraform -chdir=02-build/infra destroy -var project_id=$PJ
gcloud artifacts repositories list --location=asia-northeast1 --format="value(name)"
```

```text
Destroy complete! Resources: 21 destroyed.
…/repositories/gcf-artifacts
```

21個が、35秒で消えました。関数のビルドが自動で作った`gcf-artifacts`が残っていました。作られた時刻（`createTime`）が、関数を作った時刻と同じことを確かめてから消します。

```bash
gcloud artifacts repositories describe gcf-artifacts --location=asia-northeast1 --format="value(createTime,labels)"
gcloud artifacts repositories delete gcf-artifacts --location=asia-northeast1
python 04-delivery/leftovers.py --project $PJ; echo "exit=$?"
```

残りが空（`{}`）なら、終了コードは0です。翌日に、請求のレポートでラベル`lesson=16-cap`の費用を見ます。

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| destroyのあとも、データベースが見つかる | cloneで作ったデータベースを消したか |
| `gcf-artifacts`が残る | 関数のビルドが作る。ほかの関数が使っていないか確かめて消す |
| ログのバケットが`DELETE_REQUESTED`のまま | 7日たつと消える。同じ名前は、その間は作れない |
| もう消したものが見つかる | Asset Inventoryへの反映が遅れることがある。サービスの一覧で確かめる |

!!! question "考えてみよう　`CG01-CAP-004-Q1`"

    森さんから「納品のあと、困ったら作った人に直接電話していいですか」と聞かれました。どう答え、何を用意しますか。

!!! question "考えてみよう　`CG01-CAP-004-Q2`"

    本当の案件では、片付けで全部消すことはありません。納品のあとも残すもの・消すものを、どう決めますか。

## Claudeと答え合わせしよう

```text
CG01-CAP-004-H1
delivery.yml の acceptance を見て、課長への報告の順番を一緒に考えてください。
```

!!! essential "ここが大事"

    - 納めるものをファイルと結びつけ、要件ごとに証拠をそろえる
    - まだ確かめられないことは、`ok: false`と残課題に正直に書く
    - 鍵ではなく、権限で引き継ぐ
    - 消したあと、残りをプログラムで探す。ラベルの付かないものは名前でも探す

## 片付け

上の「消して、確かめる」で、全部消えました。これでクラウド編は終わりです。

!!! next "おわりに"

    要件を決め、作り、試し、引き渡すまでを、1つの案件として通しました。ほかの章の技術（ネットワーク・セキュリティ・監視・費用）を組み合わせると、もっと大きな案件にも同じ流れで取り組めます。
