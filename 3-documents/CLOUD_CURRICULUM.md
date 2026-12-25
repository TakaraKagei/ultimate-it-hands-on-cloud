# クラウド編 カリキュラム

- **AWSコースとGoogle Cloudコースに分ける**（DECISIONS 12）。各章は1つの架空の案件で、案件（お客さま・要件）は2つのコースで同じ。章の中のレッスンは、コースごとに、要件と設計 → 構築（コンソール → IaC）→ 運用・改善の順に並べる。
- 下の表は、案件ごとの内容の一覧。「（AWS）」「Google Cloudで作る」と書いたレッスンは、それぞれのコースのレッスンになる。もう一方のコースにも、同じ役割のレッスン（コンソール・IaC・障害試験など）を、そのクラウドのサービスで作る。
- IDは、AWSコースが `CA01-分野-番号`、Google Cloudコースが `CG01-分野-番号`。番号はコースの中で01から振る。
- どの章からでも始められる。00章だけは、最初に必ず行う（安全な練習環境と予算の知らせを作るため）。
- 費用は「作ってから1時間以内に消す」ときの目安。値段は変わるので、各レッスンで公式の料金ページを確かめるよう書く。
- ☆は任意（費用が比較的かかる、または発展的な内容）。

## 00 クラウド特化の始め方（START）

| レッスン | 内容 | 主なサービス・道具 |
|---|---|---|
| 01 案件の進め方とこのコースの歩き方 | 要件→設計→構築→検証→運用→片付けの流れ。コンソールとIaCの選び方 | – |
| 02 安全な練習環境を作る | ルートユーザーを使わない・MFA・予算の知らせ・タグ/ラベル・片付けの習慣 | IAM Identity Center、AWS Budgets、Google Cloudのプロジェクト・予算アラート |
| 03 道具をそろえる | CLIのログイン（一時的な認証）、Terraformの基本と状態ファイルの置き場所、Claude in Chromeでコンソールを見てもらう | AWS CLI、gcloud、Terraform、S3/Cloud Storageのstate |

## 01 静的サイトを世界に届ける（WEB）——「みなと市 防災情報サイト」

災害のときにアクセスが100倍に増えても落ちない、安く速いお知らせサイト。

| レッスン | 内容 | 主なサービス |
|---|---|---|
| 01 要件と設計 | アクセスの山、キャッシュ、配信元の保護、費用。CDNとオリジンの役割 | – |
| 02 コンソールで作る（AWS） | 非公開のS3＋CloudFront（OAC）、HTTPS、キャッシュの設定 | S3、CloudFront |
| 03 Terraformで作る（AWS） | 同じ構成をIaCで。セキュリティヘッダー、ログ、無効化 | S3、CloudFront、Terraform |
| 04 Google Cloudで作る | Cloud Storage＋外部アプリケーションロードバランサー＋Cloud CDN | Cloud Storage、Cloud Load Balancing、Cloud CDN |
| 05 更新を自動化する | GitHub ActionsからOIDCで（キーなしで）デプロイ、キャッシュの無効化 | IAM OIDC、Workload Identity連携 |

## 02 3層のWebシステム（TIER）——「まるやまスーパー ネットスーパー」

注文が集中する夕方に耐え、1台・1ゾーンが止まっても続く、定番の3層構成。

| レッスン | 内容 | 主なサービス |
|---|---|---|
| 01 要件と設計 | 可用性、マルチAZ、オートスケール、NATとVPCエンドポイント、費用の比べ方 | – |
| 02 ネットワークを作る（AWS・コンソール） | VPC・サブネット・ルートテーブル・セキュリティグループ | VPC |
| 03 Terraformで3層を作る（AWS） | ALB＋Auto Scaling（起動テンプレート）＋RDS、Systems Managerで接続 | EC2、ALB、Auto Scaling、RDS、SSM |
| 04 Google Cloudで作る | VPC・マネージドインスタンスグループ・Cloud SQL（プライベートIP）・LB | Compute Engine、Cloud SQL |
| 05 障害試験と復旧 | インスタンスを止める・フェイルオーバー・スナップショットから戻す | Auto Scaling、RDS、Cloud SQL |

## 03 コンテナのAPI（CNTR）——「フィットネスジム会員API」

| レッスン | 内容 | 主なサービス |
|---|---|---|
| 01 要件と設計 | Cloud Run・ECS Fargate・Kubernetesの選び方、秘密の値、イメージの置き場所 | – |
| 02 Cloud Runで作る | Artifact Registry、Secret Manager、サービスアカウント、最小権限 | Cloud Run、Artifact Registry、Secret Manager |
| 03 ECS on Fargateで作る（Terraform） | ECR、ALB、タスクロール、Secrets Manager、ログ | ECS、ECR、Secrets Manager、CloudWatch Logs |
| 04 CI/CDで届ける | GitHub ActionsからOIDCでビルド・デプロイ・ロールバック | ECR、Artifact Registry、Cloud Run |

