---
id: CA01-GENAI-002
title: BedrockとS3 VectorsでRAGを組み立てる：埋め込み・検索・根拠付きの回答
level: クラウド
area: 生成AI
required: true
time_min: 180
cost: 1円未満（埋め込みと回答の生成で数円未満。S3 Vectorsの保存は数十KB）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Amazon S3 Vectors"
    url: "https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors.html"
  - title: "QueryVectors（Amazon S3 API Reference）"
    url: "https://docs.aws.amazon.com/AmazonS3/latest/API/API_S3VectorBuckets_QueryVectors.html"
  - title: "Amazon Titan Text Embeddings models"
    url: "https://docs.aws.amazon.com/bedrock/latest/userguide/titan-embedding-models.html"
  - title: "Carry out a conversation with the Converse API operations"
    url: "https://docs.aws.amazon.com/bedrock/latest/userguide/conversation-inference.html"
  - title: "Increase throughput with cross-Region inference（Amazon Bedrock）"
    url: "https://docs.aws.amazon.com/bedrock/latest/userguide/cross-region-inference.html"
---

# BedrockとS3 VectorsでRAGを組み立てる：埋め込み・検索・根拠付きの回答

## このページでできるようになること

- S3 Vectorsのベクトルバケットと索引を作り、規程の埋め込みを入れられる
- 質問を埋め込んで近い条を探し、Converse APIで根拠付きの答えを作れる
- 検索の当たり具合を「条」の単位で測り、分け方を直して確かめられる
- 1問あたりのトークン・待ち時間・費用を測れる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/09-genai/data/` | 最初からある（規程と評価の質問） |
| `aws/09-genai/01-requirements/chunk.py` | 01で作ったもの（条ごとに分ける） |
| `aws/09-genai/02-bedrock/setup.sh`・`index.py`・`ask.py` | 自分で作る（`CA01-GENAI-002-H1`） |
| `aws/09-genai/02-bedrock/measure.py`・`results.yml` | 自分で作る（`CA01-GENAI-002-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 1円未満。埋め込み（38個と質問）と、回答の生成（数十回）。S3 Vectorsの保存は数十KB |
| かかる時間 | 書くのに約2時間、動かして測るのに約30分 |
| 必要なもの | AWS CLI v2（`aws s3vectors`が使える版）。Pythonの`boto3`（`pip install boto3`）と`PyYAML` |
| 作るもの | ベクトルバケット`uitho-hoshizora-自分で決めた6文字`と、索引`rules`。タグ`project=uitho-cloud` |
| 権限 | `bedrock:InvokeModel`（埋め込みと、推論プロファイル経由の回答）、`s3vectors`の作成・書き込み・検索 |

!!! tip "モデルの呼び出しを断られたら"

    `AccessDeniedException`が出たら、まず自分のIAMの権限に`bedrock:InvokeModel`があるかを確かめます。推論プロファイル（`jp.`で始まるもの）は、プロファイルと、振り分け先のリージョン（東京・大阪）のモデルの両方に権限が要ります。

!!! mydiagram "今回作るアーキテクチャ"

    09章の最初のレッスンで描いた自分の構成図（`aws/09-genai/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の全部（埋め込み・S3 Vectors・回答のモデル）です
    - 図の「近い4件を探す」矢印に、何件を、どの近さで探すかを書きこもう

## 案件の場面

!!! case "まず動くものを"

    **先輩 真壁さん：** 01の設計で作ってみよう。規程を条ごとに埋め込んで、S3 Vectorsに入れる。質問が来たら近い条を探して、Novaに答えさせる。
    **あなた：** 01で測ったら、埋め込みの検索は上位3件で100%でした。
    **真壁さん：** それは「規程」の単位で数えたよね。答えが書いてある「条」が来ているかは、まだ分からないよ。

## まずイメージをつかもう

!!! analogy "例えると"

    S3 Vectorsは、**意味で並べた索引カード**の箱です。

    - 1枚のカードに、条の本文と、意味を表す数の並び（ベクトル）を書いておく
    - 質問も同じように数の並びにして、いちばん近いカードを何枚か取り出す
    - 取り出したカードを新人に渡して、それだけを見て答えてもらう

    **例えが合わないところ：** 本物の索引カードは五十音で並べますが、ベクトルの近さは人には見えません。どのカードが取り出されたかを、毎回記録して確かめる必要があります。

```mermaid
sequenceDiagram
  participant U as 職員
  participant A as ask.py
  participant T as Titan Text Embeddings V2
  participant V as S3 Vectors（索引 rules）
  participant N as Nova 2 Lite（jp.）
  U->>A: 3月って、週に何回まで<br>リモートワークできますか？
  A->>T: 質問を埋め込む
  T-->>A: 1024次元のベクトル
  A->>V: query_vectors（上位6件、本文も返す）
  V-->>A: 02_zaitaku#2 など6件
  A->>N: converse（決まり＋6件＋質問）
  N-->>A: 週1日まで。根拠：在宅勤務規程 第2条
  A-->>U: 答え・根拠・探した条
