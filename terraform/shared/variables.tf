variable "project_id" {
  description = "GCP Project ID dùng cho bài lab CIS GKE Security Audit."
  type        = string
}

variable "region" {
  description = "GCP Region cho VPC, Artifact Registry, Cloud KMS và GKE."
  type        = string
  default     = "asia-southeast1"
}

variable "zone" {
  description = "GCP Zone dùng cho optional GCE Self-hosted Runner VM (cùng zone với GKE zonal cluster)."
  type        = string
  default     = "asia-southeast1-a"
}

variable "network_name" {
  description = "Tên Custom VPC."
  type        = string
  default     = "vleague-vpc"
}

variable "subnet_name" {
  description = "Tên Subnet chính cho GKE nodes và optional runner."
  type        = string
  default     = "vleague-subnet"
}

variable "subnet_cidr" {
  description = "CIDR chính của subnet cho GKE nodes."
  type        = string
  default     = "10.10.0.0/20"
}

variable "pods_range_name" {
  description = "Tên secondary IP range cho GKE Pods."
  type        = string
  default     = "pods-range"
}

variable "pods_cidr" {
  description = "CIDR secondary cho GKE Pods."
  type        = string
  default     = "10.20.0.0/16"
}

variable "services_range_name" {
  description = "Tên secondary IP range cho GKE Services."
  type        = string
  default     = "services-range"
}

variable "services_cidr" {
  description = "CIDR secondary cho GKE Services."
  type        = string
  default     = "10.30.0.0/20"
}

variable "artifact_registry_repo_id" {
  description = "Tên repository Docker trên Artifact Registry (CIS 5.1.1)."
  type        = string
  default     = "vleague-images"
}

variable "kms_keyring_name" {
  description = "Tên Cloud KMS KeyRing cho CMEK (CIS 5.9.1)."
  type        = string
  default     = "vleague-cmek-ring"
}

variable "kms_crypto_key_name" {
  description = "Tên Cloud KMS CryptoKey cho StorageClass pd-cmek (CIS 5.9.1)."
  type        = string
  default     = "vleague-pd-cmek"
}

variable "k8s_app_namespace" {
  description = "Namespace ứng dụng VLeague dùng cho GKE Workload Identity của ESO."
  type        = string
  default     = "vleague"
}

variable "k8s_eso_service_account" {
  description = "Tên Kubernetes ServiceAccount của ESO trong namespace ứng dụng."
  type        = string
  default     = "vleague-eso-sa"
}

variable "github_repository" {
  description = "Tên repository GitHub đầy đủ (<owner>/<repo>) được phép xác thực qua GitHub OIDC WIF."
  type        = string

  validation {
    condition     = can(regex("^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", var.github_repository))
    error_message = "github_repository phải có định dạng <owner>/<repo>, ví dụ: daithang59/cis-gke-security-audit."
  }
}

variable "github_allowed_refs" {
  description = "Danh sách Git ref được phép xác thực OIDC (ví dụ: [\"refs/heads/main\"]). Để rỗng nếu chỉ ràng buộc theo repository."
  type        = list(string)
  default     = ["refs/heads/main"]
}

variable "github_wif_pool_id" {
  description = "ID của Workload Identity Pool cho GitHub Actions."
  type        = string
  default     = "github-actions-pool"
}

variable "github_wif_provider_id" {
  description = "ID của OIDC Provider cho GitHub Actions."
  type        = string
  default     = "github-oidc-provider"
}

variable "enable_self_hosted_runner" {
  description = "Bật true nếu nhóm chốt dùng GCE VM Self-hosted GitHub Actions Runner nằm trong VPC để gọi K8s API nội bộ."
  type        = bool
  default     = false
}

variable "runner_machine_type" {
  description = "Loại máy GCE cho Self-hosted Runner VM (chỉ dùng khi enable_self_hosted_runner = true)."
  type        = string
  default     = "e2-small"
}
