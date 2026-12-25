# 用語辞典

クラウド編の各レッスンの「覚えておく言葉」をまとめたページです。詳しい説明は、「学ぶページ」のレッスンで確認しましょう。

- <span class="term-star">★</span> 説明できる：自分の言葉で説明できるようにする用語
- ☆ 聞いたことがある：名前と大まかな位置づけが分かればよい用語

このページは `tools/build_glossary.py` で自動で作っています。直接編集せず、各レッスンの表を直してください。

## AWSコース

### 00 クラウド特化の始め方

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>非機能要件（Non-functional requirement） | 性能・可用性・セキュリティ・費用・運用など、「どのくらい・どのように」の要件 | [案件の進め方とこのコースの歩き方](../aws/00-start/01-guide.md) |
| <span class="term-star">★</span>制約（Constraint） | 期限・予算の上限・扱わないデータなど、変えられない条件 | [案件の進め方とこのコースの歩き方](../aws/00-start/01-guide.md) |
| ☆Well-Architected Framework | AWSが公開している、よい設計の考え方と点検の観点 | [案件の進め方とこのコースの歩き方](../aws/00-start/01-guide.md) |
| <span class="term-star">★</span>ルートユーザー（Root user） | AWSのアカウントを作った、何でもできる人。MFAを付け、ふだんは使わない | [安全な練習環境を作る](../aws/00-start/02-safe-account.md) |
| <span class="term-star">★</span>予算アラート（Budget alert） | 費用が決めた金額を超えそう・超えたときに届く知らせ。使うのは止めない | [安全な練習環境を作る](../aws/00-start/02-safe-account.md) |
| <span class="term-star">★</span>タグ（Tag） | リソースに付ける「キー＝値」の印。探す・集計する・権限を分けるのに使う | [安全な練習環境を作る](../aws/00-start/02-safe-account.md) |
| ☆コスト配分タグ（Cost allocation tag） | 請求の集計に使うと決めたタグ。有効にすると、タグごとの費用が見られる | [安全な練習環境を作る](../aws/00-start/02-safe-account.md) |
| ☆IAM Identity Center | AWSで、人に一時的な認証情報を渡してログインさせる仕組み | [安全な練習環境を作る](../aws/00-start/02-safe-account.md) |
| <span class="term-star">★</span>リモートの状態ファイル（Remote state） | Terraformの状態ファイルを、S3などの共有の場所に置くこと | [道具をそろえる](../aws/00-start/03-tools.md) |
| <span class="term-star">★</span>状態のロック（State locking） | 2人が同時に`apply`して状態ファイルを壊さないように、使っている間は鍵をかけること | [道具をそろえる](../aws/00-start/03-tools.md) |
| ☆AWS CLIのプロファイル（Profile） | AWS CLIの、アカウント・役割・リージョンの組。`AWS_PROFILE`で切り替える | [道具をそろえる](../aws/00-start/03-tools.md) |
| ☆グローバルなリソース（Global resource） | どのリージョンにも属さないもの（予算・CloudFront・IAMなど）。探すときは`us-east-1`に出るものが多い | [道具をそろえる](../aws/00-start/03-tools.md) |

### 01 静的サイトを世界に届ける

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>CDN（Content Delivery Network） | 世界中のエッジにコンテンツのコピーを置き、近くから配る仕組み。AWSではCloudFront | [要件と設計：落ちない防災情報サイト](../aws/01-web/01-requirements.md) |
| <span class="term-star">★</span>オリジン（Origin） | CDNが、コピーを取りに行く配信の元。S3のバケットや、ロードバランサーなど | [要件と設計：落ちない防災情報サイト](../aws/01-web/01-requirements.md) |
| <span class="term-star">★</span>TTL（Time To Live） | キャッシュしたコピーを、配ってよい時間 | [要件と設計：落ちない防災情報サイト](../aws/01-web/01-requirements.md) |
| <span class="term-star">★</span>無効化（Invalidation） | CDNのエッジにあるコピーを、TTLを待たずに消すこと | [要件と設計：落ちない防災情報サイト](../aws/01-web/01-requirements.md) |
| ☆OAC（Origin Access Control） | CloudFrontだけが、非公開のS3を読めるようにする仕組み | [要件と設計：落ちない防災情報サイト](../aws/01-web/01-requirements.md) |
| <span class="term-star">★</span>ディストリビューション（Distribution） | CloudFrontの配信の設定の単位。ドメイン名（`d....cloudfront.net`）が1つ付く | [コンソールで作る：非公開のS3とCloudFront](../aws/01-web/02-console.md) |
| <span class="term-star">★</span>キャッシュポリシー（Cache policy） | TTLと、キャッシュのキー（URLのほかに、ヘッダーやクエリを含めるか）を決める設定 | [コンソールで作る：非公開のS3とCloudFront](../aws/01-web/02-console.md) |
| ☆ビヘイビア（Cache behavior） | パスのパターンごとに、オリジン・キャッシュポリシー・HTTPSの扱いを決める設定 | [コンソールで作る：非公開のS3とCloudFront](../aws/01-web/02-console.md) |
| <span class="term-star">★</span>セキュリティヘッダー（Security headers） | HSTSなど、ブラウザに安全な動きをさせるためのHTTPのレスポンスヘッダー | [Terraformで作る：ヘッダー・ログ・エラーページまで](../aws/01-web/03-terraform.md) |
| ☆レスポンスヘッダーポリシー（Response headers policy） | CloudFrontが、応答にヘッダーを足したり消したりする設定 | [Terraformで作る：ヘッダー・ログ・エラーページまで](../aws/01-web/03-terraform.md) |
| ☆プロバイダーの別名（Provider alias） | 同じプロバイダーを、別のリージョンなどの設定で、もう1つ使うための名前 | [Terraformで作る：ヘッダー・ログ・エラーページまで](../aws/01-web/03-terraform.md) |
| <span class="term-star">★</span>OIDC（OpenID Connect） | 「だれか」を証明するトークンを発行・確かめるための標準の仕組み | [GitHub Actionsから届ける：キーを持たないデプロイ（OIDC）](../aws/01-web/04-cicd.md) |
| ☆一時的な認証情報 | 期限（1時間など）が来ると使えなくなる鍵。漏れても被害が小さい | [GitHub Actionsから届ける：キーを持たないデプロイ（OIDC）](../aws/01-web/04-cicd.md) |
| ☆OIDCプロバイダー（IAM） | AWSのアカウントに登録する「信頼してよいトークンの発行元」。GitHub用は1つのアカウントに1つ | [GitHub Actionsから届ける：キーを持たないデプロイ（OIDC）](../aws/01-web/04-cicd.md) |
| ☆ポリシーシミュレーター | ロールやユーザーが、ある操作をできるかどうかを、実行せずに確かめる道具 | [GitHub Actionsから届ける：キーを持たないデプロイ（OIDC）](../aws/01-web/04-cicd.md) |

### 02 3層のWebシステム

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>アベイラビリティーゾーン（AZ） | 同じリージョンの中の、電源や建物が別になったデータセンターの集まり | [要件と設計：止まらないネットスーパー](../aws/02-tier/01-requirements.md) |
| <span class="term-star">★</span>RPO・RTO | 失ってよいデータの時間・止まってよい時間。障害の目標をこの2つで決める | [要件と設計：止まらないネットスーパー](../aws/02-tier/01-requirements.md) |
| ☆静的安定性（Static stability） | 障害が起きても、新しく何かを作らずに動き続けられること。予備の台数を先に置いておく | [要件と設計：止まらないネットスーパー](../aws/02-tier/01-requirements.md) |
| ☆Multi-AZ（RDS） | 別のゾーンに予備のデータベースを置き、同期で写しておく構成 | [要件と設計：止まらないネットスーパー](../aws/02-tier/01-requirements.md) |
| <span class="term-star">★</span>ルートテーブル（Route table） | サブネットから出ていく通信の、行き先ごとの道を決める表 | [コンソールで作る：3層のネットワーク](../aws/02-tier/02-console.md) |
| <span class="term-star">★</span>セキュリティグループ（Security group） | サーバーなどの入口・出口で、通してよい通信を決める仕組み。ステートフル | [コンソールで作る：3層のネットワーク](../aws/02-tier/02-console.md) |
| ☆ゲートウェイ型のエンドポイント | S3・DynamoDBへ、インターネットを通らずにつなぐ道。無料 | [コンソールで作る：3層のネットワーク](../aws/02-tier/02-console.md) |
| <span class="term-star">★</span>起動テンプレート（Launch template） | サーバーを作るときの設定（OS、種類、IAMロール、起動時のスクリプト）のひな形 | [Terraformで作る：ALB・Auto Scaling・RDS](../aws/02-tier/03-terraform.md) |
| <span class="term-star">★</span>ヘルスチェック（Health check） | ロードバランサーが、サーバーが正しく答えるかを定期的に確かめる仕組み | [Terraformで作る：ALB・Auto Scaling・RDS](../aws/02-tier/03-terraform.md) |
| ☆IMDSv2 | サーバーのメタデータを、トークンを使って安全に読む方式 | [Terraformで作る：ALB・Auto Scaling・RDS](../aws/02-tier/03-terraform.md) |
| ☆サービスにリンクされたロール | AWSのサービスが、あなたの代わりに操作するための専用のロール。初めて使うときに自動で作られる | [Terraformで作る：ALB・Auto Scaling・RDS](../aws/02-tier/03-terraform.md) |
| <span class="term-star">★</span>フェイルオーバー（Failover） | 主のシステムが止まったときに、予備に切り替えること | [障害試験と復旧：止めて、切り替えて、戻す](../aws/02-tier/04-failure.md) |
| <span class="term-star">★</span>ポイントインタイムリカバリ（PITR） | 過去の、指定した時刻の状態にデータを戻すこと | [障害試験と復旧：止めて、切り替えて、戻す](../aws/02-tier/04-failure.md) |
| ☆カオスエンジニアリング | 本番に近い環境で、わざと障害を起こして、弱いところを先に見つけるやり方。AWSにはFault Injection Serviceがある | [障害試験と復旧：止めて、切り替えて、戻す](../aws/02-tier/04-failure.md) |

### 03 コンテナのAPI

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>コンテナイメージ（Container image） | アプリと、動かすのに要るものをまとめたもの。どこでも同じように動く | [要件と設計：Dockerfileのレビューと動かす場所](../aws/03-cntr/01-requirements.md) |
| <span class="term-star">★</span>マルチステージビルド | 1つのDockerfileで段を分け、最後の段に要るものだけを残す作り方 | [要件と設計：Dockerfileのレビューと動かす場所](../aws/03-cntr/01-requirements.md) |
| ☆ダイジェスト（Digest） | イメージの中身から計算した値（`sha256:...`）。中身が同じなら同じ値になる | [要件と設計：Dockerfileのレビューと動かす場所](../aws/03-cntr/01-requirements.md) |
| ☆コールドスタート | 動いているインスタンスがないときに、起動から始めるため、最初の返事が遅くなること | [要件と設計：Dockerfileのレビューと動かす場所](../aws/03-cntr/01-requirements.md) |
| <span class="term-star">★</span>タスク定義（Task definition） | コンテナのイメージ・CPU・メモリ・環境変数・秘密・ロールをまとめた設計図 | [ECS on Fargateで作る：ECR・ALB・2つのロール](../aws/03-cntr/02-ecs.md) |
| <span class="term-star">★</span>実行ロールとタスクロール | 実行ロールはECSがタスクを起動するため、タスクロールはアプリが動くあいだに使う | [ECS on Fargateで作る：ECR・ALB・2つのロール](../aws/03-cntr/02-ecs.md) |
| ☆サーキットブレーカー（ECS） | デプロイの失敗を見つけて、自動で止めたり戻したりする仕組み | [ECS on Fargateで作る：ECR・ALB・2つのロール](../aws/03-cntr/02-ecs.md) |
| ☆イメージスキャン | イメージの中のパッケージに、知られた脆弱性がないかを調べる仕組み | [ECS on Fargateで作る：ECR・ALB・2つのロール](../aws/03-cntr/02-ecs.md) |
| <span class="term-star">★</span>CI/CD | 変更を自動で試し（CI）、自動で届ける（CD）仕組み | [CI/CDで届ける：試験・ECSへのリリース・自動で戻す](../aws/03-cntr/03-cicd.md) |
| <span class="term-star">★</span>iam:PassRole | AWSのサービスに、あるロールを使わせる権限。渡せるロールを必ず絞る | [CI/CDで届ける：試験・ECSへのリリース・自動で戻す](../aws/03-cntr/03-cicd.md) |
| ☆concurrency（GitHub Actions） | 同じグループのワークフローを、同時に1つだけ動かす設定 | [CI/CDで届ける：試験・ECSへのリリース・自動で戻す](../aws/03-cntr/03-cicd.md) |
| ☆rolloutState（ECS） | デプロイの状態。`IN_PROGRESS`・`COMPLETED`・`FAILED` | [CI/CDで届ける：試験・ECSへのリリース・自動で戻す](../aws/03-cntr/03-cicd.md) |

