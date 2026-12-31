---
id: CG01-ML-003
title: Vertex AIで学習・登録・バッチ予測：自分のコードで学び、版をそろえて届ける
level: クラウド
area: 機械学習
required: true
time_min: 180
cost: 1回約10円（学習のジョブ e2-standard-4 を数分、バッチ予測 e2-standard-2 を約15分）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Create custom training jobs（Vertex AI）"
    url: "https://cloud.google.com/vertex-ai/docs/training/create-custom-job"
  - title: "Prebuilt containers for prediction and explanation"
    url: "https://cloud.google.com/vertex-ai/docs/predictions/pre-built-containers"
  - title: "Model versioning with Model Registry"
    url: "https://cloud.google.com/vertex-ai/docs/model-registry/versioning"
  - title: "Get batch predictions from a custom trained model"
    url: "https://cloud.google.com/vertex-ai/docs/predictions/get-batch-predictions"
  - title: "Vertex AI pricing"
    url: "https://cloud.google.com/vertex-ai/pricing"
---

# Vertex AIで学習・登録・バッチ予測：自分のコードで学び、版をそろえて届ける

## このページでできるようになること

- 自分で書いた学習のコードを、コンテナにしてVertex AIのカスタム学習ジョブで動かせる
- 予測用のコンテナの中のライブラリの版を調べ、学習側をそれにそろえられる
- Model Registryに、同じモデルの新しい版として登録できる
- エンドポイントを作らずに、バッチ予測で7日分を出し、1月の実際の数で確かめられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/08-ml/data/sales_daily.csv` | 最初からある（2年分の売上） |
| `gcp/08-ml/data/forecast_0101.csv` | 最初からある（1月1日〜7日の天気予報の代わり） |
| `gcp/08-ml/data/new_2026_01.csv` | 最初からある（1月の実際の数。答え合わせに使う） |
| `gcp/08-ml/03-vertex/trainer/` | 最初からある：`features.py`・`make_instances.py`・`compare.py` |
| `gcp/08-ml/03-vertex/trainer/train.py` | 自分で作る（`CG01-ML-003-H1`） |
| `gcp/08-ml/03-vertex/trainer/Dockerfile`・`requirements.txt` | 自分で作る（`CG01-ML-003-H1`） |
| `gcp/08-ml/03-vertex/run.sh` | 自分で作る（`CG01-ML-003-H1`） |
| `gcp/08-ml/03-vertex/results.yml` | 自分で作る（`CG01-ML-003-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 1回約10円。学習のジョブ（e2-standard-4、約$0.20／時間）を数分、バッチ予測（e2-standard-2、約$0.10／時間）を約15分。Cloud Storage・Artifact Registryは置いた量だけ |
| かかる時間 | 書くのに約2時間。動かすのは1回あたり約25分（ほとんどが機械の準備を待つ時間） |
| 必要なもの | Docker（予測の入力を手元で作るのに使う）。00章で入れたgcloud |
| 作るもの | Cloud Storageのバケット・Artifact Registryのリポジトリ・Model Registryのモデル。04でも使うので、続けてやるなら残す |

