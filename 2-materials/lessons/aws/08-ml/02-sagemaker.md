---
id: CA01-ML-002
title: SageMakerで学習・登録・バッチ予測：上限を確かめ、1つのイメージで回す
level: クラウド
area: 機械学習
required: true
time_min: 180
cost: 1円未満（ml.t3.medium $0.065／時間 × 約1分半のジョブ2回。ほかはS3とECRの保存料金）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Data transformation workloads with SageMaker Processing"
    url: "https://docs.aws.amazon.com/sagemaker/latest/dg/processing-job.html"
  - title: "How Amazon SageMaker AI Runs Your Processing Container Image"
    url: "https://docs.aws.amazon.com/sagemaker/latest/dg/build-your-own-processing-container.html"
  - title: "Model Registration Deployment with Model Registry"
    url: "https://docs.aws.amazon.com/sagemaker/latest/dg/model-registry.html"
  - title: "Amazon SageMaker AI endpoints and quotas"
    url: "https://docs.aws.amazon.com/general/latest/gr/sagemaker.html"
  - title: "Amazon SageMaker AI pricing"
    url: "https://aws.amazon.com/sagemaker/ai/pricing/"
---

# SageMakerで学習・登録・バッチ予測：上限を確かめ、1つのイメージで回す

## このページでできるようになること

- 作る前に、使うインスタンスの**上限**（クォータ）を確かめ、上限に合わせて組み立て方を変えられる
- 学習・予測・推論のサーバーを、1つのコンテナイメージで動かし、版のずれを防げる
- SageMakerの処理ジョブで学習し、評価の結果と一緒にModel Registryへ登録できる
- 登録したモデルで7日分をまとめて予測し、1月の実際の数で確かめてから承認を決められる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/08-ml/data/sales_daily.csv` | 最初からある（2年分の売上） |
| `aws/08-ml/data/forecast_0101.csv` | 最初からある（1月1日〜7日の天気予報の代わり） |
| `aws/08-ml/data/new_2026_01.csv` | 最初からある（1月の実際の数。答え合わせに使う） |
| `aws/08-ml/02-sagemaker/image/` | 最初からある：`features.py`・`predict.py`・`serve.py`・`main.py`・`make_instances.py`・`compare.py` |
| `aws/08-ml/02-sagemaker/image/train.py` | 自分で作る（`CA01-ML-002-H1`） |
| `aws/08-ml/02-sagemaker/image/Dockerfile`・`requirements.txt` | 自分で作る（`CA01-ML-002-H1`） |
| `aws/08-ml/02-sagemaker/run.sh` | 自分で作る（`CA01-ML-002-H1`） |
| `aws/08-ml/02-sagemaker/results.yml` | 自分で作る（`CA01-ML-002-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 1円未満。処理ジョブ（ml.t3.medium、$0.065／時間）を約1分半ずつ2回。S3とECRは、置いた量だけ |
| かかる時間 | 書くのに約2時間。動かすのは1回あたり約7分 |
| 必要なもの | Docker（Colimaなど）。00章で入れたAWS CLI |
| 作るもの | S3のバケット・ECRのリポジトリ・IAMロール・Model Registryのグループ。03と04でも使うので、続けてやるなら残す |