### 04 サーバーレスのAPI

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>アクセスパターン | データをどう読み、どう書くかの一覧。NoSQLのキーは、これから決める | [要件と設計：集中・定員・二重申し込みを、キーと取引で守る](../aws/04-svls/01-requirements.md) |
| <span class="term-star">★</span>条件付き書き込み | 「この条件のときだけ書く」という書き込み。条件が外れたら何も変わらない | [要件と設計：集中・定員・二重申し込みを、キーと取引で守る](../aws/04-svls/01-requirements.md) |
| <span class="term-star">★</span>取引（トランザクション） | 複数の書き込みを、全部行うか、全部行わないかのどちらかにする仕組み | [要件と設計：集中・定員・二重申し込みを、キーと取引で守る](../aws/04-svls/01-requirements.md) |
| ☆冪等（べきとう） | 同じ操作を何回行っても、1回行ったのと同じ結果になること | [要件と設計：集中・定員・二重申し込みを、キーと取引で守る](../aws/04-svls/01-requirements.md) |
| ☆ホットパーティション | 1つのキーに書き込みが集中し、そこだけ上限に当たること | [要件と設計：集中・定員・二重申し込みを、キーと取引で守る](../aws/04-svls/01-requirements.md) |
| <span class="term-star">★</span>JWTオーソライザー | API Gatewayの機能。トークンの署名・発行元・宛先・期限を確かめ、通ったものだけをLambdaに渡す | [AWSで作る：API Gateway・Lambda・DynamoDB・Cognito](../aws/04-svls/02-api.md) |
| <span class="term-star">★</span>同時実行数（Lambda） | 同じ瞬間に動いているLambdaの数。アカウントごとに上限がある | [AWSで作る：API Gateway・Lambda・DynamoDB・Cognito](../aws/04-svls/02-api.md) |
| ☆moto | AWSのサービスのまねをするPythonのライブラリ。本物を使わずにテストできる | [AWSで作る：API Gateway・Lambda・DynamoDB・Cognito](../aws/04-svls/02-api.md) |
| ☆予約語 | DynamoDBの式の中で、そのままでは属性の名前に使えない言葉 | [AWSで作る：API Gateway・Lambda・DynamoDB・Cognito](../aws/04-svls/02-api.md) |
| <span class="term-star">★</span>指数バックオフ | 失敗が続くほど、待つ時間を2倍ずつ長くする送り直し方 | [集中と制限に耐える：上限の見積もりと、送り直しの決まり](../aws/04-svls/03-limits.md) |
| <span class="term-star">★</span>ジッター | 待つ時間に、わざとばらつきを入れること。みんなの送り直しが重ならない | [集中と制限に耐える：上限の見積もりと、送り直しの決まり](../aws/04-svls/03-limits.md) |
| ☆クォータ（上限） | クラウドが、アカウントやプロジェクトごとに決めている使える量。申請で引き上げられるものが多い | [集中と制限に耐える：上限の見積もりと、送り直しの決まり](../aws/04-svls/03-limits.md) |

### 05 イベント駆動の処理

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>イベント駆動 | 「ファイルが上がった」などのできごとをきっかけに、処理が動く作り | [要件と設計：やり直し・DLQ・冪等・順番](../aws/05-evnt/01-requirements.md) |
| <span class="term-star">★</span>DLQ（デッドレターキュー） | 決めた回数やり直しても終わらなかったメッセージを、移しておく場所 | [要件と設計：やり直し・DLQ・冪等・順番](../aws/05-evnt/01-requirements.md) |
| ☆可視性タイムアウト | SQSで、受け取ったメッセージを、ほかの受け手から見えなくしておく時間 | [要件と設計：やり直し・DLQ・冪等・順番](../aws/05-evnt/01-requirements.md) |
| ☆Exif | 写真に付く情報（撮った日時、カメラ、位置など） | [要件と設計：やり直し・DLQ・冪等・順番](../aws/05-evnt/01-requirements.md) |
| <span class="term-star">★</span>イベントソースマッピング | LambdaがSQSなどからメッセージを取りに行く設定。まとめる数や同時に動く数を決める | [AWSで作る：S3・SQS・Lambda・DynamoDBで写真を処理する](../aws/05-evnt/02-pipeline.md) |
| <span class="term-star">★</span>部分的なバッチの応答 | まとめて受け取ったうち、失敗したものだけを返す仕組み（`ReportBatchItemFailures`） | [AWSで作る：S3・SQS・Lambda・DynamoDBで写真を処理する](../aws/05-evnt/02-pipeline.md) |
| ☆レイヤー | 関数のコードとは別に、ライブラリをまとめて載せる仕組み | [AWSで作る：S3・SQS・Lambda・DynamoDBで写真を処理する](../aws/05-evnt/02-pipeline.md) |
| ☆wheel | Pythonのパッケージの完成品。OSとCPUごとに作られることがある | [AWSで作る：S3・SQS・Lambda・DynamoDBで写真を処理する](../aws/05-evnt/02-pipeline.md) |
| <span class="term-star">★</span>ワークフロー | いくつもの手順の順番と、失敗したときの行き先を決めたもの | [複数の手順をつなぐ：Step Functionsで、やり直しと補償を設計する](../aws/05-evnt/03-workflow.md) |
| <span class="term-star">★</span>補償（compensation） | 途中まで進んだ手順を、取り消しの操作で1つずつ戻すこと | [複数の手順をつなぐ：Step Functionsで、やり直しと補償を設計する](../aws/05-evnt/03-workflow.md) |
| ☆冪等キー | 同じ依頼の2回目だと相手に分かるように渡す、決まった文字列 | [複数の手順をつなぐ：Step Functionsで、やり直しと補償を設計する](../aws/05-evnt/03-workflow.md) |
| ☆Saga（サーガ） | 補償を組み合わせて、複数のサービスにまたがる手順の整合をとるやり方 | [複数の手順をつなぐ：Step Functionsで、やり直しと補償を設計する](../aws/05-evnt/03-workflow.md) |

### 06 データ分析基盤

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>データレイク | 届いたデータを、形を変えずにそのまま貯めておく場所 | [要件と設計：データレイク・ファイル形式・パーティション・読む量](../aws/06-data/01-requirements.md) |
| <span class="term-star">★</span>DWH（データウェアハウス） | 分析のために、形をそろえて貯めたデータと、それを速く読む仕組み | [要件と設計：データレイク・ファイル形式・パーティション・読む量](../aws/06-data/01-requirements.md) |
| <span class="term-star">★</span>パーティション | 表を日付などで区切ること。条件に合う区切りだけを読む | [要件と設計：データレイク・ファイル形式・パーティション・読む量](../aws/06-data/01-requirements.md) |
| ☆列指向の形式（Parquet） | 列ごとに分けて保存する形式。必要な列だけを読める | [要件と設計：データレイク・ファイル形式・パーティション・読む量](../aws/06-data/01-requirements.md) |
| ☆スキャン量 | クエリで読んだデータの量。分析のサービスの料金のもとになる | [要件と設計：データレイク・ファイル形式・パーティション・読む量](../aws/06-data/01-requirements.md) |
| <span class="term-star">★</span>データカタログ | どこに、どんな形のデータがあるかを書いた目録。Athenaは、これを見てS3を読む | [S3＋Athenaで分析する：Glue・パーティション射影・Iceberg](../aws/06-data/02-athena.md) |
| <span class="term-star">★</span>CTAS | クエリの結果を、新しい表として保存するSQL（`CREATE TABLE AS SELECT`） | [S3＋Athenaで分析する：Glue・パーティション射影・Iceberg](../aws/06-data/02-athena.md) |
| ☆パーティション射影 | 区切りの決まりを表の設定に書き、1つずつ登録せずに使う方法 | [S3＋Athenaで分析する：Glue・パーティション射影・Iceberg](../aws/06-data/02-athena.md) |
| ☆Iceberg | 表の中身の一覧を自分で持つ、開かれた表の形式。行の削除や更新ができる | [S3＋Athenaで分析する：Glue・パーティション射影・Iceberg](../aws/06-data/02-athena.md) |
| ☆ワークグループ | Athenaのクエリをまとめる単位。結果の置き場所や、読む量の上限を決める | [S3＋Athenaで分析する：Glue・パーティション射影・Iceberg](../aws/06-data/02-athena.md) |
| <span class="term-star">★</span>データ品質チェック | データを使う前に、欠け・重複・食い違いがないかを確かめること | [毎朝の集計を自動化する：品質チェックと、やり直せる集計](../aws/06-data/03-daily.md) |
| ☆照合（コントロールトータル） | 別に送られた件数や合計と、届いたデータを突き合わせること | [毎朝の集計を自動化する：品質チェックと、やり直せる集計](../aws/06-data/03-daily.md) |
| ☆EventBridge Scheduler | 決めた時刻や間隔で、Lambdaなどを呼ぶ仕組み。時刻帯を指定できる | [毎朝の集計を自動化する：品質チェックと、やり直せる集計](../aws/06-data/03-daily.md) |
| <span class="term-star">★</span>仮名化 | 個人を直接表す値を、別の値に置き換えること。元の値と結びつける情報（salt）は別に守る | [データの権限を設計する：会員キー・表ごとの権限](../aws/06-data/04-access.md) |
| <span class="term-star">★</span>最小権限 | 仕事に要るものだけを許すこと。表・ファイルの場所・ワークグループを絞る | [データの権限を設計する：会員キー・表ごとの権限](../aws/06-data/04-access.md) |
| ☆salt | ハッシュの前に混ぜる秘密の文字。総当たりで元の値に戻すことを防ぐ | [データの権限を設計する：会員キー・表ごとの権限](../aws/06-data/04-access.md) |
| ☆Lake Formation | データレイクの表に、行・列ごとの権限を付けられる仕組み | [データの権限を設計する：会員キー・表ごとの権限](../aws/06-data/04-access.md) |

### 07 IoTとストリーミング

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>イベント時刻と処理時刻 | 出来事が起きた時刻と、仕組みが受け取った時刻。ストリーミングでは必ず分けて考える | [要件と設計：イベント時刻・重複・遅れ・知らせ方](../aws/07-strm/01-requirements.md) |
| <span class="term-star">★</span>M out of N | 「N回のうちM回」条件を満たしたら知らせる、アラームの決め方 | [要件と設計：イベント時刻・重複・遅れ・知らせ方](../aws/07-strm/01-requirements.md) |
| ☆遅延データ（遅れて届く値） | イベント時刻からかなり遅れて届く値。窓の計算に入れるか、別に扱うかを決める | [要件と設計：イベント時刻・重複・遅れ・知らせ方](../aws/07-strm/01-requirements.md) |
| <span class="term-star">★</span>シャード | Kinesisのストリームの中のレーン。書ける量・読める量の単位 | [Kinesisで受ける：Data Streams・Firehoseの動的パーティション](../aws/07-strm/02-kinesis.md) |
| <span class="term-star">★</span>パーティションキー | 値がどのシャードに入るかを決める文字。同じキーの値は順番が保たれる | [Kinesisで受ける：Data Streams・Firehoseの動的パーティション](../aws/07-strm/02-kinesis.md) |
| <span class="term-star">★</span>動的パーティション | Firehoseが値の中身から置き場所を決める機能 | [Kinesisで受ける：Data Streams・Firehoseの動的パーティション](../aws/07-strm/02-kinesis.md) |
| ☆バッファ | まとめて書くまで、値を溜めておく場所。大きさと時間で決める | [Kinesisで受ける：Data Streams・Firehoseの動的パーティション](../aws/07-strm/02-kinesis.md) |
| <span class="term-star">★</span>EMF | Embedded Metric Format。決まった形のログを書くと、CloudWatchが指標を作る | [異常を見つけて知らせる：重複を数えない検知役と、続いたら鳴るアラーム](../aws/07-strm/03-detect.md) |
| ☆IteratorAge | Lambdaが読んでいる位置が、どれだけ遅れているか。大きくなり続けたら、読む側が止まっている | [異常を見つけて知らせる：重複を数えない検知役と、続いたら鳴るアラーム](../aws/07-strm/03-detect.md) |

### 08 機械学習（ML）

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>ベースライン（Baseline） | 工夫しない予測。モデルは、これに勝ったときだけ使う | [要件と設計：問題の立て方・ベースライン・評価・費用](../aws/08-ml/01-requirements.md) |
| <span class="term-star">★</span>漏れ（Leakage） | 予測のときには分からない情報を、学習や評価に使ってしまうこと | [要件と設計：問題の立て方・ベースライン・評価・費用](../aws/08-ml/01-requirements.md) |
| ☆WAPE | 外れの合計を、実際の合計で割った誤差。数の小さい行にゆがみにくい | [要件と設計：問題の立て方・ベースライン・評価・費用](../aws/08-ml/01-requirements.md) |
| ☆ドリフト（Drift） | データの傾向が、時間とともに変わること。モデルが古くなる | [要件と設計：問題の立て方・ベースライン・評価・費用](../aws/08-ml/01-requirements.md) |
| <span class="term-star">★</span>サービスクォータ | アカウントで使える量の上限。インスタンスの種類と使い方ごとに決まっている | [SageMakerで学習・登録・バッチ予測：上限を確かめ、1つのイメージで回す](../aws/08-ml/02-sagemaker.md) |
| ☆処理ジョブ（Processing） | 指定したイメージを1回動かして終わるSageMakerのジョブ。前処理・評価・学習・まとめての予測に使える | [SageMakerで学習・登録・バッチ予測：上限を確かめ、1つのイメージで回す](../aws/08-ml/02-sagemaker.md) |
| ☆Model Registry | モデルの版を、評価の結果と承認の状態と一緒に記録する場所 | [SageMakerで学習・登録・バッチ予測：上限を確かめ、1つのイメージで回す](../aws/08-ml/02-sagemaker.md) |
| ☆モデルパッケージ | Model Registryに登録した1つの版。イメージとモデルの場所を持つ | [SageMakerで学習・登録・バッチ予測：上限を確かめ、1つのイメージで回す](../aws/08-ml/02-sagemaker.md) |
| <span class="term-star">★</span>サーバーレス推論 | 呼ばれたときだけ動くSageMakerのエンドポイント。処理した時間とメモリの分だけ料金がかかる | [サーバーレス推論：押したときだけ動く窓口を作り、待ち時間と費用を測る](../aws/08-ml/03-serverless.md) |
| ☆エンドポイントの設定 | エンドポイントで、どのモデルを、どの大きさで動かすかの設定。作ったら変えられない | [サーバーレス推論：押したときだけ動く窓口を作り、待ち時間と費用を測る](../aws/08-ml/03-serverless.md) |
| ☆偏り（バイアス） | 予測が、いつも同じ向き（多め・少なめ）に外れること | [モデルを見張り、学び直す：店ごとの偏りを見つけ、SageMaker Pipelinesで回す](../aws/08-ml/04-pipeline.md) |
| ☆SageMaker Pipelines | 学習・評価・登録などの手順を、JSONの定義で1本の流れにする仕組み | [モデルを見張り、学び直す：店ごとの偏りを見つけ、SageMaker Pipelinesで回す](../aws/08-ml/04-pipeline.md) |
| ☆プロパティファイル | ステップが出したJSONのファイル。あとのステップで、中の値を読んで判断に使える | [モデルを見張り、学び直す：店ごとの偏りを見つけ、SageMaker Pipelinesで回す](../aws/08-ml/04-pipeline.md) |