!!! mydiagram "今回作るアーキテクチャ"

    08章の最初のレッスンで描いた自分の構成図（`gcp/08-ml/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の中ほど（Artifact Registry・学習のジョブ・Cloud Storage・Model Registry・バッチ予測）です
    - 図の「勝ったら登録」の矢印に、何と比べて勝ったら登録するかを書きこもう

## 案件の場面

!!! case "BigQuery MLでは届かないところへ"

    **先輩 真壁さん：** BigQuery MLは、7日先まではベースラインに勝った。でも、ARIMAは学習した日から先を一度に予測するから、毎朝学び直さないといけない。それに「7日前の数」や「4週間の平均」みたいな特徴量は、自分で選べない。
    **あなた：** 01で考えた特徴量を、自分のコードで作って学習します。scikit-learnの勾配ブースティングにします。
    **先輩 真壁さん：** いいね。予測は毎朝1回だから、ずっと動くエンドポイントは要らない。バッチ予測にしよう。登録した版を、Model Registryで追えるようにしてね。

## まずイメージをつかもう

!!! analogy "例えると"

    学習と予測は、**レシピを考える試作の厨房と、毎朝作る本番の厨房**です。

    - 試作の厨房（学習のコンテナ）は、自分で道具をそろえる
    - 本番の厨房（予測用のコンテナ）は、Googleが用意した決まった道具を使う
    - 試作で新しい型の計量カップを使うと、本番の古いカップでは同じ量を量れない（ライブラリの版のずれ）

    **例えが合わないところ：** 本物の厨房なら、量り方が違えば誰かが気づきます。モデルの場合は、予測の機械が起動するまで分かりません。このレッスンでは、約13分待ったあとに全部失敗しました。

```mermaid
flowchart LR
  CB["Cloud Build<br>trainer:v1"] --> AR["Artifact Registry"]
  AR --> J["カスタム学習ジョブ<br>e2-standard-4"]
  D["gs://…/data/"] --> J
  J --> M["gs://…/models/v1/<br>model.joblib"]
  M --> MR["Model Registry<br>版1・版2…"]
  SC["予測用コンテナ<br>sklearn-cpu.1-6"] --> MR
  MR --> BP["バッチ予測<br>e2-standard-2"]
  I["instances.jsonl<br>1月1〜7日"] --> BP
  BP --> O["gs://…/batch/…/out"]
  O --> C["1月の実際の数と比べる"]
```

## 仕組みを知ろう

### 1. カスタム学習ジョブ

学習のコードをコンテナにして、Artifact Registryに置きます。ジョブを作ると、Vertex AIが機械を用意し、コンテナを動かし、終わったら機械を片付けます。料金は、動いた時間の分です。

- Cloud Storageは、`/gcs/バケット名/...`というフォルダとして読み書きできる（Cloud Storage FUSE）。`train.py`は、`gs://`を`/gcs/`に読み替える
- ジョブの引数（`--args`）で、データの場所と、モデルを書く場所を渡す

### 2. 予測用のコンテナと、ライブラリの版

scikit-learnのモデルは、Googleが用意した予測用のコンテナ（`sklearn-cpu.1-6`）で動かせます。予測用のコンテナは、`model.joblib`を読み込んでから予測します。このとき、学習で使ったライブラリと、予測用のコンテナの中のライブラリの版がずれていると、読み込めないことがあります。

!!! warning "学習はNumPy 2、予測はNumPy 1で、全部失敗した"

    最初は、学習の`requirements.txt`に`numpy==2.2.6`と書いていました。学習は成功し、精度も出ました。ところが、バッチ予測は約13分後に失敗しました。Cloud Loggingには、次のように出ていました。

    ```text
    ValueError: <class 'numpy.random._pcg64.PCG64'> is not a known BitGenerator module.
    ```

    予測用のコンテナの中を調べると、NumPyは1.26.4でした。NumPy 2で保存したモデルを、NumPy 1では読めなかったのです。

予測用のコンテナの中の版は、手元のDockerで調べられます（初回はイメージのダウンロードに数分かかります）。

```bash
docker run --rm --platform linux/amd64 --entrypoint python \
  asia-docker.pkg.dev/vertex-ai/prediction/sklearn-cpu.1-6:latest \
  -c "import sys,numpy,sklearn,joblib;print(sys.version);print(numpy.__version__,sklearn.__version__,joblib.__version__)"
```

この教材で調べたときは、Python 3.10、NumPy 1.26.4、scikit-learn 1.6.1、joblib 1.5.3でした。学習の`requirements.txt`を、この版にそろえます。予測用のコンテナには、サポートの終わる日があります（`sklearn-cpu.1-6`は2026年10月14日にサポートが終わり、2027年10月14日に使えなくなる）。

### 3. Model Registryの版

同じ名前のモデルを登録し直すと、別のモデルになってしまいます。2回目からは`--parent-model`で、元のモデルの新しい版として登録します。`--parent-model`には、`projects/…/locations/…/models/ID`の完全な名前を渡します。IDだけだと「Location ID is not provided」と断られました。版には、別名（エイリアス）を付けられます。