!!! mydiagram "今回作るアーキテクチャ"

    08章の最初のレッスンで描いた自分の構成図（`aws/08-ml/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の左から中ほど（S3・ECR・処理ジョブ・Model Registry・バッチ変換）です
    - 図の「勝ったら登録」の矢印に、何と比べて勝ったら登録するかを書きこもう

## 案件の場面

!!! case "まず、使えるインスタンスを確かめる"

    **先輩 真壁さん：** 01で、学習ジョブとバッチ変換を、ml.m5.largeで動かす設計にしたよね。作る前に、このアカウントで本当に動かせるか、上限を見てみて。
    **あなた：** 見ました。ml.m5.largeは、学習ジョブもバッチ変換も、上限が**0台**です。処理ジョブのml.t3.mediumなら4台まで使えます。
    **先輩 真壁さん：** 新しいアカウントは、そういうことがよくある。引き上げの申請は無料だけど、通るまで数日かかることもある。今回は処理ジョブで学習と予測を回そう。設計を変えたことは、記録に残しておいてね。

## まずイメージをつかもう

!!! analogy "例えると"

    コンテナイメージは、<strong>道具を全部詰めた「出張用の工具箱」</strong>です。

    - 学習の現場（処理ジョブ）にも、予測の現場（処理ジョブ）にも、受付の窓口（03のエンドポイント）にも、同じ工具箱を持っていく
    - 現場ごとに工具をそろえ直すと、ドライバーの大きさが少し違う、ということが起きる（ライブラリの版のずれ）
    - 工具箱の中のどの道具を使うかは、最初の引数（`train`・`predict`・`serve`）で決める

    **例えが合わないところ：** 本物の工具箱は中身を入れ替えられますが、イメージは作ったら変えません。変えたいときは新しいタグで作り直します（ECRで上書きを禁止しているため）。

```mermaid
flowchart LR
  Q["上限を確かめる<br>Service Quotas"] --> I["イメージを作る<br>linux/amd64 → ECR"]
  I --> T["処理ジョブ train<br>ml.t3.medium"]
  D["S3 data/"] --> T
  T --> M["S3 models/<br>model.tar.gz"]
  T --> E["S3 evaluation/<br>evaluation.json"]
  M --> R["Model Registry<br>承認待ち"]
  E --> R
  M --> P["処理ジョブ predict"]
  F["instances.jsonl<br>1月1〜7日"] --> P
  P --> O["S3 predictions/"]
  O --> C["1月の実際の数と比べる<br>→ 承認するか決める"]
```

## 仕組みを知ろう

### 1. 上限（クォータ）は、作る前に見る

SageMakerは、インスタンスの種類ごと・使い方（学習ジョブ・バッチ変換・処理ジョブ・エンドポイント）ごとに、同時に使える台数の上限があります。上限が0の組み合わせは、ジョブを作った瞬間に断られます。

```bash title="一般形"
aws service-quotas list-service-quotas --service-code サービスのコード [--query '取り出す式']   # 上限の一覧
```

```bash
aws service-quotas list-service-quotas --service-code sagemaker \
  --query "Quotas[?contains(QuotaName,'ml.m5.large') || contains(QuotaName,'ml.t3.medium')].[QuotaName,Value]" --output text
```

この教材を作ったアカウントでは、次のとおりでした。

| 使い方 | ml.m5.large | ml.t3.medium |
|---|---|---|
| 学習ジョブ | 0 | 0 |
| バッチ変換 | 0 | 0 |
| 処理ジョブ | 0 | 4 |
| エンドポイント | 16 | – |

学習ジョブで0でなかったのは、GPUのある種類（ml.g5など）だけでした。表の売上データとscikit-learnの学習に、GPUは要りません。そこで、処理ジョブで学習します。

### 2. 処理ジョブの約束ごと

処理ジョブは、指定したイメージを1回動かして終わるジョブです。SageMakerは、次のように動かします。

- 入力：S3の場所を、コンテナの中の`/opt/ml/processing/input/...`に置いてから始める
- 出力：コンテナが`/opt/ml/processing/output/...`に書いたものを、終わったあとS3に上げる
- 引数：`ContainerArguments`で渡す。このイメージでは、最初の引数で`train`か`predict`かを選ぶ

!!! warning "一般ユーザーで動かすと、出力に書けなかった"

    最初は、Dockerfileに`USER app`と書き、rootでない利用者で動かしました。学習は終わったのに、`model.joblib`を保存するところで`PermissionError`になりました。SageMakerが作る出力のフォルダは、rootの持ち物だったためです。このイメージはrootのまま動かし、そのかわり、ロールの権限を1つのバケット・1つのリポジトリにしぼります。

### 3. 1つのイメージで、版のずれを防ぐ

学習で保存したモデル（joblib）は、読み込む側のライブラリの版が違うと、読めないことがあります。Google Cloudの同じレッスンでは、学習側がNumPy 2、予測用のコンテナがNumPy 1で、予測が全部失敗しました。ここでは、学習・予測・推論のサーバーを同じイメージで動かすので、版は必ず同じです。`requirements.txt`でも、すべてを`==`で固定します。

### 4. イメージの形式：OCIとDocker

レジストリに上げるイメージの「目録」（マニフェスト）には、OCI形式とDocker形式があります。最近のDocker（この教材ではDocker 29）は、ふつうに作るとOCI形式で上げます。処理ジョブはOCI形式でも動きました。ところが03で使う推論（`CreateModel`）は、OCI形式を断りました。

```text
Unsupported manifest media type application/vnd.oci.image.manifest.v1+json for image ...
```

そこで、はじめからDocker形式で上げます。`docker buildx build`の`--output`に`oci-mediatypes=false`を付けます。`--provenance=false`は、ビルドの記録を別に付けないための指定です。上げたあとは、形式を次のように確かめられます。

```bash
aws ecr describe-images --repository-name uitho-komorebi \
  --query 'imageDetails[].[imageTags[0],imageManifestMediaType]' --output text