## 04 サーバーレスのAPI（SVLS）——「地域マラソン大会 エントリー受付」

| レッスン | 内容 | 主なサービス |
|---|---|---|
| 01 要件と設計 | 受付開始直後の集中、NoSQLのキー設計、認証、費用 | – |
| 02 AWSで作る | API Gateway＋Lambda＋DynamoDB＋Cognito | API Gateway、Lambda、DynamoDB、Cognito |
| 03 Google Cloudで作る | Cloud Run functions＋Firestore＋認証 | Cloud Run functions、Firestore |
| 04 集中と制限に耐える | スロットリング、同時実行数、冪等性、条件付き書き込み | Lambda、DynamoDB、Firestore |

## 05 イベント駆動の処理（EVNT）——「写真共有アプリ フォトリレー」

| レッスン | 内容 | 主なサービス |
|---|---|---|
| 01 要件と設計 | 非同期、再試行、DLQ、冪等性、順番 | – |
| 02 AWSで作る | S3のイベント→SQS→Lambdaでサムネイル、DLQ | S3、SQS、Lambda |
| 03 Google Cloudで作る | Cloud Storage→Eventarc→Cloud Run、デッドレター | Eventarc、Pub/Sub、Cloud Run |
| 04 複数の手順をつなぐ | 失敗と再試行を設計したワークフロー | Step Functions、Workflows |

## 06 データ分析基盤（DATA）——「さくら書店チェーン 売上分析」

| レッスン | 内容 | 主なサービス |
|---|---|---|
| 01 要件と設計 | データレイクとDWH、ファイル形式、パーティション、スキャン量と費用 | – |
| 02 BigQueryで分析する | 読み込み、パーティション・クラスタ、費用の上限 | BigQuery、Cloud Storage |
| 03 S3＋Athenaで分析する | Glueのデータカタログ、Parquet、パーティション | S3、Glue、Athena |
| 04 毎日の集計を自動化する | スケジュール実行、データの品質チェック | Cloud Run jobs、Cloud Scheduler、EventBridge Scheduler |
| 05 データの権限を設計する | 列・行の権限、承認済みビュー、監査 | BigQuery、Lake Formation |

## 07 IoTとストリーミング（STRM）——「ひなた農園 温室センサー」

| レッスン | 内容 | 主なサービス |
|---|---|---|
| 01 要件と設計 | 秒単位のデータ、遅れと抜け、保存先、異常の知らせ | – |
| 02 Google Cloudで受ける | Pub/Sub→BigQueryサブスクリプション | Pub/Sub、BigQuery |
| 03 AWSで受ける | Kinesis Data Streams→Lambda/Firehose→S3 | Kinesis、Firehose、Lambda |
| 04 異常を見つけて知らせる | しきい値と通知、重複と遅延への対処 | SNS、Cloud Monitoring |

## 08 機械学習（ML）——「こもれび珈琲チェーン 需要予測」

| レッスン | 内容 | 主なサービス |
|---|---|---|
| 01 要件と設計 | 問題の立て方、ベースライン、評価、MLOps、費用 | – |
| 02 BigQuery MLで予測する | SQLで時系列モデルを作り、評価する | BigQuery ML |
| 03 Vertex AIで学習・推論する | カスタム学習ジョブ、モデルの登録、バッチ予測 | Vertex AI |
| 04 SageMakerで学習・推論する | 学習ジョブ、サーバーレス推論 | SageMaker AI |
| 05 モデルを見張り、学び直す | ドリフト、再学習のパイプライン | Vertex AI Pipelines、SageMaker Pipelines |

## 09 生成AI（GENAI）——「ほしぞら会計事務所 社内規程Q&A」

| レッスン | 内容 | 主なサービス |
|---|---|---|
| 01 要件と設計 | RAG、データの扱い、ガードレール、評価、費用 | – |
| 02 Amazon Bedrockで作る | 埋め込み・検索・回答の生成 | Amazon Bedrock |
| 03 Vertex AIで作る | Geminiと埋め込み、BigQueryのベクトル検索 | Vertex AI、BigQuery |
| 04 評価とガードレール | 回答の評価、禁止の話題、個人情報 | Bedrock Guardrails、Vertex AI |

## 10 Kubernetes（K8S）——「シフトくん（SaaS）マルチテナントAPI」

