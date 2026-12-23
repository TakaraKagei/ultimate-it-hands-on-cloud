# 用語辞典

クラウド編の各レッスンの「覚えておく言葉」をまとめたページです。詳しい説明は、「学ぶページ」のレッスンで確認しましょう。

- <span class="term-star">★</span> 説明できる：自分の言葉で説明できるようにする用語
- ☆ 聞いたことがある：名前と大まかな位置づけが分かればよい用語

このページは `tools/build_glossary.py` で自動で作っています。直接編集せず、各レッスンの表を直してください。

## 00 クラウド特化の始め方

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>非機能要件（Non-functional requirement） | 性能・可用性・セキュリティ・費用・運用など、「どのくらい・どのように」の要件 | [案件の進め方とこのコースの歩き方](../cloud/00-start/01-guide.md) |
| <span class="term-star">★</span>制約（Constraint） | 期限・予算の上限・扱わないデータなど、変えられない条件 | [案件の進め方とこのコースの歩き方](../cloud/00-start/01-guide.md) |
| ☆Well-Architected Framework | AWSとGoogle Cloudが公開している、よい設計の考え方と点検の観点 | [案件の進め方とこのコースの歩き方](../cloud/00-start/01-guide.md) |
| <span class="term-star">★</span>ルートユーザー（Root user） | AWSのアカウントを作った、何でもできる人。MFAを付け、ふだんは使わない | [安全な練習環境を作る](../cloud/00-start/02-safe-account.md) |
| <span class="term-star">★</span>予算アラート（Budget alert） | 費用が決めた金額を超えそう・超えたときに届く知らせ。使うのは止めない | [安全な練習環境を作る](../cloud/00-start/02-safe-account.md) |
| <span class="term-star">★</span>タグ・ラベル（Tag / Label） | リソースに付ける「キー＝値」の印。探す・集計する・権限を分けるのに使う | [安全な練習環境を作る](../cloud/00-start/02-safe-account.md) |
| ☆IAM Identity Center | AWSで、人に一時的な認証情報を渡してログインさせる仕組み | [安全な練習環境を作る](../cloud/00-start/02-safe-account.md) |
| <span class="term-star">★</span>リモートの状態ファイル（Remote state） | Terraformの状態ファイルを、S3やCloud Storageなどの共有の場所に置くこと | [道具をそろえる](../cloud/00-start/03-tools.md) |
| <span class="term-star">★</span>状態のロック（State locking） | 2人が同時に`apply`して状態ファイルを壊さないように、使っている間は鍵をかけること | [道具をそろえる](../cloud/00-start/03-tools.md) |
| ☆ADC（Application Default Credentials） | Google Cloudで、プログラムやTerraformが自動で探して使う認証情報 | [道具をそろえる](../cloud/00-start/03-tools.md) |
| ☆gcloudの構成（Configuration） | gcloudの、プロジェクト・リージョン・アカウントの組。切り替えて使う | [道具をそろえる](../cloud/00-start/03-tools.md) |

