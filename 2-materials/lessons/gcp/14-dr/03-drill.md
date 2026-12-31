---
id: CG01-DR-003
title: 災害対策の訓練：大阪でDBを戻し、RTOを測る
level: クラウド
area: 災害対策
required: true
time_min: 150
cost: 約2円（大阪で Cloud SQL を30分ほど）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-25
sources:
  - title: "Cloud SQL：Restore an instance（別のリージョンへの復元）"
    url: "https://cloud.google.com/sql/docs/postgres/backup-recovery/restoring"
  - title: "gcloud sql backups restore"
    url: "https://cloud.google.com/sdk/gcloud/reference/sql/backups/restore"
  - title: "Disaster recovery planning guide（Google Cloud）"
    url: "https://cloud.google.com/architecture/dr-scenarios-planning-guide"
---

# 災害対策の訓練：大阪でDBを戻し、RTOを測る

## このページでできるようになること

- 東京が使えない前提で、大阪のバックアップから新しいインスタンスを作れる
- 訓練の決めごとを、ファイルに書いて残せる
- 戻したデータが正しいことを、行数とハッシュで確かめられる
- 訓練の時間を測り、手順書のRTOと比べられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/14-dr/02-backup/db/journaldb.py` | 02で使ったもの（つなぐ・要約を出す） |
| `gcp/14-dr/03-drill/drill/expected.json` | 02で保存した要約（行数とハッシュ） |
| `gcp/14-dr/03-drill/drill/drill.yml` | 自分で作る（`CG01-DR-003-H1`） |
| `gcp/14-dr/03-drill/drill/drill.py` | 自分で作る（`CG01-DR-003-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 約2円。大阪のCloud SQL（db-f1-micro）は1時間$0.0137 |
| かかる時間 | 書くのに約1時間、訓練に約25分 |
| 必要なもの | 02で作ったもの（大阪に置いたバックアップと、DBのパスワード） |
| 作るもの | 大阪のCloud SQLのインスタンス（訓練のときにバックアップから作り、終わったら消す） |

!!! mydiagram "今回作るアーキテクチャ"

    14章の最初のレッスンで描いた自分の構成図（`gcp/14-dr/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図の大阪の側で DB を戻す訓練をします。大阪のバックアップから Cloud SQL を作ります
    - 戻すのにかかった時間を、図の大阪の側に書きこもう

## 案件の場面

!!! case "本当に戻せますか"

    **代表 伊呂波さん：** お客さまに「東京で地震があっても、1営業日で再開します」と言ってよいですか。
    **先輩 真壁さん：** 言う前に、一度やってみましょう。大阪に置いたバックアップから、大阪に新しいDBを作れるかを確かめます。

## まずイメージをつかもう

```mermaid
sequenceDiagram
  participant Y as あなた（drill.py）
  participant G as gcloud
  participant N as Cloud SQL（大阪・新しいインスタンス）
  Y->>G: 大阪の、いちばん新しいバックアップを選ぶ
  Y->>G: バックアップの名前で、大阪の新しいインスタンスに戻す
  G->>N: 作る（約20分）
  Y->>N: つないで、行数とハッシュを比べる
