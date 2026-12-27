---
id: CG01-CNTR-003
title: CI/CDで届ける：試験・Cloud Runへのリリース・自動で戻す
level: クラウド
area: コンテナのAPI
required: true
time_min: 240
cost: 約2円／時間（02の最小インスタンス）。GitHub Actionsは無料枠の中
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Security hardening for GitHub Actions（OpenID Connect）"
    url: "https://docs.github.com/en/actions/concepts/security/openid-connect"
  - title: "GitHub-hosted runners reference（arm64 runners）"
    url: "https://docs.github.com/en/actions/reference/runners/github-hosted-runners"
  - title: "Rollbacks, gradual rollouts, and traffic migration（Cloud Run）"
    url: "https://cloud.google.com/run/docs/rollouts-rollbacks-traffic-migration"
  - title: "Cloud Run IAM roles"
    url: "https://cloud.google.com/run/docs/reference/iam/roles"
---

# CI/CDで届ける：試験・Cloud Runへのリリース・自動で戻す

## このページでできるようになること

- 試験に通ったコミットだけを、Cloud Runへ自動で届けるワークフローを書ける
- リリース用の権限を、「そのリポジトリ・そのサービス・そのサービスアカウントだけ」に絞れる
- 失敗したリリースを見つけて戻す仕組みを作り、本当に戻ることを確かめられる
- トラフィックを流さずに出してから切り替える（`--no-traffic`）流れを説明できる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/03-cntr/app/` | 01・02で使ったアプリと`Dockerfile` |
| `gcp/03-cntr/03-cicd/repo/` | 自分で作る：練習用のリポジトリの中身（`app/`をコピーし、ワークフローを書く） |
| `gcp/03-cntr/03-cicd/repo/.github/workflows/release.yml` | 自分で作る（`CG01-CNTR-003-H1`） |
| `gcp/03-cntr/03-cicd/oidc/` | 自分で作る（`CG01-CNTR-003-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 02のCloud Run（最小インスタンス1つ）を置いているあいだ、1時間に約2円。GitHub Actionsは、無料のプランでも月2,000分まで無料（プライベートリポジトリ） |
| かかる時間 | 1回のリリースで約2分 |
| 必要なもの | 01章（`CG01-WEB-004`）で作ったような、練習用のGitHubリポジトリ。02の`deploy.sh`で環境を作っておく |
| 気をつけること | リポジトリ変数の値（プロジェクトIDなど）を、ワークフローのファイルに直接書かない |

!!! mydiagram "今回作るアーキテクチャ"

    03章の最初のレッスンで描いた自分の構成図（`gcp/03-cntr/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図の「開発者がイメージを置く」矢印が、CI/CD（試験・ビルド・リリース）に変わります
    - 図に、GitHub Actions と、失敗したら前の版に戻す流れを描き足そう

## 案件の場面

!!! case "手で出すのをやめたい"

    **お客さま 久保さん：** 新しい版を出すたびに、真壁さんに頼んでいます。担当の2人だけで、安心して出せるようにしたいです。
    **先輩 真壁さん：** mainに入れたら、試験してから出す。失敗したら、利用者に影響が出る前に止めるか、すぐ戻す。そこまでを自動にしよう。

## まずイメージをつかもう

!!! analogy "例えると"

    CI/CDは、**お弁当工場の出荷ライン**です。

    - 試験のジョブは、出荷前の味見。味見で落ちたら、トラックに積まない
    - Cloud Runの`--no-traffic`は、お店の裏で店員だけが試食すること。よければ店頭に並べる

    **例えが合わないところ：** 本物の工場では、出荷した商品は戻せません。ソフトウェアは、前の版がそのまま残っているので、すぐ戻せます。

```mermaid
flowchart LR
  P["main に push"] --> T["test<br>イメージを作り、中で動かす"]
  T --> G["gcp<br>amd64 → Artifact Registry"]
  G --> G1["--no-traffic で出す"] --> G2["タグの URL で試す"] --> G3["100% に切り替え"]
  G3 -. "失敗" .-> GB["前のリビジョンへ"]