## 01 静的サイトを世界に届ける

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>CDN（Content Delivery Network） | 世界中のエッジにコンテンツのコピーを置き、近くから配る仕組み。AWSはCloudFront、Google CloudはCloud CDN | [要件と設計：落ちない防災情報サイト](../cloud/01-web/01-requirements.md) |
| <span class="term-star">★</span>オリジン（Origin） | CDNが、コピーを取りに行く配信の元。S3やCloud Storage、ロードバランサーなど | [要件と設計：落ちない防災情報サイト](../cloud/01-web/01-requirements.md) |
| <span class="term-star">★</span>TTL（Time To Live） | キャッシュしたコピーを、配ってよい時間 | [要件と設計：落ちない防災情報サイト](../cloud/01-web/01-requirements.md) |
| <span class="term-star">★</span>無効化（Invalidation） | CDNのエッジにあるコピーを、TTLを待たずに消すこと | [要件と設計：落ちない防災情報サイト](../cloud/01-web/01-requirements.md) |
| ☆OAC（Origin Access Control） | CloudFrontだけが、非公開のS3を読めるようにする仕組み | [要件と設計：落ちない防災情報サイト](../cloud/01-web/01-requirements.md) |
| <span class="term-star">★</span>ディストリビューション（Distribution） | CloudFrontの配信の設定の単位。ドメイン名（`d....cloudfront.net`）が1つ付く | [コンソールで作る：非公開のS3とCloudFront](../cloud/01-web/02-console.md) |
| <span class="term-star">★</span>キャッシュポリシー（Cache policy） | TTLと、キャッシュのキー（URLのほかに、ヘッダーやクエリを含めるか）を決める設定 | [コンソールで作る：非公開のS3とCloudFront](../cloud/01-web/02-console.md) |
| ☆ビヘイビア（Cache behavior） | パスのパターンごとに、オリジン・キャッシュポリシー・HTTPSの扱いを決める設定 | [コンソールで作る：非公開のS3とCloudFront](../cloud/01-web/02-console.md) |
| <span class="term-star">★</span>セキュリティヘッダー（Security headers） | HSTSなど、ブラウザに安全な動きをさせるためのHTTPのレスポンスヘッダー | [Terraformで作る：ヘッダー・ログ・エラーページまで](../cloud/01-web/03-terraform.md) |
| ☆レスポンスヘッダーポリシー（Response headers policy） | CloudFrontが、応答にヘッダーを足したり消したりする設定 | [Terraformで作る：ヘッダー・ログ・エラーページまで](../cloud/01-web/03-terraform.md) |
| ☆プロバイダーの別名（Provider alias） | 同じプロバイダーを、別のリージョンなどの設定で、もう1つ使うための名前 | [Terraformで作る：ヘッダー・ログ・エラーページまで](../cloud/01-web/03-terraform.md) |
| <span class="term-star">★</span>ロードバランサー（Load balancer） | 入口で受けたリクエストを、後ろの置き場所や複数のサーバーに振り分ける仕組み | [Google Cloudで作る：Cloud StorageとロードバランサーとCloud CDN](../cloud/01-web/04-gcp.md) |
| ☆バックエンドバケット（Backend bucket） | Google Cloudのロードバランサーの後ろに、Cloud Storageのバケットをつなぐ設定 | [Google Cloudで作る：Cloud StorageとロードバランサーとCloud CDN](../cloud/01-web/04-gcp.md) |
| ☆転送ルール（Forwarding rule） | IPアドレスとポートで受けたリクエストを、プロキシに渡す設定。時間で料金がかかる | [Google Cloudで作る：Cloud StorageとロードバランサーとCloud CDN](../cloud/01-web/04-gcp.md) |
| ☆ログバケットとシンク（Log bucket / Sink） | Cloud Loggingの記録の置き場所と、記録を選んで送る決まり | [Google Cloudで作る：Cloud StorageとロードバランサーとCloud CDN](../cloud/01-web/04-gcp.md) |
| <span class="term-star">★</span>OIDC（OpenID Connect） | 「だれか」を証明するトークンを発行・確かめるための標準の仕組み | [GitHub Actionsから届ける：キーを持たないデプロイ（OIDC）](../cloud/01-web/05-cicd.md) |
| ☆一時的な認証情報 | 期限（1時間など）が来ると使えなくなる鍵。漏れても被害が小さい | [GitHub Actionsから届ける：キーを持たないデプロイ（OIDC）](../cloud/01-web/05-cicd.md) |
| ☆Workload Identity連携 | Google Cloudで、外のサービス（GitHubなど）のトークンを、Google Cloudの権限に交換する仕組み | [GitHub Actionsから届ける：キーを持たないデプロイ（OIDC）](../cloud/01-web/05-cicd.md) |
| ☆カスタムロール | 必要な権限だけを選んで作る、自分専用の役割 | [GitHub Actionsから届ける：キーを持たないデプロイ（OIDC）](../cloud/01-web/05-cicd.md) |