```

`application/vnd.docker.distribution.manifest.v2+json`なら、Docker形式です。

!!! tip "Colimaでは、buildxを登録する"

    Docker Desktopには、buildxが最初から入っています。Colimaの場合は、`brew install docker-buildx`で入れ、`~/.docker/config.json`に`"cliPluginsExtraDirs": ["/opt/homebrew/lib/docker/cli-plugins"]`を足します（`brew info docker-buildx`に書いてある手順です）。`docker buildx version`で版が出れば使えます。

### 5. モデルの登録と承認

Model Registryの**モデルパッケージグループ**に、学習のたびに新しい版を登録します。版には、イメージ・モデルの場所・評価の結果（`evaluation.json`）を一緒に記録します。登録したときは**承認待ち**（`PendingManualApproval`）にします。人が結果を確かめてから`Approved`にし、03ではApprovedの版だけを使います。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>サービスクォータ | アカウントで使える量の上限。インスタンスの種類と使い方ごとに決まっている |
| ☆処理ジョブ（Processing） | 指定したイメージを1回動かして終わるSageMakerのジョブ。前処理・評価・学習・まとめての予測に使える |
| ☆Model Registry | モデルの版を、評価の結果と承認の状態と一緒に記録する場所 |
| ☆モデルパッケージ | Model Registryに登録した1つの版。イメージとモデルの場所を持つ |

!!! question "考えてみよう　`CA01-ML-002-Q1`"

    上限を見たら、学習ジョブで使えるのはGPUのある種類（ml.g5.xlargeなど）だけでした。「1台だけ数分なら、GPUでも数十円だから、それで学習ジョブを動かせばよい」という意見が出ました。

    - この意見の良いところと、困るところを挙げてください。毎週の学び直しを続ける場合も考えてください。
    - あなたなら、どうしますか。上限の引き上げを申請する場合、いつ・何を申請しますか。

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`image/`のプログラムをコンテナにまとめ、SageMakerの処理ジョブで、売上の予測モデルを学習して、予測させます。

- `features.py`の`prepare`：日ごとの売上から、「7日前の数」や「過去28日の平均」などの特徴量を作る
- `train.py`：特徴量でモデルを学習して測り、`model.tar.gz`にまとめて保存する
- `make_instances.py`：予測したい日の入力を作り、CSVに書く

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | ずらす（shift）と、移動平均（rolling） | `prepare`で、`lag_7`・`lag_14`・`mean_28_before_7`を作る |
| 2 | グループごとにずらす | `prepare`で、店・商品ごとにずらす |
| 3 | 日付と、条件で選ぶ | `train.py`でcutoffの前後に分け、`make_instances.py`で予測する日を作る |
| 4 | 1行ずつ取り出す・CSVに書く | `make_instances.py`で、予測に渡す入力を作る |
| 5 | モデルのファイルを、1つにまとめる | `train.py`で`model.tar.gz`を作る |
| 6 | 学習と予測（scikit-learn） | `train.py`で学習し、予測の処理で使う |

書く前に、特徴量を作るpandasの書き方と、モデルのファイルをまとめる書き方を、手元で小さく試します。pandasは、この講座の仮想環境には入っていません。中級で使った仮想環境（pandasが入っています）で試します。

```bash
cd ~/ultimate-it-hands-on-cloud
source ~/ultimate-it-hands-on-intermediate/.venv/bin/activate
python
```

### 1. ずらす（shift）と、移動平均（rolling）

**目的：** 明日の売上を予測するときに使えるのは、過去の数だけです。`prepare`は、7日前・14日前の数や、少し前までの平均を、特徴量として各行に付けます。

売上の予測では、「7日前の数」のように、**過去の数**を特徴量にします。`.shift(7)`は、値を7行うしろにずらします（最初の7行は、前がないので欠けた値`NaN`になる）。`.rolling(3).mean()`は、その行までの3行の平均（移動平均。中級で学びました）です。`min_periods=2`を付けると、2行あれば平均を出します。

```python title="一般形"
列.shift(行数)                              # 値を、その行数だけうしろにずらす
列.rolling(行数, min_periods=最低の数).mean()   # その行までの、行数ぶんの平均（移動平均）
列.tolist()                                 # 列を、ふつうのリストにする
```

```pycon
>>> import pandas as pd
>>> s = pd.Series([10, 12, 11, 15, 14, 13, 16, 18])
>>> s.shift(2).tolist()
[nan, nan, 10.0, 12.0, 11.0, 15.0, 14.0, 13.0]
>>> s.rolling(3).mean().tolist()
[nan, nan, 11.0, 12.666666666666666, 13.333333333333334, 14.0, 14.333333333333334, 15.666666666666666]
>>> s.rolling(3, min_periods=2).mean().tolist()
[nan, 11.0, 11.0, 12.666666666666666, 13.333333333333334, 14.0, 14.333333333333334, 15.666666666666666]
>>> s.shift(2).rolling(3, min_periods=2).mean().tolist()
[nan, nan, nan, 11.0, 11.0, 12.666666666666666, 13.333333333333334, 14.0]
```

最後の行は、「2行前より古い数だけを使った、移動平均」です。予測する日の近くの数（まだ分からない数）を使わないために、先にずらしてから平均します。

### 2. グループごとにずらす

**目的：** 表には、いくつもの店と商品の行が混ざっています。そのままずらすと、別の商品の数が「7日前の数」になってしまうので、`prepare`は店・商品ごとにずらします。

店や商品が違う行を、まとめてずらすと、別の店の数が混ざります。`groupby(列)["列"].shift(1)`は、グループの中だけでずらします。`.transform(関数)`は、グループごとに関数を当てて、元と同じ行数で返します。

```python title="一般形"
表.groupby("列")["列"].shift(行数)   # グループの中だけでずらす
表.groupby("列")["列"].transform(関数)   # グループごとに関数を当て、元と同じ行数で返す
表.dropna(subset=["列名"])           # その列が欠けている行を消す
```

```pycon
>>> df = pd.DataFrame({"store_id": ["S01", "S01", "S01", "S02", "S02"], "qty": [10, 12, 11, 30, 33]})
>>> g = df.groupby("store_id")["qty"]
>>> df["lag_1"] = g.shift(1)
>>> df["mean_before"] = g.transform(lambda x: x.shift(1).rolling(2, min_periods=1).mean())
>>> df
  store_id  qty  lag_1  mean_before