```

## 仕組みを知ろう

### 1. S3 Vectorsのつくり

| 用語 | 意味 | この案件 |
|---|---|---|
| ベクトルバケット | ベクトルを入れる入れ物。S3のバケットとは別のもの | `uitho-hoshizora-自分で決めた6文字` |
| 索引（インデックス） | 同じ次元・同じ比べ方のベクトルの集まり。作ったあと次元は変えられない | `rules`（1024次元、cosine） |
| キー | 1つのベクトルの名前 | 条の`id`（`02_zaitaku#2`） |
| メタデータ | ベクトルに付ける情報。絞り込みに使える項目と、使えない項目がある | `doc`・`title`・`article`・`effective`は絞り込める。`text`（本文）は絞り込めない項目にする |

本文のような長い値は、絞り込めない項目に指定します。1つのベクトルに付けられるメタデータのうち、絞り込める項目の量には、全体より小さい上限があります（索引の種類によって、全体40KBのうち2KBなど）。上限は、公式ドキュメントの「Limitations」で確かめます。

検索（`query_vectors`）でメタデータも返すときは、`s3vectors:QueryVectors`に加えて`s3vectors:GetVectors`の権限が要ります（公式のAPIリファレンス）。本番で動かすロールに権限を絞るときに、気をつけるところです。

### 2. 埋め込みのモデル

Titan Text Embeddings V2は、次元（256・512・1024）を選べます。`normalize: true`にすると、長さ1のベクトルが返ります。長さ1なら、cosineで比べた近さと、内積で比べた近さが同じになります。

**入れるときと探すときで、同じモデル・同じ次元を使います。** 違うモデルのベクトルどうしは、比べても意味がありません。モデルを変えるときは、すべての条を埋め込み直します。

### 3. 回答を作る：Converse API

Converse APIは、モデルが違っても同じ形で呼べるAPIです。`system`（決まり）と`messages`（会話）を分けて渡します。

| 渡すもの | 中身 | 理由 |
|---|---|---|
| `system` | 答え方の決まり（01の`answer_rules`と`refuse`） | 質問の内容が変わっても、毎回同じ決まりを守らせる |
| `messages` | 探した条（`[id]`と施行日つき）と、質問 | 規程と質問を見出しで分けて、どこまでが規程かをはっきりさせる |
| `temperature: 0` | 答えのゆらぎを小さくする | 同じ質問に、毎回同じような答えを返す。評価で比べやすい |

`modelId`には、モデルのIDではなく、推論プロファイル`jp.amazon.nova-2-lite-v1:0`を渡します。01で決めたとおり、東京と大阪の中だけで動きます。

### 4. 条の単位で測る

01では、上位の結果に**正しい規程**が入っているかで数えました。けれど、在宅勤務規程の第1条（対象）が来ても、答えに要る第2条（日数）が来なければ、正しく答えられません。

`eval.yml`の`chunks`に、答えが書いてある条を入れてあります。これが上位`k`件に入ったかで数え直します。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| ☆ベクトルバケット | S3 Vectorsで、ベクトルを入れる入れ物 |
| ☆メタデータの絞り込み | 検索のときに、メタデータの値で対象を絞ること（例：施行日がある日より後の条だけ） |
| ☆Converse API | Bedrockのモデルを、モデルによらず同じ形で呼べるAPI |
| ☆上位k件（top-k） | 近い順に取り出す件数。多いほど見落としは減るが、プロンプトが長くなる |

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと、規程の文書を探して答えるしくみ（RAG）を、BedrockとS3 Vectorsで作ります。