```

## 仕組みを知ろう

### 1. 新しいインスタンスに戻す

`gcloud sql backups restore`は、バックアップを別のインスタンスに戻せます。リージョンや大きさを変えて新しいインスタンスに戻すには、バックアップを**名前**（`projects/…/backups/…`）で指定します。番号（`id`）で指定すると、次のように断られました。

```text
Overrides are only supported for backup name based restore to new instance.
Unsupported flags: ['region', 'tier', 'edition', 'ssl_mode', 'authorized_networks']
```

名前は、`gcloud sql backups list --filter=instance:<インスタンス>`で分かります（`--instance`を付けたときとは、出てくる形が違う）。

### 2. 元のインスタンスを上書きしない

同じインスタンスに戻すと、いまのデータが消えます。訓練では、必ず新しいインスタンスに戻します。消したインスタンスの名前は、しばらく使えないので、訓練ごとに番号を変えます。

### 3. 戻したデータを確かめる

DBが動いただけでは、戻せたとは言えません。02で取った要約（行数と、中身から作ったハッシュ）と比べます。同じなら、バックアップを取ったときのデータが、そのまま戻っています。利用者とパスワードも、バックアップのときのものが戻ります。

### 4. 決めごとをファイルに残す

どのバックアップから、どこへ、どんな形で戻すかを`drill.yml`に書きます。次の訓練でも、同じ条件で比べられます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| ☆DR訓練 | 災害が起きたつもりで、実際に戻してみる練習 |
| ☆復元 | バックアップから、インスタンスを作ること |
| ☆ハッシュ | データから計算した短い値。データが1文字でも違うと、値が変わる |

## 自分で書いてみよう　`CG01-DR-003-H1`

**作るファイル：** `gcp/14-dr/03-drill/drill/drill.yml`

<!-- design:gcp/14-dr/03-drill/drill/drill.yml -->
**`drill.yml`の設計**

1. `source_instance`（02のインスタンス）と`target_instance`（`uitho-`で始まる、別の名前）。
2. `region`と`backup_location`：どちらも大阪（`asia-northeast2`）。
3. `tier`（db-f1-micro）・`edition`（ENTERPRISE）・`ssl_mode`（ENCRYPTED_ONLY）。
4. `expected`（比べる要約のファイル）・`rto_goal_minutes`（手順書のDBの分、40）・`delete_after: true`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-DR-003-H1
```

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`drill/drill.py`に、大阪に取ったバックアップから、本当にCloud SQLを戻せるかを試す訓練のプログラムを書きます。

- `pick_backup`：大阪のバックアップのうち、成功したものを選ぶ
- `restore_command`：戻すための`gcloud`のコマンドを作る
- `run`：戻して、つないで、データが元と同じかを比べる

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 条件に合う最初の1つ：next | `run`で、戻したインスタンスのアドレスから`PRIMARY`のものを選ぶ |
| 2 | やめるときのメッセージ（`raise SystemExit`） | `run`で、戻せるものがないときに止める |

`drill.py`を書く前に、新しく使う書き方を、手元で小さく試します。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 1. 条件に合う最初の1つ：next

**目的：** インスタンスの情報の`ipAddresses`には、種類のちがうアドレスが並んでいます。その中から、つなぐのに使う`PRIMARY`のアドレスを1つ取り出します。

`next(式 for … if 条件)`は、条件に合う最初の1つを取り出します。`ipAddresses`のように、種類の違うものが並んだリストから、1つを選ぶときに使います。

```pycon
>>> inst = {"ipAddresses": [{"type": "OUTGOING", "ipAddress": "203.0.113.9"}, {"type": "PRIMARY", "ipAddress": "203.0.113.5"}]}
>>> next(a["ipAddress"] for a in inst["ipAddresses"] if a["type"] == "PRIMARY")
'203.0.113.5'
>>> msg = "ERROR: (gcloud.sql.backups.restore) The instance is not ready."
>>> msg[-10:]
'not ready.'
```

`文字列[-10:]`は、最後の10文字です。プログラムでは`[-300:]`で、最後の300文字を出します。エラーの説明は長いことがあるので、最後の大事な部分だけを出します。

### やめるときのメッセージ：raise SystemExit

**目的：** バックアップが1つもないときは、訓練を続けられません。理由を表示して、0以外の終了コードで止めます。

`raise SystemExit(値)`は、プログラムを終わらせます。値が文字列なら、画面（エラーの出力）に出して、終了コード1で終わります。値が数なら、その数が終了コードになります（`raise SystemExit(main())`は、`main()`の返した数を終了コードにする書き方です）。`sys.exit(値)`と同じです。別のプログラムとして動かして、終了コードを確かめます。

```pycon
>>> import subprocess, sys
>>> r = subprocess.run([sys.executable, "-c", "raise SystemExit('バックアップがない')"], capture_output=True, text=True)
>>> r.returncode, r.stderr
(1, 'バックアップがない\n')
>>> r = subprocess.run([sys.executable, "-c", "raise SystemExit(2)"])
>>> r.returncode
2
```