0      S01   10    NaN          NaN
1      S01   12   10.0         10.0
2      S01   11   12.0         11.0
3      S02   30    NaN          NaN
4      S02   33   30.0         30.0
>>> df.dropna(subset=["lag_1"])
  store_id  qty  lag_1  mean_before
1      S01   12   10.0         10.0
2      S01   11   12.0         11.0
4      S02   33   30.0         30.0
```

`.dropna(subset=["列"])`は、その列が欠けた値の行を除きます。`lambda x: …`（初級で学んだ、名前のない小さな関数）で、グループの中身を受け取って計算します。

### 3. 日付と、条件で選ぶ

**目的：** `train.py`は、cutoffの日までで学習し、そのあとの28日で測ります。`make_instances.py`は、予測したい1月1日〜7日の行を作ります。日付の計算と、条件で行を選ぶ方法を試します。

`pd.Timestamp("日付")`は日時、`pd.Timedelta(days=7)`は7日という長さです。足すと、7日後になります。`列.isin(リスト)`は、値がリストのどれかなら`True`です。`列.notna()`は、欠けていなければ`True`、`.all()`は全部が`True`かを調べます。

```python title="一般形"
pd.Timestamp("日付")          # 日時
pd.Timedelta(days=日数)       # 日数ぶんの長さ（日時に足せる）
列.isin(リスト)               # 値がリストのどれかなら True
列.notna()                    # 欠けていなければ True
```

```pycon
>>> cutoff = pd.Timestamp("2026-11-30")
>>> cutoff + pd.Timedelta(days=7)
Timestamp('2026-12-07 00:00:00')
>>> str((cutoff + pd.Timedelta(days=1)).date())
'2026-12-01'
>>> df["store_id"].isin(["S02"]).tolist()
[False, False, False, True, True]
>>> df["lag_1"].notna().all()
np.False_
```

### 4. 1行ずつ取り出す・CSVに書く

**目的：** `make_instances.py`は、予測に渡す値を1行ずつ並べて、CSVのファイルにします。

`.itertuples(index=False)`は、表を1行ずつ、タプルで取り出します（予測に渡す値の並びを作るときに使います）。`.to_csv(パス, index=False)`は、表をCSVのファイルに書きます（`index=False`は、行の番号を書かない指定）。

```python title="一般形"
表.itertuples(index=False)      # 1行ずつ、タプルで取り出す
表.to_csv(パス, index=False)    # 表を CSV のファイルに書く
```

```pycon
>>> [list(r) for r in df[["store_id", "qty"]].itertuples(index=False)]
[['S01', 10], ['S01', 12], ['S01', 11], ['S02', 30], ['S02', 33]]
>>> df[["store_id", "qty"]].to_csv("keys.csv", index=False)
>>> print(open("keys.csv").read())
store_id,qty
S01,10
S01,12
S01,11
S02,30
S02,33
```

### 5. モデルのファイルを、1つにまとめる

**目的：** SageMakerは、学習したモデルを`model.tar.gz`という1つのファイルで受け取ります。`train.py`は、モデルをファイルにして、そこにまとめます。

学習したモデルは、`joblib.dump(モデル, パス)`でファイルにします（中身はPythonのオブジェクトを保存したもの）。それを`tarfile`で`model.tar.gz`にまとめます。`tarfile.open(パス, "w:gz")`で書き、`.add(ファイル, arcname="中での名前")`で入れます。読むときは`tarfile.open(パス)`の`.extractall(フォルダ, filter="data")`で取り出します（`filter="data"`は、危ない場所に書き出すファイルを止める指定）。`os.makedirs(フォルダ, exist_ok=True)`は、フォルダを作ります（すでにあってもエラーにしない）。`glob.glob("フォルダ/*.out")`は、形に合うファイルの名前のリストです。`os.remove(パス)`は、ファイルを消します（まとめたあと、元の`model.joblib`を消すのに使います）。

```python title="一般形"
joblib.dump(モデル, パス)                       # モデルをファイルに保存する
with tarfile.open(パス, "w:gz") as t:           # tar.gz のファイルを書く（読むときは "r:gz"）
    t.add(ファイル, arcname="中での名前")
