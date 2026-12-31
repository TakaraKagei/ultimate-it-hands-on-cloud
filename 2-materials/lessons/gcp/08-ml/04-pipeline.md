---
id: CG01-ML-004
title: モデルを見張り、学び直す：店ごとの偏りを見つけ、Vertex AI Pipelinesで回す
level: クラウド
area: 機械学習
required: true
time_min: 180
cost: 1回約15円（実行の手数料$0.03と、学習のe2-standard-4などの数分。待ち時間には料金がかからない）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Introduction to Vertex AI Pipelines"
    url: "https://cloud.google.com/vertex-ai/docs/pipelines/introduction"
  - title: "Build a pipeline（Vertex AI Pipelines）"
    url: "https://cloud.google.com/vertex-ai/docs/pipelines/build-pipeline"
  - title: "Configure a service account for Vertex AI Pipelines"
    url: "https://cloud.google.com/vertex-ai/docs/pipelines/configure-project"
  - title: "Kubeflow Pipelines：Control flow"
    url: "https://www.kubeflow.org/docs/components/pipelines/user-guides/core-functions/control-flow/"
  - title: "Vertex AI pricing（Pipelines）"
    url: "https://cloud.google.com/vertex-ai/pricing"
---

# モデルを見張り、学び直す：店ごとの偏りを見つけ、Vertex AI Pipelinesで回す

## このページでできるようになること

- 予測の記録と実際の数から、週ごと・店ごとにモデルを見張るスクリプトを書ける
- 全体の数字では見えない「いつも同じ向きに外れる店」を見つけられる
- 「学習→評価→合格なら登録、届かなければ失敗」を、Kubeflow Pipelines（KFP）で書き、Vertex AI Pipelinesで動かせる
- パイプライン専用のサービスアカウントに、必要な権限だけを付けられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/08-ml/data/predictions_2026_01.csv` | 最初からある（1月に毎日出した予測と、ベースラインの記録） |
| `gcp/08-ml/data/new_2026_01.csv` | 最初からある（1月の実際の数） |
| `gcp/08-ml/04-pipeline/monitor.py` | 自分で作る（`CG01-ML-004-H1`） |
| `gcp/08-ml/04-pipeline/pipeline.py` | 自分で作る（`CG01-ML-004-H2`） |
| `gcp/08-ml/04-pipeline/run.sh`・`requirements-pipeline.txt` | 自分で作る（`CG01-ML-004-H2`） |
| `gcp/08-ml/04-pipeline/results.yml` | 自分で作る（`CG01-ML-004-H3`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 1回約15円。実行ごとの手数料$0.03と、部品が使った機械（学習のe2-standard-4など）の数分の料金 |
| かかる時間 | 書くのに約2時間半。パイプラインは1回15〜40分（機械の準備を待つ時間が大きい） |
| 前提 | 03のバケット・学習のイメージ・Model Registryのモデルがある |
| 必要なもの | 手元に、KFPを入れる仮想環境（`python3 -m venv .venv-kfp`）。KFPは`requirements-pipeline.txt`で版を決めて入れる |
| 作るもの | パイプライン専用のサービスアカウント`uitho-komorebi-pipeline`。パイプラインの実行の記録 |

!!! mydiagram "今回作るアーキテクチャ"

    08章の最初のレッスンで描いた自分の構成図（`gcp/08-ml/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の下の「Vertex AI Pipelines」（見張って学び直す流れ）です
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
  subgraph P["Vertex AI Pipelines：uitho-komorebi-retrain"]
    TR["train<br>03のイメージ"] --> EV["evaluate<br>metrics.jsonを読む"]
    EV -->|"passed"| RG["register<br>新しい版（既定にしない）"]
    EV -->|"failed"| FL["too-weak<br>失敗にする"]
  end
  T --> TR
  RG --> H["人が確かめて<br>既定の版を切り替える"]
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

### 2. KFPでパイプラインを書く

