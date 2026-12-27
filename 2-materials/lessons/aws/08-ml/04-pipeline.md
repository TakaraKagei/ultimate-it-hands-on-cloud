---
id: CA01-ML-004
title: モデルを見張り、学び直す：店ごとの偏りを見つけ、SageMaker Pipelinesで回す
level: クラウド
area: 機械学習
required: true
time_min: 180
cost: 1回1円未満（処理ジョブ ml.t3.medium を約2分半。パイプラインそのものは無料）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Pipelines（Amazon SageMaker AI）"
    url: "https://docs.aws.amazon.com/sagemaker/latest/dg/pipelines.html"
  - title: "SageMaker Pipelines definition JSON schema"
    url: "https://aws-sagemaker-mlops.github.io/sagemaker-model-building-pipeline-definition-JSON-schema/"
  - title: "Add a step（Pipelines）"
    url: "https://docs.aws.amazon.com/sagemaker/latest/dg/build-and-manage-steps.html"
  - title: "IAM Access Management（Pipelines）"
    url: "https://docs.aws.amazon.com/sagemaker/latest/dg/build-and-manage-access.html"
---

# モデルを見張り、学び直す：店ごとの偏りを見つけ、SageMaker Pipelinesで回す

## このページでできるようになること

- 予測の記録と実際の数から、週ごと・店ごとにモデルを見張るスクリプトを書ける
- 全体の数字では見えない「いつも同じ向きに外れる店」を見つけられる
- 「学習→評価→合格なら登録、届かなければ失敗」を、SageMaker Pipelinesの定義（JSON）で書ける
- 学び直しで偏りが直ったかを、学習に使っていない期間で確かめられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/08-ml/data/predictions_2026_01.csv` | 最初からある（1月に毎日出した予測と、ベースラインの記録） |
| `aws/08-ml/data/new_2026_01.csv` | 最初からある（1月の実際の数） |
| `aws/08-ml/04-pipeline/monitor.py` | 自分で作る（`CA01-ML-004-H1`） |
| `aws/08-ml/04-pipeline/pipeline.json` | 自分で作る（`CA01-ML-004-H2`） |
| `aws/08-ml/04-pipeline/run.sh` | 自分で作る（`CA01-ML-004-H2`） |
| `aws/08-ml/04-pipeline/results.yml` | 自分で作る（`CA01-ML-004-H3`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 1回1円未満。処理ジョブ（ml.t3.medium、$0.065／時間）が約2分半。パイプラインそのものに料金はかからない |
| かかる時間 | 書くのに約2時間半。パイプラインは1回約3分 |
| 前提 | 02のバケット・ロール・Model Registryのグループと、`oci-mediatypes=false`で上げたイメージがある |
| 作るもの | パイプライン`uitho-komorebi-retrain`。ロールに権限を1つ足す |

!!! mydiagram "今回作るアーキテクチャ"

    08章の最初のレッスンで描いた自分の構成図（`aws/08-ml/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の下の「SageMaker Pipelines」（見張って学び直す流れ）です
    - どの値がどこまで悪くなったら学び直すかを、図の矢印に書きこもう

## 案件の場面

!!! case "1月が終わって"

    **木下さん（代表）：** 1月は、全体ではよく当たっていました。でも、S03の店長から「毎日少しずつ余る」と言われています。
    **先輩 真壁さん：** 01で決めた学び直しの条件は「直近7日のWAPEが、ベースラインより悪くなったら」だったよね。1月の記録で、その条件が一度でも満たされたか、見てみよう。それと、店ごとにどっちへ外れているかも。
    **あなた：** 見張るスクリプトを書いて、気づいたら学び直す流れを、パイプラインにします。

## まずイメージをつかもう

!!! analogy "例えると"

    見張りは、**体重計と、毎週の通知**です。

    - 平均だけ見ると「家族みんな、だいたい同じ」でも、1人だけ毎週少しずつ増えていることがある（店ごとの偏り）
    - 1回だけ増えたのは、たまたまかもしれない。2週続けて同じ向きなら、生活が変わった合図（S03の近くの競合店）
    - パイプラインは、**決まった手順の健康診断**。測る→基準と比べる→基準を満たしたときだけ記録する、を毎回同じ順で行う

    **例えが合わないところ：** 体重は本人が気をつければ戻りますが、モデルは自分では直りません。新しいデータで学び直す必要があります。