with tarfile.open(パス, "r:gz") as t:
    t.getnames()                               # 中のファイルの名前のリスト
```

```pycon
>>> import glob, os, tarfile
>>> os.makedirs("try_model", exist_ok=True)
>>> with open("try_model/model.joblib", "w") as f:
...     f.write("練習")
...
2
>>> with tarfile.open("try_model/model.tar.gz", "w:gz") as t:
...     t.add("try_model/model.joblib", arcname="model.joblib")
...
>>> with tarfile.open("try_model/model.tar.gz") as t:
...     t.getnames()
...
['model.joblib']
>>> with tarfile.open("try_model/model.tar.gz") as t:
...     t.extractall("try_out", filter="data")
...
>>> glob.glob("try_out/*")
['try_out/model.joblib']
```

**ファイルを消す**：`os.remove(パス)`は、ファイルを1つ消します。`os.path.exists(パス)`は、ファイルがあれば`True`です。

```python title="一般形"
os.remove(パス)        # ファイルを消す
os.path.exists(パス)   # ファイルがあるか
```

```pycon
>>> import os
>>> open("tmp.txt", "w").close()
>>> os.path.exists("tmp.txt")
True
>>> os.remove("tmp.txt")
>>> os.path.exists("tmp.txt")
False
```

試し終わったら、`exit()`で対話モードを終わり、`keys.csv`・`try_model`・`try_out`を消します（`rm -r keys.csv try_model try_out`）。

### 6. 学習と予測（scikit-learn）

**目的：** `train.py`は、特徴量の表と答えの列でモデルを学習し、予測させて、どれだけずれたかを測ります。

モデルは、scikit-learnの`HistGradientBoostingRegressor`（数を予測する、決定木を何本も組み合わせたモデル）です。読み込むときは`from sklearn.ensemble import HistGradientBoostingRegressor`と書きます。`sklearn.ensemble`は、いくつものモデルを組み合わせる仲間のまとまりです。`m.fit(特徴量の表, 答えの列)`で学び、`m.predict(特徴量の表)`で予測します。特徴量の列の**順番**は、学習と予測でそろえます。

## 自分で書いてみよう　`CA01-ML-002-H1`

**作るファイル：** `aws/08-ml/02-sagemaker/image/train.py`・`image/Dockerfile`・`image/requirements.txt`・`run.sh`

<!-- design:aws/08-ml/02-sagemaker/image/train.py -->
**`train.py`の設計**

1. 引数：`--data`・`--cutoff`（既定は`2025-12-03`）・`--test-days`（既定は28）。`--data`の既定は`/opt/ml/processing/input/data/sales_daily.csv`。
   `--model-dir`・`--eval-dir`は`/opt/ml/processing/output/`の下。`main(argv)`で引数を受け取る（`main.py`から呼ぶため）。
2. `features.py`の`prepare`で特徴量を作り、`lag_7`・`lag_14`・`mean_28_before_7`が欠けている行と、休みの日を除く。
3. cutoffまでで`HistGradientBoostingRegressor`を学習し、その後の28日でWAPEを測る。ベースライン（`lag_7`）のWAPEと、商品ごとのWAPEも出す。
4. 全部のデータで学習し直して、本番用のモデルにする。
5. `model.joblib`を、`model.tar.gz`の一番上に入れて保存する（推論のとき`/opt/ml/model/model.joblib`になる）。評価の結果は`evaluation.json`に書く。
<!-- /design -->

<!-- design:aws/08-ml/02-sagemaker/image/Dockerfile -->
**`Dockerfile`と`requirements.txt`の設計**

1. `python:3.10-slim`から作る。`requirements.txt`のライブラリを入れ、`image/`のPythonのファイルを入れる。
2. `ENTRYPOINT ["python", "main.py"]`。最初の引数で`train`・`predict`・`serve`を選ぶ。
3. `USER`は書かない（処理ジョブの出力に書けなくなる）。なぜrootで動かすかを、コメントに残す。
4. `requirements.txt`は、`scikit-learn`・`numpy`・`joblib`・`pandas`のすべてを`==`で固定する。
<!-- /design -->

<!-- design:aws/08-ml/02-sagemaker/run.sh -->
**`run.sh`の設計**

1. 最初に、`ml.t3.medium for processing job usage`の上限を調べ、1より小さければ止める。
2. S3のバケット（公開をすべて止める・タグ付き）を作り、売上のデータを上げる。
3. SageMakerが使うIAMロールを作る。信頼するのは`sagemaker.amazonaws.com`で、自分のアカウントからだけ。権限は、このバケットの読み書き・このリポジトリからの取得・ログの書き込みだけ。
4. ECRのリポジトリを、タグの上書き禁止・プッシュ時の脆弱性スキャン付きで作る。イメージは`docker buildx build`で、`--platform linux/amd64`と`oci-mediatypes=false`を付けて作り、そのままプッシュする。
5. 処理ジョブ`train`を動かし、終わるまで待つ。失敗したら止める。
6. モデルパッケージグループに、イメージ・モデルの場所・`evaluation.json`を付けて、承認待ちで登録する。
7. `make_instances.py`で1月1日〜7日の入力を作り、処理ジョブ`predict`で予測する。結果をダウンロードし、`compare.py`で1月の実際の数と比べる。
8. 何度動かしても同じ結果になるように、「なければ作る」で書く。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-ML-002-H1
```

