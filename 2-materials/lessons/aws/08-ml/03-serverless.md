---
id: CA01-ML-003
title: サーバーレス推論：押したときだけ動く窓口を作り、待ち時間と費用を測る
level: クラウド
area: 機械学習
required: true
time_min: 150
cost: 1円未満（呼んだ時間だけ。2GBで1秒$0.00004。置いているだけなら0円）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Deploy models with Amazon SageMaker Serverless Inference"
    url: "https://docs.aws.amazon.com/sagemaker/latest/dg/serverless-endpoints.html"
  - title: "Use your own inference code with hosting services"
    url: "https://docs.aws.amazon.com/sagemaker/latest/dg/your-algorithms-inference-code.html"
  - title: "Deploy models from the Model Registry"
    url: "https://docs.aws.amazon.com/sagemaker/latest/dg/model-registry-deploy.html"
  - title: "Amazon SageMaker AI pricing"
    url: "https://aws.amazon.com/sagemaker/ai/pricing/"
---

# サーバーレス推論：押したときだけ動く窓口を作り、待ち時間と費用を測る

## このページでできるようになること

- 推論のサーバーがSageMakerと交わす約束（`/ping`・`/invocations`・8080番）を説明できる
- 承認した版だけを、サーバーレス推論のエンドポイントに出せる
- しばらく呼ばれないあとの1回目の待ち時間（コールドスタート）を、本物で測れる
- 呼ばれる回数から、サーバーレス推論とリアルタイムのエンドポイントの費用を比べて選べる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/08-ml/02-sagemaker/image/serve.py` | 02からある（推論のサーバー） |
| `aws/08-ml/02-sagemaker/instances.jsonl` | 02で作った（呼ぶときの入力に使う） |
| `aws/08-ml/03-serverless/deploy.sh` | 自分で作る（`CA01-ML-003-H1`） |
| `aws/08-ml/03-serverless/measure.sh` | 自分で作る（`CA01-ML-003-H1`） |
| `aws/08-ml/03-serverless/results.yml` | 自分で作る（`CA01-ML-003-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 1円未満。サーバーレス推論は、呼んで処理した時間とメモリの大きさだけ（2GBで1秒$0.00004）。呼ばなければ0円 |
| かかる時間 | 書くのに約1時間半。エンドポイントができるまで約7分。コールドスタートを測るには、30分ほど呼ばずに待つ |
| 前提 | 02を終え、Model Registryに承認（Approved）した版がある |
| 作るもの | SageMakerのモデル・エンドポイントの設定・エンドポイント。確かめたら消す |

!!! mydiagram "今回作るアーキテクチャ"

    08章の最初のレッスンで描いた自分の構成図（`aws/08-ml/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の右上の「サーバーレス推論」です
    - 押してから返事までの時間と、1回の費用を、図の矢印に書きこもう

## 案件の場面

!!! case "店長が押したら、すぐ答えてほしい"

    **木下さん（代表）：** 毎朝の数は、02のバッチ予測で十分です。でも、昼に急に雨が降ったとき、店長が「明日の数を出し直す」を押したら、その店の分だけすぐ見たいんです。1日に数回、全部の店で合わせて20回くらいでしょうか。
    **先輩 真壁さん：** ずっと動くサーバーを置くと、使わない夜中にも料金がかかる。サーバーレス推論なら、呼ばれたときだけ動く。ただ、しばらく呼ばれないと、最初の1回が遅くなるはずだ。どれくらい遅いか、測ってから決めよう。

## まずイメージをつかもう

!!! analogy "例えると"

    サーバーレス推論は、**呼び鈴を押すと奥から出てくる店員**です。

    - お客さんがいないとき、店員は奥で休んでいる（料金がかからない）
    - 呼び鈴が鳴ると出てくるが、しばらく休んでいた後は、出てくるまでに時間がかかる（コールドスタート）
    - 続けてお客さんが来るあいだは、カウンターにいるのですぐ答える

    リアルタイムのエンドポイントは、**ずっとカウンターに立っている店員**です。すぐ答えますが、お客さんがいなくても給料（料金）がかかります。

    **例えが合わないところ：** 本物の店員は、お客さんが多ければ自分で判断して人を呼びます。サーバーレス推論は、同時に動く数の上限（`MaxConcurrency`）を超えると、断ります。

```mermaid
flowchart LR
  MR["Model Registry<br>承認した版"] --> MD["モデル<br>uitho-komorebi-v3"]
  MD --> CFG["エンドポイントの設定<br>サーバーレス 2GB・同時2"]
  CFG --> EP["エンドポイント<br>uitho-komorebi"]
  U["発注の画面<br>（店長が押す）"] -->|invoke-endpoint| EP
  EP -->|"POST /invocations"| C["コンテナ serve.py<br>/opt/ml/model/model.joblib"]