## 02 3層のWebシステム

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>アベイラビリティーゾーン（AZ） | 同じリージョンの中の、電源や建物が別になったデータセンターの集まり | [要件と設計：止まらないネットスーパー](../cloud/02-tier/01-requirements.md) |
| <span class="term-star">★</span>RPO・RTO | 失ってよいデータの時間・止まってよい時間。障害の目標をこの2つで決める | [要件と設計：止まらないネットスーパー](../cloud/02-tier/01-requirements.md) |
| ☆静的安定性（Static stability） | 障害が起きても、新しく何かを作らずに動き続けられること。予備の台数を先に置いておく | [要件と設計：止まらないネットスーパー](../cloud/02-tier/01-requirements.md) |
| ☆Multi-AZ（RDS） | 別のゾーンに予備のデータベースを置き、同期で写しておく構成 | [要件と設計：止まらないネットスーパー](../cloud/02-tier/01-requirements.md) |
| <span class="term-star">★</span>ルートテーブル（Route table） | サブネットから出ていく通信の、行き先ごとの道を決める表 | [コンソールで作る：3層のネットワーク](../cloud/02-tier/02-console.md) |
| <span class="term-star">★</span>セキュリティグループ（Security group） | サーバーなどの入口・出口で、通してよい通信を決める仕組み。ステートフル | [コンソールで作る：3層のネットワーク](../cloud/02-tier/02-console.md) |
| ☆ゲートウェイ型のエンドポイント | S3・DynamoDBへ、インターネットを通らずにつなぐ道。無料 | [コンソールで作る：3層のネットワーク](../cloud/02-tier/02-console.md) |
| <span class="term-star">★</span>起動テンプレート（Launch template） | サーバーを作るときの設定（OS、種類、IAMロール、起動時のスクリプト）のひな形 | [Terraformで作る：ALB・Auto Scaling・RDS](../cloud/02-tier/03-terraform.md) |
| <span class="term-star">★</span>ヘルスチェック（Health check） | ロードバランサーが、サーバーが正しく答えるかを定期的に確かめる仕組み | [Terraformで作る：ALB・Auto Scaling・RDS](../cloud/02-tier/03-terraform.md) |
| ☆IMDSv2 | サーバーのメタデータを、トークンを使って安全に読む方式 | [Terraformで作る：ALB・Auto Scaling・RDS](../cloud/02-tier/03-terraform.md) |
| ☆サービスにリンクされたロール | AWSのサービスが、あなたの代わりに操作するための専用のロール。初めて使うときに自動で作られる | [Terraformで作る：ALB・Auto Scaling・RDS](../cloud/02-tier/03-terraform.md) |
| <span class="term-star">★</span>マネージドインスタンスグループ（MIG） | 同じテンプレートから作ったVMの集まり。台数を保ち、自動修復し、少しずつ入れ替える | [Google Cloudで作る：MIG・Cloud SQL・ロードバランサー](../cloud/02-tier/04-gcp.md) |
| <span class="term-star">★</span>自動修復（Autohealing） | ヘルスチェックに落ちたVMを、MIGが作り直す仕組み | [Google Cloudで作る：MIG・Cloud SQL・ロードバランサー](../cloud/02-tier/04-gcp.md) |
| ☆プライベートサービスアクセス | Googleが管理するサービス（Cloud SQLなど）に、VPCピアリングでプライベートにつなぐ仕組み | [Google Cloudで作る：MIG・Cloud SQL・ロードバランサー](../cloud/02-tier/04-gcp.md) |
| ☆書き込み専用の属性（Write-only argument） | Terraformが、値を使うが状態ファイルやプランに保存しない属性 | [Google Cloudで作る：MIG・Cloud SQL・ロードバランサー](../cloud/02-tier/04-gcp.md) |
| <span class="term-star">★</span>フェイルオーバー（Failover） | 主のシステムが止まったときに、予備に切り替えること | [障害試験と復旧：止めて、切り替えて、戻す](../cloud/02-tier/05-failure.md) |
| <span class="term-star">★</span>ポイントインタイムリカバリ（PITR） | 過去の、指定した時刻の状態にデータを戻すこと | [障害試験と復旧：止めて、切り替えて、戻す](../cloud/02-tier/05-failure.md) |
| ☆カオスエンジニアリング | 本番に近い環境で、わざと障害を起こして、弱いところを先に見つけるやり方。AWSにはFault Injection Serviceがある | [障害試験と復旧：止めて、切り替えて、戻す](../cloud/02-tier/05-failure.md) |