試し終わったら、`exit()`で対話モードを終わります。

## 訓練のプログラム　`CG01-DR-003-H2`

**作るファイル：** `gcp/14-dr/03-drill/drill/drill.py`

<!-- design:gcp/14-dr/03-drill/drill/drill.py -->
**`drill.py`の設計**

1. `pick_backup(backups, location)`：`state`が`SUCCESSFUL`で、`location`が合うものを選ぶ。
    - その中で、`backupInterval.endTime`がいちばん新しいもの。なければ`None`
2. `restore_command(cfg, backup_name, my_ip)`：戻すコマンドのリスト。
    - `gcloud sql backups restore <名前> --restore-instance=…`
    - リージョン・形・`--ssl-mode`・`--authorized-networks=<IP>/32`を付ける
3. `compare(expected, actual)`・`timeline(marks)`：AWSの訓練と同じ（違う項目の名前・始まりからの分）。
4. `run`：選ぶ → 戻す → つないで要約を比べる。`rto_minutes`と`within_goal`をJSONで出す。
5. `--cleanup`：訓練で作ったインスタンスを消す。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-DR-003-H2
```

## 使って確かめよう

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/14-dr/03-drill/drill
export DB_PASSWORD=$(cd ../../02-backup/infra && terraform output -raw db_password)
python drill.py --source $(cd ../../02-backup/infra && terraform output -raw instance) --my-ip $MYIP
```

```text
{"timeline_minutes": [["start", 0.0], ["restored", 19.8], ["verified", 19.8]], "rto_minutes": 19.8,
 "within_goal": true, "actual": {"rows": 2000, "sha256_16": "6c6513086e85a1e4", ...}, "diff": []}
```

- 大阪のバックアップから、約20分で新しいインスタンスができました
- 元の利用者とパスワードで、そのままつながりました
- 行数とハッシュが、02で取った要約と同じでした（`diff`が空）

手順書では、DBを戻すのに40分を見ていました。実際は約20分でした。ただし、アプリを作る・DNSを切り替えるところは、まだ測っていません。手順書の`drills`に、測った分と、測っていないことを書き残します。

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `Overrides are only supported for backup name based restore` | バックアップを番号ではなく、名前で指定したか |
| 名前が見つからない | `--filter=instance:<名前>`で一覧を出したか |
| 同じ名前で作れない | 消した名前は、しばらく使えない。`target_instance`の番号を変える |
| 戻したDBにつながらない | `--authorized-networks`の`my_ip`。CAの証明書は、新しいインスタンスのものを使う |

!!! question "考えてみよう　`CG01-DR-003-Q1`"

    訓練のRTOは約20分でしたが、手順書の災害の合計は205分です。

    - 残りの時間がかかるのは、どの手順ですか。
    - いちばん短くできるのはどこですか。何をすれば短くなりますか。

!!! question "考えてみよう　`CG01-DR-003-Q2`"

    訓練で戻したデータは、02でバックアップを取った時点のものでした。本当の災害のときに失うデータは、どのくらいになりますか。どう説明しますか。

## Claudeと答え合わせしよう

```text
CG01-DR-003-H2
drill.py を見て、乗っ取りのとき（書き出しから戻す）の訓練にするには、何を変えればよいか、一緒に考えてください。
```

!!! essential "ここが大事"

    - 訓練は、大阪に置いたものだけで行う
    - 新しいインスタンスに戻すときは、バックアップを名前で指定する
    - 動いたかではなく、データが同じかを確かめる
    - 時間を測り、手順書と比べる。測っていないことも書き残す

## 片付け

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/14-dr/03-drill/drill
python drill.py --cleanup                # 約2分
gcloud sql instances list                # 02 のインスタンスだけになった
```

続けて、02の片付けをします。消したあと、`gcloud sql backups list`で、バックアップも残っていないことを確かめました。

これで14章は終わりです。ラベル`project=uitho-cloud`で、残っているものがないか確かめます。

!!! next "次の章"

    次は、費用の最適化です。請求を読み、ラベルで配り、無駄を見つけて減らします。