```

## 仕組みを知ろう

### 1. 推論のサーバーの約束

SageMakerは、推論のコンテナを`docker run イメージ serve`で起動します。モデル（`model.tar.gz`）は、展開して`/opt/ml/model/`に置きます。コンテナは8080番で待ち受け、次の2つに答えます。

| 呼ばれ方 | 答えること |
|---|---|
| `GET /ping` | 準備ができたら200。できるまでは、ほかのものを返す |
| `POST /invocations` | 本文（ここではJSON）を受け取り、予測を返す |

02の`serve.py`は、この約束どおりに書いてあります。`main.py`は、最初の引数が`serve`なら`serve.py`を動かします。学習・予測・推論が、同じイメージ・同じライブラリの版で動きます。

### 2. 承認した版だけを出す

`create-model`の`ModelPackageName`に、Model Registryの版を指定します。どのイメージ・どのモデルかは、版が覚えています。`deploy.sh`は、承認（Approved）した版のうち、いちばん新しいものを探して使います。承認していない版は、本番に出ません。

!!! warning "OCI形式のイメージは、推論で断られた"

    最初は、02で作った版（イメージはDocker 29でふつうに作ったもの）で`create-model`を呼び、次のように断られました。

    ```text
    Unsupported manifest media type application/vnd.oci.image.manifest.v1+json
    ```

    処理ジョブは同じイメージで動いたので、推論だけの制限でした。`oci-mediatypes=false`で作り直したイメージで、版を登録し直しました（02の「イメージの形式」）。使えない版は、Model Registryで「却下（Rejected）」にして、理由を残しました。

### 3. エンドポイントの設定は、作ったら変えない

エンドポイントの設定（どのモデルを、どのメモリで）は、作ったあと変えられません。版やメモリを変えるときは、新しい設定を作り、`update-endpoint`で切り替えます。切り替わるまでは、古い設定のまま答えます。

### 4. 費用の比べ方

| 出し方 | 料金の数え方（東京） | 1か月（20回／日、1回0.3秒） |
|---|---|---|
| サーバーレス推論（2GB） | 処理した時間 × $0.00004／秒 | 約$0.01 |
| リアルタイム（ml.m5.large、1台） | 置いている時間 × $0.149／時間 | 約$109 |

サーバーレス推論には、ほかに受け取り・返したデータの量の料金がかかりますが、この大きさならごくわずかです。月5,000円の予算に、リアルタイムのエンドポイントは入りません。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>サーバーレス推論 | 呼ばれたときだけ動くSageMakerのエンドポイント。処理した時間とメモリの分だけ料金がかかる |
| ★コールドスタート | しばらく呼ばれず休んでいたあと、最初の1回に、起動の時間がかかること |
| ☆エンドポイントの設定 | エンドポイントで、どのモデルを、どの大きさで動かすかの設定。作ったら変えられない |

!!! question "考えてみよう　`CA01-ML-003-Q1`"

    店長からは、「押したら3秒以内に出てほしい」と言われています。

    - 測ったコールドスタート（このページの「確かめる」）は、この要望を満たしていますか。
    - 満たさないとき、どんな手がありますか。費用も考えて、2つ以上挙げてください（ヒント：プロビジョニングされた同時実行、画面の作り方、呼び方）。

## 自分で書いてみよう　`CA01-ML-003-H1`

**作るファイル：** `aws/08-ml/03-serverless/deploy.sh`・`measure.sh`

<!-- design:aws/08-ml/03-serverless/deploy.sh -->
**`deploy.sh`の設計**

1. Model Registryのグループ`uitho-komorebi-demand`から、承認（Approved）した版のうち一番新しいものを探す。なければ止める。
2. その版を`ModelPackageName`にしたモデル`uitho-komorebi-v版`を作る（あれば作らない）。ロールは02のもの。
3. エンドポイントの設定を、版とメモリの大きさが分かる名前で作る。`ServerlessConfig`は、メモリ2048MB・同時に動く数2。
4. エンドポイント`uitho-komorebi`がなければ作る。あって設定が違えば`update-endpoint`で切り替える。同じなら何もしない。
5. 使えるようになるまで待つ。失敗したら、理由を出して止める。
<!-- /design -->

<!-- design:aws/08-ml/03-serverless/measure.sh -->
**`measure.sh`の設計**

1. 02の`instances.jsonl`の最初の15行（1日分：5店×3商品）を、`{"instances": [...]}`にする。
2. `aws sagemaker-runtime invoke-endpoint`で呼び、かかったミリ秒と答えの最初の部分を出す。
3. 回数を引数で受け取る（既定は1回）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-ML-003-H1
```

## 試してみよう

