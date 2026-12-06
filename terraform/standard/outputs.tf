output "cluster_name" {
  description = "Tên cụm GKE Standard."
  value       = google_container_cluster.vleague.name
}

output "cluster_location" {
  description = "Zone của cụm GKE Standard."
  value       = google_container_cluster.vleague.location
}

output "cluster_endpoint" {
  description = "IP endpoint của Kubernetes Control Plane."
  value       = google_container_cluster.vleague.endpoint
}

output "datapath_provider" {
  description = "Cấu hình Datapath (phải là ADVANCED_DATAPATH cho CIS 4.3.1 & 4.3.2)."
  value       = google_container_cluster.vleague.datapath_provider
}

output "workload_identity_pool" {
  description = "GKE Workload Identity Pool (CIS 4.4.2)."
  value       = "${var.project_id}.svc.id.goog"
}

output "get_credentials_command" {
  description = "Lệnh lấy kubeconfig về máy cá nhân."
  value       = "gcloud container clusters get-credentials ${google_container_cluster.vleague.name} --zone ${google_container_cluster.vleague.location} --project ${var.project_id}"
}

output "get_credentials_internal_command" {
  description = "Lệnh lấy kubeconfig qua private endpoint (dùng trên Self-hosted Runner VM trong VPC)."
  value       = "gcloud container clusters get-credentials ${google_container_cluster.vleague.name} --zone ${google_container_cluster.vleague.location} --project ${var.project_id} --internal-ip"
}

output "lab_handoff_summary" {
  description = "Tổng hợp thông số Lab cố định để bàn giao nhanh cho Hoàng (Luồng 3) & Thái (Luồng 4)."
  value = {
    project_id            = var.project_id
    location              = google_container_cluster.vleague.location
    cluster_name          = google_container_cluster.vleague.name
    namespace             = data.terraform_remote_state.shared.outputs.k8s_app_namespace
    storage_class         = "pd-cmek"
    approved_kms_key      = data.terraform_remote_state.shared.outputs.kms_crypto_key_id
    artifact_registry_url = data.terraform_remote_state.shared.outputs.artifact_registry_url
    eso_gsa_email         = data.terraform_remote_state.shared.outputs.eso_service_account_email
    ci_builder_gsa        = data.terraform_remote_state.shared.outputs.ci_builder_service_account_email
    cis_auditor_gsa       = data.terraform_remote_state.shared.outputs.cis_auditor_service_account_email
    github_wif_provider   = data.terraform_remote_state.shared.outputs.github_wif_provider_name
    runner_internal_ip    = data.terraform_remote_state.shared.outputs.runner_internal_ip
  }
}
