data "terraform_remote_state" "shared" {
  backend = "gcs"
  config = {
    bucket = var.tfstate_bucket
    prefix = var.shared_state_prefix
  }
}

locals {
  # Terraform bỏ qua output mang giá trị null trong terraform_remote_state, nên dùng try(..., null)
  runner_internal_ip = try(data.terraform_remote_state.shared.outputs.runner_internal_ip, null)

  runner_authorized_network = local.runner_internal_ip != null ? [
    {
      cidr_block   = "${local.runner_internal_ip}/32"
      display_name = "github-self-hosted-runner-vpc"
    }
  ] : []

  effective_authorized_networks = concat(var.authorized_networks, local.runner_authorized_network)
}

resource "google_container_cluster" "vleague" {
  name     = var.cluster_name
  project  = var.project_id
  location = var.zone

  network    = data.terraform_remote_state.shared.outputs.vpc_self_link
  subnetwork = data.terraform_remote_state.shared.outputs.subnet_self_link

  # Tách default node pool để dùng custom node pool có GKE_METADATA & SA tối thiểu quyền
  remove_default_node_pool = true
  initial_node_count       = 1

  # Cho phép dọn cụm sạch bằng terraform destroy vào Ngày 7
  deletion_protection = false

  # CIS 4.3.1 & 4.3.2: BẮT BUỘC bật GKE Dataplane V2 ngay khi tạo cụm
  datapath_provider = "ADVANCED_DATAPATH"

  # CIS 4.4.2: BẮT BUỘC bật Workload Identity Federation for GKE
  workload_identity_config {
    workload_pool = "${var.project_id}.svc.id.goog"
  }

  release_channel {
    channel = "REGULAR"
  }

  ip_allocation_policy {
    cluster_secondary_range_name  = data.terraform_remote_state.shared.outputs.pods_range_name
    services_secondary_range_name = data.terraform_remote_state.shared.outputs.services_range_name
  }

  # Private Nodes: Worker nodes không có Public IP, đi internet qua Cloud NAT
  private_cluster_config {
    enable_private_nodes    = true
    enable_private_endpoint = var.enable_private_endpoint
    master_ipv4_cidr_block  = var.master_ipv4_cidr_block
  }

  # Cho phép GitHub Actions runner gọi Kubernetes API qua GKE DNS-based endpoint (IAM + RBAC, không mở 0.0.0.0/0)
  control_plane_endpoints_config {
    dns_endpoint_config {
      allow_external_traffic = true
    }
  }

  # Giới hạn nghiêm ngặt nguồn truy cập K8s API (tự động gộp IP nội bộ của Runner nếu bật)
  master_authorized_networks_config {
    dynamic "cidr_blocks" {
      for_each = local.effective_authorized_networks
      content {
        cidr_block   = cidr_blocks.value.cidr_block
        display_name = cidr_blocks.value.display_name
      }
    }
  }

  logging_config {
    enable_components = ["SYSTEM_COMPONENTS", "WORKLOADS"]
  }

  monitoring_config {
    enable_components = ["SYSTEM_COMPONENTS"]
  }

  resource_labels = {
    project    = "cis-gke-security-audit"
    managed_by = "terraform"
    mode       = "standard"
  }
}

resource "google_container_node_pool" "primary" {
  name       = "vleague-pool"
  project    = var.project_id
  location   = var.zone
  cluster    = google_container_cluster.vleague.name
  node_count = var.node_count

  management {
    auto_repair  = true
    auto_upgrade = true
  }

  node_config {
    machine_type    = var.node_machine_type
    disk_size_gb    = var.node_disk_size_gb
    disk_type       = "pd-balanced"
    service_account = data.terraform_remote_state.shared.outputs.gke_nodes_service_account_email

    # BẮT BUỘC để kích hoạt GKE Workload Identity Metadata Server trên mỗi node
    workload_metadata_config {
      mode = "GKE_METADATA"
    }

    shielded_instance_config {
      enable_secure_boot          = true
      enable_integrity_monitoring = true
    }

    oauth_scopes = [
      "https://www.googleapis.com/auth/cloud-platform",
    ]

    labels = {
      workload = "vleague"
    }

    tags = ["vleague-gke-node"]
  }
}

# Gắn binding GKE Workload Identity cho sa-eso-vleague SAU KHI cụm GKE đã khởi tạo pool <PROJECT_ID>.svc.id.goog
resource "google_service_account_iam_member" "eso_gke_workload_identity" {
  service_account_id = data.terraform_remote_state.shared.outputs.eso_service_account_name
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:${var.project_id}.svc.id.goog[${data.terraform_remote_state.shared.outputs.k8s_app_namespace}/${data.terraform_remote_state.shared.outputs.k8s_eso_service_account}]"

  depends_on = [google_container_cluster.vleague]
}
