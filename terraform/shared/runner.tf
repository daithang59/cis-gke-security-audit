# Optional: GCE VM Self-hosted GitHub Actions Runner nằm trong cùng VPC (không gắn Public IP).
# Bật var.enable_self_hosted_runner = true nếu Thắng & Thái chốt phương án Runner gọi K8s API nội bộ.
# Truy cập quản trị qua IAP: gcloud compute ssh vleague-github-runner --zone=<ZONE> --tunnel-through-iap

resource "google_service_account" "github_runner" {
  count = var.enable_self_hosted_runner ? 1 : 0

  project      = var.project_id
  account_id   = "sa-github-runner-vm"
  display_name = "Minimal VM SA for Self-hosted GitHub Actions Runner"

  depends_on = [google_project_service.required]
}

resource "google_compute_instance" "github_runner" {
  count = var.enable_self_hosted_runner ? 1 : 0

  project      = var.project_id
  name         = "vleague-github-runner"
  machine_type = var.runner_machine_type
  zone         = var.zone
  tags         = ["github-runner"]

  boot_disk {
    initialize_params {
      image = "ubuntu-os-cloud/ubuntu-2404-lts-amd64"
      size  = 25
      type  = "pd-balanced"
    }
  }

  # Không khai báo access_config -> VM không có Public IP, đi internet qua Cloud NAT
  network_interface {
    subnetwork = google_compute_subnetwork.main.id
  }

  shielded_instance_config {
    enable_secure_boot          = true
    enable_vtpm                 = true
    enable_integrity_monitoring = true
  }

  service_account {
    email  = google_service_account.github_runner[0].email
    scopes = ["https://www.googleapis.com/auth/cloud-platform"]
  }

  metadata = {
    enable-oslogin = "TRUE"
  }

  labels = {
    project    = "cis-gke-security-audit"
    managed_by = "terraform"
    role       = "self-hosted-runner"
  }
}