Vertex AI Pipelinesは、Kubeflow Pipelines（KFP）で書いたパイプラインを動かします。Pythonで部品（コンポーネント）とつなぎ方を書き、**コンパイル**してYAMLにし、それをVertex AIに渡します。

| 部品 | 種類 | すること |
|---|---|---|
| `train` | コンテナの部品（`@dsl.container_component`） | 03の学習のイメージで`train.py`を動かす。モデルと`metrics.json`を、パイプラインが用意した場所（`Output[Model]`）に書く |
| `evaluate` | Pythonの部品（`@dsl.component`） | `metrics.json`を読み、合格（`max_wape`以下、かつベースラインより小さい）かを返す |
| `register` | Pythonの部品 | 合格なら、同じモデルの新しい版として登録する。既定の版にはしない |
| `too_weak` | コンテナの部品 | 届かなければ、メッセージを出して失敗にする |

つなぎ方は、`with dsl.If(...)`と`with dsl.Else()`で書きます。部品の中で入れるパッケージ（`packages_to_install`）も、`==`で版を固定します。

### 3. パイプライン専用のサービスアカウント

パイプラインの部品は、ジョブを作るときに指定したサービスアカウントで動きます。何も指定しないと、プロジェクトの既定のサービスアカウントで動き、必要より広い権限を持つことがあります。専用のサービスアカウントを作り、次だけを付けます。

| 付けるもの | 付ける場所 | 理由 |
|---|---|---|
| Vertex AI ユーザー（`roles/aiplatform.user`） | プロジェクト | 部品のジョブを動かす・モデルを登録する |
| Storage オブジェクト ユーザー | 03のバケットだけ | データを読み、モデルと記録を書く |
| Storage 以前のバケット読み取り | 03のバケットだけ | バケットの中の一覧を見る |
| Artifact Registry 読み取り | 03のリポジトリだけ | 学習のイメージを取ってくる |

!!! warning "付けた直後は、権限が効いていなかった"

    権限を付けた直後にパイプラインを動かすと、`Permission 'aiplatform.metadataStores.get' denied`と言われ、30秒で失敗しました。1分待って動かし直すと、始まりました。IAMの変更は、行き渡るまで少し時間がかかります。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| ★ドリフト | 時間がたつにつれ、データや当てたい数の性質が変わり、モデルが合わなくなること |
| ☆偏り（バイアス） | 予測が、いつも同じ向き（多め・少なめ）に外れること |
| ☆Vertex AI Pipelines | KFPで書いたパイプラインを、Google Cloudの上で動かす仕組み。部品ごとにジョブを動かす |
| ☆コンポーネント | パイプラインの部品。コンテナかPythonの関数で書き、入力と出力を持つ |

!!! question "考えてみよう　`CG01-ML-004-Q1`"

    1月のS03は、WAPEではベースラインに勝っていました（モデル18.6%、ベースライン21.9%）。それでも、偏りの条件で知らせます。

    - WAPEで勝っているのに知らせるのは、なぜですか。お店の損で説明してください。
    - 「±5%を2週続けて」の5%と2週を、小さくしすぎると、大きくしすぎると、それぞれ何が困りますか。

## 自分で書いてみよう　`CG01-ML-004-H1`

**作るファイル：** `gcp/08-ml/04-pipeline/monitor.py`

<!-- design:gcp/08-ml/04-pipeline/monitor.py -->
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
python check.py CG01-ML-004-H1
```

動かしてみます。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/08-ml/04-pipeline
python monitor.py ../data/predictions_2026_01.csv ../data/new_2026_01.csv
```

この教材で動かしたときは、知らせることは次の1つでした。

```text
"alerts": [{"kind": "store_bias", "store": "S03", "weeks": [1, 2], "bias": [12.9, 9.4]}]
```

2週目の終わり（1月14日）に、S03の偏りに気づけます。S02も3週目に+7.7%でしたが、4週目は−8.9%と向きが逆なので、知らせません。

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`pipeline.py`に、学習・評価・登録を順に動かすVertex AI Pipelinesのパイプラインを、KFPで書きます。

