# 教材づくりへの参加方法

誤字の修正、分かりにくい説明の改善、動かないコマンドの報告など、どんな貢献も歓迎します。

## 報告だけしたいとき

[Issue](https://github.com/TakaraKagei/ultimate-it-hands-on-cloud/issues/new/choose) から「教材の誤りを報告する」または「改善の提案」を選んでください。

## 修正を提案するとき（Pull Request）

1. このリポジトリをForkし、ブランチを作って修正します。
2. 公開元（`TakaraKagei/ultimate-it-hands-on-cloud`）の `main` に向けて Pull Request を作ります。
3. 自動チェックが通ることを確認します。

ローカルでのチェック方法：

```bash
source .venv/bin/activate
pip install -r requirements.txt
python 2-materials/tools/check_content.py
python 2-materials/tools/check_exercises.py
zensical build --strict
npm ci && npm run lint
```

## 書き方のルール

- 設計とルールは [`3-documents/`](../3-documents/) にあります。特に [`PROJECT_RULES.md`](../3-documents/PROJECT_RULES.md) と [`LESSON_TEMPLATE.md`](../3-documents/LESSON_TEMPLATE.md) を読んでください。
- 教材本文は `2-materials/lessons/`、答え合わせは `2-materials/answers/`、演習の動作確認は `2-materials/checks/` にあります。学習者の作業フォルダ `1-workspace/` には、演習で使うデータだけを置きます（完成したコードや雛形は置きません）。
- 文章は中学生でも読みやすく、内容は実務で通用する正確さにします。
- コマンドやコードは、実際に実行して確かめたものだけを書きます。

## ライセンス

貢献した内容は、文章・図は CC BY 4.0、コードは MIT で公開されることに同意したものとみなします。
