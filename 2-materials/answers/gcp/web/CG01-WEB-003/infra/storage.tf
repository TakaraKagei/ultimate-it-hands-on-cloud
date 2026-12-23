data "google_project" "this" {}

resource "random_id" "suffix" {
  byte_length = 3
}

# ---- サイトのファイルを置くバケット（非公開） ----
resource "google_storage_bucket" "site" {
  name                        = "${var.name}-site-${random_id.suffix.hex}"
  location                    = "ASIA-NORTHEAST1"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced" # allUsers に公開できないようにする

  versioning {
    enabled = true
  }

  # ロードバランサーのバックエンドバケットでも使われる設定
  website {
    main_page_suffix = "index.html"
    not_found_page   = "404.html"
  }
}

# ロードバランサー（Cloud CDN）のサービスアカウントにだけ、読み取りを許す（AWS の OAC にあたる）
# このサービスアカウントは、プロジェクトに最初のバックエンドバケットができたあとに使えるようになる
resource "google_storage_bucket_iam_member" "lb_read" {
  bucket     = google_storage_bucket.site.name
  role       = "roles/storage.objectViewer"
  member     = "serviceAccount:service-${data.google_project.this.number}@https-lb.iam.gserviceaccount.com"
  depends_on = [google_compute_backend_bucket.site]
}
