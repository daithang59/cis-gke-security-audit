locals {
  # 5 quyền đọc metadata tối thiểu cho sa-cis-auditor (tuyệt đối KHÔNG có quyền ghi hoặc đọc Secret)
  cis_auditor_project_roles = toset([
    "roles/container.viewer",
    "roles/compute.viewer",
    "roles/artifactregistry.reader",
    "roles/serviceusage.serviceUsageViewer",
    "roles/cloudkms.viewer",
  ])

  # Quyền tối thiểu cho GKE Worker Nodes (thay thế Compute Engine Default SA có roles/editor quá rộng)
  gke_node_project_roles = toset([
    "roles/logging.logWriter",
    "roles/monitoring.metricWriter",
    "roles/monitoring.viewer",
    "roles/stackdriver.resourceMetadata.writer",
  ])

  github_refs_cel = join(", ", [for r in var.github_allowed_refs : "'${r}'"])
  github_oidc_condition = length(var.github_allowed_refs) > 0 ? (
    "assertion.repository == '${var.github_repository}' && assertion.ref in [${local.github_refs_cel}]"
  ) : "assertion.repository == '${var.github_repository}'"
}

# =============================================================================
# 1. Service Account tối thiểu quyền cho GKE Worker Nodes
# =============================================================================
resource "google_service_account" "gke_nodes" {
  project      = var.project_id
  account_id   = "sa-gke-nodes"
  display_name = "Dedicated Least-Privilege SA for VLeague GKE Nodes"

  depends_on = [google_project_service.required]
}

resource "google_project_iam_member" "gke_nodes_telemetry" {
  for_each = local.gke_node_project_roles

  project = var.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.gke_nodes.email}"
}

resource "google_artifact_registry_repository_iam_member" "gke_nodes_pull_vleague" {
  project    = var.project_id
  location   = google_artifact_registry_repository.vleague_images.location
  repository = google_artifact_registry_repository.vleague_images.name
  role       = "roles/artifactregistry.reader"
  member     = "serviceAccount:${google_service_account.gke_nodes.email}"
}

# =============================================================================
# 2. GitHub Actions OIDC Workload Identity Federation (không dùng JSON key tĩnh)
# =============================================================================
resource "google_iam_workload_identity_pool" "github" {
  project                   = var.project_id
  workload_identity_pool_id = var.github_wif_pool_id
  display_name              = "GitHub Actions OIDC Pool"
  description               = "Workload Identity Pool cho CI/CD và Remote Audit của cis-gke-security-audit"

  depends_on = [google_project_service.required]
}

resource "google_iam_workload_identity_pool_provider" "github" {
  project                            = var.project_id
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = var.github_wif_provider_id
  display_name                       = "GitHub OIDC Provider"

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }

  attribute_mapping = {
    "google.subject"             = "assertion.sub"
    "attribute.actor"            = "assertion.actor"
    "attribute.repository"       = "assertion.repository"
    "attribute.repository_owner" = "assertion.repository_owner"
    "attribute.ref"              = "assertion.ref"
  }

  attribute_condition = local.github_oidc_condition
}

# =============================================================================
# 3. Danh tính CI #1: sa-ci-builder (CHỈ được push image vào repo vleague-images)
# =============================================================================
resource "google_service_account" "ci_builder" {
  project      = var.project_id
  account_id   = "sa-ci-builder"
  display_name = "CI Builder SA (Artifact Registry push only)"

  depends_on = [google_project_service.required]
}

resource "google_artifact_registry_repository_iam_member" "ci_builder_writer" {
  project    = var.project_id
  location   = google_artifact_registry_repository.vleague_images.location
  repository = google_artifact_registry_repository.vleague_images.name
  role       = "roles/artifactregistry.writer"
  member     = "serviceAccount:${google_service_account.ci_builder.email}"
}

resource "google_service_account_iam_member" "ci_builder_wif" {
  service_account_id = google_service_account.ci_builder.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/attribute.repository/${var.github_repository}"
}

# =============================================================================
# 4. Danh tính CI #2: sa-cis-auditor (CHỈ đọc metadata GCP, KHÔNG đọc Secret, KHÔNG ghi)
# =============================================================================
resource "google_service_account" "cis_auditor" {
  project      = var.project_id
  account_id   = "sa-cis-auditor"
  display_name = "CIS Remote Auditor SA (Read-only GCP metadata)"

  depends_on = [google_project_service.required]
}

resource "google_project_iam_member" "cis_auditor_readonly" {
  for_each = local.cis_auditor_project_roles

  project = var.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.cis_auditor.email}"
}

resource "google_service_account_iam_member" "cis_auditor_wif" {
  service_account_id = google_service_account.cis_auditor.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/attribute.repository/${var.github_repository}"
}