- `train`：03で作った学習のイメージを、そのまま動かす
- `evaluate`：学習したモデルの成績を読み、合格かどうかと、2つのWAPEを返す
- `register`：合格したときだけ、モデルをModel Registryに新しい版として登録する

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 関数を、パイプラインの部品にする | `evaluate`と`register` |
| 2 | いくつも返す・結果で分ける | `evaluate`が`passed`などを返し、合格のときだけ`register`を動かす |
| 3 | コンテナをそのまま動かす部品 | `train` |

`pipeline.py`は、**KFP**（Kubeflow Pipelines）というライブラリで書きます。書く前に、KFPの書き方を、小さなファイルで試します。KFPは、`requirements-pipeline.txt`（H2で作るファイル。中身は、版を決めた1行）で版を決めて、別の仮想環境に入れます（「試してみよう」と同じ手順です）。

```bash title="一般形"
python3 -m venv フォルダ                     # 仮想環境を、そのフォルダに作る
フォルダ/bin/pip install -r ファイル           # その仮想環境に入れる（有効にしなくても使える）
フォルダ/bin/python ファイル.py                # その仮想環境の Python で動かす
```

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/gcp/08-ml/04-pipeline
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/08-ml/04-pipeline
echo "kfp==2.18.3" > requirements-pipeline.txt
python3 -m venv .venv-kfp && .venv-kfp/bin/pip install -r requirements-pipeline.txt
```

KFPの部品は、関数の**ソースコード**を読んで作られます。対話モードで打った関数にはソースのファイルがないので、ここでは、小さなファイルを作って動かします。

### 1. 関数を、パイプラインの部品にする

**目的：** `evaluate`と`register`は、ふつうのPythonの関数として書き、パイプラインの部品にします。部品はクラウドの別々のコンテナで動くので、守ることがあります。

ふつうの関数に`@dsl.component`（デコレーター。初級・中級で使いました）を付けると、**部品**（コンポーネント）になります。部品は、手元では動かず、クラウドのコンテナの中で、1つずつ別々に動きます。そのため、次の3つを守ります。

- 引数と返す値に、**型**（`str`・`float`など）を書く。部品の間で値を渡すために使われます
- `import`は、関数の**中**に書く。関数の中身だけが、コンテナに送られるからです
- `base_image`で、動かすコンテナのイメージを決める

部品は、`@dsl.pipeline`を付けた関数の中で呼んで、つなぎます。部品を呼ぶと、計算の結果ではなく、**タスク**（あとで動く1つの作業）が返ります。`タスク.output`（返す値が1つのとき）を次の部品の引数に渡すと、「前の結果を使う」というつながりになります。部品を呼ぶときは、引数をすべて`名前=値`で渡します。

`タスク.set_cpu_limit("4")`・`.set_memory_limit("16G")`は、その作業に使うCPUとメモリの上限です（どちらもタスク自身を返すので、続けて書けます）。`compiler.Compiler().compile(パイプライン, "ファイル名")`で、クラウドに渡すYAMLのファイルにします（**コンパイル**）。

```python title="try_kfp.py"
from kfp import compiler, dsl


@dsl.component(base_image="python:3.10-slim")
def add(a: float, b: float) -> float:
    return a + b


@dsl.pipeline(name="uitho-try")
def try_pipeline(x: float = 1.0):
    t1 = add(a=x, b=2.0).set_cpu_limit("1").set_memory_limit("1G")
    add(a=t1.output, b=10.0)