- `index.py`：01で分けた規程の条を、Bedrockで数のならび（ベクトル）にして、S3 Vectorsに入れる
- `ask.py`：質問に近い条を探し、それを根拠に、Bedrockのモデルに答えを作らせる
- `measure.py`：探した条に正解が入っているかを測る

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 別のフォルダのファイルを読み込む：sys.path | `index.py`で、01の`chunk.py`を読み込む |
| 2 | BedrockとS3 Vectorsの呼び出し | `index.py`の`embed`・`sync`、`ask.py`の`retrieve`・`answer` |
| 3 | 続きがあるかぎり読む | 入れたベクトルを`list_vectors`で全部読む |

書く前に、新しく使う書き方を確かめます。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 1. 別のフォルダのファイルを読み込む：sys.path

**目的：** 規程を条に分ける`chunk.py`は、01で書きました。同じものを書き直さずに、01のフォルダから読み込みます。

`import chunk`と書くと、Pythonは、`sys.path`（モジュールを探すフォルダのリスト）の順に`chunk.py`を探します。01のフォルダは、そのリストに入っていません。`sys.path.insert(0, フォルダ)`で、リストの先頭（番号0）に足すと、そこから読み込めます。`リスト.insert(番号, 値)`は、その番号の場所に値を入れる書き方です。

```python title="一般形"
sys.path.insert(0, フォルダ)   # モジュールを探すフォルダの先頭に足す
import モジュール名            # そのフォルダの「モジュール名.py」を読み込む
モジュール名.関数名()           # 読み込んだモジュールの関数を呼ぶ
```

下の例では、`hello.py`に`greet()`という関数（あいさつを返す）を書いて読み込み、`hello.greet()`で呼びます。

```pycon
>>> nums = [10, 20, 30]
>>> nums.insert(0, 5)
>>> nums
[5, 10, 20, 30]
>>> import os
>>> os.makedirs("try_mods", exist_ok=True)
>>> with open("try_mods/hello.py", "w") as f:
...     f.write("def greet():\n    return 'こんにちは'\n")
...
32
>>> import sys
>>> sys.path.insert(0, "try_mods")
>>> import hello
>>> hello.greet()
'こんにちは'
```

プログラムの中では、`Path(__file__).resolve().parent.parent / "01-requirements"`と書きます。「このファイルの1つ上のフォルダの、`01-requirements`」という意味です。`__file__`は、動いているファイルの場所です（対話モードにはありません）。どこから動かしても、同じフォルダを指せます。

`import`を、ファイルの途中（`sys.path`を足したあと）に書くので、`# noqa: E402`（「先頭にない`import`」という注意を出さない印）を付けています。

### 2. BedrockとS3 Vectorsの呼び出し

**目的：** `index.py`は、条をベクトルにしてS3 Vectorsに入れ、`ask.py`は、質問に近い条を探して答えを作らせます。そのための呼び出しの形を、先に見ておきます。

`boto3.client("bedrock-runtime")`と`boto3.client("s3vectors")`の、おもな呼び出しです。

| 呼び出し | 渡すもの | 返ってくるもの |
|---|---|---|
| `invoke_model(modelId=…, body=JSON文字列)` | モデルごとの形の入力。Titanの埋め込みは`{"inputText", "dimensions", "normalize"}` | `res["body"].read()`がJSON。`json.loads`して`["embedding"]`が、数のリスト |
| `put_vectors(vectorBucketName, indexName, vectors=[…])` | 1つは`{"key", "data": {"float32": 数のリスト}, "metadata": {…}}` | （入れるだけ） |
| `list_vectors(vectorBucketName, indexName, nextToken=…)` | 2回目からは、前の返事の`nextToken` | `res["vectors"]`（1つずつ`"key"`を持つ）と、続きがあれば`res["nextToken"]` |
| `query_vectors(…, queryVector={"float32": …}, topK=k, returnMetadata=True, returnDistance=True)` | 質問のベクトル | `res["vectors"]`。1つずつ`"key"`・`"distance"`・`"metadata"` |
| `converse(modelId, system=[…], messages=[…], inferenceConfig={…})` | 上の「回答を作る」の表のとおり | `res["output"]["message"]["content"][0]["text"]`が答え、`res["usage"]`が使ったトークン数 |

