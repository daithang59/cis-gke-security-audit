locals {
  required_services = toset([
    "compute.googleapis.com",
    "container.googleapis.com",
    "artifactregistry.googleapis.com",
    "containerscanning.googleapis.com", # CIS 5.1.1: Bật Artifact Analysis container scanning
    "secretmanager.googleapis.com",     # CIS 4.4.2: Quản lý bí mật bên ngoài cụm
    "cloudkms.googleapis.com",          # CIS 5.9.1: Mã hóa Persistent Disk bằng CMEK
    "iam.googleapis.com",
    "iamcredentials.googleapis.com",
    "sts.googleapis.com",
    "serviceusage.googleapis.com",
    "logging.googleapis.com",
    "monitoring.googleapis.com",
  ])
}

resource "google_project_service" "required" {
  for_each = local.required_services

  project                    = var.project_id
  service                    = each.value
  disable_dependent_services = false
  disable_on_destroy         = false
}