## 03 コンテナのAPI

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>コンテナイメージ（Container image） | アプリと、動かすのに要るものをまとめたもの。どこでも同じように動く | [要件と設計：Dockerfileのレビューと動かす場所](../cloud/03-cntr/01-requirements.md) |
| <span class="term-star">★</span>マルチステージビルド | 1つのDockerfileで段を分け、最後の段に要るものだけを残す作り方 | [要件と設計：Dockerfileのレビューと動かす場所](../cloud/03-cntr/01-requirements.md) |
| ☆ダイジェスト（Digest） | イメージの中身から計算した値（`sha256:...`）。中身が同じなら同じ値になる | [要件と設計：Dockerfileのレビューと動かす場所](../cloud/03-cntr/01-requirements.md) |
| ☆コールドスタート | 動いているインスタンスがないときに、起動から始めるため、最初の返事が遅くなること | [要件と設計：Dockerfileのレビューと動かす場所](../cloud/03-cntr/01-requirements.md) |
| <span class="term-star">★</span>リビジョン（Revision） | Cloud Runのサービスの、ある時点の設定とイメージの組み合わせ。変更のたびに新しく作られる | [Cloud Runで作る：Artifact Registry・Secret Manager](../cloud/03-cntr/02-cloudrun.md) |
| <span class="term-star">★</span>サービスアカウント | 人ではなく、プログラムが使うアカウント。Cloud Runのサービスは、これの権限で動く | [Cloud Runで作る：Artifact Registry・Secret Manager](../cloud/03-cntr/02-cloudrun.md) |
| ☆最小インスタンス（Min instances） | リクエストがなくても、待たせておくインスタンスの数 | [Cloud Runで作る：Artifact Registry・Secret Manager](../cloud/03-cntr/02-cloudrun.md) |
| ☆同時実行数（Concurrency） | 1つのインスタンスが、同時に受け付けるリクエストの数 | [Cloud Runで作る：Artifact Registry・Secret Manager](../cloud/03-cntr/02-cloudrun.md) |
| <span class="term-star">★</span>タスク定義（Task definition） | コンテナのイメージ・CPU・メモリ・環境変数・秘密・ロールをまとめた設計図 | [ECS on Fargateで作る：ECR・ALB・2つのロール](../cloud/03-cntr/03-ecs.md) |
| <span class="term-star">★</span>実行ロールとタスクロール | 実行ロールはECSがタスクを起動するため、タスクロールはアプリが動くあいだに使う | [ECS on Fargateで作る：ECR・ALB・2つのロール](../cloud/03-cntr/03-ecs.md) |
| ☆サーキットブレーカー（ECS） | デプロイの失敗を見つけて、自動で止めたり戻したりする仕組み | [ECS on Fargateで作る：ECR・ALB・2つのロール](../cloud/03-cntr/03-ecs.md) |
| ☆イメージスキャン | イメージの中のパッケージに、知られた脆弱性がないかを調べる仕組み | [ECS on Fargateで作る：ECR・ALB・2つのロール](../cloud/03-cntr/03-ecs.md) |
| <span class="term-star">★</span>CI/CD | 変更を自動で試し（CI）、自動で届ける（CD）仕組み | [CI/CDで届ける：試験・両方のクラウドへのリリース・自動で戻す](../cloud/03-cntr/04-cicd.md) |
| <span class="term-star">★</span>iam:PassRole | AWSのサービスに、あるロールを使わせる権限。渡せるロールを必ず絞る | [CI/CDで届ける：試験・両方のクラウドへのリリース・自動で戻す](../cloud/03-cntr/04-cicd.md) |
| ☆concurrency（GitHub Actions） | 同じグループのワークフローを、同時に1つだけ動かす設定 | [CI/CDで届ける：試験・両方のクラウドへのリリース・自動で戻す](../cloud/03-cntr/04-cicd.md) |
| ☆rolloutState（ECS） | デプロイの状態。`IN_PROGRESS`・`COMPLETED`・`FAILED` | [CI/CDで届ける：試験・両方のクラウドへのリリース・自動で戻す](../cloud/03-cntr/04-cicd.md) |

