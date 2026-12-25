# AWSコースのロードマップ

AWSコースでは、架空のクラウドインテグレーター「そらまど技研」の新人エンジニアとして、章ごとに違うお客さまの案件を担当します。どの案件も、**要件を聞いて設計し、AWSで一から組み立て、動かし続けて片付ける**ところまで行います。

- 必須コース：約153時間
- 任意レッスン：約6時間

!!! warning "本物のクラウドを使います"

    このコースでは、本物のAWSを使うので、**費用がかかります**。どのレッスンにも「費用の目安」と「片付け」の節があります。最初に00章で、予算の知らせ（使いすぎたらメールが届く仕組み）を必ず設定してください。

## 1つの案件の進め方

```mermaid
flowchart LR
  R["要件と設計<br>（妥当性を考える）"] --> C["コンソールで作る<br>（やさしい）"] --> I["Terraformで作る<br>（むずかしい）"] --> O["運用・障害・改善"]
```

- コンソール（画面）とTerraform（コード）は、どちらから始めてもかまいません。迷ったら、やさしいコンソールから始めましょう。
- どの章からでも始められます。00章だけは、最初に必ず行ってください。
- 作業フォルダは`1-workspace/aws/`です。答え合わせの問題IDは`CA01-`で始まります。

## 章の一覧

| 章 | 案件 | 主なテーマ |
|---|---|---|
| [00 クラウド特化の始め方](00-start/index.md) | – | 案件の進め方、予算とタグ、AWS CLI・Terraform |
| [01 静的サイトを世界に届ける](01-web/index.md) | みなと市 防災情報サイト | 見積もり、S3・CloudFront・OAC、Terraform、OIDC |
| [02 3層のWebシステム](02-tier/index.md) | まるやまスーパー ネットスーパー | 台数と費用、VPC、ALB・Auto Scaling・RDS、障害試験 |
| [03 コンテナのAPI](03-cntr/index.md) | ゆるりフィット 会員チェックイン | Dockerfileのレビュー、ECR・ECS on Fargate、Secrets Manager、安全な入れ替え |
| [04 サーバーレスのAPI](04-svls/index.md) | みどり川ハーフマラソン エントリー受付 | キーの設計、条件付きの書き込み、API Gateway・Lambda・DynamoDB・Cognito、上限 |
| [05 イベント駆動の処理](05-evnt/index.md) | 写真共有アプリ フォトリレー | やり直し・DLQ・冪等、S3・SQS・Lambda、Step Functions |
| [06 データ分析基盤](06-data/index.md) | さくら書店 売上分析 | S3・Glue・Athena、Parquet・Iceberg、毎朝の集計、IAMで表ごとの権限 |
| [07 IoTとストリーミング](07-strm/index.md) | ひなた農園 温室センサー | イベント時刻、Kinesis・Firehose、Lambdaの検知役、CloudWatchのアラーム |
| [08 機械学習](08-ml/index.md) | こもれび珈琲チェーン 需要予測 | ベースラインと評価、SageMakerの処理ジョブ・Model Registry・バッチ予測、サーバーレス推論、見張りとSageMaker Pipelines |
| [09 生成AI](09-genai/index.md) | ほしぞら会計事務所 社内規程Q&A | 要件と評価の質問、分け方、Bedrock・S3 Vectorsで検索と回答、評価とGuardrails |
| [10 Kubernetes](10-k8s/index.md) | シフトくん マルチテナントAPI | テナントの分け方、名前空間・NetworkPolicy・ResourceQuota、EKS Auto Mode・Pod Identity・ALB、HPAとローリング更新 |
| [11 監視と障害対応](11-ops/index.md) | こだまEC 夏のセール | SLOとエラーバジェット、CloudWatchの燃え方のアラーム・Logs Insights・X-Ray、ランブックとポストモーテム |
| [12 セキュリティとコンプライアンス](12-sec/index.md) | あおば内科クリニック | 責任共有モデルと最小権限、KMSの鍵のポリシー・Secrets Managerのローテーション、CloudTrail・EventBridge・Access Analyzer、planのレビュー、（任意）GuardDuty・AWS Config |
| [13 ネットワーク](13-net/index.md) | やまびこ製作所 | アドレスの計画、VPCエンドポイント（ゲートウェイ型・インターフェース型）とポリシー、☆AWSとGoogle CloudのBGPのVPN、プライベートホストゾーン |
| [14 バックアップと災害対策](14-dr/index.md) | いろは会計クラウド | RPO・RTOと4つの作り方、RDSのPITR、AWS Backupの大阪へのコピーとボールトロック、S3 Object Lock、大阪での復元の訓練 |
| [15 費用の最適化](15-cost/index.md) | ぽけっとラボ | 請求の明細とコスト配分タグ、共通の費用の配り方、Athenaでの集計、使っていないリソースの検出、止める予定、S3のライフサイクル |
| [16 総合プロジェクト](16-cap/index.md) | あおば市 粗大ごみ予約 | RFPから要件・見積もり・リスク、DynamoDBの条件付きトランザクション、Lambda・HTTP API・Terraform、負荷試験と同時実行の上限、設定のずれ、PITR、納品と片付けの確かめ |

00〜16の全章を公開しました。全体の計画は [カリキュラム](https://github.com/TakaraKagei/ultimate-it-hands-on-cloud/blob/main/3-documents/CLOUD_CURRICULUM.md) にあります。

!!! info "もう一方のクラウドも"

    同じ案件を、[Google Cloudコース](../gcp/index.md)でも作れます。1つのクラウドで最後まで進んでから、もう一方で同じ案件を作ると、違いがよく分かります。

登場する会社・人物・団体は架空のもので、実在のものとは関係ありません。
