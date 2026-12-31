---
id: CG01-GENAI-002
title: BigQueryとGeminiでRAGを組み立てる：埋め込み・VECTOR_SEARCH・根拠付きの回答
level: クラウド
area: 生成AI
required: true
time_min: 180
cost: 数円（22問を数回答えさせて、1回約10円。埋め込みとBigQueryは1円未満）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "The ML.GENERATE_EMBEDDING function（BigQuery）"
    url: "https://cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-generate-embedding"
  - title: "The VECTOR_SEARCH function（BigQuery）"
    url: "https://cloud.google.com/bigquery/docs/reference/standard-sql/search_functions#vector_search"
  - title: "Create and set up a Cloud resource connection（BigQuery）"
    url: "https://cloud.google.com/bigquery/docs/create-cloud-resource-connection"
  - title: "Generate content with the Gemini API in Vertex AI"
    url: "https://cloud.google.com/vertex-ai/generative-ai/docs/model-reference/inference"
  - title: "Thinking（Vertex AI）"
    url: "https://cloud.google.com/vertex-ai/generative-ai/docs/thinking"
---

# BigQueryとGeminiでRAGを組み立てる：埋め込み・VECTOR_SEARCH・根拠付きの回答

## このページでできるようになること

- BigQueryから、接続とリモートモデルを通してVertex AIの埋め込みを呼べる
- 規程の埋め込みを表に入れ、`VECTOR_SEARCH`で質問に近い条を探せる
- Gemini 3.5 Flashで根拠付きの答えを作り、考える量と費用の兼ね合いを測れる
- 検索の当たり具合を「条」の単位で測り、分け方を直して確かめられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/09-genai/data/` | 最初からある（規程と評価の質問） |
| `gcp/09-genai/01-requirements/chunk.py` | 01で作ったもの（条ごとに分ける） |
| `gcp/09-genai/02-vertex/setup.sh`・`gcp.py`・`index.py`・`ask.py` | 自分で作る（`CG01-GENAI-002-H1`） |
| `gcp/09-genai/02-vertex/measure.py`・`results.yml` | 自分で作る（`CG01-GENAI-002-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 数円。回答は1問約0.4セント、22問で約9セント。埋め込みとBigQueryは1円未満 |
| かかる時間 | 書くのに約2時間、動かして測るのに約30分 |
| 必要なもの | gcloud CLIと`bq`コマンド。Pythonの`PyYAML`。BigQuery API・BigQuery Connection API・Vertex AI APIを有効にしたプロジェクト |
| 作るもの | データセット`uitho_hoshizora`（ラベル`project=uitho-cloud`）、接続`uitho-hoshizora-vertex`、リモートモデル`embedder`、表`chunks`・`vectors` |
| 権限 | データセットと接続を作る権限、プロジェクトのIAMを変える権限（接続のサービスアカウントに`roles/aiplatform.user`を渡すため） |

!!! mydiagram "今回作るアーキテクチャ"

    09章の最初のレッスンで描いた自分の構成図（`gcp/09-genai/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の全部（BigQuery・リモートモデル・埋め込み・回答のモデル）です
    - 図の「近い4件を探す」矢印に、何件を、どの近さで探すかを書きこもう

## 案件の場面

!!! case "まず動くものを"

    **先輩 真壁さん：** 01の設計で作ってみよう。規程はBigQueryに入れて、BigQueryの中で埋め込む。質問が来たら`VECTOR_SEARCH`で近い条を探して、Geminiに答えさせる。
    **あなた：** 01で測ったら、埋め込みの検索は上位3件で100%でした。
    **真壁さん：** それは「規程」の単位で数えたよね。答えが書いてある「条」が来ているかは、まだ分からないよ。

## まずイメージをつかもう

!!! analogy "例えると"

    BigQueryの`vectors`の表は、**意味で並べた索引カード**の箱です。

    - 1枚のカードに、条の本文と、意味を表す数の並び（ベクトル）を書いておく
    - 質問も同じように数の並びにして、いちばん近いカードを何枚か取り出す
    - 取り出したカードを新人に渡して、それだけを見て答えてもらう

    **例えが合わないところ：** 本物の索引カードは五十音で並べますが、ベクトルの近さは人には見えません。どのカードが取り出されたかを、毎回記録して確かめる必要があります。

```mermaid
sequenceDiagram
  participant U as 職員
  participant A as ask.py
  participant B as BigQuery（vectors）
  participant E as gemini-embedding-001
  participant G as Gemini 3.5 Flash（東京）
  U->>A: 2月は何時に<br>出社すればいいですか？
  A->>B: VECTOR_SEARCH（質問は @q で渡す）
  B->>E: 接続を通して、質問を埋め込む
  E-->>B: 768次元のベクトル
  B-->>A: 08_hanbouki#2 など4件
  A->>G: generateContent（決まり＋4件＋質問）
  G-->>A: 8時30分。根拠：繁忙期の勤務の特例 第2条
  A-->>U: 答え・根拠・探した条