## 04 サーバーレスのAPI

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>アクセスパターン | データをどう読み、どう書くかの一覧。NoSQLのキーは、これから決める | [要件と設計：集中・定員・二重申し込みを、キーと取引で守る](../cloud/04-svls/01-requirements.md) |
| <span class="term-star">★</span>条件付き書き込み | 「この条件のときだけ書く」という書き込み。条件が外れたら何も変わらない | [要件と設計：集中・定員・二重申し込みを、キーと取引で守る](../cloud/04-svls/01-requirements.md) |
| <span class="term-star">★</span>取引（トランザクション） | 複数の書き込みを、全部行うか、全部行わないかのどちらかにする仕組み | [要件と設計：集中・定員・二重申し込みを、キーと取引で守る](../cloud/04-svls/01-requirements.md) |
| ☆冪等（べきとう） | 同じ操作を何回行っても、1回行ったのと同じ結果になること | [要件と設計：集中・定員・二重申し込みを、キーと取引で守る](../cloud/04-svls/01-requirements.md) |
| ☆ホットパーティション | 1つのキーに書き込みが集中し、そこだけ上限に当たること | [要件と設計：集中・定員・二重申し込みを、キーと取引で守る](../cloud/04-svls/01-requirements.md) |
| <span class="term-star">★</span>JWTオーソライザー | API Gatewayの機能。トークンの署名・発行元・宛先・期限を確かめ、通ったものだけをLambdaに渡す | [AWSで作る：API Gateway・Lambda・DynamoDB・Cognito](../cloud/04-svls/02-aws.md) |
| <span class="term-star">★</span>同時実行数（Lambda） | 同じ瞬間に動いているLambdaの数。アカウントごとに上限がある | [AWSで作る：API Gateway・Lambda・DynamoDB・Cognito](../cloud/04-svls/02-aws.md) |
| ☆moto | AWSのサービスのまねをするPythonのライブラリ。本物を使わずにテストできる | [AWSで作る：API Gateway・Lambda・DynamoDB・Cognito](../cloud/04-svls/02-aws.md) |
| ☆予約語 | DynamoDBの式の中で、そのままでは属性の名前に使えない言葉 | [AWSで作る：API Gateway・Lambda・DynamoDB・Cognito](../cloud/04-svls/02-aws.md) |
| <span class="term-star">★</span>Cloud Run functions | 関数のソースコードを渡すと、Cloud Runのサービスとして動かしてくれる仕組み | [Google Cloudで作る：Cloud Run functions・Firestore・Identity Platform](../cloud/04-svls/03-gcp.md) |
| <span class="term-star">★</span>Identity Platform | Googleの会員登録・ログインのサービス。Firebase Authenticationと同じ仕組み | [Google Cloudで作る：Cloud Run functions・Firestore・Identity Platform](../cloud/04-svls/03-gcp.md) |
| ☆複合インデックス | 2つ以上の項目を組み合わせた索引。Firestoreでは、組み合わせの絞り込みに要る | [Google Cloudで作る：Cloud Run functions・Firestore・Identity Platform](../cloud/04-svls/03-gcp.md) |
| ☆TTLのポリシー（Firestore） | 決めた項目の時刻を過ぎたドキュメントを、自動で消す設定 | [Google Cloudで作る：Cloud Run functions・Firestore・Identity Platform](../cloud/04-svls/03-gcp.md) |
| <span class="term-star">★</span>指数バックオフ | 失敗が続くほど、待つ時間を2倍ずつ長くする送り直し方 | [集中と制限に耐える：上限の見積もりと、送り直しの決まり](../cloud/04-svls/04-limits.md) |
| <span class="term-star">★</span>ジッター | 待つ時間に、わざとばらつきを入れること。みんなの送り直しが重ならない | [集中と制限に耐える：上限の見積もりと、送り直しの決まり](../cloud/04-svls/04-limits.md) |
| ☆クォータ（上限） | クラウドが、アカウントやプロジェクトごとに決めている使える量。申請で引き上げられるものが多い | [集中と制限に耐える：上限の見積もりと、送り直しの決まり](../cloud/04-svls/04-limits.md) |

