# 03 コンテナのAPI

この章では、架空のフィットネスジム「ゆるりフィット」から、**会員のチェックインAPIを、委託先の1台のサーバーからコンテナへ移す**案件を受けます。同じコンテナを、Google CloudのCloud RunとAWSのECS on Fargateで動かします。委託先から受け取ったDockerfileのレビューから始め、イメージの作り方・秘密の渡し方・安全な入れ替え方の妥当性を考えます。

!!! case "案件の概要"

    - お客さま：株式会社ゆるりフィット システム担当（架空）
    - 困りごと：委託先との契約が終わる。1台のサーバーで動くAPIを、2人で面倒を見られる形にしたい
    - 求められていること：入口で1秒以内に返事、秘密をイメージに入れない、AWSとGoogle Cloudの両方で動かせる、月2万円以内

## この章のゴール

- Dockerfileをレビューし、小さく・固定され・rootで動かないイメージに直せる
- Cloud Run・ECS on Fargate・Kubernetesを、要件と費用で選び分けられる
- 秘密をSecret Manager・Secrets Managerから、動かすときに渡せる
- 新しい版を、利用者を止めずに出し、失敗したら戻せる

## レッスン

| ID | レッスン | 必須/任意 | 目安 | 費用の目安 |
|---|---|---|---|---|
| `C01-CNTR-001` | [要件と設計：Dockerfileのレビューと動かす場所](01-requirements.md) | 必須 | 150分 | 無料（手元のDockerを使う） |
| `C01-CNTR-002` | [Cloud Runで作る：Artifact Registry・Secret Manager](02-cloudrun.md) | 必須 | 180分 | ほぼ0円（無料枠の中） |
| `C01-CNTR-003` | [ECS on Fargateで作る：ECR・ALB・2つのロール](03-ecs.md) | 必須 | 240分 | 約12円／時間 |
| `C01-CNTR-004` | [CI/CDで届ける：試験・両方のクラウドへのリリース・自動で戻す](04-cicd.md) | 必須 | 240分 | 約12円／時間 |

```mermaid
flowchart LR
  A["001 要件と設計<br>Dockerfileのレビュー"] --> B["002 Cloud Run<br>gcloud"] --> C["003 ECS on Fargate<br>Terraform"] --> D["004 CI/CD<br>GitHub Actions"]
```

!!! tip "初級・中級とのつながり"

    中級のコンテナ（Dockerfile、イメージ、レイヤー）、セキュリティ（最小権限、秘密の扱い）、HTTP（状態コード、ヘルスチェック）の知識を使います。