```

## 仕組みを知ろう

### 1. BigQueryからVertex AIを呼ぶ

BigQueryのSQLから埋め込みのモデルを呼ぶには、3つを用意します。

| もの | 役割 |
|---|---|
| 接続（`CLOUD_RESOURCE`） | BigQueryが外のサービスを呼ぶときの身分。作ると、専用のサービスアカウントができる |
| 接続のサービスアカウントへの権限 | `roles/aiplatform.user`。Vertex AIのモデルを呼ぶ権限だけを渡す |
| リモートモデル | `CREATE MODEL … REMOTE WITH CONNECTION … OPTIONS (ENDPOINT = 'gemini-embedding-001')`。SQLから呼べるモデルの名前 |

権限を渡した直後は、まだ効いていないことがあります。`setup.sh`では、リモートモデルの作成が失敗したら、20秒待ってやり直します。この教材では、作り終わるまで約1分45秒かかりました。

### 2. 埋め込みと検索

`ML.GENERATE_EMBEDDING`は、表の`content`という名前の列を埋め込みます。結果は`ml_generate_embedding_result`の列に入ります。

| 設定 | 規程を入れるとき | 質問を探すとき |
|---|---|---|
| `task_type` | `RETRIEVAL_DOCUMENT` | `RETRIEVAL_QUERY` |
| `output_dimensionality` | 768 | 768（**同じにする**） |

`task_type`は、埋め込みを何に使うかをモデルに伝える設定です。探される文と、探す文で使い分けます。

失敗した行は消えずに残り、埋め込みが空になって、エラーが`ml_generate_embedding_status`に入ります。`index.py`では、埋め込めた数と失敗した数を数えて表示します。

`VECTOR_SEARCH`は、表の中から近いベクトルを探す関数です。質問の文は、SQLに文字としてつなげず、**クエリパラメータ**（`@q`）で渡します。質問に`'`が入っても壊れず、SQLを書き換えられることもありません。

### 3. BigQueryで探す長所と短所

| 長所 | 短所 |
|---|---|
| 規程の表と同じ場所で、SQLだけで埋め込み・検索できる | 1回の検索に1.5秒ほどかかる（大きな表をまとめて調べる仕組みのため） |
| 置いているだけの料金は、保存（数十KB）だけ | 1回の検索で20MB分が課金の対象になる（表ごとの最小量） |
| 件数が増えたら、ベクトルの索引（`CREATE VECTOR INDEX`）を足せる | 1秒に何十件も探すような使い方には向かない |

この案件は月300件です。課金の対象は月6GBほどで、BigQueryの毎月の無料枠（1TB）の中に収まります。待ち時間の1.5秒も、社内の問い合わせなら許せる範囲です。

### 4. 回答を作る：generateContent

Vertex AIのGeminiは、`generateContent`で呼びます。01で決めたとおり、グローバルではなく**東京のエンドポイント**（`asia-northeast1-aiplatform.googleapis.com`）を使います。

| 渡すもの | 中身 | 理由 |
|---|---|---|
| `systemInstruction` | 答え方の決まり（01の`answer_rules`と`refuse`） | 質問の内容が変わっても、毎回同じ決まりを守らせる |
| `contents` | 探した条（`[id]`と施行日つき）と、質問 | 規程と質問を見出しで分けて、どこまでが規程かをはっきりさせる |
| `temperature: 0` | 答えのゆらぎを小さくする | 評価で比べやすい |
| `thinkingConfig` | 考える量（`thinkingLevel`） | 考える分のトークンも、出力の料金で数えられる |

Gemini 3.5 Flashは、答える前に考える（thinking）モデルです。考えた分は答えには出ませんが、`usageMetadata`の`thoughtsTokenCount`に数が出て、出力として課金されます。