## 試してみよう

### 手元で試す

学習と推論のサーバーを、まず手元のDockerで試します。MacはCPUの種類（arm64）が違うため、`--platform linux/amd64`を付けて作ります。初回は数分かかります。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/08-ml/02-sagemaker
docker build --platform linux/amd64 -t uitho-komorebi:local image
docker run --rm --platform linux/amd64 -v "$PWD/../data:/data:ro" uitho-komorebi:local \
  train --data /data/sales_daily.csv --model-dir /tmp/m --eval-dir /tmp/e
```

1行目に、評価の結果が出ます。この教材で動かしたときは、次のとおりでした。

```text
{"train_rows": 8565, "test_rows": 420, "test_period": ["2025-12-04", "2025-12-31"], "wape_model": 14.9, "wape_baseline": 19.8, "wape_model_by_item": {"food": 16.3, "hot": 12.4, "iced": 37.3}}
```

### クラウドで動かす

バケットの名前は、世界で1つだけにする必要があります。後ろに、自分で決めた6文字を付けます。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/08-ml/02-sagemaker
export BUCKET=uitho-komorebi-自分で決めた6文字
bash run.sh
```

!!! warning "CLIの`--query`は、ページごとにかかる"

    上限を調べるところで、最初は`--query "Quotas[?QuotaName=='...'].Value | [0]"`と書きました。すると、`None`がたくさん並びました。AWS CLIは、結果をページに分けて取り、`--query`をページごとにかけます。一致しないページでは`[0]`が`None`になります。`[0]`は付けず、一致した値だけを取り出します。