### 09 生成AI（GENAI）

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>RAG（検索拡張生成） | 質問に関係のある文書を探し、それを見ながら生成AIに答えさせる仕組み | [要件と設計：RAGの組み立て・入れるデータの線引き・評価・費用](../aws/09-genai/01-requirements.md) |
| <span class="term-star">★</span>埋め込み（エンベディング） | 文の意味を、数の並び（ベクトル）に直したもの。意味の近い文は近いベクトルになる | [要件と設計：RAGの組み立て・入れるデータの線引き・評価・費用](../aws/09-genai/01-requirements.md) |
| ☆チャンク | 検索のために、文書を分けた小さなかたまり | [要件と設計：RAGの組み立て・入れるデータの線引き・評価・費用](../aws/09-genai/01-requirements.md) |
| ☆プロンプトインジェクション | 質問の中に指示を混ぜて、決めた答え方を破らせようとすること | [要件と設計：RAGの組み立て・入れるデータの線引き・評価・費用](../aws/09-genai/01-requirements.md) |
| ☆推論プロファイル | 生成AIのモデルを、決まったリージョンの組の中で振り分けて動かす設定 | [要件と設計：RAGの組み立て・入れるデータの線引き・評価・費用](../aws/09-genai/01-requirements.md) |
| ☆ベクトルバケット | S3 Vectorsで、ベクトルを入れる入れ物 | [BedrockとS3 VectorsでRAGを組み立てる：埋め込み・検索・根拠付きの回答](../aws/09-genai/02-bedrock.md) |
| ☆メタデータの絞り込み | 検索のときに、メタデータの値で対象を絞ること（例：施行日がある日より後の条だけ） | [BedrockとS3 VectorsでRAGを組み立てる：埋め込み・検索・根拠付きの回答](../aws/09-genai/02-bedrock.md) |
| ☆Converse API | Bedrockのモデルを、モデルによらず同じ形で呼べるAPI | [BedrockとS3 VectorsでRAGを組み立てる：埋め込み・検索・根拠付きの回答](../aws/09-genai/02-bedrock.md) |
| ☆上位k件（top-k） | 近い順に取り出す件数。多いほど見落としは減るが、プロンプトが長くなる | [BedrockとS3 VectorsでRAGを組み立てる：埋め込み・検索・根拠付きの回答](../aws/09-genai/02-bedrock.md) |
| <span class="term-star">★</span>評価セット | 答えの良し悪しを、毎回同じように測るための質問と、合格の決まりの組 | [評価とガードレール：22問で採点し、答えない質問を確実に止める](../aws/09-genai/03-guardrails.md) |
| <span class="term-star">★</span>ガードレール | モデルとは別に、入力と出力を決まった基準で判定し、止める仕組み | [評価とガードレール：22問で採点し、答えない質問を確実に止める](../aws/09-genai/03-guardrails.md) |
| ☆断りすぎ（過剰な拒否） | 答えるべき質問まで断ってしまうこと。止める基準を強くすると起きやすい | [評価とガードレール：22問で採点し、答えない質問を確実に止める](../aws/09-genai/03-guardrails.md) |
| ☆調整に使わない質問（ホールドアウト） | 直すときには見ずに、最後に確かめるためだけに使う質問 | [評価とガードレール：22問で採点し、答えない質問を確実に止める](../aws/09-genai/03-guardrails.md) |

### 10 Kubernetes（K8S）

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>テナント | SaaSを使うお客さま（会社）の単位。データや設定をテナントごとに分ける | [要件と設計：Kubernetesを選ぶ理由・テナントの分け方・テナントごとのマニフェスト](../aws/10-k8s/01-requirements.md) |
| <span class="term-star">★</span>名前空間（Namespace） | クラスタの中を区切る単位。権限・上限・通信の決まりを付ける | [要件と設計：Kubernetesを選ぶ理由・テナントの分け方・テナントごとのマニフェスト](../aws/10-k8s/01-requirements.md) |
| ☆ResourceQuota | 名前空間の中で使える資源の合計の上限 | [要件と設計：Kubernetesを選ぶ理由・テナントの分け方・テナントごとのマニフェスト](../aws/10-k8s/01-requirements.md) |
| ☆NetworkPolicy | Podに入ってくる・出ていく通信を、Podのラベルや送信元の範囲で許す決まり | [要件と設計：Kubernetesを選ぶ理由・テナントの分け方・テナントごとのマニフェスト](../aws/10-k8s/01-requirements.md) |
| ☆HPA（Horizontal Pod Autoscaler） | CPUの使い方などを見て、Podの台数を増やしたり減らしたりする仕組み | [要件と設計：Kubernetesを選ぶ理由・テナントの分け方・テナントごとのマニフェスト](../aws/10-k8s/01-requirements.md) |
| ☆マルチテナント | 1つの仕組みを、いくつものテナントで分け合うこと | [要件と設計：Kubernetesを選ぶ理由・テナントの分け方・テナントごとのマニフェスト](../aws/10-k8s/01-requirements.md) |
| <span class="term-star">★</span>EKS Pod Identity | Podに、サービスアカウントに結び付けたIAMロールの一時的な認証情報を渡す仕組み。キーを配らない | [EKS Auto Modeで動かす：Pod Identity・NetworkPolicy・ALBでテナントを分ける](../aws/10-k8s/02-eks.md) |
| ☆EKS Auto Mode | ノード・ロードバランサ・ストレージなどの管理を、AWSに任せるEKSの動かし方 | [EKS Auto Modeで動かす：Pod Identity・NetworkPolicy・ALBでテナントを分ける](../aws/10-k8s/02-eks.md) |
| ☆Ingress | Kubernetesで、外からの入口の道（ホスト名・パス）を表すもの。EKSではALBになる | [EKS Auto Modeで動かす：Pod Identity・NetworkPolicy・ALBでテナントを分ける](../aws/10-k8s/02-eks.md) |
| ☆アドオン | EKSに足せる部品。metrics-serverなど | [EKS Auto Modeで動かす：Pod Identity・NetworkPolicy・ALBでテナントを分ける](../aws/10-k8s/02-eks.md) |
| <span class="term-star">★</span>ローリング更新 | Podを少しずつ新しい版に入れ替えること。止めずに更新できる | [運用する：負荷で台数を増やし、止めずに入れ替え、壊れた版から戻す](../aws/10-k8s/03-ops.md) |
| ☆スケールダウンの安定化 | 台数を減らす前に、しばらく様子を見ること。HPAの既定は5分 | [運用する：負荷で台数を増やし、止めずに入れ替え、壊れた版から戻す](../aws/10-k8s/03-ops.md) |
| ☆ロールバック | 前の版に戻すこと | [運用する：負荷で台数を増やし、止めずに入れ替え、壊れた版から戻す](../aws/10-k8s/03-ops.md) |
| ☆p95 | 待ち時間を短い順に並べたとき、95%のところの値。遅いほうの利用者の体感に近い | [運用する：負荷で台数を増やし、止めずに入れ替え、壊れた版から戻す](../aws/10-k8s/03-ops.md) |

### 11 監視と障害対応（OPS）

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>SLI・SLO | お客さまから見たよさを測る数字（SLI）と、その目標（SLO） | [SLOと監視の設計：お客さまが困ったときだけ起こす](../aws/11-ops/01-requirements.md) |
| <span class="term-star">★</span>エラーバジェット | SLOで許される失敗の量。新しい機能を出す冒険に使える | [SLOと監視の設計：お客さまが困ったときだけ起こす](../aws/11-ops/01-requirements.md) |
| ☆バーンレート（燃え方） | 失敗の割合が、SLOで許す割合の何倍か | [SLOと監視の設計：お客さまが困ったときだけ起こす](../aws/11-ops/01-requirements.md) |
| ☆page と ticket | すぐに人を起こすアラート（page）と、次の朝に見る知らせ（ticket） | [SLOと監視の設計：お客さまが困ったときだけ起こす](../aws/11-ops/01-requirements.md) |
| <span class="term-star">★</span>複合アラーム | ほかのアラームの状態を、AND・ORで組み合わせたアラーム | [CloudWatchで見張る：燃え方のアラーム・ダッシュボード・Logs Insights・X-Ray](../aws/11-ops/02-cloudwatch.md) |
| ☆メトリクスの計算（metric math） | いくつかのメトリクスから、割合などを計算すること。アラームでも使える | [CloudWatchで見張る：燃え方のアラーム・ダッシュボード・Logs Insights・X-Ray](../aws/11-ops/02-cloudwatch.md) |
| ☆Logs Insights | CloudWatch Logs を、項目ごとに絞り込み・集計できる検索の仕組み | [CloudWatchで見張る：燃え方のアラーム・ダッシュボード・Logs Insights・X-Ray](../aws/11-ops/02-cloudwatch.md) |
| ☆X-Ray | 1件ごとの処理の流れと時間（トレース）を記録するサービス | [CloudWatchで見張る：燃え方のアラーム・ダッシュボード・Logs Insights・X-Ray](../aws/11-ops/02-cloudwatch.md) |
| ☆スロットリング | 上限を超えた呼び出しを断ること。Lambdaでは同時実行数の上限で起きる | [CloudWatchで見張る：燃え方のアラーム・ダッシュボード・Logs Insights・X-Ray](../aws/11-ops/02-cloudwatch.md) |
| <span class="term-star">★</span>ランブック | アラームやアラートが来たときの手順書。そのまま実行できる形で書く | [障害対応の演習：夜中の新しい版・ランブック・戻す・ポストモーテム](../aws/11-ops/03-incident.md) |
| <span class="term-star">★</span>ポストモーテム | 障害のあとに書く振り返り。時系列・影響・原因・次にすることを、責めずに書く | [障害対応の演習：夜中の新しい版・ランブック・戻す・ポストモーテム](../aws/11-ops/03-incident.md) |
| ☆MTTR | 障害が起きてから、元に戻るまでの時間の平均（mean time to recovery） | [障害対応の演習：夜中の新しい版・ランブック・戻す・ポストモーテム](../aws/11-ops/03-incident.md) |

### 12 セキュリティとコンプライアンス（SEC）

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>責任共有モデル | クラウドの事業者と使う側で、守る範囲を分ける考え方 | [セキュリティの設計：守るデータ・責任の分け方・最小権限](../aws/12-sec/01-requirements.md) |
| ☆要配慮個人情報 | 病歴・信条など、不当な差別につながりうるため、特に慎重に扱うと法律で決められた個人情報 | [セキュリティの設計：守るデータ・責任の分け方・最小権限](../aws/12-sec/01-requirements.md) |
| ☆カスタマー管理キー | 使う側が作り、だれが使えるかを決める暗号の鍵（KMS） | [セキュリティの設計：守るデータ・責任の分け方・最小権限](../aws/12-sec/01-requirements.md) |
| ☆IAM Access Analyzer | ポリシーの検証や、外から見えるリソースの発見をするAWSの仕組み | [セキュリティの設計：守るデータ・責任の分け方・最小権限](../aws/12-sec/01-requirements.md) |
| <span class="term-star">★</span>鍵のポリシー | KMSの鍵に付く、だれが何をできるかの決まり。IAMより先に見られる | [暗号の鍵と秘密の値：KMS・鍵のポリシー・Secrets Managerのローテーション](../aws/12-sec/02-kms.md) |
| <span class="term-star">★</span>ローテーション | 鍵や秘密の値を、決まった間隔で新しくすること | [暗号の鍵と秘密の値：KMS・鍵のポリシー・Secrets Managerのローテーション](../aws/12-sec/02-kms.md) |
| ☆データキー | データを実際に暗号化する鍵。KMSの鍵で守られる（エンベロープ暗号化） | [暗号の鍵と秘密の値：KMS・鍵のポリシー・Secrets Managerのローテーション](../aws/12-sec/02-kms.md) |
| ☆kms:ViaService | 決まったサービスを通したときだけ、鍵を使えるようにする条件 | [暗号の鍵と秘密の値：KMS・鍵のポリシー・Secrets Managerのローテーション](../aws/12-sec/02-kms.md) |
| ☆バケットキー | S3がKMSを呼ぶ回数を減らす仕組み | [暗号の鍵と秘密の値：KMS・鍵のポリシー・Secrets Managerのローテーション](../aws/12-sec/02-kms.md) |
| <span class="term-star">★</span>監査ログ | だれが、いつ、何をしたかの記録。あとから説明するために残す | [記録と検知：CloudTrail・EventBridge・IAM Access Analyzer](../aws/12-sec/03-audit.md) |
| <span class="term-star">★</span>証跡（トレイル） | CloudTrailの記録を、S3などに長く残す設定 | [記録と検知：CloudTrail・EventBridge・IAM Access Analyzer](../aws/12-sec/03-audit.md) |
| ☆データイベント | データそのものへの操作（読む・書く）の記録 | [記録と検知：CloudTrail・EventBridge・IAM Access Analyzer](../aws/12-sec/03-audit.md) |
| ☆ログファイルの検証 | 記録が書き換えられていないかを、ハッシュと署名で確かめる仕組み | [記録と検知：CloudTrail・EventBridge・IAM Access Analyzer](../aws/12-sec/03-audit.md) |
| ☆EventBridge | 操作や出来事を受け取り、ルールに合えば知らせる仕組み | [記録と検知：CloudTrail・EventBridge・IAM Access Analyzer](../aws/12-sec/03-audit.md) |
| <span class="term-star">★</span>シフトレフト | 確かめる作業を、作る前（左側）に寄せること | [作る前に止める：terraform planのレビューと直し方](../aws/12-sec/04-review.md) |
| ☆planのJSON | `terraform show -json`で出す、作る予定の設定。プログラムで読める | [作る前に止める：terraform planのレビューと直し方](../aws/12-sec/04-review.md) |
| ☆Session Manager | 入口を開けずに、サーバーに入れるAWSの仕組み | [作る前に止める：terraform planのレビューと直し方](../aws/12-sec/04-review.md) |
| <span class="term-star">★</span>脅威の検出 | 記録や通信から、乗っ取りや不正な利用の兆しを見つけること | [☆怪しい動きと設定の誤りに気づく：GuardDuty・AWS Config](../aws/12-sec/05-detect.md) |
| ☆検出結果（finding） | GuardDutyが見つけたもの。種類と重大度が付く | [☆怪しい動きと設定の誤りに気づく：GuardDuty・AWS Config](../aws/12-sec/05-detect.md) |
| ☆重大度 | 検出結果の急ぎ具合。1.0〜10.0で、Low・Medium・High・Criticalに分ける | [☆怪しい動きと設定の誤りに気づく：GuardDuty・AWS Config](../aws/12-sec/05-detect.md) |
| ☆AWS Config | リソースの設定の変化を記録し、決まりに合っているかを見るサービス | [☆怪しい動きと設定の誤りに気づく：GuardDuty・AWS Config](../aws/12-sec/05-detect.md) |
| ☆記録した項目 | Configが残す、ある時点のリソースの設定。数で費用がかかる | [☆怪しい動きと設定の誤りに気づく：GuardDuty・AWS Config](../aws/12-sec/05-detect.md) |
| ☆準拠（コンプライアンス） | 決まりに合っているか。合っていれば`COMPLIANT`、合わなければ`NON_COMPLIANT` | [☆怪しい動きと設定の誤りに気づく：GuardDuty・AWS Config](../aws/12-sec/05-detect.md) |