print(type(add).__name__)
compiler.Compiler().compile(try_pipeline, "try.yaml")
```

```bash
.venv-kfp/bin/python try_kfp.py
grep -n -A1 "dependentTasks" try.yaml
grep -n "resourceCpuLimit\|resourceMemoryLimit" try.yaml
```

```text
PythonComponent
117:        dependentTasks:
118-        - add
63:          resourceCpuLimit: '1'
64:          resourceMemoryLimit: 1G
```

`add`は、関数ではなく部品（`PythonComponent`）になりました。2つ目の作業（YAMLの中の名前は`add-2`）は、1つ目（`add`）の結果を使うので、`dependentTasks`（先に終わっている作業）に`add`が入りました。YAMLの中には、`add`の関数のソースもそのまま入っています。

### 2. いくつも返す・結果で分ける

**目的：** `evaluate`は、合格かどうかと2つのWAPEを、名前を付けて返します。パイプラインは、`passed`を見て、合格のときだけ`register`へ進みます。

部品が値をいくつも返すときは、返す値の型に`NamedTuple("名前", [("値の名前", 型), …])`（`typing`の、名前の付いたタプル）を書きます。受け取る側は`タスク.outputs["値の名前"]`で取り出します。

`with dsl.If(条件, name=…):`の中の部品は、条件に合うときだけ動き、`with dsl.Else(name=…):`の中は、合わないときに動きます。Pythonの`if`と違い、**クラウドで動いたときに決まる値**で分けられます。

```python title="try_kfp2.py"
from typing import NamedTuple

from kfp import compiler, dsl


@dsl.component(base_image="python:3.10-slim")
def judge(score: float) -> NamedTuple("Result", [("passed", str), ("score", float)]):
    return ("true" if score <= 16.8 else "false", score)


@dsl.component(base_image="python:3.10-slim")
def report(message: str):
    print(message)


@dsl.pipeline(name="uitho-try2")
def try2(score: float = 15.0):
    j = judge(score=score)
    with dsl.If(j.outputs["passed"] == "true", name="passed"):
        report(message="合格")
    with dsl.Else(name="failed"):
        report(message="不合格")


compiler.Compiler().compile(try2, "try2.yaml")
```

```bash
.venv-kfp/bin/python try_kfp2.py
grep -n "name: passed\|name: failed\|condition: " try2.yaml
```

```text
55:            name: passed
57:            condition: inputs.parameter_values['pipelinechannel--judge-passed'] ==
67:            name: failed
69:            condition: '!(inputs.parameter_values[''pipelinechannel--judge-passed'']
```

`passed`と`failed`の2つの分かれ道ができ、`failed`の条件は、`passed`の条件の否定（`!`）になりました。

### 3. コンテナをそのまま動かす部品

**目的：** 学習のイメージは、03で作ってあります。`train`は、Pythonの関数を書かずに、そのイメージのコマンドを動かす部品にします。

`@dsl.container_component`を付けた関数は、`dsl.ContainerSpec(image=…, command=[…], args=[…])`を返します。Pythonの関数の代わりに、決めたイメージで、決めたコマンドを動かす部品です（03で作った学習のイメージを、そのまま使えます）。

引数に`model: dsl.Output[dsl.Model]`と書くと、パイプラインがモデルを書く場所を用意し、`model.path`でその場所をコマンドに渡せます。受け取る側の部品では`dsl.Input[dsl.Model]`と書き、`model.path`（コンテナの中の場所）や`model.uri`（Cloud Storageの場所）で読みます。

試し終わったら、`rm try_kfp.py try_kfp2.py try.yaml try2.yaml`で消します。

## 自分で書いてみよう　`CG01-ML-004-H2`

**作るファイル：** `gcp/08-ml/04-pipeline/pipeline.py`・`run.sh`・`requirements-pipeline.txt`

<!-- design:gcp/08-ml/04-pipeline/pipeline.py -->
**`pipeline.py`の設計**

1. コマンドラインの最初の引数で、学習のイメージの名前を受け取る。
2. `train`（`@dsl.container_component`）：03のイメージで`train.py`を動かす（`--data`・`--cutoff`・`--model-dir`に出力の場所）。出力は`dsl.Output[dsl.Model]`。
3. `evaluate`（`@dsl.component`、`python:3.10-slim`）：モデルの場所の`metrics.json`を読み、合否と2つのWAPEを返す。名前は`passed`（`"true"`か`"false"`）・`wape_model`・`wape_baseline`。
4. `register`（`@dsl.component`）：`google-cloud-aiplatform`を`==`で版を決めて入れる。同じ名前のモデルがあれば`parent_model`にして、新しい版として登録する。`is_default_version=False`、別名は`pending-review`。
5. `too_weak`（`@dsl.container_component`）：メッセージを出して`exit 1`する。
6. `@dsl.pipeline`：引数は`project`・`data`・`cutoff`（既定`2026-01-03`）・`max_wape`（既定16.8）など。`train`→`evaluate`→`dsl.If(passed == "true")`なら`register`、`dsl.Else()`なら`too_weak`。学習の部品には、CPU 4・メモリ16GBを指定する。
7. `python pipeline.py イメージ`で、`pipeline.yaml`にコンパイルする。
<!-- /design -->

<!-- design:gcp/08-ml/04-pipeline/run.sh -->
**`run.sh`の設計**

1. パイプライン専用のサービスアカウントを作り、上の表の権限だけを付ける。
2. 売上のデータに1月の実際の数を足し（見出しは1回だけ）、Cloud Storageに上げる。
3. `pipeline.py`をコンパイルし、`pipeline.yaml`をJSONにして、REST APIでパイプラインのジョブを作る。サービスアカウント・出力の場所（`gs://バケット/pipeline-root`）・引数を渡す。
4. 終わるまで待ち、部品ごとの結果と、Model Registryの版を出す。
5. 合格の線を引数で変えられるようにする（不合格の流れも試すため）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-ML-004-H2
```

## 試してみよう

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/08-ml/04-pipeline
python3 -m venv .venv-kfp && .venv-kfp/bin/pip install -r requirements-pipeline.txt
export PROJECT_ID=自分のプロジェクトID
export BUCKET=uitho-komorebi-自分で決めた6文字
export TAG=03で作った学習のイメージのタグ
bash run.sh          # 合格の線 16.8
bash run.sh 10       # わざと届かない線にして、失敗の流れを確かめる
```

