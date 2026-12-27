---
id: CA01-CAP-004
title: 納品して引き継ぐ：要件ごとの証拠、残っていること、片付けの確かめ
level: クラウド
area: 総合プロジェクト
required: true
time_min: 120
cost: 0円（消すことと、一覧を読むことだけ）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-25
sources:
  - title: "Resource Groups Tagging API：GetResources"
    url: "https://docs.aws.amazon.com/resourcegroupstagging/latest/APIReference/API_GetResources.html"
  - title: "Services that support the Resource Groups Tagging API"
    url: "https://docs.aws.amazon.com/resourcegroupstagging/latest/APIReference/supported-services.html"
  - title: "IAM ListRoleTags"
    url: "https://docs.aws.amazon.com/IAM/latest/APIReference/API_ListRoleTags.html"
  - title: "AWS IAM Identity Center"
    url: "https://docs.aws.amazon.com/singlesignon/latest/userguide/what-is.html"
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
| `aws/16-cap/01-proposal/`〜`03-test/` | これまでに作ったもの |
| `aws/16-cap/04-delivery/delivery.yml` | 自分で作る（`CA01-CAP-004-H1`） |
| `aws/16-cap/04-delivery/leftovers.py` | 自分で作る（`CA01-CAP-004-H2`） |

!!! mydiagram "今回作るアーキテクチャ"

    16章の最初のレッスンで描いた自分の構成図（`aws/16-cap/01-proposal/architecture.drawio`）を開いて、横に置こう。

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
| 95%が1秒以内 | peakで、p95 141ms | true |
| 前の日に戻せる | PITRで戻し、件数が同じ | true |
| 止まってよいのは月3.6時間 | まだ測れない。稼働後に毎月確かめる | false |

`ok: false`があってもかまいません。何をいつ確かめるかを書いておけば、お客さまは安心できます。

### 2. 渡すもの、渡さないもの

| 渡す | 渡さない |
|---|---|
| Gitのリポジトリ（コードと手順書） | 個人のアクセスキー |
| Terraformの状態を置く場所 | パスワード |
| アラームのトピックの名前 | 作った人だけが知っている手順 |

権限は、鍵を渡すのではなく、市のアカウントのIAM Identity Centerで、市の人に付けます。作った人が抜けても、市が自分で権限を管理できます。

### 3. 片付けの確かめ

`terraform destroy`のあと、本当に何も残っていないかを確かめます。タグで探すと、Terraformの外で作ったもの（PITRで戻した表など）も見つかります。

| 探し方 | 見つかるもの | 見つからないもの |
|---|---|---|
| Resource Groups Tagging API（`get_resources`） | そのリージョンの、タグの付いたリソースの多く | IAMのロール（リージョンのないサービス） |
| IAMの`list_roles`と`list_role_tags` | タグの付いたロール | — |

実際に試すと、`lesson=16-cap`で12件が見つかりましたが、IAMのロールは入っていませんでした。IAMは別に探します。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| ☆受け入れ（検収） | お客さまが、要件どおりにできたかを確かめて受け取ること |
| ☆残課題 | 納品の時点で、まだ終わっていないこと |
| ☆引き継ぎ | 作った人から、運用する人へ、知識と権限を渡すこと |

## 納品の点検　`CA01-CAP-004-H1`

**作るファイル：** `aws/16-cap/04-delivery/delivery.yml`

<!-- design:aws/16-cap/04-delivery/delivery.yml -->
**`delivery.yml`の設計**

1. `deliverables`：RFPの1〜5。それぞれ`rfp`・`what`・`files`。
2. `acceptance`：要件ごとに`req`・`evidence`・`ok`。40件・1秒・1年・5,000円を入れる。まだ測れないものは`ok: false`。
3. `open_items`：まだ終わっていないこと。
4. `handover`：`give`・`never_give`（アクセスキー・パスワード）・`walkthrough`。
5. `cleanup`：`order`（`terraform destroy`→`leftovers.py`で0件→翌日に費用を見る）・`keep`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-CAP-004-H1
```

## 残りを探すプログラム　`CA01-CAP-004-H2`

**作るファイル：** `aws/16-cap/04-delivery/leftovers.py`

<!-- design:aws/16-cap/04-delivery/leftovers.py -->
**`leftovers.py`の設計**

1. `parse_arn(arn)`：`(サービス, リソースの部分)`。リソースの部分に`:`があっても、6つ目から後ろはまとめて1つ。
2. `group(arns)`：サービスごとにまとめる。アカウントIDは出さない。
3. `tagged_arns(tagging, key, value)`：`get_resources`を、`PaginationToken`が空になるまで続ける。
4. `tagged_roles(iam, key, value)`：`uitho-`で始まるロールの、タグを見て拾う。
5. `find(key, value, tagging, iam)`：両方を合わせて、サービスごとにまとめる。
6. `main`：`--tag lesson=16-cap`。結果をJSONで出し、何か残っていれば終了コード1。
<!-- /design -->

```bash
python check.py CA01-CAP-004-H2
```

チェックは、偽物のクライアントで確かめます。

## 使って確かめよう：消して、確かめる

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/16-cap
terraform -chdir=02-build/infra destroy
python 04-delivery/leftovers.py --tag lesson=16-cap; echo "exit=$?"
```

```text
Destroy complete! Resources: 19 destroyed.
{}
exit=0
```

19個が、19秒で消えました。残りは0件です。翌日に、Cost Explorerでタグ`lesson=16-cap`の費用を見ます（タグの費用は、有効にしてから出るまでに時間がかかります）。

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| destroyのあとも、表が見つかる | PITRで戻した表を消したか |
| ロールが残っているのに見つからない | IAMは、Tagging APIに出てこない。別に探したか |
| 消したのに、少しの間だけ一覧に出る | 一覧への反映には時間がかかることがある。数分後にもう一度 |

!!! question "考えてみよう　`CA01-CAP-004-Q1`"

    森さんから「納品のあと、困ったら作った人に直接電話していいですか」と聞かれました。どう答え、何を用意しますか。

!!! question "考えてみよう　`CA01-CAP-004-Q2`"

    本当の案件では、片付けで全部消すことはありません。納品のあとも残すもの・消すものを、どう決めますか。

## Claudeと答え合わせしよう

```text
CA01-CAP-004-H1
delivery.yml の acceptance を見て、課長への報告の順番を一緒に考えてください。
```

!!! essential "ここが大事"

    - 納めるものをファイルと結びつけ、要件ごとに証拠をそろえる
    - まだ確かめられないことは、`ok: false`と残課題に正直に書く
    - 鍵ではなく、権限で引き継ぐ
    - 消したあと、残りをプログラムで探す。IAMのように、別に探すものもある

## 片付け

上の「消して、確かめる」で、全部消えました。これでクラウド編は終わりです。

!!! next "おわりに"

    要件を決め、作り、試し、引き渡すまでを、1つの案件として通しました。ほかの章の技術（ネットワーク・セキュリティ・監視・費用）を組み合わせると、もっと大きな案件にも同じ流れで取り組めます。