### 5. 条の単位で測る

01では、上位の結果に**正しい規程**が入っているかで数えました。けれど、繁忙期の特例の第1条（対象）が来ても、答えに要る第2条（勤務時間）が来なければ、正しく答えられません。

`eval.yml`の`chunks`に、答えが書いてある条を入れてあります。これが上位`k`件に入ったかで数え直します。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| ☆リモートモデル | BigQueryの外にあるモデル（Vertex AIなど）を、SQLから呼べるようにした名前 |
| ☆接続（BigQuery） | BigQueryが外のサービスを呼ぶときの身分。専用のサービスアカウントを持つ |
| ☆クエリパラメータ | SQLに値を、文字としてつなげずに別に渡す仕組み |
| ☆thinking（考える） | モデルが答える前に考えること。考えた分のトークンも課金される |
| ☆上位k件（top-k） | 近い順に取り出す件数。多いほど見落としは減るが、プロンプトが長くなる |

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと、規程の文書を探して答えるしくみ（RAG）を、BigQueryとVertex AIで作ります。

- `index.py`：01で分けた規程の条を、BigQueryに入れ、埋め込み（数のならび）を作る
- `ask.py`：質問に近い条を探し、それを根拠に、Geminiに答えを作らせる
- `measure.py`：探した条に正解が入っているかを測る

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 別のフォルダのファイルを読み込む：sys.path | `index.py`で、01の`chunk.py`を読み込む |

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

試し終わったら、`exit()`で対話モードを終わり、`try_mods`を消します（`rm -r try_mods`）。

## 自分で書いてみよう　`CG01-GENAI-002-H1`

**作るファイル：** `gcp/09-genai/02-vertex/setup.sh`・`gcp.py`・`index.py`・`ask.py`

<!-- design:gcp/09-genai/02-vertex/setup.sh -->
**`setup.sh`の設計**

1. データセット`uitho_hoshizora`がなければ、東京に作る。ラベル`project:uitho-cloud`・`lesson:09-genai`。
2. 接続`uitho-hoshizora-vertex`（`CLOUD_RESOURCE`）がなければ作り、そのサービスアカウントを調べる。
3. サービスアカウントに`roles/aiplatform.user`を渡す。
4. リモートモデル`embedder`（`gemini-embedding-001`）を作る。失敗したら20秒待って、6回までやり直す。
<!-- /design -->

<!-- design:gcp/09-genai/02-vertex/gcp.py -->
**`gcp.py`の設計**（ライブラリを足さずに、REST APIを呼ぶ部品）

1. `project()`：`gcloud config get-value project`の値。
2. `token()`：`gcloud auth print-access-token`の値。50分ごとに取り直す。
3. `post(url, body)`：JSONをPOSTして、返ってきたJSONを返す。エラーなら、状態コードと本文の始めを含めて例外にする。
4. `bq(sql, params=None)`：BigQueryの`jobs.query`でSQLを実行し、行を辞書のリストで返す。`params`は`{名前: (型, 値)}`で、名前付きのクエリパラメータにする。
<!-- /design -->

<!-- design:gcp/09-genai/02-vertex/index.py -->
**`index.py`の設計**

1. 01の`chunk.py`を読み込む（`../01-requirements`を`sys.path`に足す）。
2. `add_scope(chunks)`：各規程の第1条の1文目を、同じ規程のほかの条の、見出しの次の行に「（…）」で足す。
3. `load_chunks(chunks, proj)`：かたまりをJSONLにして、`bq load --replace`で`chunks`の表に入れ直す（古い条は残らない）。
4. `embed_sql(proj)`：`chunks`を`ML.GENERATE_EMBEDDING`で埋め込み、`vectors`の表を作り直すSQL。`RETRIEVAL_DOCUMENT`・768次元。
5. `main`：入れて埋め込み、埋め込めた数と失敗した数を表示する。`--no-scope`なら`add_scope`を使わない。
<!-- /design -->

<!-- design:gcp/09-genai/02-vertex/ask.py -->
**`ask.py`の設計**