```mermaid
flowchart LR
  L["予測の記録<br>predictions_2026_01.csv"] --> MO["monitor.py<br>週ごと・店ごと"]
  A["実際の数<br>new_2026_01.csv"] --> MO
  MO -->|"S03が2週続けて+5%超"| T["パイプラインを動かす"]
  subgraph P["SageMaker Pipelines：uitho-komorebi-retrain"]
    TR["Train<br>処理ジョブ"] --> CQ{"CheckQuality<br>WAPE≦16.8 かつ<br>ベースライン未満"}
    CQ -->|合格| RG["Register<br>承認待ちで登録"]
    CQ -->|不合格| FL["TooWeak<br>失敗にする"]
  end
  T --> TR
  RG --> H["人が確かめて承認<br>→ 03のdeploy.sh"]
```

## 仕組みを知ろう

### 1. 何を見張るか

01では、学び直しの条件を「直近7日のWAPEが、ベースラインより悪くなったら」と決めました。1月の記録で週ごとに見ると、次のとおりでした。

| 週 | 期間 | モデル | ベースライン |
|---|---|---|---|
| 1 | 1月1日〜7日 | 15.4 | 20.3 |
| 2 | 1月8日〜14日 | 15.3 | 29.1 |
| 3 | 1月15日〜21日 | 15.1 | 24.9 |
| 4 | 1月22日〜28日 | 13.7 | 20.6 |

01の条件は、一度も満たされません。ところが、店ごとの**偏り**（予測の合計÷実際の合計−1）を見ると、S03だけが1〜3週目に+12.9%、+9.4%、+10.4%と、毎週多めに出していました。WAPEは、多めと少なめの外れを同じように数えるので、向きの偏りが見えにくいのです。多めの予測は、そのまま作りすぎ（廃棄）になります。

そこで、見張る条件を2つにします。

1. 週ごとに、モデルのWAPEがベースラインより悪くないか（01の条件）
2. 店ごとの偏りが、同じ向きに±5%を超えて**2週続いて**いないか（1週だけなら、たまたまのこともある）

7日そろわない最後の週は、判断に使いません。

### 2. パイプラインの定義

SageMaker Pipelinesは、手順（ステップ）をJSONで定義します。ステップの`Arguments`は、そのAPI（たとえば`CreateProcessingJob`）に渡す中身とほぼ同じです。02の`run.sh`で書いた内容を、そのまま使えます。

| ステップ | 種類 | すること |
|---|---|---|
| `Train` | `Processing` | 02と同じイメージで学習・評価。`evaluation.json`を**プロパティファイル**として登録する |
| `CheckQuality` | `Condition` | `evaluation.json`の`wape_model`を読み（`Std:JsonGet`）、合格の線とベースラインと比べる |
| `Register` | `RegisterModel` | 合格なら、承認待ちで新しい版を登録する |
| `TooWeak` | `Fail` | 不合格なら、WAPEを書いたメッセージで失敗にする |

値は決め打ちにせず、**パラメータ**にします（`Cutoff`・`MaxWape`・`DataUri`）。出力の場所には、実行ごとに違うID（`Execution.PipelineExecutionId`）を入れて、前の実行の結果を上書きしないようにします。

### 3. パイプラインの権限

パイプラインが各ステップのAPIを呼ぶときは、`create-pipeline`で渡したロールを使います。02のロールに、次を足します。

- 処理ジョブを作る・見る・止める
- このグループに版を登録する。登録のステップは、グループがあっても`CreateModelPackageGroup`を呼ぶので、それも許す
- 処理ジョブに、このロール自身を渡す（`iam:PassRole`。渡す先はSageMakerだけ）

!!! warning "足した権限は、すぐには効かなかった"

    権限を足した直後にパイプラインを動かすと、`iam:PassRole`がないと言われて失敗しました。20秒ほど待って動かし直すと、成功しました。IAMの変更は、行き渡るまで少し時間がかかります。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| ★ドリフト | 時間がたつにつれ、データや当てたい数の性質が変わり、モデルが合わなくなること |
| ☆偏り（バイアス） | 予測が、いつも同じ向き（多め・少なめ）に外れること |
| ☆SageMaker Pipelines | 学習・評価・登録などの手順を、JSONの定義で1本の流れにする仕組み |
| ☆プロパティファイル | ステップが出したJSONのファイル。あとのステップで、中の値を読んで判断に使える |

!!! question "考えてみよう　`CA01-ML-004-Q1`"

    1月のS03は、WAPEではベースラインに勝っていました（モデル18.6%、ベースライン21.9%）。それでも、偏りの条件で知らせます。

    - WAPEで勝っているのに知らせるのは、なぜですか。お店の損で説明してください。
    - 「±5%を2週続けて」の5%と2週を、小さくしすぎると、大きくしすぎると、それぞれ何が困りますか。