| レッスン | 内容 | 主なサービス |
|---|---|---|
| 01 要件と設計 | Kubernetesを選ぶ理由、テナントの分け方、名前空間、ネットワークポリシー | – |
| 02 GKE Autopilotで動かす | Workload Identity、Gateway、HPA | GKE |
| ☆03 EKSで動かす | Terraformのモジュール、Pod Identity、ALB | EKS |
| 04 運用する | ローリング更新、リソースの上限、監視 | GKE、EKS |

## 11 監視と障害対応（OPS）——「こだまEC 夏のセール」

| レッスン | 内容 | 主なサービス |
|---|---|---|
| 01 SLOと監視の設計 | SLI/SLO、エラーバジェット、何を見張るか | – |
| 02 AWSで見張る | メトリクス、Logs Insights、アラーム、ダッシュボード、トレース | CloudWatch、X-Ray |
| 03 Google Cloudで見張る | 稼働時間チェック、アラートポリシー、ログベースの指標 | Cloud Monitoring、Cloud Logging |
| 04 障害対応の演習 | 手順書（ランブック）、本物のログから原因を探す、ポストモーテム | CloudWatch、Cloud Logging |

## 12 セキュリティとコンプライアンス（SEC）——「あおば内科クリニック 予約システム」

| レッスン | 内容 | 主なサービス |
|---|---|---|
| 01 要件と設計 | 責任共有モデル、暗号化、監査、最小権限、個人情報 | – |
| 02 暗号化と秘密の値 | 鍵の管理、ローテーション | KMS、Secrets Manager、Cloud KMS、Secret Manager |
| 03 監査と検知 | 誰が何をしたか、危ない操作の検知 | CloudTrail、EventBridge、IAM Access Analyzer、Cloud Audit Logs |
| 04 危ないIaCをレビューして直す | 公開・暗号化なし・広すぎる権限を見つける | Terraform |
| ☆05 怪しい動きと設定の誤りに気づく（任意） | 脅威の検出、設定の監視、受け入れたものの管理 | GuardDuty、Config、Cloud Asset Inventory（Security Command Centerは組織が要るので説明だけ） |

## 13 ネットワーク（NET）——「やまびこ製作所 本社と工場」

| レッスン | 内容 | 主なサービス |
|---|---|---|
| 01 要件と設計 | アドレス設計、閉じた接続、DNS、つなぎ方の比べ方 | – |
| 02 インターネットを通らずにつなぐ | VPCエンドポイント、PrivateLink、限定公開のGoogleアクセス | VPC endpoints、Private Google Access |
| ☆03 AWSとGoogle CloudをVPNでつなぐ | サイト間VPN、BGP、ルート | Site-to-Site VPN、Cloud VPN、Cloud Router |
| 04 社内向けのDNS | プライベートなゾーン、名前解決の流れ | Route 53、Cloud DNS |

## 14 バックアップと災害対策（DR）——「いろは会計クラウド」

| レッスン | 内容 | 主なサービス |
|---|---|---|
| 01 RPO・RTOと設計 | バックアップ、レプリケーション、パイロットライト、費用との釣り合い | – |
| 02 バックアップを作る | 計画、保持期間、別リージョンへのコピー、消せない保存 | AWS Backup、S3 Object Lock、Cloud SQLのバックアップ、Cloud Storageの保持ポリシー |
| 03 災害対策の訓練 | 別リージョンで戻し、RTOを測る | RDS、Cloud SQL |

## 15 費用の最適化（COST）——「ぽけっとラボ（スタートアップ）」

| レッスン | 内容 | 主なサービス |
|---|---|---|
| 01 請求を読み、タグを設計する | 何にいくらかかっているか、配賦、請求データの書き出し | Cost Explorer、請求データのBigQueryエクスポート |
| 02 無駄を見つけて減らす | 使っていないリソース、サイズの見直し、ストレージクラス、確約利用の考え方 | Compute Optimizer、Recommender、S3ライフサイクル |

## 16 総合プロジェクト（CAP）——「提案から納品まで」

RFP（提案依頼書）から、要件定義・提案書（構成と見積もり）・IaCでの構築・テスト・運用手順書・納品・片付けまで、一人で通して行う。AWSかGoogle Cloudを選ぶ。

| レッスン | 内容 |
|---|---|
| 01 RFPを読み、提案する | 要件定義書、構成案、見積もり、リスク |
| 02 IaCで構築する | ネットワーク・アプリ・データ・監視をまとめて |
| 03 テストと運用の準備 | 負荷試験、障害試験、監視、手順書 |
| 04 納品と片付け | 納品物の点検、引き継ぎ、すべての削除 |