### 4. バッチ予測

バッチ予測は、Cloud Storageの入力（JSON Lines）を読み、機械を用意して予測し、結果をCloud Storageに書いて、機械を片付けます。エンドポイントを作らないので、予測しないあいだの料金はかかりません。そのかわり、機械の準備に毎回数分かかります。

- 入力の1行は、特徴量を`features.py`の`FEATURES`の順に並べた配列
- 結果の1行は、`{"instance": [...], "prediction": 数}`。行の順番は、入力と同じとは限らないので、`compare.py`は特徴量の値で日付・店・商品に戻す

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>カスタム学習ジョブ | 自分のコンテナで学習を動かすVertex AIのジョブ。終わったら機械は片付く |
| ☆事前構築済みコンテナ | Googleが用意した学習・予測用のコンテナ。中のライブラリの版が決まっている |
| ☆Model Registry | モデルの版を記録する場所。版ごとに別名を付けられる |
| ☆バッチ予測 | まとめて予測するジョブ。エンドポイントを作らない |

!!! question "考えてみよう　`CG01-ML-003-Q1`"

    NumPyの版のずれは、バッチ予測を動かしてから約13分後に分かりました。

    - この失敗を、もっと早く（クラウドで待つ前に）見つけるには、どうしますか。2つ以上挙げてください。
    - 「予測用のコンテナを使わず、学習と同じイメージで予測するカスタムコンテナにする」という案の、良いところと困るところは何ですか。

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`trainer/`のプログラムをコンテナにまとめ、Vertex AIのカスタム学習ジョブで、売上の予測モデルを学習します。

- `features.py`の`prepare`：日ごとの売上から、「7日前の数」や「過去28日の平均」などの特徴量を作る
- `train.py`：特徴量でモデルを学習して測り、モデルのファイルを保存する
- `make_instances.py`：予測したい日の入力を作り、ファイルに書く

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | ずらす（shift）と、移動平均（rolling） | `prepare`で、`lag_7`・`lag_14`・`mean_28_before_7`を作る |
| 2 | グループごとにずらす | `prepare`で、店・商品ごとにずらす |
| 3 | 日付と、条件で選ぶ | `train.py`でcutoffの前後に分け、`make_instances.py`で予測する日を作る |
| 4 | 1行ずつ取り出す・CSVに書く | `make_instances.py`で、予測に渡す入力を作る |
| 5 | モデルのファイルを、1つにまとめる | `train.py`でモデルを保存する |
| 6 | 学習と予測（scikit-learn） | `train.py`で学習し、予測で使う |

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

**目的：** `make_instances.py`は、予測に渡す値を1行ずつ並べて、ファイルにします。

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

**目的：** `train.py`は、学習したモデルをファイルにして保存します。ファイルを1つにまとめる方法と、取り出す方法を試します。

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

試し終わったら、`exit()`で対話モードを終わり、`keys.csv`・`try_model`・`try_out`を消します（`rm -r keys.csv try_model try_out`）。

### 6. 学習と予測（scikit-learn）

**目的：** `train.py`は、特徴量の表と答えの列でモデルを学習し、予測させて、どれだけずれたかを測ります。

モデルは、scikit-learnの`HistGradientBoostingRegressor`（数を予測する、決定木を何本も組み合わせたモデル）です。読み込むときは`from sklearn.ensemble import HistGradientBoostingRegressor`と書きます。`sklearn.ensemble`は、いくつものモデルを組み合わせる仲間のまとまりです。`m.fit(特徴量の表, 答えの列)`で学び、`m.predict(特徴量の表)`で予測します。特徴量の列の**順番**は、学習と予測でそろえます。

## 自分で書いてみよう　`CG01-ML-003-H1`

**作るファイル：** `gcp/08-ml/03-vertex/trainer/train.py`・`trainer/Dockerfile`・`trainer/requirements.txt`・`run.sh`

<!-- design:gcp/08-ml/03-vertex/trainer/train.py -->
**`train.py`の設計**

