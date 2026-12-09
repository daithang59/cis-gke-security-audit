locals {
  # Chỉ tạo "vỏ" secret trong Terraform — tuyệt đối không hardcode giá trị mật khẩu vào code Git.
  # Giá trị lab tổng hợp được nạp bằng CLI: gcloud secrets versions add <secret> --data-file=-
  vleague_secret_ids = toset([
    "vleague-database-url",
    "vleague-jwt-access-secret",
    "vleague-jwt-refresh-secret",
    "vleague-postgres-password",
  ])
}

# CIS 4.4.2: Quản lý bí mật tập trung tại Google Cloud Secret Manager
resource "google_secret_manager_secret" "vleague" {
  for_each = local.vleague_secret_ids

  project   = var.project_id
  secret_id = each.value

  replication {
    auto {}
  }

  labels = {
    project    = "cis-gke-security-audit"
    managed_by = "terraform"
    cis        = "4-4-2"
  }

  depends_on = [google_project_service.required]
}

# Danh tính GCP chuyên biệt cho External Secrets Operator (ESO) trong namespace vleague.
# Tách hoàn toàn khỏi 2 danh tính CI (sa-ci-builder, sa-cis-auditor).
# Lưu ý: Binding roles/iam.workloadIdentityUser với <PROJECT_ID>.svc.id.goog nằm ở terraform/standard/
# để đảm bảo GKE Workload Identity Pool đã tồn tại trước khi gắn IAM.
resource "google_service_account" "eso_vleague" {
  project      = var.project_id
  account_id   = "sa-eso-vleague"
  display_name = "External Secrets Operator SA for VLeague (Read-only specific secrets)"

  depends_on = [google_project_service.required]
}

# Tối thiểu đặc quyền: chỉ cấp secretAccessor trên đúng 4 secret của VLeague
resource "google_secret_manager_secret_iam_member" "eso_accessor" {
  for_each = google_secret_manager_secret.vleague

  project   = var.project_id
  secret_id = each.value.secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.eso_vleague.email}"
}

# CIS 4.4.2: Chỉ cấp secretmanager.viewer (đọc metadata, không đọc giá trị secret) cho sa-cis-auditor trên đúng 4 secret VLeague
resource "google_secret_manager_secret_iam_member" "cis_auditor_viewer" {
  for_each = google_secret_manager_secret.vleague

  project   = var.project_id
  secret_id = each.value.secret_id
  role      = "roles/secretmanager.viewer"
  member    = "serviceAccount:${google_service_account.cis_auditor.email}"
}