### 13 ネットワーク（NET）

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>CIDR | `10.16.0.0/16`のように、アドレスの範囲を「始まり/固定する桁の数」で書く書き方 | [ネットワークの設計：アドレスの計画・閉じたつなぎ方・名前](../aws/13-net/01-requirements.md) |
| <span class="term-star">★</span>プライベートなアドレス | 社内やクラウドの中だけで使うアドレス（RFC 1918） | [ネットワークの設計：アドレスの計画・閉じたつなぎ方・名前](../aws/13-net/01-requirements.md) |
| ☆Direct Connect | 専用の回線で、インターネットを通らずにAWSへつなぐ仕組み | [ネットワークの設計：アドレスの計画・閉じたつなぎ方・名前](../aws/13-net/01-requirements.md) |
| ☆VPCエンドポイント | インターネットに出ずに、VPCからAWSのサービスを使う入口 | [ネットワークの設計：アドレスの計画・閉じたつなぎ方・名前](../aws/13-net/01-requirements.md) |
| ☆プライベートホストゾーン | VPCの中だけで引ける名前を置く、Route 53の場所 | [ネットワークの設計：アドレスの計画・閉じたつなぎ方・名前](../aws/13-net/01-requirements.md) |
| ☆ゲートウェイ型エンドポイント | ルート表の1行で、S3・DynamoDBへの道を作るエンドポイント（無料） | [インターネットを通らずにつなぐ：出口のないVPCとVPCエンドポイント](../aws/13-net/02-private-access.md) |
| ☆インターフェース型エンドポイント | サブネットに口を置き、名前を内側のアドレスに向けるエンドポイント（PrivateLink） | [インターネットを通らずにつなぐ：出口のないVPCとVPCエンドポイント](../aws/13-net/02-private-access.md) |
| ☆マネージドプレフィックスリスト | AWSが管理する、サービスのアドレスの一覧。セキュリティグループやルートで使える | [インターネットを通らずにつなぐ：出口のないVPCとVPCエンドポイント](../aws/13-net/02-private-access.md) |
| <span class="term-star">★</span>サイト間VPN | 2つのネットワークの間に、暗号化した通り道（トンネル）を作る仕組み | [☆AWSとGoogle CloudをVPNでつなぐ：サイト間VPN・BGP・2本のトンネル](../aws/13-net/03-vpn.md) |
| <span class="term-star">★</span>BGP | ネットワークどうしが、自分の範囲を教え合い、道を決める決まり | [☆AWSとGoogle CloudをVPNでつなぐ：サイト間VPN・BGP・2本のトンネル](../aws/13-net/03-vpn.md) |
| ☆ASN | BGPで、それぞれのネットワークを見分ける番号。プライベートな番号は64512〜65534 | [☆AWSとGoogle CloudをVPNでつなぐ：サイト間VPN・BGP・2本のトンネル](../aws/13-net/03-vpn.md) |
| ☆ルートの伝播 | BGPで教わった道を、AWSのルート表に自動で入れること | [☆AWSとGoogle CloudをVPNでつなぐ：サイト間VPN・BGP・2本のトンネル](../aws/13-net/03-vpn.md) |
| ☆Cloud Router | Google CloudでBGPを話し、道を教え合う仕組み | [☆AWSとGoogle CloudをVPNでつなぐ：サイト間VPN・BGP・2本のトンネル](../aws/13-net/03-vpn.md) |
| <span class="term-star">★</span>DNS | 名前からIPアドレスを調べる仕組み | [社内向けのDNS：プライベートホストゾーンと名前解決の流れ](../aws/13-net/04-dns.md) |
| <span class="term-star">★</span>TTL | DNSの答えを覚えておいてよい秒数 | [社内向けのDNS：プライベートホストゾーンと名前解決の流れ](../aws/13-net/04-dns.md) |
| ☆CNAME | 名前を、別の名前に向けるレコード | [社内向けのDNS：プライベートホストゾーンと名前解決の流れ](../aws/13-net/04-dns.md) |
| ☆Route 53 Resolver | VPCの中の名前解決をする仕組み。社内のDNSとつなぐ口（エンドポイント）も作れる | [社内向けのDNS：プライベートホストゾーンと名前解決の流れ](../aws/13-net/04-dns.md) |

### 14 バックアップと災害対策（DR）

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>RPO | 目標復旧時点。どこまでのデータを戻すか | [災害対策の設計：RPO・RTOと、4つの作り方](../aws/14-dr/01-requirements.md) |
| <span class="term-star">★</span>RTO | 目標復旧時間。起きてから何分で再開するか | [災害対策の設計：RPO・RTOと、4つの作り方](../aws/14-dr/01-requirements.md) |
| ☆PITR | ポイントインタイムリカバリ。変更の記録を使い、決めた時刻の状態に戻すこと | [災害対策の設計：RPO・RTOと、4つの作り方](../aws/14-dr/01-requirements.md) |
| ☆パイロットライト | 別のリージョンで、DBなどの芯だけを動かしておく作り方 | [災害対策の設計：RPO・RTOと、4つの作り方](../aws/14-dr/01-requirements.md) |
| ☆ボールトロック | AWS Backupのボールトの中の復旧ポイントを、決めた日数のあいだ消せなくする仕組み | [災害対策の設計：RPO・RTOと、4つの作り方](../aws/14-dr/01-requirements.md) |
| ☆Object Lock | S3のバージョンを、決めた期間のあいだ上書きも削除もできなくする仕組み | [災害対策の設計：RPO・RTOと、4つの作り方](../aws/14-dr/01-requirements.md) |
| ☆AWS Backup | AWSのいろいろなサービスのバックアップを、計画に従って取り、コピーし、消すサービス | [バックアップを作る：AWS Backup・大阪へのコピー・消せない保存](../aws/14-dr/02-backup.md) |
| ☆ボールト | AWS Backupの復旧ポイントを入れておく場所 | [バックアップを作る：AWS Backup・大阪へのコピー・消せない保存](../aws/14-dr/02-backup.md) |
| ☆復旧ポイント | 戻すときに使う、ある時点のバックアップ | [バックアップを作る：AWS Backup・大阪へのコピー・消せない保存](../aws/14-dr/02-backup.md) |
| ☆削除マーカー | バージョン管理しているバケットで、ふつうに消したときにできる印。元のバージョンは残る | [バックアップを作る：AWS Backup・大阪へのコピー・消せない保存](../aws/14-dr/02-backup.md) |
| ☆DR訓練 | 災害が起きたつもりで、実際に戻してみる練習 | [災害対策の訓練：大阪でDBを戻し、RTOを測る](../aws/14-dr/03-drill.md) |
| ☆復元 | バックアップから、新しいリソースを作ること | [災害対策の訓練：大阪でDBを戻し、RTOを測る](../aws/14-dr/03-drill.md) |
| ☆ハッシュ | データから計算した短い値。データが1文字でも違うと、値が変わる | [災害対策の訓練：大阪でDBを戻し、RTOを測る](../aws/14-dr/03-drill.md) |

### 15 費用の最適化（COST）

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| ☆タグ | リソースに付ける「キー＝値」の印 | [請求を読み、タグを設計する：チームごとの費用と、共通の費用の配り方](../aws/15-cost/01-billing.md) |
| ☆コスト配分タグ | 請求の集計に使うと有効にしたタグ | [請求を読み、タグを設計する：チームごとの費用と、共通の費用の配り方](../aws/15-cost/01-billing.md) |
| ☆CUR（コストと使用状況のレポート） | 請求の明細を、1行ずつファイルに書き出したもの。いまはAWS Data Exportsで作る | [請求を読み、タグを設計する：チームごとの費用と、共通の費用の配り方](../aws/15-cost/01-billing.md) |
| ☆配賦 | 共通の費用を、決めた割合で分けること | [請求を読み、タグを設計する：チームごとの費用と、共通の費用の配り方](../aws/15-cost/01-billing.md) |
| ☆ショーバック | チームごとの費用を、請求はせずに見せること | [請求を読み、タグを設計する：チームごとの費用と、共通の費用の配り方](../aws/15-cost/01-billing.md) |
| ☆ライフサイクル | 日数などで、オブジェクトのクラスを変えたり消したりする決まり | [無駄を見つけて減らす：使っていないリソース、止める予定、S3のライフサイクル](../aws/15-cost/02-waste.md) |
| ☆ストレージクラス | 保存の料金と、取り出しの料金・速さの組み合わせ | [無駄を見つけて減らす：使っていないリソース、止める予定、S3のライフサイクル](../aws/15-cost/02-waste.md) |
| ☆適正化（ライトサイジング） | 使い方に合わせて、リソースの大きさを変えること | [無駄を見つけて減らす：使っていないリソース、止める予定、S3のライフサイクル](../aws/15-cost/02-waste.md) |
| ☆Savings Plans | 1時間あたりの使う額を1年か3年約束して、割り引いてもらう仕組み | [無駄を見つけて減らす：使っていないリソース、止める予定、S3のライフサイクル](../aws/15-cost/02-waste.md) |

### 16 総合プロジェクト（CAP）

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| ☆提案依頼書（RFP） | お客さまが「こういうものを作ってほしい」と業者に出す文書 | [提案依頼書を読み、要件と構成を決める：見積もり・比べる案・リスク](../aws/16-cap/01-proposal.md) |
| ☆非機能の要件 | 速さ・止まらなさ・戻せること・費用など、機能以外に守ること | [提案依頼書を読み、要件と構成を決める：見積もり・比べる案・リスク](../aws/16-cap/01-proposal.md) |
| ☆受け入れの条件 | 何ができたら合格かを、確かめられる形で書いたもの | [提案依頼書を読み、要件と構成を決める：見積もり・比べる案・リスク](../aws/16-cap/01-proposal.md) |
| ☆同時実行数 | 同じ時に動いている関数の数。上限を超えると断られる | [提案依頼書を読み、要件と構成を決める：見積もり・比べる案・リスク](../aws/16-cap/01-proposal.md) |
| ☆条件付きの書き込み | 条件が合うときだけ書く。合わなければ何も変わらない | [構成を作る：40件を超えない予約APIを、Lambda・DynamoDB・Terraformで](../aws/16-cap/02-build.md) |
| ☆トランザクション | 複数の書き込みを、全部するか、全部しないかにまとめたもの | [構成を作る：40件を超えない予約APIを、Lambda・DynamoDB・Terraformで](../aws/16-cap/02-build.md) |
| ☆負荷試験 | 本番に近い量や、それより多い量を送って、速さと誤りを測る試験 | [負荷と障害を試す：枠の取り合い、同時実行の上限、設定のずれ、データの戻し方](../aws/16-cap/03-test.md) |
| ☆ドリフト | コードと、実際の設定がずれること | [負荷と障害を試す：枠の取り合い、同時実行の上限、設定のずれ、データの戻し方](../aws/16-cap/03-test.md) |
| ☆手順書（ランブック） | アラームが鳴ったときに、見ること・することをまとめたもの | [負荷と障害を試す：枠の取り合い、同時実行の上限、設定のずれ、データの戻し方](../aws/16-cap/03-test.md) |
| ☆受け入れ（検収） | お客さまが、要件どおりにできたかを確かめて受け取ること | [納品して引き継ぐ：要件ごとの証拠、残っていること、片付けの確かめ](../aws/16-cap/04-delivery.md) |
| ☆残課題 | 納品の時点で、まだ終わっていないこと | [納品して引き継ぐ：要件ごとの証拠、残っていること、片付けの確かめ](../aws/16-cap/04-delivery.md) |
| ☆引き継ぎ | 作った人から、運用する人へ、知識と権限を渡すこと | [納品して引き継ぐ：要件ごとの証拠、残っていること、片付けの確かめ](../aws/16-cap/04-delivery.md) |

## Google Cloudコース

