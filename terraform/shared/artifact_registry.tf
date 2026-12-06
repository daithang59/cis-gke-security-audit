# CIS 5.1.1: Repository Docker cho FE & BE VLeague (kết hợp containerscanning.googleapis.com -> SCANNING_ACTIVE)
resource "google_artifact_registry_repository" "vleague_images" {
  project       = var.project_id
  location      = var.region
  repository_id = var.artifact_registry_repo_id
  description   = "VLeague FE and BE production container images (CIS 5.1.1 scanning enabled)"
  format        = "DOCKER"

  labels = {
    project    = "cis-gke-security-audit"
    managed_by = "terraform"
    cis        = "5-1-1"
  }

  depends_on = [google_project_service.required]
}