1. 引数：`--data`、`--cutoff`（既定は`2025-12-03`）、`--test-days`（既定は28）、`--model-dir`（既定は環境変数`AIP_MODEL_DIR`）。
2. `gs://`で始まる場所は、`/gcs/`に読み替えて読み書きする。
3. `features.py`の`prepare`で特徴量を作り、`lag_7`・`lag_14`・`mean_28_before_7`が欠けている行と、休みの日を除く。
4. cutoffまでで`HistGradientBoostingRegressor`を学習し、その後の28日でWAPEを測る。ベースライン（`lag_7`）と、商品ごとのWAPEも出す。
5. 全部のデータで学習し直して、`model.joblib`（予測用のコンテナが読む名前）と`metrics.json`を保存する。
<!-- /design -->

<!-- design:gcp/08-ml/03-vertex/trainer/Dockerfile -->
**`Dockerfile`と`requirements.txt`の設計**

1. 予測用のコンテナと同じPython（3.10）の`python:3.10-slim`から作る。
2. `requirements.txt`は、予測用のコンテナの中で調べた版に、`==`でそろえる（scikit-learn・numpy・joblib）。pandasも`==`で固定する。
3. 一般ユーザーを作って`USER`で切り替える。`ENTRYPOINT ["python", "train.py"]`。
<!-- /design -->

<!-- design:gcp/08-ml/03-vertex/run.sh -->
**`run.sh`の設計**

1. バケット（公開を止める・ラベル付き）を作り、売上のデータを上げる。
2. Artifact Registryのリポジトリを、タグの上書き禁止で作る。Cloud Buildで学習のイメージを作る。
3. カスタム学習ジョブ（e2-standard-4）を作り、終わるまで待つ。失敗したら止める。
4. 予測用のコンテナ`sklearn-cpu.1-6:latest`を指定して、Model Registryに登録する。2回目からは`--parent-model`（完全な名前）で新しい版にする。
5. `make_instances.py`で1月1日〜7日の入力を作り、Cloud Storageに上げる。
6. REST APIでバッチ予測（e2-standard-2、レプリカ1）を作り、終わるまで待つ。失敗したら、エラーと、ログを見る場所を出す。
7. 結果をダウンロードし、`compare.py`で1月の実際の数と比べる。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-ML-003-H1
```

## 試してみよう

バケットの名前は、世界で1つだけにする必要があります。後ろに、自分で決めた6文字を付けます。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/08-ml/03-vertex
export PROJECT_ID=自分のプロジェクトID
export BUCKET=uitho-komorebi-自分で決めた6文字
bash run.sh
```

学習の途中経過は、コンソールの「Vertex AI」→「トレーニング」→「カスタムジョブ」で見られます。ログはCloud Loggingに出ます。

### 確かめる

この教材で動かしたときの結果です。

| 項目 | 結果 |
|---|---|
| Cloud Buildでイメージを作る | 約1分20秒 |
| カスタム学習ジョブ | 5〜11分（機械の準備が大半。コードが動いたのは約3分） |
| バッチ予測 | 約16分半。105行（5店×3商品×7日） |
| 12月4日〜31日（学習に使っていない28日） | モデル14.9%、ベースライン19.8% |
| 1月1日〜7日（モデルを作ったあとの7日） | モデル**15.4%**、ベースライン20.3% |

1月の商品ごとのWAPEは、次のとおりでした。

| 商品 | モデル | ベースライン |
|---|---|---|
| 温かい飲み物 | 12.9 | 16.9 |
| 冷たい飲み物 | 39.9 | 46.1 |
| フード | 16.8 | 23.9 |

1月は、モデルを作ったあとの日なので、本番に一番近い確かめ方です。01で決めた合格の線（16.8%以下）を満たしました。BigQuery MLのARIMA_PLUS_XREG（1〜7日先で15.7%）とほぼ同じですが、こちらは毎朝学び直さなくても、7日前の数を入れれば予測できます。ただし、天気は**実際の値**を予報の代わりに使っています。

登録した版は、次のように見られます。