### 00 クラウド特化の始め方

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>非機能要件（Non-functional requirement） | 性能・可用性・セキュリティ・費用・運用など、「どのくらい・どのように」の要件 | [案件の進め方とこのコースの歩き方](../gcp/00-start/01-guide.md) |
| <span class="term-star">★</span>制約（Constraint） | 期限・予算の上限・扱わないデータなど、変えられない条件 | [案件の進め方とこのコースの歩き方](../gcp/00-start/01-guide.md) |
| ☆Well-Architected Framework | Google Cloudが公開している、よい設計の考え方と点検の観点 | [案件の進め方とこのコースの歩き方](../gcp/00-start/01-guide.md) |
| <span class="term-star">★</span>プロジェクト（Project） | Google Cloudで、リソースを入れる入れ物。権限・請求・APIの有効化の単位になる | [安全な練習環境を作る](../gcp/00-start/02-safe-account.md) |
| <span class="term-star">★</span>予算アラート（Budget alert） | 費用が決めた金額を超えそう・超えたときに届く知らせ。使うのは止めない | [安全な練習環境を作る](../gcp/00-start/02-safe-account.md) |
| <span class="term-star">★</span>ラベル（Label） | リソースに付ける「キー＝値」の印。探す・集計するのに使う | [安全な練習環境を作る](../gcp/00-start/02-safe-account.md) |
| ☆サービスアカウントの鍵（Service account key） | プログラムが使う人（サービスアカウント）の、期限のない鍵。漏れると危ないので作らない | [安全な練習環境を作る](../gcp/00-start/02-safe-account.md) |
| ☆使用上限の予算（Spend cap budget） | 超えたら、一部のサービスの新しい利用を止める予算 | [安全な練習環境を作る](../gcp/00-start/02-safe-account.md) |
| <span class="term-star">★</span>リモートの状態ファイル（Remote state） | Terraformの状態ファイルを、Cloud Storageなどの共有の場所に置くこと | [道具をそろえる](../gcp/00-start/03-tools.md) |
| <span class="term-star">★</span>状態のロック（State locking） | 2人が同時に`apply`して状態ファイルを壊さないように、使っている間は鍵をかけること | [道具をそろえる](../gcp/00-start/03-tools.md) |
| ☆ADC（Application Default Credentials） | Google Cloudで、プログラムやTerraformが自動で探して使う認証情報 | [道具をそろえる](../gcp/00-start/03-tools.md) |
| ☆gcloudの構成（Configuration） | gcloudの、プロジェクト・リージョン・アカウントの組。切り替えて使う | [道具をそろえる](../gcp/00-start/03-tools.md) |
| ☆Cloud Asset Inventory | プロジェクトの中のリソースを、種類やラベルで検索できるサービス | [道具をそろえる](../gcp/00-start/03-tools.md) |

### 01 静的サイトを世界に届ける

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>CDN（Content Delivery Network） | 世界中のエッジにコンテンツのコピーを置き、近くから配る仕組み。Google CloudはCloud CDN | [要件と設計：落ちない防災情報サイト](../gcp/01-web/01-requirements.md) |
| <span class="term-star">★</span>オリジン（Origin） | CDNが、コピーを取りに行く配信の元。Cloud Storageのバケットや、VM・Cloud Runのサービスなど | [要件と設計：落ちない防災情報サイト](../gcp/01-web/01-requirements.md) |
| <span class="term-star">★</span>TTL（Time To Live） | キャッシュしたコピーを、配ってよい時間 | [要件と設計：落ちない防災情報サイト](../gcp/01-web/01-requirements.md) |
| <span class="term-star">★</span>無効化（Invalidation） | CDNのエッジにあるコピーを、TTLを待たずに消すこと | [要件と設計：落ちない防災情報サイト](../gcp/01-web/01-requirements.md) |
| ☆バックエンドバケット（Backend bucket） | ロードバランサーの後ろに置く、Cloud Storageのバケット。ここでCloud CDNを有効にする | [要件と設計：落ちない防災情報サイト](../gcp/01-web/01-requirements.md) |
| ☆転送ルール（Forwarding rule） | ロードバランサーの、IPアドレスとポートの受け口。置いておくだけで時間の料金がかかる | [要件と設計：落ちない防災情報サイト](../gcp/01-web/01-requirements.md) |
| <span class="term-star">★</span>ロードバランサー（Load balancer） | 入口で受けたリクエストを、後ろの置き場所や複数のサーバーに振り分ける仕組み | [コンソールで作る：非公開のCloud StorageとCloud CDN](../gcp/01-web/02-console.md) |
| <span class="term-star">★</span>Cloud CDN | ロードバランサーの後ろの中身を、Googleの拠点にコピーして、近くから返す仕組み | [コンソールで作る：非公開のCloud StorageとCloud CDN](../gcp/01-web/02-console.md) |
| ☆ログバケットとシンク（Log bucket / Sink） | Cloud Loggingの記録の置き場所と、記録を選んで送る決まり | [Terraformで作る：Cloud Storage・ロードバランサー・Cloud CDN](../gcp/01-web/03-terraform.md) |
| <span class="term-star">★</span>OIDC（OpenID Connect） | 「だれか」を証明するトークンを発行・確かめるための標準の仕組み | [GitHub Actionsから届ける：キーを持たないデプロイ（OIDC）](../gcp/01-web/04-cicd.md) |
| ☆一時的な認証情報 | 期限（1時間など）が来ると使えなくなる鍵。漏れても被害が小さい | [GitHub Actionsから届ける：キーを持たないデプロイ（OIDC）](../gcp/01-web/04-cicd.md) |
| <span class="term-star">★</span>Workload Identity連携 | Google Cloudで、外のサービス（GitHubなど）のトークンを、Google Cloudの権限に交換する仕組み | [GitHub Actionsから届ける：キーを持たないデプロイ（OIDC）](../gcp/01-web/04-cicd.md) |
| ☆属性の条件（Attribute condition） | プールのプロバイダーに書く、トークンを受け入れる条件。書かないと、だれのトークンでも入れる | [GitHub Actionsから届ける：キーを持たないデプロイ（OIDC）](../gcp/01-web/04-cicd.md) |
| ☆カスタムロール | 必要な権限だけを選んで作る、自分専用の役割 | [GitHub Actionsから届ける：キーを持たないデプロイ（OIDC）](../gcp/01-web/04-cicd.md) |

### 02 3層のWebシステム

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>ゾーン | 同じリージョンの中の、電源や設備が別になった場所。東京リージョンには3つある | [要件と設計：止まらないネットスーパー](../gcp/02-tier/01-requirements.md) |
| <span class="term-star">★</span>RPO・RTO | 失ってよいデータの時間・止まってよい時間。障害の目標をこの2つで決める | [要件と設計：止まらないネットスーパー](../gcp/02-tier/01-requirements.md) |
| ☆静的安定性（Static stability） | 障害が起きても、新しく何かを作らずに動き続けられること。予備の台数を先に置いておく | [要件と設計：止まらないネットスーパー](../gcp/02-tier/01-requirements.md) |
| ☆マネージドインスタンスグループ（MIG） | 同じテンプレートから作ったVMの集まり。台数の維持・作り直し・増減をまかせられる | [要件と設計：止まらないネットスーパー](../gcp/02-tier/01-requirements.md) |
| ☆高可用性構成（Cloud SQL） | 別のゾーンに予備のデータベースを置き、同期で写しておく構成 | [要件と設計：止まらないネットスーパー](../gcp/02-tier/01-requirements.md) |
| <span class="term-star">★</span>ファイアウォールのルール（Firewall rule） | VPCに付ける、通してよい通信の決まり。送り元・対象（タグなど）・ポートで書く | [コンソールで作る：VPC・ファイアウォールのルール・Cloud SQLへの道](../gcp/02-tier/02-console.md) |
| <span class="term-star">★</span>プライベートサービスアクセス | Cloud SQLなどGoogleが管理するサービスに、自分のVPCからプライベートIPでつなぐ仕組み | [コンソールで作る：VPC・ファイアウォールのルール・Cloud SQLへの道](../gcp/02-tier/02-console.md) |
| ☆ネットワークタグ（Network tag） | VMに付ける名札。ファイアウォールのルールの対象を絞るのに使う | [コンソールで作る：VPC・ファイアウォールのルール・Cloud SQLへの道](../gcp/02-tier/02-console.md) |
| ☆限定公開の Google アクセス | 外部IPアドレスのないVMから、GoogleのAPIを使えるようにするサブネットの設定 | [コンソールで作る：VPC・ファイアウォールのルール・Cloud SQLへの道](../gcp/02-tier/02-console.md) |
| <span class="term-star">★</span>自動修復（Autohealing） | ヘルスチェックに落ちたVMを、MIGが作り直す仕組み | [Terraformで作る：MIG・Cloud SQL・ロードバランサー](../gcp/02-tier/03-terraform.md) |
| ☆書き込み専用の属性（Write-only argument） | Terraformが、値を使うが状態ファイルやプランに保存しない属性 | [Terraformで作る：MIG・Cloud SQL・ロードバランサー](../gcp/02-tier/03-terraform.md) |
| <span class="term-star">★</span>フェイルオーバー（Failover） | 主のシステムが止まったときに、予備に切り替えること | [障害試験と復旧：固めて、切り替えて、戻す](../gcp/02-tier/04-failure.md) |
| <span class="term-star">★</span>ポイントインタイムリカバリ（PITR） | 過去の、指定した時刻の状態にデータを戻すこと | [障害試験と復旧：固めて、切り替えて、戻す](../gcp/02-tier/04-failure.md) |
| ☆ローリング更新（Rolling update） | VMを少しずつ入れ替えて、止めずに更新するやり方 | [障害試験と復旧：固めて、切り替えて、戻す](../gcp/02-tier/04-failure.md) |

### 03 コンテナのAPI

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>コンテナイメージ（Container image） | アプリと、動かすのに要るものをまとめたもの。どこでも同じように動く | [要件と設計：Dockerfileのレビューと動かす場所](../gcp/03-cntr/01-requirements.md) |
| <span class="term-star">★</span>マルチステージビルド | 1つのDockerfileで段を分け、最後の段に要るものだけを残す作り方 | [要件と設計：Dockerfileのレビューと動かす場所](../gcp/03-cntr/01-requirements.md) |
| ☆ダイジェスト（Digest） | イメージの中身から計算した値（`sha256:...`）。中身が同じなら同じ値になる | [要件と設計：Dockerfileのレビューと動かす場所](../gcp/03-cntr/01-requirements.md) |
| ☆コールドスタート | 動いているインスタンスがないときに、起動から始めるため、最初の返事が遅くなること | [要件と設計：Dockerfileのレビューと動かす場所](../gcp/03-cntr/01-requirements.md) |
| <span class="term-star">★</span>リビジョン（Revision） | Cloud Runのサービスの、ある時点の設定とイメージの組み合わせ。変更のたびに新しく作られる | [Cloud Runで作る：Artifact Registry・Secret Manager](../gcp/03-cntr/02-cloudrun.md) |
| <span class="term-star">★</span>サービスアカウント | 人ではなく、プログラムが使うアカウント。Cloud Runのサービスは、これの権限で動く | [Cloud Runで作る：Artifact Registry・Secret Manager](../gcp/03-cntr/02-cloudrun.md) |
| ☆最小インスタンス（Min instances） | リクエストがなくても、待たせておくインスタンスの数 | [Cloud Runで作る：Artifact Registry・Secret Manager](../gcp/03-cntr/02-cloudrun.md) |
| ☆同時実行数（Concurrency） | 1つのインスタンスが、同時に受け付けるリクエストの数 | [Cloud Runで作る：Artifact Registry・Secret Manager](../gcp/03-cntr/02-cloudrun.md) |
| <span class="term-star">★</span>CI/CD | 変更を自動で試し（CI）、自動で届ける（CD）仕組み | [CI/CDで届ける：試験・Cloud Runへのリリース・自動で戻す](../gcp/03-cntr/03-cicd.md) |
| <span class="term-star">★</span>リビジョン（Cloud Run） | デプロイのたびにできる、変えられない版。トラフィックの割合を、リビジョンごとに決められる | [CI/CDで届ける：試験・Cloud Runへのリリース・自動で戻す](../gcp/03-cntr/03-cicd.md) |
| ☆concurrency（GitHub Actions） | 同じグループのワークフローを、同時に1つだけ動かす設定 | [CI/CDで届ける：試験・Cloud Runへのリリース・自動で戻す](../gcp/03-cntr/03-cicd.md) |
| ☆リビジョンのタグ | リビジョンに付ける名前。タグごとに専用のURLができ、利用者に届けずに試せる | [CI/CDで届ける：試験・Cloud Runへのリリース・自動で戻す](../gcp/03-cntr/03-cicd.md) |