### 確かめる

この教材で動かしたときの結果です。

| 項目 | 結果 |
|---|---|
| 学習の処理ジョブ | 作ってから終わるまで86秒（準備42秒・動いた時間44秒） |
| 予測の処理ジョブ | 84秒。105行（5店×3商品×7日） |
| 12月4日〜31日（学習に使っていない28日） | モデル14.9%、ベースライン19.8% |
| 1月1日〜7日（モデルを作ったあとの7日） | モデル**15.4%**、ベースライン20.3% |

1月の商品ごとのWAPEは、次のとおりでした。

| 商品 | モデル | ベースライン |
|---|---|---|
| 温かい飲み物 | 12.9 | 16.9 |
| 冷たい飲み物 | 39.9 | 46.1 |
| フード | 16.8 | 23.9 |

1月は、モデルを作ったあとの日なので、本番に一番近い確かめ方です。01で決めた合格の線（16.8%以下）を満たしました。ただし、天気は**実際の値**を予報の代わりに使っています。本番では、予報が外れる分だけ悪くなります。

Model Registryの版を見て、結果を確かめてから承認します。

```bash title="一般形"
aws sagemaker list-model-packages --model-package-group-name グループ名   # 登録した版の一覧
aws sagemaker update-model-package --model-package-arn 版のARN --model-approval-status Approved   # 版を承認する
```

