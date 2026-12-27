# 作業フォルダ（1-workspace）

ここは、あなたが手を動かす場所です。VS Codeでは、このフォルダを開いて学習します。

## このフォルダの使い方

- `aws/`（AWSコース）と`gcp/`（Google Cloudコース）に分かれています。選んだコースのフォルダで作業します。
- レッスンを進めながら、章とレッスンの番号が付いたフォルダ（例：`aws/01-web/02-console/`）を自分で作り、その中にファイルを作ります。
- フォルダの番号と名前は、教材サイトの章・レッスンと同じです。迷ったら、レッスンの最初にある「このレッスンで使うファイル」を見ます。
- 最初から置いてあるのは、演習で使うデータや、調べる対象のプログラム（レビューする、不具合のあるコードなど）だけです。

## よく使うコマンド

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
source ../.venv/bin/activate        # 仮想環境を使い始める（VS Codeのターミナルなら自動）
python check.py CA01-WEB-002-H1    # 演習の動作確認（問題IDはレッスンに書いてあります。Google Cloudは CG01-）
python check.py                     # 動作確認がある問題の一覧
python diagram.py 構成図.drawio      # 構成図の中身を、AIが読むのと同じように文字で表示する
```

## progress/

自分だけのノートを、章ごとに書きためる場所です（`note_04.md`など）。`README.md`と`TEMPLATE.md`以外は、GitHubに送られません。