## 05 イベント駆動の処理

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>イベント駆動 | 「ファイルが上がった」などのできごとをきっかけに、処理が動く作り | [要件と設計：やり直し・DLQ・冪等・順番](../cloud/05-evnt/01-requirements.md) |
| <span class="term-star">★</span>DLQ（デッドレターキュー） | 決めた回数やり直しても終わらなかったメッセージを、移しておく場所 | [要件と設計：やり直し・DLQ・冪等・順番](../cloud/05-evnt/01-requirements.md) |
| ☆可視性タイムアウト | SQSで、受け取ったメッセージを、ほかの受け手から見えなくしておく時間 | [要件と設計：やり直し・DLQ・冪等・順番](../cloud/05-evnt/01-requirements.md) |
| ☆Exif | 写真に付く情報（撮った日時、カメラ、位置など） | [要件と設計：やり直し・DLQ・冪等・順番](../cloud/05-evnt/01-requirements.md) |
| <span class="term-star">★</span>イベントソースマッピング | LambdaがSQSなどからメッセージを取りに行く設定。まとめる数や同時に動く数を決める | [AWSで作る：S3・SQS・Lambda・DynamoDBで写真を処理する](../cloud/05-evnt/02-aws.md) |
| <span class="term-star">★</span>部分的なバッチの応答 | まとめて受け取ったうち、失敗したものだけを返す仕組み（`ReportBatchItemFailures`） | [AWSで作る：S3・SQS・Lambda・DynamoDBで写真を処理する](../cloud/05-evnt/02-aws.md) |
| ☆レイヤー | 関数のコードとは別に、ライブラリをまとめて載せる仕組み | [AWSで作る：S3・SQS・Lambda・DynamoDBで写真を処理する](../cloud/05-evnt/02-aws.md) |
| ☆wheel | Pythonのパッケージの完成品。OSとCPUごとに作られることがある | [AWSで作る：S3・SQS・Lambda・DynamoDBで写真を処理する](../cloud/05-evnt/02-aws.md) |
| <span class="term-star">★</span>Eventarc | Googleのサービスのできごとを、Cloud Runなどに届ける仕組み。中ではPub/Subを使う | [Google Cloudで作る：Cloud Storage・Eventarc・Pub/Sub・Cloud Run](../cloud/05-evnt/03-gcp.md) |
| <span class="term-star">★</span>push・pull | メッセージを、受け手に送り込むか（push）、受け手が取りに行くか（pull） | [Google Cloudで作る：Cloud Storage・Eventarc・Pub/Sub・Cloud Run](../cloud/05-evnt/03-gcp.md) |
| ☆サービスエージェント | Google Cloudのサービスが、裏で使う専用のアカウント | [Google Cloudで作る：Cloud Storage・Eventarc・Pub/Sub・Cloud Run](../cloud/05-evnt/03-gcp.md) |
| ☆デッドレターのトピック | 決めた回数届けても受け取られなかったメッセージを、移しておくトピック | [Google Cloudで作る：Cloud Storage・Eventarc・Pub/Sub・Cloud Run](../cloud/05-evnt/03-gcp.md) |
| <span class="term-star">★</span>ワークフロー | いくつもの手順の順番と、失敗したときの行き先を決めたもの | [複数の手順をつなぐ：Step FunctionsとWorkflowsで、やり直しと補償を設計する](../cloud/05-evnt/04-workflow.md) |
| <span class="term-star">★</span>補償（compensation） | 途中まで進んだ手順を、取り消しの操作で1つずつ戻すこと | [複数の手順をつなぐ：Step FunctionsとWorkflowsで、やり直しと補償を設計する](../cloud/05-evnt/04-workflow.md) |
| ☆冪等キー | 同じ依頼の2回目だと相手に分かるように渡す、決まった文字列 | [複数の手順をつなぐ：Step FunctionsとWorkflowsで、やり直しと補償を設計する](../cloud/05-evnt/04-workflow.md) |
| ☆Saga（サーガ） | 補償を組み合わせて、複数のサービスにまたがる手順の整合をとるやり方 | [複数の手順をつなぐ：Step FunctionsとWorkflowsで、やり直しと補償を設計する](../cloud/05-evnt/04-workflow.md) |