```bash title="一般形"
gcloud ai models list --region=リージョン [--filter=条件] [--format='value(項目)']   # モデルの一覧
gcloud ai models list-version モデルの名前 --region=リージョン   # モデルの版の一覧
```

```bash
ID=$(gcloud ai models list --region=asia-northeast1 --filter=displayName=uitho-komorebi-demand --format='value(name)')
gcloud ai models list-version projects/$PROJECT_ID/locations/asia-northeast1/models/$ID \
  --region=asia-northeast1 --format='table(versionId,versionAliases.list(),versionCreateTime)'
```

## 自分で書いてみよう　`CG01-ML-003-H2`

**作るファイル：** `gcp/08-ml/03-vertex/results.yml`

<!-- design:gcp/08-ml/03-vertex/results.yml -->
**`results.yml`の設計**

1. `serving_container`：予測用のコンテナの名前と、中で調べた`python`・`numpy`・`scikit_learn`・`joblib`の版。
2. `runs`：イメージを作る・学習・バッチ予測にかかった分（`build_min`・`train_min`・`batch_min`）。
3. `evaluation`：`december`と`january`の、`model`と`baseline`のWAPE。
4. `troubles`：つまずいたこと（`symptom`・`cause`・`fix`）。1つ以上。
5. `decision`：`use_version`（使う版）・`endpoint`（常に動くエンドポイントを作るか：true/false）・`reason`・`conditions`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-ML-003-H2
```

!!! question "考えてみよう　`CG01-ML-003-Q2`"

    バッチ予測は、105行を予測するのに約16分半かかりました。予測そのものは1秒もかかりません。

    - 毎朝6時に発注の画面へ数を出したいとき、何時にバッチ予測を始めますか。失敗したときはどうしますか。
    - 「天気予報が変わったら、すぐ出し直したい」という要望（01のヒアリング）に、バッチ予測で応えられますか。応えられないなら、何を足しますか。費用も考えてください。

## Claudeと答え合わせしよう

```text
CG01-ML-003-H2
results.yml を見て、この版を毎朝の発注に使い始めてよいか、まだ足りない確認を一緒に考えてください。
```

!!! essential "ここが大事"

    - 予測用のコンテナを使うなら、その中のライブラリの版を調べ、学習側を`==`でそろえる
    - 同じモデルの学び直しは、Model Registryの新しい版として登録する（`--parent-model`は完全な名前）
    - 1日1回の予測なら、エンドポイントは作らずバッチ予測。準備に時間がかかる分、早めに始める

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| バッチ予測が`Model server terminated`で失敗 | Cloud Loggingで予測のログを見る。`numpy`・`sklearn`の版が予測用のコンテナとそろっているか |
| `Location ID is not provided` | `--parent-model`に、`projects/…/locations/…/models/ID`の完全な名前を渡したか |
| 学習のジョブで`No such file`（gs://…） | `gs://`を`/gcs/`に読み替えたか |
| 予測用のコンテナの指定で断られる | 末尾の`:latest`を付けたか |
| `make_instances.py`で手元のDockerが失敗 | Dockerが動いているか。Cloud Shellで`pip install pandas`してから動かしてもよい |
| Cloud Buildで`PERMISSION_DENIED` | Cloud BuildのAPIを有効にしたか。プロジェクトの編集者の権限があるか |

## 片付け

04を続けてやるなら、まだ消しません。終わったら、次のように消します。

```bash
REGION=asia-northeast1
ID=$(gcloud ai models list --region=$REGION --filter=displayName=uitho-komorebi-demand --format='value(name)')
gcloud ai models delete $ID --region=$REGION --quiet
gcloud storage rm -r gs://$BUCKET
gcloud artifacts repositories delete uitho-komorebi --location=$REGION --quiet
```

学習のジョブとバッチ予測のジョブの記録は残りますが、料金はかかりません。

!!! next "次のレッスン"

    次は、モデルを見張り、学び直す仕組みを作ります。1月の実際の数で、店ごとの外れ方（S03の客の減り）を調べ、Vertex AI Pipelinesで「学習→評価→合格なら登録」を1本の流れにします。