```

## 仕組みを知ろう

### 1. ジョブを分ける

| ジョブ | すること | 権限 |
|---|---|---|
| `test` | イメージを作り、`STORE=memory`で動かし、`/health`とチェックインを試す。rootで動かないことも確かめる | `contents: read`だけ。クラウドにはログインしない |
| `gcp` | amd64のイメージを作って置く。トラフィックを流さずに出し、試してから切り替える | `id-token: write`（OIDC）と`contents: read` |

ワークフローの先頭は`permissions: {}`にして、要るジョブでだけ足します。`concurrency`で、リリースが同時に2つ走らないようにします。途中で止めると半端な状態が残るので、`cancel-in-progress: false`です。

### 2. リリース用の権限

`oidc/wif.tf`で、次の役割だけを付けます。

| 役割 | 付ける先 |
|---|---|
| `roles/artifactregistry.writer` | 02のリポジトリだけ |
| `roles/run.developer` | 02のサービスだけ（`roles/run.admin`はIAMの設定まで変えられる） |
| `roles/iam.serviceAccountUser` | Cloud Run専用のサービスアカウントだけ |

新しいリビジョンは、02で作った専用のサービスアカウントで動きます。そのアカウントとして動かす権限（`actAs`）が要るので、そのアカウントにだけ`roles/iam.serviceAccountUser`を付けます。

### 3. 利用者に届ける前に試す

`gcloud run deploy`に`--no-traffic`と`--tag candidate`を付けると、新しいリビジョンはできますが、利用者のトラフィックは前のリビジョンのままです。タグを付けたリビジョンには、専用のURL（`https://candidate---...`）ができます。そのURLで`/health`を呼び、返ってきた版（`version`）が今回のコミットかを確かめてから、`update-traffic`で100%を切り替えます。

前のリビジョンは消えずに残るので、切り替えた後でおかしければ、`update-traffic`で前のリビジョンに戻せます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>CI/CD | 変更を自動で試し（CI）、自動で届ける（CD）仕組み |
| <span class="term-star">★</span>リビジョン（Cloud Run） | デプロイのたびにできる、変えられない版。トラフィックの割合を、リビジョンごとに決められる |
| ☆concurrency（GitHub Actions） | 同じグループのワークフローを、同時に1つだけ動かす設定 |
| ☆リビジョンのタグ | リビジョンに付ける名前。タグごとに専用のURLができ、利用者に届けずに試せる |

!!! question "考えてみよう　`CG01-CNTR-003-Q1`"

    このワークフローは、試したあとで100%を一度に切り替えます。

    - 10%だけ新しいリビジョンに流し、様子を見てから100%にする（段階的な切り替え）と、何がよくなりますか。
    - その代わりに、どんな困ることがありますか（例：同じ会員が、続けて違う版に当たる）。この案件では、どちらを勧めますか。

## 自分で書いてみよう　`CG01-CNTR-003-H2`

先に、リリース用の権限を作ります。

**作るファイル：** `gcp/03-cntr/03-cicd/oidc/`の6個

<!-- design:gcp/03-cntr/03-cicd/oidc -->
**`oidc/`の設計**