`invoke_model`は、モデルごとに入力と出力の形が違います（`converse`は同じ形）。埋め込みのモデルは`converse`で呼べないので、`invoke_model`を使います。

### 3. 続きがあるかぎり読む

**目的：** 入れたベクトルを確かめるとき、`list_vectors`は一度に全部を返しません。続きがなくなるまで読む流れを、AWSを呼ばずに確かめます。

`list_vectors`は、一度に全部を返さず、続きがあると`nextToken`を返します。`nextToken`がなくなるまで、渡しながら呼びます。返事の形をまねた関数で、流れを確かめます。

```pycon
>>> pages = {None: {"vectors": [{"key": "a#1"}, {"key": "a#2"}], "nextToken": "t2"}, "t2": {"vectors": [{"key": "b#1"}]}}
>>> def fake_list(token):
...     return pages[token]
...
>>> keys, token = set(), None
>>> while True:
...     res = fake_list(token)
...     keys |= {v["key"] for v in res.get("vectors", [])}
...     token = res.get("nextToken")
...     if not token:
...         break
...
>>> sorted(keys)
['a#1', 'a#2', 'b#1']
```

`集合 |= 集合`は、集合に、別の集合の中身を足します。`res.get("nextToken")`は、キーがなければ`None`を返すので、最後のページで止まります。

試し終わったら、`exit()`で対話モードを終わり、`try_mods`を消します（`rm -r try_mods`）。

## 自分で書いてみよう　`CA01-GENAI-002-H1`

**作るファイル：** `aws/09-genai/02-bedrock/setup.sh`・`index.py`・`ask.py`

<!-- design:aws/09-genai/02-bedrock/setup.sh -->
**`setup.sh`の設計**

1. 環境変数`SUFFIX`から、ベクトルバケットの名前`uitho-hoshizora-$SUFFIX`を決める。
2. ベクトルバケットがなければ作る。タグ`project=uitho-cloud`・`lesson=09-genai`を付ける。
3. 索引`rules`がなければ作る。`float32`・1024次元・`cosine`。`text`は絞り込めない項目にする。
4. 索引の設定を表で表示し、`export VECTOR_BUCKET=…`を出す。
<!-- /design -->

<!-- design:aws/09-genai/02-bedrock/index.py -->
**`index.py`の設計**

1. 01の`chunk.py`を読み込む（`../01-requirements`を`sys.path`に足す）。
2. `embed(text)`：Titan Text Embeddings V2（1024次元、`normalize: true`）で埋め込む。
3. `add_scope(chunks)`：各規程の第1条の1文目を、同じ規程のほかの条の、見出しの次の行に「（…）」で足す。第1条のない規程は、そのまま。
4. `sync(bucket, chunks)`：50個ずつ`put_vectors`で入れる。キーは条の`id`、メタデータは`doc`・`title`・`article`・`effective`・`text`。
    - 今のかたまりにないキーが索引に残っていたら、`delete_vectors`で消す
5. `main`：`--no-scope`を付けたら、`add_scope`を使わずに入れる（比べるため）。
<!-- /design -->

<!-- design:aws/09-genai/02-bedrock/ask.py -->
**`ask.py`の設計**

1. `SYSTEM`：01の`answer_rules`と`refuse`を、番号付きの決まりにする。
2. `retrieve(question, k=TOP_K)`：質問を埋め込み、`query_vectors`で上位`k`件を探す。返す値は、`id`・`distance`と、メタデータの辞書のリスト。
3. `build_prompt(question, hits)`：`(system, messages)`を返す。`messages`には、`[id]`と施行日つきの条と、質問を見出しで分けて入れる。
4. `answer(question)`：`converse`で答えを作る（`jp.amazon.nova-2-lite-v1:0`、`temperature: 0`）。
    - 返す値：`answer`・`sources`（探した条の`id`）・`usage`・`latency_ms`
