# Ultimate IT Hands-on

Ultimate IT Hands-on のクラウド編のリポジトリ。初級編・中級編（別リポジトリ）の次に進む実践教材。教材本文は日本語。章ごとに違う架空のお客さまの案件を、要件から組み立てる。

**AWSコースとGoogle Cloudコースの2つに分かれている。** 学習者は最初にどちらかを選び、そのクラウドだけで最後まで進む。フォルダは `aws/` と `gcp/` で分かれ、問題IDは `CA01-`（AWS）と `CG01-`（Google Cloud）で始まる。

## 役割の切り替え

このリポジトリでは、Claude Code を2つの役割で使う。

- **学習者の答え合わせ（先生役）**：メッセージに問題ID（例：`CA01-WEB-001-Q2`、`CG01-DATA-004-H1`）が含まれていたら、`tutor` スキルの手順に従う。学習者は `/tutor` で明示的に呼ぶこともある。
- **教材の制作**：ユーザーが `/authoring` を実行したときだけ、制作ルールに従って教材を作る。

学習者から明示的に頼まれない限り、教材・課題・学習者のファイルを編集しない。

## フォルダ構成

| パス | 内容 |
|---|---|
| `1-workspace/` | 作業フォルダ。学習者が自分でフォルダ・ファイルを作ってコードを書く。演習のデータ、`check.py`（動作確認の入口）、`progress/`（学習者の個人メモ。Git管理外）がある |
| `2-materials/lessons/` | 教材本文（Markdown）。サイトに表示される。`aws/`・`gcp/` の下に章のフォルダ |
| `2-materials/answers/` | 模範解答と答え合わせの観点。答え合わせの根拠にする（サイトには非表示） |
| `2-materials/checks/` | 演習の動作確認（`exercise.yml` とテスト）。`1-workspace` と同じ章・レッスンのフォルダ構成 |
| `2-materials/ids.yml` | レッスンIDの台帳 |
| `2-materials/tools/` | 検査スクリプト |
| `3-documents/` | 設計書。方針は `3-documents/DECISIONS.md` |

## ID の形式

`CA01-WEB-003-Q1` ＝ コース（`CA`＝AWS、`CG`＝Google Cloud）と第1版・分野コード・レッスン番号・問題種別（Q=思考問題、H=ハンズオン、R=調査/レビュー、D=構成図）と番号。

- レッスンのページ：`2-materials/ids.yml` で引く（front matter の `id` と一致）
- 答え合わせの観点：`2-materials/answers/<aws か gcp>/<分野コード小文字>/<レッスンID>.md` の「## 問題ID」見出し
- 学習者のファイル：`1-workspace/<aws か gcp>/<章フォルダ>/<レッスンのファイル名>/`（例：`1-workspace/aws/01-web/02-console/`）。演習ごとの場所は `2-materials/checks/**/exercise.yml` の `target`

## よく使うコマンド

```bash
source .venv/bin/activate          # 仮想環境
zensical serve                     # 教材サイトをローカルで起動（http://localhost:8000）
zensical build --strict            # サイトのビルド
python 2-materials/tools/check_render.py       # ビルドしたサイトで、太字・箇条書きの崩れの検査
python 2-materials/tools/check_content.py      # ID・front matter・答え合わせファイルの検査
python 2-materials/tools/check_exercises.py    # 演習の検査（模範解答は合格・何もない状態は不合格）
python 2-materials/tools/check_intro.py        # 新しい書き方の一般形を、使う前に示しているか（Python・コマンド・SQL）
cd 1-workspace && python check.py <問題ID>      # 学習者の演習の動作確認（例：CA01-WEB-002-H1）
```

## 安全のルール

- GitHub への push、公開設定の変更、クラウドリソースの作成、課金が発生する操作は、ユーザーの明示的な許可なしに行わない。
- APIキー・パスワード・秘密鍵・個人情報をファイルやコミットに含めない。`.env` は読まない。
- 技術的な説明は、公式ドキュメントや実行結果で確かめる。確かめていないことを事実として断定しない。
- 教材の制作でクラウドに作るものは、名前の頭と印（タグ・ラベル `project=uitho-cloud`）を付け、確かめたらその日のうちに削除する。それ以外のリソースには触れない。アカウントIDなどの個人の情報を、公開するファイルに入れない。