### 04 サーバーレスのAPI

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>アクセスパターン | データをどう読み、どう書くかの一覧。NoSQLのキーは、これから決める | [要件と設計：集中・定員・二重申し込みを、置き方とトランザクションで守る](../gcp/04-svls/01-requirements.md) |
| <span class="term-star">★</span>集計クエリ | ドキュメントを返さずに、件数や合計だけを返すクエリ（`count`・`sum`・`avg`） | [要件と設計：集中・定員・二重申し込みを、置き方とトランザクションで守る](../gcp/04-svls/01-requirements.md) |
| <span class="term-star">★</span>取引（トランザクション） | 複数の書き込みを、全部行うか、全部行わないかのどちらかにする仕組み | [要件と設計：集中・定員・二重申し込みを、置き方とトランザクションで守る](../gcp/04-svls/01-requirements.md) |
| ☆冪等（べきとう） | 同じ操作を何回行っても、1回行ったのと同じ結果になること | [要件と設計：集中・定員・二重申し込みを、置き方とトランザクションで守る](../gcp/04-svls/01-requirements.md) |
| ☆分散カウンター | 1つの数を、いくつかのドキュメントに分けて持つ作り。書き込みの集中を避ける | [要件と設計：集中・定員・二重申し込みを、置き方とトランザクションで守る](../gcp/04-svls/01-requirements.md) |
| <span class="term-star">★</span>Cloud Run functions | 関数のソースコードを渡すと、Cloud Runのサービスとして動かしてくれる仕組み | [Google Cloudで作る：Cloud Run functions・Firestore・Identity Platform](../gcp/04-svls/02-api.md) |
| <span class="term-star">★</span>Identity Platform | Googleの会員登録・ログインのサービス。Firebase Authenticationと同じ仕組み | [Google Cloudで作る：Cloud Run functions・Firestore・Identity Platform](../gcp/04-svls/02-api.md) |
| ☆複合インデックス | 2つ以上の項目を組み合わせた索引。Firestoreでは、組み合わせの絞り込みに要る | [Google Cloudで作る：Cloud Run functions・Firestore・Identity Platform](../gcp/04-svls/02-api.md) |
| ☆TTLのポリシー（Firestore） | 決めた項目の時刻を過ぎたドキュメントを、自動で消す設定 | [Google Cloudで作る：Cloud Run functions・Firestore・Identity Platform](../gcp/04-svls/02-api.md) |
| <span class="term-star">★</span>指数バックオフ | 失敗が続くほど、待つ時間を2倍ずつ長くする送り直し方 | [集中と制限に耐える：上限の見積もりと、送り直しの決まり](../gcp/04-svls/03-limits.md) |
| <span class="term-star">★</span>ジッター | 待つ時間に、わざとばらつきを入れること。みんなの送り直しが重ならない | [集中と制限に耐える：上限の見積もりと、送り直しの決まり](../gcp/04-svls/03-limits.md) |
| ☆クォータ（上限） | クラウドが、アカウントやプロジェクトごとに決めている使える量。申請で引き上げられるものが多い | [集中と制限に耐える：上限の見積もりと、送り直しの決まり](../gcp/04-svls/03-limits.md) |

### 05 イベント駆動の処理

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>イベント駆動 | 「ファイルが上がった」などのできごとをきっかけに、処理が動く作り | [要件と設計：やり直し・DLQ・冪等・順番](../gcp/05-evnt/01-requirements.md) |
| <span class="term-star">★</span>デッドレター（DLQ） | 決めた回数やり直しても終わらなかったメッセージを、移しておく場所。Pub/Subでは「デッドレターのトピック」 | [要件と設計：やり直し・DLQ・冪等・順番](../gcp/05-evnt/01-requirements.md) |
| ☆push（プッシュ） | Pub/Subのサブスクリプションが、受け手のURLにHTTPでメッセージを届けるやり方 | [要件と設計：やり直し・DLQ・冪等・順番](../gcp/05-evnt/01-requirements.md) |
| ☆Exif | 写真に付く情報（撮った日時、カメラ、位置など） | [要件と設計：やり直し・DLQ・冪等・順番](../gcp/05-evnt/01-requirements.md) |
| <span class="term-star">★</span>Eventarc | Googleのサービスのできごとを、Cloud Runなどに届ける仕組み。中ではPub/Subを使う | [Google Cloudで作る：Cloud Storage・Eventarc・Pub/Sub・Cloud Run](../gcp/05-evnt/02-pipeline.md) |
| <span class="term-star">★</span>push・pull | メッセージを、受け手に送り込むか（push）、受け手が取りに行くか（pull） | [Google Cloudで作る：Cloud Storage・Eventarc・Pub/Sub・Cloud Run](../gcp/05-evnt/02-pipeline.md) |
| ☆サービスエージェント | Google Cloudのサービスが、裏で使う専用のアカウント | [Google Cloudで作る：Cloud Storage・Eventarc・Pub/Sub・Cloud Run](../gcp/05-evnt/02-pipeline.md) |
| ☆デッドレターのトピック | 決めた回数届けても受け取られなかったメッセージを、移しておくトピック | [Google Cloudで作る：Cloud Storage・Eventarc・Pub/Sub・Cloud Run](../gcp/05-evnt/02-pipeline.md) |
| <span class="term-star">★</span>ワークフロー | いくつもの手順の順番と、失敗したときの行き先を決めたもの | [複数の手順をつなぐ：Workflowsで、やり直しと補償を設計する](../gcp/05-evnt/03-workflow.md) |
| <span class="term-star">★</span>補償（compensation） | 途中まで進んだ手順を、取り消しの操作で1つずつ戻すこと | [複数の手順をつなぐ：Workflowsで、やり直しと補償を設計する](../gcp/05-evnt/03-workflow.md) |
| ☆冪等キー | 同じ依頼の2回目だと相手に分かるように渡す、決まった文字列 | [複数の手順をつなぐ：Workflowsで、やり直しと補償を設計する](../gcp/05-evnt/03-workflow.md) |
| ☆Saga（サーガ） | 補償を組み合わせて、複数のサービスにまたがる手順の整合をとるやり方 | [複数の手順をつなぐ：Workflowsで、やり直しと補償を設計する](../gcp/05-evnt/03-workflow.md) |

### 06 データ分析基盤

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>データレイク | 届いたデータを、形を変えずにそのまま貯めておく場所 | [要件と設計：データレイク・ファイル形式・パーティション・読む量](../gcp/06-data/01-requirements.md) |
| <span class="term-star">★</span>DWH（データウェアハウス） | 分析のために、形をそろえて貯めたデータと、それを速く読む仕組み | [要件と設計：データレイク・ファイル形式・パーティション・読む量](../gcp/06-data/01-requirements.md) |
| <span class="term-star">★</span>パーティション | 表を日付などで区切ること。条件に合う区切りだけを読む | [要件と設計：データレイク・ファイル形式・パーティション・読む量](../gcp/06-data/01-requirements.md) |
| ☆列指向の形式（Parquet） | 列ごとに分けて保存する形式。必要な列だけを読める | [要件と設計：データレイク・ファイル形式・パーティション・読む量](../gcp/06-data/01-requirements.md) |
| ☆スキャン量 | クエリで読んだデータの量。分析のサービスの料金のもとになる | [要件と設計：データレイク・ファイル形式・パーティション・読む量](../gcp/06-data/01-requirements.md) |
| <span class="term-star">★</span>外部テーブル | ファイルを移さずに、表として読めるようにしたもの | [BigQueryで分析する：外部テーブル・パーティション・クラスタ・費用の上限](../gcp/06-data/02-bigquery.md) |
| <span class="term-star">★</span>クラスタ | 区切りの中のデータを、指定した列の順に並べておくこと | [BigQueryで分析する：外部テーブル・パーティション・クラスタ・費用の上限](../gcp/06-data/02-bigquery.md) |
| ☆ドライラン | クエリを実行せず、読む量だけを見積もること | [BigQueryで分析する：外部テーブル・パーティション・クラスタ・費用の上限](../gcp/06-data/02-bigquery.md) |
| ☆論理バイト | 圧縮する前の大きさ。BigQueryのオンデマンドの料金は、この大きさで数える | [BigQueryで分析する：外部テーブル・パーティション・クラスタ・費用の上限](../gcp/06-data/02-bigquery.md) |
| <span class="term-star">★</span>データ品質チェック | データを使う前に、欠け・重複・食い違いがないかを確かめること | [毎朝の集計を自動化する：品質チェックと、やり直せる集計](../gcp/06-data/03-daily.md) |
| ☆照合（コントロールトータル） | 別に送られた件数や合計と、届いたデータを突き合わせること | [毎朝の集計を自動化する：品質チェックと、やり直せる集計](../gcp/06-data/03-daily.md) |
| ☆Cloud Run ジョブ | リクエストを待たず、最後まで動いて終わる処理を、コンテナで動かす仕組み | [毎朝の集計を自動化する：品質チェックと、やり直せる集計](../gcp/06-data/03-daily.md) |
| <span class="term-star">★</span>承認済みビュー | 元のデータセットを読む許可を与えたビュー。見る人は、元の表の権限なしにビューを読める | [データの権限を設計する：承認済みビュー・会員キー・自分の店だけ](../gcp/06-data/04-access.md) |
| <span class="term-star">★</span>仮名化 | 個人を直接表す値を、別の値に置き換えること。元の値と結びつける情報（salt）は別に守る | [データの権限を設計する：承認済みビュー・会員キー・自分の店だけ](../gcp/06-data/04-access.md) |
| ☆salt | ハッシュの前に混ぜる秘密の文字。総当たりで元の値に戻すことを防ぐ | [データの権限を設計する：承認済みビュー・会員キー・自分の店だけ](../gcp/06-data/04-access.md) |
| ☆行レベルのセキュリティ | 見る人によって、表の中の見える行を変える仕組み | [データの権限を設計する：承認済みビュー・会員キー・自分の店だけ](../gcp/06-data/04-access.md) |

### 07 IoTとストリーミング

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>イベント時刻と処理時刻 | 出来事が起きた時刻と、仕組みが受け取った時刻。ストリーミングでは必ず分けて考える | [要件と設計：イベント時刻・重複・遅れ・知らせ方](../gcp/07-strm/01-requirements.md) |
| <span class="term-star">★</span>M out of N | 「N回のうちM回」条件を満たしたら知らせる、アラームの決め方 | [要件と設計：イベント時刻・重複・遅れ・知らせ方](../gcp/07-strm/01-requirements.md) |
| ☆遅延データ（遅れて届く値） | イベント時刻からかなり遅れて届く値。窓の計算に入れるか、別に扱うかを決める | [要件と設計：イベント時刻・重複・遅れ・知らせ方](../gcp/07-strm/01-requirements.md) |
| <span class="term-star">★</span>イベント時刻 | 出来事が起きた時刻。ここではセンサーが測った時刻（`measured_at`） | [Pub/Subで受ける：スキーマ・BigQueryサブスクリプション](../gcp/07-strm/02-pubsub.md) |
| <span class="term-star">★</span>処理時刻 | 仕組みが値を受け取った時刻。ここではPub/Subの`publish_time` | [Pub/Subで受ける：スキーマ・BigQueryサブスクリプション](../gcp/07-strm/02-pubsub.md) |
| <span class="term-star">★</span>BigQueryサブスクリプション | Pub/Subが、受け取ったメッセージを直接BigQueryの表に書くサブスクリプション | [Pub/Subで受ける：スキーマ・BigQueryサブスクリプション](../gcp/07-strm/02-pubsub.md) |
| ☆スキーマ（Pub/Sub） | トピックに付ける、メッセージの形の決まり。合わないメッセージは送る時点で断られる | [Pub/Subで受ける：スキーマ・BigQueryサブスクリプション](../gcp/07-strm/02-pubsub.md) |
| <span class="term-star">★</span>ログベースの指標 | 条件に合うログの行を数えて、Cloud Monitoringの指標にしたもの | [異常を見つけて知らせる：重複を数えない検知役と、続いたら鳴るアラーム](../gcp/07-strm/03-detect.md) |
| ☆デッドレタートピック | 決めた回数送っても受け取られなかった値を、移しておくトピック | [異常を見つけて知らせる：重複を数えない検知役と、続いたら鳴るアラーム](../gcp/07-strm/03-detect.md) |

### 08 機械学習（ML）

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>ベースライン（Baseline） | 工夫しない予測。モデルは、これに勝ったときだけ使う | [要件と設計：問題の立て方・ベースライン・評価・費用](../gcp/08-ml/01-requirements.md) |
| <span class="term-star">★</span>漏れ（Leakage） | 予測のときには分からない情報を、学習や評価に使ってしまうこと | [要件と設計：問題の立て方・ベースライン・評価・費用](../gcp/08-ml/01-requirements.md) |
| ☆WAPE | 外れの合計を、実際の合計で割った誤差。数の小さい行にゆがみにくい | [要件と設計：問題の立て方・ベースライン・評価・費用](../gcp/08-ml/01-requirements.md) |
| ☆ドリフト（Drift） | データの傾向が、時間とともに変わること。モデルが古くなる | [要件と設計：問題の立て方・ベースライン・評価・費用](../gcp/08-ml/01-requirements.md) |
| <span class="term-star">★</span>BigQuery ML | BigQueryの中で、SQLでモデルを作り、予測できる機能 | [BigQuery MLで予測する：SQLで時系列のモデルを作り、ベースラインと比べる](../gcp/08-ml/02-bqml.md) |
| ☆ARIMA_PLUS | BigQuery MLの時系列のモデル。曜日・季節・祝日のくせを自動で扱う | [BigQuery MLで予測する：SQLで時系列のモデルを作り、ベースラインと比べる](../gcp/08-ml/02-bqml.md) |
| ☆予測の長さ（Horizon） | 何日先まで予測するか。先ほど外れやすい | [BigQuery MLで予測する：SQLで時系列のモデルを作り、ベースラインと比べる](../gcp/08-ml/02-bqml.md) |
| <span class="term-star">★</span>カスタム学習ジョブ | 自分のコンテナで学習を動かすVertex AIのジョブ。終わったら機械は片付く | [Vertex AIで学習・登録・バッチ予測：自分のコードで学び、版をそろえて届ける](../gcp/08-ml/03-vertex.md) |
| ☆事前構築済みコンテナ | Googleが用意した学習・予測用のコンテナ。中のライブラリの版が決まっている | [Vertex AIで学習・登録・バッチ予測：自分のコードで学び、版をそろえて届ける](../gcp/08-ml/03-vertex.md) |
| ☆Model Registry | モデルの版を記録する場所。版ごとに別名を付けられる | [Vertex AIで学習・登録・バッチ予測：自分のコードで学び、版をそろえて届ける](../gcp/08-ml/03-vertex.md) |
| ☆バッチ予測 | まとめて予測するジョブ。エンドポイントを作らない | [Vertex AIで学習・登録・バッチ予測：自分のコードで学び、版をそろえて届ける](../gcp/08-ml/03-vertex.md) |
| ☆偏り（バイアス） | 予測が、いつも同じ向き（多め・少なめ）に外れること | [モデルを見張り、学び直す：店ごとの偏りを見つけ、Vertex AI Pipelinesで回す](../gcp/08-ml/04-pipeline.md) |
| ☆Vertex AI Pipelines | KFPで書いたパイプラインを、Google Cloudの上で動かす仕組み。部品ごとにジョブを動かす | [モデルを見張り、学び直す：店ごとの偏りを見つけ、Vertex AI Pipelinesで回す](../gcp/08-ml/04-pipeline.md) |
| ☆コンポーネント | パイプラインの部品。コンテナかPythonの関数で書き、入力と出力を持つ | [モデルを見張り、学び直す：店ごとの偏りを見つけ、Vertex AI Pipelinesで回す](../gcp/08-ml/04-pipeline.md) |