## 自分で書いてみよう　`CA01-ML-004-H1`

**作るファイル：** `aws/08-ml/04-pipeline/monitor.py`

<!-- design:aws/08-ml/04-pipeline/monitor.py -->
**`monitor.py`の設計**（標準ライブラリだけで書く）

1. `wape(actual, predicted)`：誤差の絶対値の合計÷実際の合計×100（小数1桁）。実際の合計が0なら`None`。
2. `bias(actual, predicted)`：（予測の合計−実際の合計）÷実際の合計×100（小数1桁）。
3. `join(予測の記録, 実際)`：日付・店・商品でつなぐ。休みの日（その店の全商品の実際が0）は除く。
4. `report(予測の記録, 実際, 始まりの日)`：始まりの日から7日ずつに分け、7日そろった週だけで、次を返す。
    - `weeks`：週ごとの`week`・`from`・`to`・`wape_model`・`wape_baseline`・`bias_by_store`
    - `alerts`：知らせることの一覧。`kind`が`worse_than_baseline`（`week`付き）と`store_bias`の2種類
    - `store_bias`には、`store`・`weeks`・`bias`（週ごとの偏りの一覧）を入れる
    - `store_bias`は、同じ向きに±5%超が2週続いた店で、店ごとに最初の1回だけ出す
    - `retrain`：知らせることが1つでもあれば`True`
5. `python monitor.py 予測の記録.csv 実際.csv`で、結果をJSONで出す。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-ML-004-H1
```

動かしてみます。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/08-ml/04-pipeline
python monitor.py ../data/predictions_2026_01.csv ../data/new_2026_01.csv
```

この教材で動かしたときは、知らせることは次の1つでした。

```text
"alerts": [{"kind": "store_bias", "store": "S03", "weeks": [1, 2], "bias": [12.9, 9.4]}]
```

2週目の終わり（1月14日）に、S03の偏りに気づけます。S02も3週目に+7.7%でしたが、4週目は−8.9%と向きが逆なので、知らせません。

## 自分で書いてみよう　`CA01-ML-004-H2`

**作るファイル：** `aws/08-ml/04-pipeline/pipeline.json`・`run.sh`

<!-- design:aws/08-ml/04-pipeline/pipeline.json -->
**`pipeline.json`の設計**

1. `Version`は`2020-12-01`。パラメータは`DataUri`（文字列）・`Cutoff`（文字列、既定`2026-01-03`）・`MaxWape`（数、既定16.8）。
2. `Train`（`Processing`）：02の処理ジョブと同じ中身。`ContainerArguments`は`["train", "--cutoff", {"Get": "Parameters.Cutoff"}]`。入力は`{"Get": "Parameters.DataUri"}`。出力の場所は`Std:Join`で`s3://BUCKET/pipeline/実行のID/model`などにする。`PropertyFiles`で`evaluation.json`を`Evaluation`として登録する。
3. `CheckQuality`（`Condition`）：`wape_model`が`MaxWape`以下、かつ`wape_baseline`より小さい。
4. `IfSteps`に`Register`（`RegisterModel`）：承認待ち。モデルの場所は、`Train`の出力`model`の場所に`model.tar.gz`をつなげたもの。評価の結果も付ける。
5. `ElseSteps`に`TooWeak`（`Fail`）：WAPEとベースラインを入れたメッセージ。
6. バケット・ロール・イメージは、`BUCKET`・`ROLE_ARN`・`IMAGE_URI`と書いておき、`run.sh`で置き換える（アカウントIDをファイルに書かない）。
<!-- /design -->

<!-- design:aws/08-ml/04-pipeline/run.sh -->
**`run.sh`の設計**

1. 02のロールに、パイプラインの権限を足す（処理ジョブ・このグループへの登録・自分自身を渡す）。
2. 売上のデータに1月の実際の数を足し（見出しは1回だけ）、S3に上げる。
3. `pipeline.json`の置き換えをして、パイプラインを作る（あれば定義を更新する）。
4. `Cutoff`を`2026-01-03`にして動かし、終わるまで待つ。ステップごとの結果、`evaluation.json`、Model Registryの版を出す。
5. 合格の線を引数で変えられるようにする（不合格の流れも試すため）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-ML-004-H2
```

## 試してみよう

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/08-ml/04-pipeline
export BUCKET=uitho-komorebi-自分で決めた6文字
export TAG=Docker形式で上げたタグ
bash run.sh          # 合格の線 16.8
bash run.sh 10       # わざと届かない線にして、失敗の流れを確かめる
```