1. 01章の`CG01-WEB-004`と同じく、信頼はリポジトリの番号と`main`だけ（`attribute_condition`）。
2. プールとプロバイダー。
3. 役割は、リソースの単位で付ける。
    - リポジトリに`google_artifact_registry_repository_iam_member`
    - サービスに`google_cloud_run_v2_service_iam_member`
    - サービスアカウントに`google_service_account_iam_member`
    - プロジェクト全体の役割（`google_project_iam_member`）は使わない
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-CNTR-003-H2
```

## 自分で書いてみよう　`CG01-CNTR-003-H1`

**作るファイル：** `gcp/03-cntr/03-cicd/repo/.github/workflows/release.yml`

<!-- design:gcp/03-cntr/03-cicd/repo/.github/workflows/release.yml -->
**`release.yml`の設計**

1. `on.push.branches: [main]`、`paths`は`app/**`とこのファイル。`permissions: {}`、`concurrency`（`cancel-in-progress: false`）。
2. `env`：`TAG: ${{ github.sha }}`、`NAME: uitho-checkin`。
3. `test`：イメージを作り、`STORE=memory`で動かし、`/health`と`POST /checkins`（201）、rootでないことを試す。
4. `gcp`（`needs: test`）：
    - OIDCでログインし、`--platform linux/amd64`で作って置く
    - 今100%を受けているリビジョンを`PREV`に覚える（タグだけのものは`percent`がない）
    - `gcloud run deploy --no-traffic --tag candidate`、タグのURLで`/health`の版を確かめる
    - `update-traffic --to-revisions 新しいリビジョン=100`。切り替えた後で失敗したときだけ、`PREV`に戻す
5. `actions/checkout`は`persist-credentials: false`。アクションは40文字のハッシュで固定。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-CNTR-003-H1
```

`actionlint`（GitHub Actionsの書き方の検査）も通しておくと、シェルの書き間違いを見つけられます。

### 本物で確かめる

リポジトリの変数（Settings → Secrets and variables → Actions → Variables）を2つ作ります。`GCP_WIF_PROVIDER`・`GCP_PROJECT_ID`です。それから`main`にpushします。

**1回目のリリース**

| ジョブ | かかった時間 |
|---|---|
| test | 29秒 |
| gcp | 1分35秒 |

**失敗するリリース**

「営業時間の設定（環境変数`OPEN_HOURS`）がないと起動しない」変更を入れました。試験のジョブでは`OPEN_HOURS`を渡したので通りますが、Cloud Runには設定していません。その間、URLを0.5秒ごとに呼び続けました。

| 見たもの | 起きたこと |
|---|---|
| Cloud Run | 新しいリビジョンが起動に失敗し、`gcloud run deploy`が18秒でエラーになった。トラフィックは前のリビジョンのまま |
| 利用者 | 1,531回呼んで、**失敗は0回** |

**試してみて直したこと（2つ）**

1. はじめは、失敗したら必ず`update-traffic`で前のリビジョンに戻していました。ところが、新しいリビジョンが壊れたままだと、この`update-traffic`も同じエラーで失敗しました。トラフィックは最初から動いていないので、戻す必要はありません。**切り替えた後の失敗だけ**戻すようにしました。
2. はじめは、リリースごとに`c-コミット`という名前のタグを付けていました。タグはリリースのたびに増え、トラフィックの一覧の先頭が「タグだけのリビジョン」になりました。`PREV`を正しく取れなくなるので、タグは`candidate`の1つに固定し、`percent == 100`のものを`PREV`にしました。

また、Google Cloudのコンソールでは、サービスが「失敗（Ready: False）」と赤く表示されたままでした。利用者には前のリビジョンが届いていて、問題はありません。直した版を出すと、元に戻りました。

**ほかのブランチからは、ログインできない**

`feature/try`ブランチから同じワークフローを動かすと、拒まれました。

```text
... response_message=The given credential is rejected by the attribute condition
```

!!! question "考えてみよう　`CG01-CNTR-003-Q2`"

    起動しない版は、`gcloud run deploy`が18秒でエラーにして、利用者には届きませんでした。

    - では、起動して`/health`も通るが、チェックインのときだけ500を返すバグは、このワークフローで止められますか。
    - 止めるには、タグのURLで何を試せばよいですか。試すときに、本物のデータを汚さない工夫は何ですか。

## Claudeと答え合わせしよう

```text
CG01-CNTR-003-H1
release.yml を見て、失敗したのに成功に見えるところや、権限が強すぎるところがないか確かめてください。
```

!!! essential "ここが大事"

    - 試験に通ったものだけを届ける。権限は、届けるジョブにだけ、届け先のリソースにだけ付ける
    - 「待ったら落ち着いた」は「成功した」ではない。新しい版で落ち着いたかを確かめる
    - 戻す手順も、本物で失敗させて確かめる。試してはじめて見つかる間違いがある
    - 利用者に届ける前に、本番と同じ場所（タグのURL）で試してから切り替える

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `rejected by the attribute condition` | `attribute_condition`の番号とブランチ。`GCP_WIF_PROVIDER`の値 |
| Cloud Runのデプロイで`actAs`の権限がない | Cloud Run用のサービスアカウントに、`roles/iam.serviceAccountUser`を付けたか |
| 切り替えたあと、前のリビジョンに戻せない | `PREV`を、`percent == 100`のリビジョンから取っているか（タグだけのリビジョンを選んでいないか） |

## 片付け

```bash
terraform -chdir=oidc destroy -var ...
# 02 の片付けを行う（Cloud Run のサービス、Artifact Registry、秘密、Firestore のデータ）
gcloud artifacts docker images list asia-northeast1-docker.pkg.dev/$PROJECT_ID/uitho-checkin
```

CI/CDが置いたイメージは、リリースのたびにArtifact Registryで増えていきます。リポジトリごと消すか、古いイメージを消す決まり（クリーンアップポリシー）を付けます。リポジトリの変数も消しておきましょう。

!!! next "次のレベル"

    03章はここまでです。04章では、サーバーを持たない作り（サーバーレス）で、申し込みが一度に集中する受付のシステムを作ります。