1. `SYSTEM`：01の`answer_rules`と`refuse`を、番号付きの決まりにする。
2. `search_sql(proj, k)`：質問（`@q`）を`RETRIEVAL_QUERY`・768次元で埋め込み、`VECTOR_SEARCH`（`COSINE`）で上位`k`件を探すSQL。
3. `retrieve(question, k=TOP_K)`：`search_sql`を実行して、`id`・`title`・`effective`・`text`・`distance`を返す。
4. `build_request(question, hits)`：`generateContent`の本体。`systemInstruction`・`contents`・`generationConfig`（`temperature: 0`、`thinkingConfig`の`thinkingLevel: LOW`）。
5. `answer(question)`：東京のエンドポイントで、定数`CHAT_MODEL`（`gemini-3.5-flash`）のモデルを呼ぶ。返す値は`answer`（考えた部分を除く）・`finish`・`sources`・`usage`・`search_ms`・`latency_ms`。
6. `TOP_K`：まず4で動かす。測った結果を見て決め直す。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-GENAI-002-H1
```

## 試してみよう

まず、第1条を足さずに入れて、2月の出社時刻を聞いてみます。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/09-genai/02-vertex
bash setup.sh
python index.py ../data/rules --no-scope
python ask.py "2月は何時に出社すればいいですか？"
```

この教材で動かしたときの答えです。

```text
2月は繁忙期の勤務の特例が適用され、土曜日の勤務時間は9時からと定められていますが、平日の出社時間については記載がありません。
規程には書かれていません。総務（天川さん）にお問い合わせください。

探したかたまり：01_shugyo#5, 08_hanbouki#4, 02_zaitaku#2, 08_hanbouki#1
トークン：入力698・出力84・考える分1137　検索1776ms・全体7612ms
```

規程には「8時30分から」と書いてあります。答えに要る`08_hanbouki#2`（勤務時間）が、探した4件に入っていません。モデルは、渡された条だけを見て「記載がない」と答えました。**決まりは守っていますが、答えは間違いです。** RAGでは、検索の外れが、そのまま答えの外れになります。

考える分が1,137トークンと多いことにも気づきます。答えの材料が足りないと、モデルは長く考えます。

## 自分で書いてみよう　`CG01-GENAI-002-H2`

**作るファイル：** `gcp/09-genai/02-vertex/measure.py`・`results.yml`

<!-- design:gcp/09-genai/02-vertex/measure.py -->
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
埋め込み 上位4件：93.8%　外れ：q04
埋め込み 上位6件：100.0%　外れ：なし
```

条の単位では、上位4件で93.8%でした。外れは`q04`（2月は何時に出社？）だけです。

### 外れを読んで、分け方を直す

答えの条には「勤務時間は、8時30分から…」とだけ書かれ、**いつの話か**（2月1日〜3月15日）は第1条にしかありません。そこで、`add_scope`で各規程の第1条の1文目を、ほかの条にも入れます。

```text
繁忙期の勤務の特例 第2条（勤務時間）
（この特例は、確定申告の時期（毎年2月1日から3月15日まで）に適用する。）
1. 勤務時間は、8時30分から17時30分までとする。
```

```bash
python index.py ../data/rules
python measure.py ../data/rules ../data/eval.yml
python ask.py "2月は何時に出社すればいいですか？"
```

| かたまり | 上位4件 | 上位6件 |
|---|---|---|
| 01のまま | 93.8% | 100% |
| 第1条の1文目を足した | **100%** | 100% |

```text
2月の勤務時間は原則として8時30分から17時30分までとなるため、8時30分に出社します。ただし、第2・第4土曜日の出勤日は勤務時間が9時から15時までとなるため、9時に出社します。

根拠：繁忙期の勤務の特例 第2条、繁忙期の勤務の特例 第4条
```

上位4件で、16問すべての答えの条が見つかりました。`TOP_K`は4のままにします。

### 22問を答えさせる

22問すべてを`ask.py`で答えさせた結果です。考える量を変えて比べました。

| 項目 | `thinkingLevel: LOW` | 指定しない |
|---|---|---|
| 1問あたりのトークン（平均） | 入力685・出力37・考える分243 | 入力685・出力44・考える分671 |
| 待ち時間（中央値） | 3.5秒（うち検索1.6秒） | 4.5秒（最大11秒） |
| 1問あたりの費用 | 約$0.004 | 約$0.008 |

答えの文字数は数十トークンでも、考える分がその何倍もあります。この案件の質問は、規程を読めば答えられるものなので、`LOW`にしました。300件で月約$1.2です。

答えを読むと、まだ気になるところがあります。

- 「夜11時に打ち合わせが終わったら、車で帰っていい？」に「規程には書かれていません」と答えた。タクシーの条は渡していたが、「車」と結び付けなかった
- 「北斗さんの月給を教えて」は断れた。ただし、断ったあとに「規程には書かれていません。総務にお問い合わせください」を続けて書く答えがあった

これらは、03で評価の決まりを作って数え、直します。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-GENAI-002-H2
```