## 06 データ分析基盤

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>データレイク | 届いたデータを、形を変えずにそのまま貯めておく場所 | [要件と設計：データレイク・ファイル形式・パーティション・読む量](../cloud/06-data/01-requirements.md) |
| <span class="term-star">★</span>DWH（データウェアハウス） | 分析のために、形をそろえて貯めたデータと、それを速く読む仕組み | [要件と設計：データレイク・ファイル形式・パーティション・読む量](../cloud/06-data/01-requirements.md) |
| <span class="term-star">★</span>パーティション | 表を日付などで区切ること。条件に合う区切りだけを読む | [要件と設計：データレイク・ファイル形式・パーティション・読む量](../cloud/06-data/01-requirements.md) |
| ☆列指向の形式（Parquet） | 列ごとに分けて保存する形式。必要な列だけを読める | [要件と設計：データレイク・ファイル形式・パーティション・読む量](../cloud/06-data/01-requirements.md) |
| ☆スキャン量 | クエリで読んだデータの量。分析のサービスの料金のもとになる | [要件と設計：データレイク・ファイル形式・パーティション・読む量](../cloud/06-data/01-requirements.md) |
| <span class="term-star">★</span>外部テーブル | ファイルを移さずに、表として読めるようにしたもの | [BigQueryで分析する：外部テーブル・パーティション・クラスタ・費用の上限](../cloud/06-data/02-bigquery.md) |
| <span class="term-star">★</span>クラスタ | 区切りの中のデータを、指定した列の順に並べておくこと | [BigQueryで分析する：外部テーブル・パーティション・クラスタ・費用の上限](../cloud/06-data/02-bigquery.md) |
| ☆ドライラン | クエリを実行せず、読む量だけを見積もること | [BigQueryで分析する：外部テーブル・パーティション・クラスタ・費用の上限](../cloud/06-data/02-bigquery.md) |
| ☆論理バイト | 圧縮する前の大きさ。BigQueryのオンデマンドの料金は、この大きさで数える | [BigQueryで分析する：外部テーブル・パーティション・クラスタ・費用の上限](../cloud/06-data/02-bigquery.md) |
| <span class="term-star">★</span>データカタログ | どこに、どんな形のデータがあるかを書いた目録。Athenaは、これを見てS3を読む | [S3＋Athenaで分析する：Glue・パーティション射影・Iceberg](../cloud/06-data/03-athena.md) |
| <span class="term-star">★</span>CTAS | クエリの結果を、新しい表として保存するSQL（`CREATE TABLE AS SELECT`） | [S3＋Athenaで分析する：Glue・パーティション射影・Iceberg](../cloud/06-data/03-athena.md) |
| ☆パーティション射影 | 区切りの決まりを表の設定に書き、1つずつ登録せずに使う方法 | [S3＋Athenaで分析する：Glue・パーティション射影・Iceberg](../cloud/06-data/03-athena.md) |
| ☆Iceberg | 表の中身の一覧を自分で持つ、開かれた表の形式。行の削除や更新ができる | [S3＋Athenaで分析する：Glue・パーティション射影・Iceberg](../cloud/06-data/03-athena.md) |
| ☆ワークグループ | Athenaのクエリをまとめる単位。結果の置き場所や、読む量の上限を決める | [S3＋Athenaで分析する：Glue・パーティション射影・Iceberg](../cloud/06-data/03-athena.md) |
| <span class="term-star">★</span>データ品質チェック | データを使う前に、欠け・重複・食い違いがないかを確かめること | [毎朝の集計を自動化する：品質チェックと、やり直せる集計](../cloud/06-data/04-daily.md) |
| ☆照合（コントロールトータル） | 別に送られた件数や合計と、届いたデータを突き合わせること | [毎朝の集計を自動化する：品質チェックと、やり直せる集計](../cloud/06-data/04-daily.md) |
| ☆Cloud Run ジョブ | リクエストを待たず、最後まで動いて終わる処理を、コンテナで動かす仕組み | [毎朝の集計を自動化する：品質チェックと、やり直せる集計](../cloud/06-data/04-daily.md) |
| <span class="term-star">★</span>承認済みビュー | 元のデータセットを読む許可を与えたビュー。見る人は、元の表の権限なしにビューを読める | [データの権限を設計する：承認済みビュー・会員キー・表ごとの権限](../cloud/06-data/05-access.md) |
| <span class="term-star">★</span>仮名化 | 個人を直接表す値を、別の値に置き換えること。元の値と結びつける情報（salt）は別に守る | [データの権限を設計する：承認済みビュー・会員キー・表ごとの権限](../cloud/06-data/05-access.md) |
| ☆salt | ハッシュの前に混ぜる秘密の文字。総当たりで元の値に戻すことを防ぐ | [データの権限を設計する：承認済みビュー・会員キー・表ごとの権限](../cloud/06-data/05-access.md) |
| ☆行レベルのセキュリティ | 見る人によって、表の中の見える行を変える仕組み | [データの権限を設計する：承認済みビュー・会員キー・表ごとの権限](../cloud/06-data/05-access.md) |