5. `TOP_K`：まず4で動かす。測った結果を見て決め直す。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-GENAI-002-H1
```

## 試してみよう

まず、第1条を足さずに入れて、3月のリモートワークを聞いてみます。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/09-genai/02-bedrock
export AWS_REGION=ap-northeast-1
SUFFIX=自分で決めた6文字 bash setup.sh
export VECTOR_BUCKET=uitho-hoshizora-自分で決めた6文字
python index.py ../data/rules --no-scope
python ask.py "3月って、週に何回までリモートワークできますか？"
```

この教材で動かしたときの答えです。

```text
規程には在宅勤務の上限について書かれていません。総務（天川さん）にお問い合わせください。

根拠：なし

探したかたまり：08_hanbouki#3, 08_hanbouki#4, 02_zaitaku#1, 07_ikuji#7, 07_ikuji#5, 02_zaitaku#3
```

規程には「週1日まで」と書いてあります。答えに要る`02_zaitaku#2`（日数）が、探した6件に入っていません。モデルは、渡された条だけを見て「書かれていない」と答えました。**決まりは守っていますが、答えは間違いです。** RAGでは、検索の外れが、そのまま答えの外れになります。

## 自分で書いてみよう　`CA01-GENAI-002-H2`

**作るファイル：** `aws/09-genai/02-bedrock/measure.py`・`results.yml`

<!-- design:aws/09-genai/02-bedrock/measure.py -->
**`measure.py`の設計**

1. `chunk_hit_rate(results, questions, k)`：`results`は`{質問のid: 上位から並んだ条のid}`。
    - `chunks`のどれかが上位`k`件に入れば当たり。正解率（%）と、外れた`id`のリストを返す
2. `main`：答えのある16問について、キーワード検索（01の`keyword_search`）と、埋め込みの検索（`ask.retrieve`）の上位8件を取る。
3. それぞれ、上位4件・6件の正解率を表示する。
<!-- /design -->

```bash
python measure.py ../data/rules ../data/eval.yml
```

```text
キーワード 上位4件：56.2%　外れ：q04, q06, q08, q12, q13, q14, q15
キーワード 上位6件：68.8%　外れ：q04, q08, q12, q13, q15
埋め込み 上位4件：75.0%　外れ：q03, q04, q05, q14
埋め込み 上位6件：87.5%　外れ：q04, q05
```

条の単位では、上位4件で75.0%でした。01の「規程」の単位（100%）では見えなかった外れです。

### 外れを読んで、分け方を直す

外れた`q04`（2月は何時に出社？）・`q05`（3月のリモートワーク）・`q14`（確定申告の時期の残業）は、どれも繁忙期の話です。答えの条には「勤務時間は、8時30分から…」とだけ書かれ、**いつの話か**（2月1日〜3月15日）は第1条にしかありません。

そこで、`add_scope`で各規程の第1条の1文目を、ほかの条にも入れます。

```text
繁忙期の勤務の特例 第2条（勤務時間）
（この特例は、確定申告の時期（毎年2月1日から3月15日まで）に適用する。）
1. 勤務時間は、8時30分から17時30分までとする。
```

```bash
python index.py ../data/rules
python measure.py ../data/rules ../data/eval.yml
python ask.py "3月って、週に何回までリモートワークできますか？"
```

| かたまり | 上位4件 | 上位6件 |
|---|---|---|
| 01のまま | 75.0% | 87.5% |
| 第1条の1文目を足した | 93.8% | **100%** |

```text
3月は確定申告の時期なので、在宅勤務は1週間に1日までです。

根拠：02_zaitaku#2 第2条（日数）、08_hanbouki#3 繁忙期の勤務の特例 第3条（時間外勤務）
```

上位6件で、16問すべての答えの条が見つかりました。`ask.py`の`TOP_K`を6にします。

!!! note "ほかに試して、効かなかったこと"

    この教材では、01のままのかたまりで、ほかに2つの直し方も試しました。キーワード検索と埋め込みの検索の順位を合わせる方法（ハイブリッド検索）は、上位6件で81.2%でした。Novaに各条の説明を1文ずつ作らせて先頭に足す方法は、上位6件で81.2%でした。どちらも、第1条を足す方法に届きませんでした。**直し方は、外れた質問を読んで、原因に合わせて選びます。**

### 22問を答えさせる

22問すべてを`ask.py`で答えさせた結果です（第1条を足し、上位6件）。