コンソールの「SageMaker AI」→「パイプライン」で、ステップのつながりと結果を図で見られます。

### 確かめる

この教材で動かしたときの結果です。

| 実行 | 結果 | かかった時間 |
|---|---|---|
| 合格の線16.8 | `Train`→`CheckQuality`→`Register`が成功。版が承認待ちで増えた | 164秒 |
| 合格の線10 | `TooWeak`で失敗。「合格の線に届かない。WAPE 14.1 / ベースライン 22.6」 | 165秒 |

1月の実際の数を足して学び直したモデルは、1月4日〜31日で14.1%（ベースライン22.6%）でした。

学び直しで、S03の偏りが直るかも確かめました。1月15日〜28日（どのモデルも学習に使っていない2週間）で比べています。

| 学習に使ったデータ | WAPE | S03の偏り |
|---|---|---|
| 12月31日まで（いまのモデル） | 14.4 | +6.0% |
| 1月3日まで | 14.4 | +4.8% |
| 1月14日まで（S03を知らせた日） | **14.0** | **+0.6%** |

知らせた日までのデータで学び直すと、S03の偏りはほぼなくなりました。

## 自分で書いてみよう　`CA01-ML-004-H3`

**作るファイル：** `aws/08-ml/04-pipeline/results.yml`

<!-- design:aws/08-ml/04-pipeline/results.yml -->
**`results.yml`の設計**

1. `monitor`：01の条件が1月に満たされた回数（`baseline_rule_fired`）と、偏りで知らせた店（`bias_alerts`、店と週）。
2. `pipeline`：合格のときと不合格のときの、`status`と`seconds`（`passed`・`failed`）。
3. `retrain_effect`：1月15日〜28日のS03の偏り（`before`・`after`）と、そのときの学習の最後の日（`trained_until`）。
4. `new_rule`：これからの見張りの条件（2つ以上）。
5. `approval`：学び直した版を承認する前に、人が確かめること（1つ以上）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-ML-004-H3
```

!!! question "考えてみよう　`CA01-ML-004-Q2`"

    パイプラインは、合格すると版を**承認待ち**で登録します。承認は人がします。

    - 合格したら自動で承認し、03のエンドポイントまで切り替える案もあります。良いところと、困るところは何ですか。
    - このパイプラインを、毎週月曜と、`monitor.py`が知らせたときに動かすには、何を足しますか（ヒント：EventBridgeのスケジュール、処理ジョブで`monitor.py`を動かす）。

## Claudeと答え合わせしよう

```text
CA01-ML-004-H3
results.yml を見て、この見張りと学び直しの仕組みで、本番を任せてよいか一緒に考えてください。
```

!!! essential "ここが大事"

    - 全体のWAPEだけでなく、店ごとの偏りを、週ごとに見張る。同じ向きに続く外れは、損に直結する
    - 学び直しは、学習→評価→合格なら登録、をパイプラインにして、毎回同じ手順で行う
    - 合格の線は、パラメータにして変えられるようにする。登録は承認待ちで、人が確かめてから使う

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `Train`が`iam:PassRole`で失敗 | ロールに、自分自身を渡す権限があるか。足した直後なら、少し待って動かし直す |
| `Register`が`CreateModelPackageGroup`で失敗 | グループへの`CreateModelPackageGroup`と`DescribeModelPackageGroup`を許したか |
| `create-pipeline`で定義が正しくないと言われる | `Get`・`Std:Join`・`Std:JsonGet`の書き方。`python -m json.tool pipeline.json`でJSONとして読めるか |
| `CheckQuality`の値が読めない | `PropertyFiles`の`OutputName`が、処理ジョブの出力の名前（`evaluation`）と同じか |
| `monitor.py`の週の数が違う | 7日そろわない週を除いたか。始まりの日は`2026-01-01`か |

## 片付け

8章をここで終えるなら、02〜04で作ったものをすべて消します。

```bash
aws sagemaker delete-pipeline --pipeline-name uitho-komorebi-retrain
aws iam delete-role-policy --role-name uitho-komorebi-sagemaker --policy-name uitho-komorebi-pipeline
# 03のエンドポイント・設定・モデルを消してから（03の「片付け」）
BUCKET=uitho-komorebi-自分で決めた6文字 bash ../../../../2-materials/answers/aws/ml/CA01-ML-002/teardown.sh
```

!!! next "次の章"

    9章では、生成AIを使います。「ほしぞら会計事務所」の社内規程に答えるQ&Aを、Amazon Bedrockで作ります。答えの根拠を示すこと、答えてはいけない話題、個人情報の扱いを、要件から考えます。
