output "project_id" {
  description = "GCP Project ID."
  value       = var.project_id
}

output "region" {
  description = "GCP Region."
  value       = var.region
}

output "vpc_self_link" {
  description = "Self link của Custom VPC."
  value       = google_compute_network.vpc.self_link
}

output "subnet_self_link" {
  description = "Self link của Subnet chính."
  value       = google_compute_subnetwork.main.self_link
}

output "pods_range_name" {
  description = "Tên secondary range cho Pods."
  value       = var.pods_range_name
}

output "services_range_name" {
  description = "Tên secondary range cho Services."
  value       = var.services_range_name
}

output "artifact_registry_url" {
  description = "Đường dẫn Docker Artifact Registry repo (bàn giao Thái & Hoàng - CIS 5.1.1)."
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.vleague_images.repository_id}"
}

output "kms_crypto_key_id" {
  description = "Full KMS CryptoKey URI dùng cho StorageClass pd-cmek và policy-context.yaml (CIS 5.9.1)."
  value       = google_kms_crypto_key.pd_cmek.id
}

output "gke_nodes_service_account_email" {
  description = "Email GCP Service Account tối thiểu quyền cho GKE Worker Nodes."
  value       = google_service_account.gke_nodes.email
}

output "eso_service_account_email" {
  description = "Email GCP Service Account cho External Secrets Operator (dùng cho annotation k8s SA vleague-eso-sa)."
  value       = google_service_account.eso_vleague.email
}

output "eso_service_account_name" {
  description = "Full resource name của SA ESO (dùng bởi terraform/standard để gắn GKE WIF binding)."
  value       = google_service_account.eso_vleague.name
}

output "k8s_app_namespace" {
  description = "Namespace ứng dụng VLeague."
  value       = var.k8s_app_namespace
}

output "k8s_eso_service_account" {
  description = "Tên K8s ServiceAccount của ESO."
  value       = var.k8s_eso_service_account
}

output "github_wif_provider_name" {
  description = "Full Workload Identity Provider resource name (bàn giao Thái cho google-github-actions/auth)."
  value       = google_iam_workload_identity_pool_provider.github.name
}

output "ci_builder_service_account_email" {
  description = "Email sa-ci-builder (bàn giao Thái cho build-push-vleague.yml)."
  value       = google_service_account.ci_builder.email
}

output "cis_auditor_service_account_email" {
  description = "Email sa-cis-auditor (bàn giao Thái cho remote-audit.yml & K8s RBAC read-only)."
  value       = google_service_account.cis_auditor.email
}

output "secret_ids" {
  description = "Danh sách Secret ID đã khởi tạo vỏ trên GCP Secret Manager."
  value       = sort(keys(google_secret_manager_secret.vleague))
}

output "runner_internal_ip" {
  description = "IP nội bộ của optional GCE Self-hosted Runner VM (null nếu enable_self_hosted_runner = false)."
  value       = var.enable_self_hosted_runner ? google_compute_instance.github_runner[0].network_interface[0].network_ip : null
}