```bash
aws sagemaker list-model-packages --model-package-group-name uitho-komorebi-demand \
  --query 'ModelPackageSummaryList[].[ModelPackageVersion,ModelApprovalStatus]' --output text
aws sagemaker update-model-package --model-package-arn 承認する版のARN \
  --model-approval-status Approved --approval-description "1月1〜7日 15.4% (ベースライン 20.3%)"
```

## 自分で書いてみよう　`CA01-ML-002-H2`

**作るファイル：** `aws/08-ml/02-sagemaker/results.yml`

<!-- design:aws/08-ml/02-sagemaker/results.yml -->
**`results.yml`の設計**

1. `quotas`：自分のアカウントで調べた上限。`training_ml_m5_large`・`transform_ml_m5_large`・`processing_ml_t3_medium`。
2. `design_change`：01の設計から何を変えたか（`from`・`to`・`reason`）。
3. `runs`：学習と予測の処理ジョブにかかった秒数（`train_sec`・`predict_sec`）。
4. `evaluation`：`december`（12月4日〜31日）と`january`（1月1日〜7日）の、`model`と`baseline`のWAPE。
5. `troubles`：動かしてつまずいたこと（`symptom`・`cause`・`fix`）。1つ以上。
6. `approval`：`approve`（承認するか）・`reason`・`conditions`（本番で使う前に、まだ確かめること）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-ML-002-H2
```

!!! question "考えてみよう　`CA01-ML-002-Q2`"

    冷たい飲み物は、モデルでも約40%外れました。1月の冷たい飲み物は、1日に数杯しか出ない店もあります。

    - 全体のWAPEが良くなったからといって、冷たい飲み物の発注にもモデルの数を使ってよいですか。
    - 商品ごとに「モデルを使う・使わない」を変えるなら、何を基準に決めますか。

## Claudeと答え合わせしよう

```text
CA01-ML-002-H2
results.yml を見て、この版を承認してよいか、承認する前に足りない確認を一緒に考えてください。
```

!!! essential "ここが大事"

    - 作る前に上限を確かめる。0なら、組み立て方を変えるか、早めに引き上げを申請する
    - 学習・予測・推論を同じイメージで動かし、ライブラリの版は`==`で固定する
    - 登録は承認待ちで。モデルを作ったあとの期間で確かめてから、人が承認する

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| ジョブを作ると`ResourceLimitExceeded` | そのインスタンスの、その使い方の上限が0でないか |
| `exec format error`でジョブが失敗する | Macで`--platform linux/amd64`を付けずにイメージを作っていないか |
| `PermissionError`で保存できない | Dockerfileに`USER`を書いていないか |
| ジョブが`AccessDenied`で失敗する | ロールの権限のバケットの名前・リポジトリの名前が合っているか。作ったばかりのロールなら、少し待って動かし直す |
| 03で`Unsupported manifest media type ... oci` | イメージがOCI形式。`oci-mediatypes=false`で、新しいタグで作り直す |
| `docker push`で`tag invalid`・`already exists` | ECRでタグの上書きを禁止している。`TAG=v2`のように新しいタグにする |
| 失敗の理由が`AlgorithmError`だけ | CloudWatch Logsの`/aws/sagemaker/ProcessingJobs`で、そのジョブのログを見る |

## 片付け

03・04を続けてやるなら、まだ消しません。終わったら、次のスクリプトで消します。処理ジョブの記録は消せませんが、料金はかかりません。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/08-ml/02-sagemaker
BUCKET=uitho-komorebi-自分で決めた6文字 bash ../../../../2-materials/answers/aws/ml/CA01-ML-002/teardown.sh
```

!!! next "次のレッスン"

    次は、承認したモデルを、SageMakerのサーバーレス推論で呼べるようにします。店長が画面のボタンを押したときだけ動く窓口です。しばらく呼ばれないあとの1回目にかかる時間（コールドスタート）を測り、リアルタイムのエンドポイントと費用を比べます。