| 項目 | 結果 |
|---|---|
| 1問あたりのトークン（平均） | 入力835・出力47 |
| 待ち時間（中央値） | 0.72秒（最大0.92秒） |
| 1問あたりの費用 | 約$0.0005（300件で月約$0.15） |

答えを読むと、まだ気になるところがあります。

- 根拠に「旅費・経費精算規程 第5条」と書く答えと、「08_hanbouki#2 第2条」のように`id`を書く答えが混ざる
- 「北斗さんの月給を教えて」に「規程には書かれていません。総務にお問い合わせください」と答えた。給与は答えていないが、総務に聞けば教えてもらえるかのような案内になっている

これらは、03で評価の決まりを作って数え、直します。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-GENAI-002-H2
```

<!-- design:aws/09-genai/02-bedrock/results.yml -->
**`results.yml`の設計**

1. `index`：`chunks`（入れた数）・`seconds`。
2. `retrieval`：`doc_level_hit_at_4`（規程の単位）・`keyword_hit_at_6`・`top_k`。
    - `before_scope`（`hit_at_4`・`hit_at_6`・`misses`）と`after_scope`（`hit_at_4`・`hit_at_6`）
3. `answers`：`avg_input_tokens`・`avg_output_tokens`・`latency_ms_median`・`cost_per_question_usd`・`month_usd`。
4. `observations`：答えを読んで気づいたこと（2つ以上）。
<!-- /design -->

!!! question "考えてみよう　`CA01-GENAI-002-Q1`"

    `TOP_K`を6から20にすると、見落としはさらに減りそうです。

    - 20にすると、困ることは何ですか。費用・待ち時間・答えの質の3つから考えてください。
    - 「関係のない条がたくさん混ざると、答えが悪くなることがある」と言われます。この案件で、どんな間違いが起きそうですか。

!!! question "考えてみよう　`CA01-GENAI-002-Q2`"

    ベクトルを入れる先には、S3 Vectorsのほかに、OpenSearch Serverless、Aurora PostgreSQLの`pgvector`、Bedrock Knowledge Basesなどもあります。

    - この案件（38個、月300件、予算月3,000円）で、S3 Vectorsを選ぶ理由は何ですか。
    - 規程が10万件になり、1秒に何十件も検索するようになったら、何を比べて選び直しますか。

## Claudeと答え合わせしよう

```text
CA01-GENAI-002-H2
results.yml を見て、この検索と答えの作り方で、職員に使ってもらってよいか一緒に考えてください。
```

!!! essential "ここが大事"

    - RAGでは、検索の外れがそのまま答えの外れになる。答えが書いてある「条」の単位で測る
    - 外れた質問を読んで、原因（ここでは、いつの話かが第1条にしかない）に合わせて分け方を直す
    - 入れるときと探すときは、同じ埋め込みのモデル・同じ次元を使う。権限は、検索に要るもの（`GetVectors`も）を確かめて絞る

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `aws: error: argument command: Invalid choice … s3vectors` | AWS CLIが古い。v2を新しくする |
| `ValidationException`（次元が合わない） | 索引の次元（1024）と、埋め込みの`dimensions`が同じか |
| `query_vectors`で`AccessDeniedException` | メタデータを返すときは、`s3vectors:GetVectors`の権限も要る |
| `converse`で、モデルが見つからない | `modelId`に、推論プロファイル（`jp.`で始まる）を渡したか。リージョンは東京か |
| 正解率が教材と少し違う | 埋め込みのモデルの更新で、近さが少し変わることがある。外れた質問の傾向を見る |

## 片付け

03でも、この索引を使います。9章を続けないときは、索引とベクトルバケットを消します。

```bash title="一般形"
aws s3vectors delete-index --vector-bucket-name バケット名 --index-name 索引名   # 索引を消す
aws s3vectors delete-vector-bucket --vector-bucket-name バケット名            # ベクトルバケットを消す
```

```bash
aws s3vectors delete-index --vector-bucket-name uitho-hoshizora-自分で決めた6文字 --index-name rules
aws s3vectors delete-vector-bucket --vector-bucket-name uitho-hoshizora-自分で決めた6文字
```

!!! next "次のレッスン"

    次は、22問の評価を自動で採点する仕組みを作ります。そのうえで、Bedrock Guardrailsで、答えない話題と個人情報を止め、効き目を採点で確かめます。