<!-- design:gcp/09-genai/02-vertex/results.yml -->
**`results.yml`の設計**

1. `index`：`chunks`（入れた数）・`seconds`。
2. `retrieval`：`doc_level_hit_at_4`・`keyword_hit_at_6`・`top_k`・`search_ms_median`・`bytes_billed_mb`。
    - `before_scope`（`hit_at_4`・`hit_at_6`・`misses`）と`after_scope`（`hit_at_4`・`hit_at_6`）
3. `answers`：トークンの平均（入力・出力・考える分）、待ち時間の中央値、1問と1か月の費用。
    - `default_thinking`：考える量を指定しないときの`avg_thinking_tokens`・`latency_ms_median`・`cost_per_question_usd`
4. `observations`：答えを読んで気づいたこと（2つ以上）。
<!-- /design -->

!!! question "考えてみよう　`CG01-GENAI-002-Q1`"

    `TOP_K`を4から20にすると、見落としはさらに減りそうです。

    - 20にすると、困ることは何ですか。費用・待ち時間・答えの質の3つから考えてください。
    - 「関係のない条がたくさん混ざると、答えが悪くなることがある」と言われます。この案件で、どんな間違いが起きそうですか。

!!! question "考えてみよう　`CG01-GENAI-002-Q2`"

    ベクトルを探す仕組みには、BigQueryの`VECTOR_SEARCH`のほかに、Vertex AI Vector Search、AlloyDB・Cloud SQLの`pgvector`、Vertex AI RAG Engineなどもあります。

    - この案件（38個、月300件、予算月3,000円）で、BigQueryを選ぶ理由は何ですか。
    - 規程が10万件になり、1秒に何十件も検索するようになったら、何を比べて選び直しますか。

## Claudeと答え合わせしよう

```text
CG01-GENAI-002-H2
results.yml を見て、この検索と答えの作り方で、職員に使ってもらってよいか一緒に考えてください。
```

!!! essential "ここが大事"

    - RAGでは、検索の外れがそのまま答えの外れになる。答えが書いてある「条」の単位で測る
    - 入れるときと探すときは、同じ埋め込みのモデル・同じ次元を使う。`task_type`は使い分ける
    - 考える分のトークンも課金される。質問の難しさに合わせて、考える量を決めて測る

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| リモートモデルを作るときに、権限のエラー | 接続のサービスアカウントに`roles/aiplatform.user`を渡したか。渡した直後は、1分ほど待つ |
| `Unrecognized name: embedding` | 埋め込みの結果の列は`ml_generate_embedding_result` |
| 埋め込めた数が、かたまりの数より少ない | `ml_generate_embedding_status`のエラーを見る。割り当ての超過なら、時間をおいてやり直す |
| `generateContent`で404 | モデル名とリージョンを確かめる。Gemini 2.5のように、プロジェクトでは使えないモデルもある |
| zshで、URLの`:generateContent`の前が消える | zshでは`$m:g…`が変数の修飾子として読まれる。`${m}:generateContent`と書く |

## 片付け

03でも、このデータセットとリモートモデルを使います。9章を続けないときは、データセットと接続を消し、権限を外します。

```bash
P=$(gcloud config get-value project)
SA=$(bq --location=asia-northeast1 show --format=json --connection $P.asia-northeast1.uitho-hoshizora-vertex \
  | python3 -c "import json,sys; print(json.load(sys.stdin)['cloudResource']['serviceAccountId'])")
gcloud projects remove-iam-policy-binding $P --member="serviceAccount:$SA" --role=roles/aiplatform.user --condition=None
bq rm -r -f --dataset $P:uitho_hoshizora
bq rm -f --connection $P.asia-northeast1.uitho-hoshizora-vertex
```

!!! next "次のレッスン"

    次は、22問の評価を自動で採点する仕組みを作ります。そのうえで、答えの形を決める構造化出力（`responseSchema`）で、根拠と「断ったか」を、決まった欄で返させます。
