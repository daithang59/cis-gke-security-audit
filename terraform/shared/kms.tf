data "google_project" "current" {
  project_id = var.project_id
}

# CIS 5.9.1: Cloud KMS KeyRing và CryptoKey dùng cho StorageClass pd-cmek (PostgreSQL PV)
resource "google_kms_key_ring" "vleague" {
  name     = var.kms_keyring_name
  project  = var.project_id
  location = var.region

  depends_on = [google_project_service.required]
}

resource "google_kms_crypto_key" "pd_cmek" {
  name                       = var.kms_crypto_key_name
  key_ring                   = google_kms_key_ring.vleague.id
  purpose                    = "ENCRYPT_DECRYPT"
  rotation_period            = "7776000s" # Tự động xoay khóa mỗi 90 ngày
  destroy_scheduled_duration = "86400s"   # 24 giờ (tối thiểu GCP) để dọn lab gọn sau Ngày 7

  labels = {
    project    = "cis-gke-security-audit"
    managed_by = "terraform"
    cis        = "5-9-1"
  }
}

# BẮT BUỘC: Cấp quyền mã hóa/giải mã cho Compute Engine Service Agent.
# Nếu thiếu block này, PVC dùng StorageClass pd-cmek sẽ treo Pending với lỗi PermissionDenied.
resource "google_kms_crypto_key_iam_member" "compute_service_agent_cmek" {
  crypto_key_id = google_kms_crypto_key.pd_cmek.id
  role          = "roles/cloudkms.cryptoKeyEncrypterDecrypter"
  member        = "serviceAccount:service-${data.google_project.current.number}@compute-system.iam.gserviceaccount.com"

  depends_on = [google_project_service.required]
}