02で、`oci-mediatypes=false`で作ったイメージの版を承認しておきます。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/08-ml/03-serverless
bash deploy.sh
bash measure.sh 10
```

コールドスタートを測るには、15分・30分と呼ばずに置いてから、`bash measure.sh 2`を動かします。待っているあいだに、次の`H2`を書き始めましょう。

### 確かめる

この教材で測ったときの結果です。時間は、手元のAWS CLIの起動（約0.3〜0.4秒）を含みます。

| 呼び方 | かかった時間 |
|---|---|
| エンドポイントができた直後の1回目 | 1.3秒 |
| 続けて呼んだ2回目から10回 | 0.28〜0.31秒 |
| 15分呼ばなかったあとの1回目 | **6.3秒** |
| その直後の2回目 | 0.30秒 |
| 30分呼ばなかったあとの1回目 | **6.5秒** |
| その直後の2回目 | 0.29秒 |

エンドポイントを作り始めてから、使えるようになるまでは425秒でした。メモリの違う新しい設定に`update-endpoint`で切り替えたときは、95秒でした。

15分・30分のどちらも、1回目は6秒あまりかかりました。CloudWatchの`ModelSetupTime`（コンテナを起動し、モデルを読み込むまでの時間）は、約5.3秒でした。待ち時間の大半は、この準備です。

`ModelSetupTime`は、次のように見られます。単位はマイクロ秒です（5311830なら約5.3秒）。

```bash
aws cloudwatch get-metric-statistics --namespace AWS/SageMaker --metric-name ModelSetupTime \
  --dimensions Name=EndpointName,Value=uitho-komorebi Name=VariantName,Value=main \
  --start-time $(date -u -v-3H +%Y-%m-%dT%H:%M:%SZ) --end-time $(date -u +%Y-%m-%dT%H:%M:%SZ) \
  --period 300 --statistics Maximum --query 'Datapoints[].[Timestamp,Maximum]' --output text
```

Linuxでは、`date -u -v-3H`のかわりに`date -u -d '3 hours ago'`と書きます。

## 自分で書いてみよう　`CA01-ML-003-H2`

**作るファイル：** `aws/08-ml/03-serverless/results.yml`

<!-- design:aws/08-ml/03-serverless/results.yml -->
**`results.yml`の設計**

1. `endpoint`：`memory_mb`・`max_concurrency`・`create_sec`（作り始めてから使えるまでの秒数）。
2. `latency_ms`：`warm`（続けて呼んだとき）と、`cold_15min`・`cold_30min`（呼ばずに置いたあとの1回目）。
3. `cost_month_usd`：`serverless`と`realtime_m5_large`（1日20回、1回0.3秒として）。
4. `decision`：`use`（`serverless`か`realtime`）・`reason`・`meets_3_seconds`（3秒以内の要望を満たすか：true/false）・`next`（満たさないときの手）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-ML-003-H2
```

!!! question "考えてみよう　`CA01-ML-003-Q2`"

    `MaxConcurrency`を2にしました。アカウント全体で、サーバーレス推論の同時に動く数の上限は10でした。

    - 5店の店長が同時に「出し直す」を押したら、何が起きますか。
    - 2にした理由と、上げるときに気をつけることを説明してください。

## Claudeと答え合わせしよう

```text
CA01-ML-003-H2
results.yml を見て、店長の「3秒以内」の要望に、費用を抑えたままどう応えるか一緒に考えてください。
```

!!! essential "ここが大事"

    - 推論のコンテナは、`/ping`と`/invocations`の約束を守る。学習と同じイメージなら、版はずれない
    - 本番に出すのは、承認した版だけ。設定は作り直して切り替える
    - サーバーレス推論は、呼ばれないあいだ0円。そのかわり、コールドスタートを測ってから使う

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `Unsupported manifest media type ... oci` | イメージがOCI形式。02の`oci-mediatypes=false`で作り直し、版を登録し直す |
| エンドポイントが`Failed`で、`ping`に答えない | `serve.py`が8080番で待ち受けているか。`main.py`が`serve`を受け付けるか |
| `ModelError`で400が返る | 入力の形（`{"instances": [[10個の数], ...]}`）が合っているか |
| `ThrottlingException` | 同時に動く数の上限を超えた。`MaxConcurrency`と、アカウントの上限を見る |
| `承認した版がありません` | 02で`update-model-package --model-approval-status Approved`をしたか |

## 片付け

04を続けてやるなら、まだ消しません。エンドポイントは、置いているだけなら料金はかかりませんが、使わないなら消します。

```bash
aws sagemaker delete-endpoint --endpoint-name uitho-komorebi
aws sagemaker list-endpoint-configs --name-contains uitho-komorebi --query 'EndpointConfigs[].EndpointConfigName' --output text
aws sagemaker list-models --name-contains uitho-komorebi --query 'Models[].ModelName' --output text
```

表示された設定とモデルを、`delete-endpoint-config --endpoint-config-name 名前`と`delete-model --model-name 名前`で消します。

!!! next "次のレッスン"

    次は、モデルを見張り、学び直す仕組みを作ります。1月の実際の数で、店ごとの外れ方を調べ、SageMaker Pipelinesで「学習→評価→合格なら登録」を1本の流れにします。