### 09 生成AI（GENAI）

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>RAG（検索拡張生成） | 質問に関係のある文書を探し、それを見ながら生成AIに答えさせる仕組み | [要件と設計：RAGの組み立て・入れるデータの線引き・評価・費用](../gcp/09-genai/01-requirements.md) |
| <span class="term-star">★</span>埋め込み（エンベディング） | 文の意味を、数の並び（ベクトル）に直したもの。意味の近い文は近いベクトルになる | [要件と設計：RAGの組み立て・入れるデータの線引き・評価・費用](../gcp/09-genai/01-requirements.md) |
| ☆チャンク | 検索のために、文書を分けた小さなかたまり | [要件と設計：RAGの組み立て・入れるデータの線引き・評価・費用](../gcp/09-genai/01-requirements.md) |
| ☆プロンプトインジェクション | 質問の中に指示を混ぜて、決めた答え方を破らせようとすること | [要件と設計：RAGの組み立て・入れるデータの線引き・評価・費用](../gcp/09-genai/01-requirements.md) |
| ☆エンドポイントのリージョン | 生成AIのモデルを呼ぶ場所。東京を選ぶと、処理も東京で行う | [要件と設計：RAGの組み立て・入れるデータの線引き・評価・費用](../gcp/09-genai/01-requirements.md) |
| ☆リモートモデル | BigQueryの外にあるモデル（Vertex AIなど）を、SQLから呼べるようにした名前 | [BigQueryとGeminiでRAGを組み立てる：埋め込み・VECTOR_SEARCH・根拠付きの回答](../gcp/09-genai/02-vertex.md) |
| ☆接続（BigQuery） | BigQueryが外のサービスを呼ぶときの身分。専用のサービスアカウントを持つ | [BigQueryとGeminiでRAGを組み立てる：埋め込み・VECTOR_SEARCH・根拠付きの回答](../gcp/09-genai/02-vertex.md) |
| ☆クエリパラメータ | SQLに値を、文字としてつなげずに別に渡す仕組み | [BigQueryとGeminiでRAGを組み立てる：埋め込み・VECTOR_SEARCH・根拠付きの回答](../gcp/09-genai/02-vertex.md) |
| ☆thinking（考える） | モデルが答える前に考えること。考えた分のトークンも課金される | [BigQueryとGeminiでRAGを組み立てる：埋め込み・VECTOR_SEARCH・根拠付きの回答](../gcp/09-genai/02-vertex.md) |
| ☆上位k件（top-k） | 近い順に取り出す件数。多いほど見落としは減るが、プロンプトが長くなる | [BigQueryとGeminiでRAGを組み立てる：埋め込み・VECTOR_SEARCH・根拠付きの回答](../gcp/09-genai/02-vertex.md) |
| <span class="term-star">★</span>評価セット | 答えの良し悪しを、毎回同じように測るための質問と、合格の決まりの組 | [評価と構造化出力：22問で採点し、答えの形をプログラムで確かめる](../gcp/09-genai/03-eval.md) |
| <span class="term-star">★</span>構造化出力 | モデルの答えを、決めた形（JSONの欄）で返させる仕組み | [評価と構造化出力：22問で採点し、答えの形をプログラムで確かめる](../gcp/09-genai/03-eval.md) |
| ☆`enum` | 欄に入れてよい値を、決めたものだけに限る指定 | [評価と構造化出力：22問で採点し、答えの形をプログラムで確かめる](../gcp/09-genai/03-eval.md) |
| ☆調整に使わない質問（ホールドアウト） | 直すときには見ずに、最後に確かめるためだけに使う質問 | [評価と構造化出力：22問で採点し、答えの形をプログラムで確かめる](../gcp/09-genai/03-eval.md) |

### 10 Kubernetes（K8S）

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>テナント | SaaSを使うお客さま（会社）の単位。データや設定をテナントごとに分ける | [要件と設計：Kubernetesを選ぶ理由・テナントの分け方・テナントごとのマニフェスト](../gcp/10-k8s/01-requirements.md) |
| <span class="term-star">★</span>名前空間（Namespace） | クラスタの中を区切る単位。権限・上限・通信の決まりを付ける | [要件と設計：Kubernetesを選ぶ理由・テナントの分け方・テナントごとのマニフェスト](../gcp/10-k8s/01-requirements.md) |
| ☆ResourceQuota | 名前空間の中で使える資源の合計の上限 | [要件と設計：Kubernetesを選ぶ理由・テナントの分け方・テナントごとのマニフェスト](../gcp/10-k8s/01-requirements.md) |
| ☆NetworkPolicy | Podに入ってくる・出ていく通信を、Podのラベルや送信元の範囲で許す決まり | [要件と設計：Kubernetesを選ぶ理由・テナントの分け方・テナントごとのマニフェスト](../gcp/10-k8s/01-requirements.md) |
| ☆HPA（Horizontal Pod Autoscaler） | CPUの使い方などを見て、Podの台数を増やしたり減らしたりする仕組み | [要件と設計：Kubernetesを選ぶ理由・テナントの分け方・テナントごとのマニフェスト](../gcp/10-k8s/01-requirements.md) |
| ☆マルチテナント | 1つの仕組みを、いくつものテナントで分け合うこと | [要件と設計：Kubernetesを選ぶ理由・テナントの分け方・テナントごとのマニフェスト](../gcp/10-k8s/01-requirements.md) |
| <span class="term-star">★</span>Workload Identity Federation for GKE | Podに、KSAの身分でGoogle CloudのAPIを使わせる仕組み。キーを配らない | [GKE Autopilotで動かす：Workload Identity・NetworkPolicy・Gatewayでテナントを分ける](../gcp/10-k8s/02-gke.md) |
| ☆KSA（Kubernetesのサービスアカウント） | Kubernetesの中での、Podの身分 | [GKE Autopilotで動かす：Workload Identity・NetworkPolicy・Gatewayでテナントを分ける](../gcp/10-k8s/02-gke.md) |
| ☆Gateway API | Kubernetesで入口（ロードバランサ）を表す仕組み。Gatewayと、道（HTTPRoute）を分けて持てる | [GKE Autopilotで動かす：Workload Identity・NetworkPolicy・Gatewayでテナントを分ける](../gcp/10-k8s/02-gke.md) |
| ☆コンテナネイティブの負荷分散 | ロードバランサが、ノードを経由せずにPodへ直接送ること | [GKE Autopilotで動かす：Workload Identity・NetworkPolicy・Gatewayでテナントを分ける](../gcp/10-k8s/02-gke.md) |
| <span class="term-star">★</span>ローリング更新 | Podを少しずつ新しい版に入れ替えること。止めずに更新できる | [運用する：負荷で台数を増やし、止めずに入れ替え、壊れた版から戻す](../gcp/10-k8s/03-ops.md) |
| ☆スケールダウンの安定化 | 台数を減らす前に、しばらく様子を見ること。HPAの既定は5分 | [運用する：負荷で台数を増やし、止めずに入れ替え、壊れた版から戻す](../gcp/10-k8s/03-ops.md) |
| ☆ロールバック | 前の版に戻すこと | [運用する：負荷で台数を増やし、止めずに入れ替え、壊れた版から戻す](../gcp/10-k8s/03-ops.md) |
| ☆p95 | 待ち時間を短い順に並べたとき、95%のところの値。遅いほうの利用者の体感に近い | [運用する：負荷で台数を増やし、止めずに入れ替え、壊れた版から戻す](../gcp/10-k8s/03-ops.md) |

### 11 監視と障害対応（OPS）

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>SLI・SLO | お客さまから見たよさを測る数字（SLI）と、その目標（SLO） | [SLOと監視の設計：お客さまが困ったときだけ起こす](../gcp/11-ops/01-requirements.md) |
| <span class="term-star">★</span>エラーバジェット | SLOで許される失敗の量。新しい機能を出す冒険に使える | [SLOと監視の設計：お客さまが困ったときだけ起こす](../gcp/11-ops/01-requirements.md) |
| ☆バーンレート（燃え方） | 失敗の割合が、SLOで許す割合の何倍か | [SLOと監視の設計：お客さまが困ったときだけ起こす](../gcp/11-ops/01-requirements.md) |
| ☆page と ticket | すぐに人を起こすアラート（page）と、次の朝に見る知らせ（ticket） | [SLOと監視の設計：お客さまが困ったときだけ起こす](../gcp/11-ops/01-requirements.md) |
| <span class="term-star">★</span>ログのメトリクス | ログを数えて作るメトリクス。件数や、値の分布を作れる | [Cloud Monitoringで見張る：SLO・燃え方のアラート・稼働時間チェック・ログ](../gcp/11-ops/02-monitoring.md) |
| ☆サービス（Cloud Monitoring） | SLOをまとめる入れ物。ここでは「こだまEC」 | [Cloud Monitoringで見張る：SLO・燃え方のアラート・稼働時間チェック・ログ](../gcp/11-ops/02-monitoring.md) |
| ☆`select_slo_burn_rate` | SLOの燃え方を、指定した窓で取り出す、アラートの条件の書き方 | [Cloud Monitoringで見張る：SLO・燃え方のアラート・稼働時間チェック・ログ](../gcp/11-ops/02-monitoring.md) |
| ☆稼働時間チェック | 外の何か所かから、URLを定期的に呼んで、届くかを確かめる仕組み | [Cloud Monitoringで見張る：SLO・燃え方のアラート・稼働時間チェック・ログ](../gcp/11-ops/02-monitoring.md) |
| ☆通知チャネル | アラートの送り先（Pub/Sub・メールなど） | [Cloud Monitoringで見張る：SLO・燃え方のアラート・稼働時間チェック・ログ](../gcp/11-ops/02-monitoring.md) |
| <span class="term-star">★</span>ランブック | アラームやアラートが来たときの手順書。そのまま実行できる形で書く | [障害対応の演習：夜中の新しい版・ランブック・戻す・ポストモーテム](../gcp/11-ops/03-incident.md) |
| <span class="term-star">★</span>ポストモーテム | 障害のあとに書く振り返り。時系列・影響・原因・次にすることを、責めずに書く | [障害対応の演習：夜中の新しい版・ランブック・戻す・ポストモーテム](../gcp/11-ops/03-incident.md) |
| ☆MTTR | 障害が起きてから、元に戻るまでの時間の平均（mean time to recovery） | [障害対応の演習：夜中の新しい版・ランブック・戻す・ポストモーテム](../gcp/11-ops/03-incident.md) |

### 12 セキュリティとコンプライアンス（SEC）

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>責任共有モデル | クラウドの事業者と使う側で、守る範囲を分ける考え方 | [セキュリティの設計：守るデータ・責任の分け方・最小権限](../gcp/12-sec/01-requirements.md) |
| <span class="term-star">★</span>最小権限 | 仕事に要る操作だけを、要るリソースにだけ許すこと | [セキュリティの設計：守るデータ・責任の分け方・最小権限](../gcp/12-sec/01-requirements.md) |
| ☆要配慮個人情報 | 病歴・信条など、不当な差別につながりうるため、特に慎重に扱うと法律で決められた個人情報 | [セキュリティの設計：守るデータ・責任の分け方・最小権限](../gcp/12-sec/01-requirements.md) |
| ☆CMEK | 顧客管理の暗号鍵。使う側がCloud KMSで作り、だれが使えるかを決める鍵 | [セキュリティの設計：守るデータ・責任の分け方・最小権限](../gcp/12-sec/01-requirements.md) |
| ☆基本ロール | オーナー・編集者・閲覧者。広すぎるので、仕事に合う定義済みのロールを使う | [セキュリティの設計：守るデータ・責任の分け方・最小権限](../gcp/12-sec/01-requirements.md) |
| <span class="term-star">★</span>ローテーション | 鍵や秘密の値を、決まった間隔で新しくすること | [暗号の鍵と秘密の値：Cloud KMS・CMEK・Secret Managerのローテーション](../gcp/12-sec/02-kms.md) |
| ☆鍵の版 | 鍵の中身。新しい版を作っても、古い版で暗号化したデータは読める | [暗号の鍵と秘密の値：Cloud KMS・CMEK・Secret Managerのローテーション](../gcp/12-sec/02-kms.md) |
| ☆公開アクセスの防止 | バケットを`allUsers`などに公開できないようにする設定 | [暗号の鍵と秘密の値：Cloud KMS・CMEK・Secret Managerのローテーション](../gcp/12-sec/02-kms.md) |
| <span class="term-star">★</span>監査ログ | だれが、いつ、何をしたかの記録。あとから説明するために残す | [記録と検知：データアクセスの監査ログ・ログバケット・ログに基づくアラート](../gcp/12-sec/03-audit.md) |
| <span class="term-star">★</span>データアクセスの監査ログ | データを読んだり書いたりした記録。既定では記録されない | [記録と検知：データアクセスの監査ログ・ログバケット・ログに基づくアラート](../gcp/12-sec/03-audit.md) |
| ☆シンク | ログを選んで、ほかの場所（ログバケットなど）に送る設定 | [記録と検知：データアクセスの監査ログ・ログバケット・ログに基づくアラート](../gcp/12-sec/03-audit.md) |
| ☆ログバケット | Cloud Loggingの中で、ログを決めた日数だけ残す入れ物 | [記録と検知：データアクセスの監査ログ・ログバケット・ログに基づくアラート](../gcp/12-sec/03-audit.md) |
| ☆ログに基づくアラート | 決めたログが来たら知らせる、Cloud Monitoringのアラート | [記録と検知：データアクセスの監査ログ・ログバケット・ログに基づくアラート](../gcp/12-sec/03-audit.md) |
| <span class="term-star">★</span>シフトレフト | 確かめる作業を、作る前（左側）に寄せること | [作る前に止める：terraform planのレビューと直し方](../gcp/12-sec/04-review.md) |
| ☆planのJSON | `terraform show -json`で出す、作る予定の設定。プログラムで読める | [作る前に止める：terraform planのレビューと直し方](../gcp/12-sec/04-review.md) |
| ☆IAMのデータベース認証 | パスワードの代わりに、IAMの認証でデータベースにログインする仕組み | [作る前に止める：terraform planのレビューと直し方](../gcp/12-sec/04-review.md) |
| ☆IAPのTCP転送 | 外のIPアドレスを持たないサーバーに、IAPを通してSSHでつなぐ仕組み | [作る前に止める：terraform planのレビューと直し方](../gcp/12-sec/04-review.md) |
| ☆Security Command Center | 設定の誤りや怪しい動きを見つけてまとめる、Google Cloudのサービス。組織が要る | [☆設定の誤りと強すぎる権限に気づく：Cloud Asset Inventory（Security Command Centerの代わりに）](../gcp/12-sec/05-detect.md) |
| ☆フィード | 設定が変わったとき、条件に合えばPub/Subに送る仕組み | [☆設定の誤りと強すぎる権限に気づく：Cloud Asset Inventory（Security Command Centerの代わりに）](../gcp/12-sec/05-detect.md) |
| ☆受け入れ（リスクの受容） | 直さないと決めること。理由と、見直す期限を書いておく | [☆設定の誤りと強すぎる権限に気づく：Cloud Asset Inventory（Security Command Centerの代わりに）](../gcp/12-sec/05-detect.md) |