コンソールの「Vertex AI」→「パイプライン」で、部品のつながりと、どこまで進んだかを図で見られます。

### 確かめる

この教材で動かしたときの結果です。

| 実行 | 結果 | かかった時間 |
|---|---|---|
| 合格の線16.8 | `train`→`evaluate`→`register`が成功。版が増えた（既定の版は変わらない） | 30分。`train`が24分（Vertex AIの内部エラーで1回やり直した）、`evaluate`が1分、`register`が4分半（パッケージを入れる時間を含む） |
| 合格の線10 | `too-weak`で失敗 | 1分。`train`は「SKIPPED」になった（下の注意） |

!!! warning "同じ入力なら、部品は動かずに前の結果を使い回す"

    2回目の実行では、`train`が「SKIPPED」になり、1回目のモデルがそのまま使われました。KFPの**キャッシュ**です。部品のイメージと入力（ここでは`data`のパスの文字列と`cutoff`）が同じなら、前の結果を使います。

    困るのは、**同じパスのファイルを上書きしたとき**です。中身が変わっても、パスの文字列が同じなら、古いモデルが使われます。このレッスンでは、データを`data-2026-01/`のように月ごとの場所に置き、パスで区別しています。必ず学習し直したいときは、ジョブを作るときに`enable_caching`を切る方法もあります。

    答えの`run.sh`を3回目に動かしたときは、`train`・`evaluate`・`register`のすべてが「SKIPPED」になり、42秒で終わりました。登録も飛ばされたので、版は増えていません。

学習の部品が、1回目に「内部エラー」で失敗しました。Vertex AIが自動でやり直し、2回目に成功しています。こうした一時的な失敗もあるので、パイプラインの結果は、成功・失敗を毎回確かめて知らせるようにします。

1月の実際の数を足して学び直したモデルは、1月4日〜31日で14.1%（ベースライン22.6%）でした。AWSの同じレッスンと同じ数字です。