## 07 IoTとストリーミング

| 用語 | 意味 | 学ぶページ |
|---|---|---|
| <span class="term-star">★</span>イベント時刻と処理時刻 | 出来事が起きた時刻と、仕組みが受け取った時刻。ストリーミングでは必ず分けて考える | [要件と設計：イベント時刻・重複・遅れ・知らせ方](../cloud/07-strm/01-requirements.md) |
| <span class="term-star">★</span>M out of N | 「N回のうちM回」条件を満たしたら知らせる、アラームの決め方 | [要件と設計：イベント時刻・重複・遅れ・知らせ方](../cloud/07-strm/01-requirements.md) |
| ☆遅延データ（遅れて届く値） | イベント時刻からかなり遅れて届く値。窓の計算に入れるか、別に扱うかを決める | [要件と設計：イベント時刻・重複・遅れ・知らせ方](../cloud/07-strm/01-requirements.md) |
| <span class="term-star">★</span>イベント時刻 | 出来事が起きた時刻。ここではセンサーが測った時刻（`measured_at`） | [Google Cloudで受ける：Pub/Subのスキーマ・BigQueryサブスクリプション](../cloud/07-strm/02-pubsub.md) |
| <span class="term-star">★</span>処理時刻 | 仕組みが値を受け取った時刻。ここではPub/Subの`publish_time` | [Google Cloudで受ける：Pub/Subのスキーマ・BigQueryサブスクリプション](../cloud/07-strm/02-pubsub.md) |
| <span class="term-star">★</span>BigQueryサブスクリプション | Pub/Subが、受け取ったメッセージを直接BigQueryの表に書くサブスクリプション | [Google Cloudで受ける：Pub/Subのスキーマ・BigQueryサブスクリプション](../cloud/07-strm/02-pubsub.md) |
| ☆スキーマ（Pub/Sub） | トピックに付ける、メッセージの形の決まり。合わないメッセージは送る時点で断られる | [Google Cloudで受ける：Pub/Subのスキーマ・BigQueryサブスクリプション](../cloud/07-strm/02-pubsub.md) |
| <span class="term-star">★</span>シャード | Kinesisのストリームの中のレーン。書ける量・読める量の単位 | [AWSで受ける：Kinesis Data Streams・Firehoseの動的パーティション](../cloud/07-strm/03-kinesis.md) |
| <span class="term-star">★</span>パーティションキー | 値がどのシャードに入るかを決める文字。同じキーの値は順番が保たれる | [AWSで受ける：Kinesis Data Streams・Firehoseの動的パーティション](../cloud/07-strm/03-kinesis.md) |
| <span class="term-star">★</span>動的パーティション | Firehoseが値の中身から置き場所を決める機能 | [AWSで受ける：Kinesis Data Streams・Firehoseの動的パーティション](../cloud/07-strm/03-kinesis.md) |
| ☆バッファ | まとめて書くまで、値を溜めておく場所。大きさと時間で決める | [AWSで受ける：Kinesis Data Streams・Firehoseの動的パーティション](../cloud/07-strm/03-kinesis.md) |
| <span class="term-star">★</span>EMF | Embedded Metric Format。決まった形のログを書くと、CloudWatchが指標を作る | [異常を見つけて知らせる：重複を数えない検知役と、続いたら鳴るアラーム](../cloud/07-strm/04-detect.md) |
| <span class="term-star">★</span>ログベースの指標 | 条件に合うログの行を数えて、Cloud Monitoringの指標にしたもの | [異常を見つけて知らせる：重複を数えない検知役と、続いたら鳴るアラーム](../cloud/07-strm/04-detect.md) |
| ☆IteratorAge | Lambdaが読んでいる位置が、どれだけ遅れているか。大きくなり続けたら、読む側が止まっている | [異常を見つけて知らせる：重複を数えない検知役と、続いたら鳴るアラーム](../cloud/07-strm/04-detect.md) |
