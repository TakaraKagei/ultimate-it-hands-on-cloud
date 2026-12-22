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
