# Ultimate IT Hands-on クラウド編

**お客さまに届けるシステムを、AWSとGoogle Cloudで、要件をもとに一から組み立てられる**ようになる教材です。[初級編](https://takarakagei.github.io/ultimate-it-hands-on/)・[中級編](https://takarakagei.github.io/ultimate-it-hands-on-intermediate/)で学んだIT基礎を、クラウドの現場で使います。

- 架空のクラウドインテグレーター「そらまど技研」の新人として、章ごとに違うお客さまの案件を担当します。
- 最初に、AWSとGoogle Cloudのどちらのコースで進むかを選びます。
- 進む順番は、要件と設計 → コンソール → Terraform → 運用・改善です。
- 本物のクラウドを使うので、費用がかかります。どのレッスンにも、費用の目安と片付けの手順があります。
- 難しいところは、図と身近な例えで説明します。
- 答え合わせは、Claude Codeとの対話で行います。

## レベルとクラウド編

```mermaid
flowchart LR
  B["初級<br>ITの地図を作る"] --> I["中級<br>自分で作れる"] --> A["上級<br>設計・改善できる"] --> S["Specialist<br>専門分野を深掘り"]
  I --> C["クラウド編<br>案件をクラウドで組み立てる"]
  style C stroke-width:3px
```

| レベル | できるようになること | 公開状況 |
|---|---|---|
| 初級 | ITの主要な言葉と仕組みを、自分の言葉で説明できる | [公開中](https://takarakagei.github.io/ultimate-it-hands-on/) |
| 中級 | 複数の技術を組み合わせて、システムを作り・運用できる | [公開中](https://takarakagei.github.io/ultimate-it-hands-on-intermediate/) |
| クラウド編 | AWSとGoogle Cloudで、案件を要件から一から組み立てられる | 制作中（このサイト） |
| 上級 | 要件に合わせて設計し、性能・安全・費用を考えて改善できる | 予定 |
| Specialist | AWS・ネットワーク・セキュリティ・AIなどを専門的に深掘りする | 予定 |

## はじめる：使うクラウドを選ぶ

AWSとGoogle Cloudの、どちらで案件を組み立てるかを、最初に選びます。章の案件は同じで、どちらのコースも、そのクラウドだけで最後まで進めます。迷ったら、仕事や学校で使う予定のあるほうを選びましょう。

| | AWSコース | Google Cloudコース |
|---|---|---|
| 作業フォルダ | `1-workspace/aws/` | `1-workspace/gcp/` |
| 問題IDの始まり | `CA01-` | `CG01-` |
| 主に使う道具 | AWS CLI・Terraform | gcloud・Terraform |

[AWSコースへ進む](aws/index.md){ .md-button .md-button--primary }
[Google Cloudコースへ進む](gcp/index.md){ .md-button .md-button--primary }

## 教材の表示ルール

色の意味は、初級編・中級編と同じです。

!!! case "案件の場面"

    レッスンで解く問題を、現場で届くIssueや依頼の形で示します。

!!! analogy "例えると"

    難しい仕組みを、身近な場面に置きかえます。「例えが合わないところ」も一緒に書きます。

!!! essential "ここが大事"

    ページの最後のまとめです。ここに書かれたことは必ず理解しましょう。

!!! info "補足・現場では"

    理解を助ける情報や、実務での使われ方です。必要に応じて読みます。

!!! warning "注意"

    失敗しやすい点や、費用・データ消失の可能性があることです。

!!! next "次のレベル"

    さらに深く学ぶテーマの予告です。

登場する会社・人物・団体は架空のもので、実在のものとは関係ありません。