学び直しで、S03の偏りが直るかも確かめました。1月15日〜28日（どのモデルも学習に使っていない2週間）で比べています。

| 学習に使ったデータ | WAPE | S03の偏り |
|---|---|---|
| 12月31日まで（いまのモデル） | 14.4 | +6.0% |
| 1月3日まで | 14.4 | +4.8% |
| 1月14日まで（S03を知らせた日） | **14.0** | **+0.6%** |

知らせた日までのデータで学び直すと、S03の偏りはほぼなくなりました。

## 自分で書いてみよう　`CG01-ML-004-H3`

**作るファイル：** `gcp/08-ml/04-pipeline/results.yml`

<!-- design:gcp/08-ml/04-pipeline/results.yml -->
**`results.yml`の設計**

1. `monitor`：01の条件が1月に満たされた回数（`baseline_rule_fired`）と、偏りで知らせた店（`bias_alerts`、店と週）。
2. `pipeline`：合格のときと不合格のときの、`status`（`SUCCEEDED`・`FAILED`）と`minutes`（`passed`・`failed`）。
3. `retrain_effect`：1月15日〜28日のS03の偏り（`before`・`after`）。学習に使った最後の日（`trained_until`）。
4. `new_rule`：これからの見張りの条件（2つ以上）。
5. `approval`：既定の版を切り替える前に、人が確かめること（1つ以上）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-ML-004-H3
```

!!! question "考えてみよう　`CG01-ML-004-Q2`"

    パイプラインは、合格すると新しい版を登録しますが、既定の版にはしません。既定の版は、人が確かめてから切り替えます。

    - 合格したら自動で既定の版にし、次の朝のバッチ予測から使う案もあります。良いところと、困るところは何ですか。
    - このパイプラインを、毎週月曜と、`monitor.py`が知らせたときに動かすには、何を足しますか（ヒント：パイプラインのスケジュール、Cloud Scheduler、Cloud Run jobs）。

## Claudeと答え合わせしよう

```text
CG01-ML-004-H3
results.yml を見て、この見張りと学び直しの仕組みで、本番を任せてよいか一緒に考えてください。
```

!!! essential "ここが大事"

    - 全体のWAPEだけでなく、店ごとの偏りを、週ごとに見張る。同じ向きに続く外れは、損に直結する
    - 学び直しは、学習→評価→合格なら登録、をパイプラインにして、毎回同じ手順で行う
    - パイプラインは専用のサービスアカウントで動かし、登録した版は人が確かめてから既定にする

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `Permission 'aiplatform.metadataStores.get' denied` | サービスアカウントに`roles/aiplatform.user`を付けたか。付けた直後なら、1分ほど待って動かし直す |
| `train`が「Waiting for job to be provisioned」のまま進まない | 機械の空き待ちのことがある。上限（クォータ）が足りているかも確かめる |
| `train`が`Permission denied`（イメージ） | サービスアカウントに、リポジトリの読み取りを付けたか |
| `register`がパッケージを入れるところで失敗 | `packages_to_install`の版が、PyPIにあるか |
| `pipeline.py`のコンパイルで`dsl.Else`がないと言われる | KFPの版が古い。`requirements-pipeline.txt`の版で入れたか |

## 片付け

8章をここで終えるなら、03・04で作ったものをすべて消します。

```bash
gcloud iam service-accounts delete uitho-komorebi-pipeline@$PROJECT_ID.iam.gserviceaccount.com --quiet
# 03の「片付け」（モデル・バケット・リポジトリ）
```

パイプラインの実行の記録は残りますが、料金はかかりません。

!!! next "次の章"

    9章では、生成AIを使います。「ほしぞら会計事務所」の社内規程に答えるQ&Aを、Vertex AIのGeminiとBigQueryのベクトル検索で作ります。答えの根拠を示すこと、答えてはいけない話題、個人情報の扱いを、要件から考えます。