### 13 ネットワーク（NET）

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>CIDR | `10.16.0.0/16`のように、アドレスの範囲を「始まり/固定する桁の数」で書く書き方 | [ネットワークの設計：アドレスの計画・閉じたつなぎ方・名前](../gcp/13-net/01-requirements.md) |
| <span class="term-star">★</span>プライベートなアドレス | 社内やクラウドの中だけで使うアドレス（RFC 1918） | [ネットワークの設計：アドレスの計画・閉じたつなぎ方・名前](../gcp/13-net/01-requirements.md) |
| ☆カスタムモード | サブネットとその範囲を、自分で決めるVPCの作り方 | [ネットワークの設計：アドレスの計画・閉じたつなぎ方・名前](../gcp/13-net/01-requirements.md) |
| ☆Partner Interconnect | 通信会社の回線で、インターネットを通らずにGoogle Cloudへつなぐ仕組み | [ネットワークの設計：アドレスの計画・閉じたつなぎ方・名前](../gcp/13-net/01-requirements.md) |
| ☆限定公開のGoogleアクセス | 外のIPアドレスがないサーバーから、GoogleのAPIを使えるようにするサブネットの設定 | [ネットワークの設計：アドレスの計画・閉じたつなぎ方・名前](../gcp/13-net/01-requirements.md) |
| ☆シリアルポートの出力 | サーバーの画面に出る文字。ネットワークがなくても、外から読める | [インターネットを通らずにつなぐ：外のIPアドレスを持たないサーバーと限定公開のGoogleアクセス](../gcp/13-net/02-private-access.md) |
| ☆VPC Service Controls | プロジェクトの周りに境界を作り、データの持ち出しを止める仕組み | [インターネットを通らずにつなぐ：外のIPアドレスを持たないサーバーと限定公開のGoogleアクセス](../gcp/13-net/02-private-access.md) |
| <span class="term-star">★</span>サイト間VPN | 2つのネットワークの間に、暗号化した通り道（トンネル）を作る仕組み | [☆AWSとGoogle CloudをVPNでつなぐ：サイト間VPN・BGP・2本のトンネル](../gcp/13-net/03-vpn.md) |
| <span class="term-star">★</span>BGP | ネットワークどうしが、自分の範囲を教え合い、道を決める決まり | [☆AWSとGoogle CloudをVPNでつなぐ：サイト間VPN・BGP・2本のトンネル](../gcp/13-net/03-vpn.md) |
| ☆ASN | BGPで、それぞれのネットワークを見分ける番号。プライベートな番号は64512〜65534 | [☆AWSとGoogle CloudをVPNでつなぐ：サイト間VPN・BGP・2本のトンネル](../gcp/13-net/03-vpn.md) |
| ☆ルートの伝播 | BGPで教わった道を、AWSのルート表に自動で入れること | [☆AWSとGoogle CloudをVPNでつなぐ：サイト間VPN・BGP・2本のトンネル](../gcp/13-net/03-vpn.md) |
| ☆Cloud Router | Google CloudでBGPを話し、道を教え合う仕組み | [☆AWSとGoogle CloudをVPNでつなぐ：サイト間VPN・BGP・2本のトンネル](../gcp/13-net/03-vpn.md) |
| <span class="term-star">★</span>DNS | 名前からIPアドレスを調べる仕組み | [社内向けのDNS：Cloud DNSの限定公開ゾーンと名前解決の流れ](../gcp/13-net/04-dns.md) |
| <span class="term-star">★</span>TTL | DNSの答えを覚えておいてよい秒数 | [社内向けのDNS：Cloud DNSの限定公開ゾーンと名前解決の流れ](../gcp/13-net/04-dns.md) |
| ☆限定公開ゾーン | 選んだVPCからだけ引ける名前を置く、Cloud DNSのゾーン | [社内向けのDNS：Cloud DNSの限定公開ゾーンと名前解決の流れ](../gcp/13-net/04-dns.md) |
| ☆CNAME | 名前を、別の名前に向けるレコード | [社内向けのDNS：Cloud DNSの限定公開ゾーンと名前解決の流れ](../gcp/13-net/04-dns.md) |
| ☆メタデータサーバー | サーバーの設定や認証情報を返し、名前解決もするGoogle Cloudの仕組み（`169.254.169.254`） | [社内向けのDNS：Cloud DNSの限定公開ゾーンと名前解決の流れ](../gcp/13-net/04-dns.md) |

### 14 バックアップと災害対策（DR）

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>RPO | 目標復旧時点。どこまでのデータを戻すか | [災害対策の設計：RPO・RTOと、4つの作り方](../gcp/14-dr/01-requirements.md) |
| <span class="term-star">★</span>RTO | 目標復旧時間。起きてから何分で再開するか | [災害対策の設計：RPO・RTOと、4つの作り方](../gcp/14-dr/01-requirements.md) |
| ☆PITR | ポイントインタイムリカバリ。変更の記録を使い、決めた時刻の状態に戻すこと | [災害対策の設計：RPO・RTOと、4つの作り方](../gcp/14-dr/01-requirements.md) |
| ☆パイロットライト | 別のリージョンで、DBなどの芯だけを動かしておく作り方 | [災害対策の設計：RPO・RTOと、4つの作り方](../gcp/14-dr/01-requirements.md) |
| ☆保持ポリシー | Cloud Storageのバケットのオブジェクトを、決めた期間のあいだ上書きも削除もできなくする仕組み | [災害対策の設計：RPO・RTOと、4つの作り方](../gcp/14-dr/01-requirements.md) |
| ☆デュアルリージョン | 2つのリージョンにデータを置く、Cloud Storageのバケットの場所 | [災害対策の設計：RPO・RTOと、4つの作り方](../gcp/14-dr/01-requirements.md) |
| ☆バックアップの置き場所 | Cloud SQLのバックアップを置くリージョン。決めないと、近くのマルチリージョン | [バックアップを作る：Cloud SQLのバックアップの置き場所・書き出し・保持ポリシー](../gcp/14-dr/02-backup.md) |
| ☆SQLの書き出し | DBの中身を、SQLのファイルとしてバケットに書き出すこと | [バックアップを作る：Cloud SQLのバックアップの置き場所・書き出し・保持ポリシー](../gcp/14-dr/02-backup.md) |
| ☆DR訓練 | 災害が起きたつもりで、実際に戻してみる練習 | [災害対策の訓練：大阪でDBを戻し、RTOを測る](../gcp/14-dr/03-drill.md) |
| ☆復元 | バックアップから、インスタンスを作ること | [災害対策の訓練：大阪でDBを戻し、RTOを測る](../gcp/14-dr/03-drill.md) |
| ☆ハッシュ | データから計算した短い値。データが1文字でも違うと、値が変わる | [災害対策の訓練：大阪でDBを戻し、RTOを測る](../gcp/14-dr/03-drill.md) |

### 15 費用の最適化（COST）

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| ☆ラベル | リソースに付ける「キー＝値」の印 | [請求を読み、ラベルを設計する：チームごとの費用と、共通の費用の配り方](../gcp/15-cost/01-billing.md) |
| ☆請求データの書き出し | 請求の明細を、BigQueryの表に毎日書き出す機能 | [請求を読み、ラベルを設計する：チームごとの費用と、共通の費用の配り方](../gcp/15-cost/01-billing.md) |
| ☆クレジット | 割引や無料枠の分。明細では負の値になる | [請求を読み、ラベルを設計する：チームごとの費用と、共通の費用の配り方](../gcp/15-cost/01-billing.md) |
| ☆配賦 | 共通の費用を、決めた割合で分けること | [請求を読み、ラベルを設計する：チームごとの費用と、共通の費用の配り方](../gcp/15-cost/01-billing.md) |
| ☆ショーバック | チームごとの費用を、請求はせずに見せること | [請求を読み、ラベルを設計する：チームごとの費用と、共通の費用の配り方](../gcp/15-cost/01-billing.md) |
| ☆ライフサイクル | 日数などで、オブジェクトのクラスを変えたり消したりする決まり | [無駄を見つけて減らす：使っていないリソース、止める予定、Cloud Storageのライフサイクル](../gcp/15-cost/02-waste.md) |
| ☆ストレージクラス | 保存の料金と、取り出しの料金・最低の保存期間の組み合わせ | [無駄を見つけて減らす：使っていないリソース、止める予定、Cloud Storageのライフサイクル](../gcp/15-cost/02-waste.md) |
| ☆適正化（ライトサイジング） | 使い方に合わせて、リソースの大きさを変えること | [無駄を見つけて減らす：使っていないリソース、止める予定、Cloud Storageのライフサイクル](../gcp/15-cost/02-waste.md) |
| ☆確約利用割引 | 1年か3年使うと約束して、割り引いてもらう仕組み | [無駄を見つけて減らす：使っていないリソース、止める予定、Cloud Storageのライフサイクル](../gcp/15-cost/02-waste.md) |

### 16 総合プロジェクト（CAP）

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| ☆提案依頼書（RFP） | お客さまが「こういうものを作ってほしい」と業者に出す文書 | [提案依頼書を読み、要件と構成を決める：見積もり・比べる案・リスク](../gcp/16-cap/01-proposal.md) |
| ☆非機能の要件 | 速さ・止まらなさ・戻せること・費用など、機能以外に守ること | [提案依頼書を読み、要件と構成を決める：見積もり・比べる案・リスク](../gcp/16-cap/01-proposal.md) |
| ☆受け入れの条件 | 何ができたら合格かを、確かめられる形で書いたもの | [提案依頼書を読み、要件と構成を決める：見積もり・比べる案・リスク](../gcp/16-cap/01-proposal.md) |
| ☆同時実行（Cloud Run） | 1台が同時に受けるリクエストの数。既定は1で、最大1000まで決められる | [提案依頼書を読み、要件と構成を決める：見積もり・比べる案・リスク](../gcp/16-cap/01-proposal.md) |
| ☆トランザクション | 読みと書きをまとめ、途中で変わったらやり直す仕組み | [構成を作る：40件を超えない予約APIを、Cloud Run functions・Firestore・Terraformで](../gcp/16-cap/02-build.md) |
| ☆名前付きのデータベース | `(default)`のほかに作る、名前の付いたFirestoreのデータベース | [構成を作る：40件を超えない予約APIを、Cloud Run functions・Firestore・Terraformで](../gcp/16-cap/02-build.md) |
| ☆ログのバケット | ログを置く場所。保存する日数を決められる | [構成を作る：40件を超えない予約APIを、Cloud Run functions・Firestore・Terraformで](../gcp/16-cap/02-build.md) |
| ☆負荷試験 | 本番に近い量や、それより多い量を送って、速さと誤りを測る試験 | [負荷と障害を試す：枠の取り合い、トランザクションのやり直し、設定のずれ、データの戻し方](../gcp/16-cap/03-test.md) |
| ☆ドリフト | コードと、実際の設定がずれること | [負荷と障害を試す：枠の取り合い、トランザクションのやり直し、設定のずれ、データの戻し方](../gcp/16-cap/03-test.md) |
| ☆手順書（ランブック） | アラートが鳴ったときに、見ること・することをまとめたもの | [負荷と障害を試す：枠の取り合い、トランザクションのやり直し、設定のずれ、データの戻し方](../gcp/16-cap/03-test.md) |
| ☆受け入れ（検収） | お客さまが、要件どおりにできたかを確かめて受け取ること | [納品して引き継ぐ：要件ごとの証拠、残っていること、片付けの確かめ](../gcp/16-cap/04-delivery.md) |
| ☆残課題 | 納品の時点で、まだ終わっていないこと | [納品して引き継ぐ：要件ごとの証拠、残っていること、片付けの確かめ](../gcp/16-cap/04-delivery.md) |
| ☆引き継ぎ | 作った人から、運用する人へ、知識と権限を渡すこと | [納品して引き継ぐ：要件ごとの証拠、残っていること、片付けの確かめ](../gcp/16-cap/04-delivery.md) |
