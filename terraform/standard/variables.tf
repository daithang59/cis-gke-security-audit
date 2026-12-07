variable "project_id" {
  description = "GCP Project ID dùng cho cụm GKE Standard."
  type        = string
}

variable "region" {
  description = "GCP Region khớp với terraform/shared."
  type        = string
  default     = "asia-southeast1"
}

variable "zone" {
  description = "GCP Zone tạo GKE Zonal Cluster (tiết kiệm chi phí lab)."
  type        = string
  default     = "asia-southeast1-a"
}

variable "cluster_name" {
  description = "Tên cụm GKE Standard."
  type        = string
  default     = "vleague-gke-standard"
}

variable "tfstate_bucket" {
  description = "Tên GCS bucket lưu state của terraform/shared (ví dụ: <project_id>-tfstate)."
  type        = string
}

variable "shared_state_prefix" {
  description = "Prefix state của module shared trong GCS bucket."
  type        = string
  default     = "vleague/shared"
}

variable "enable_private_endpoint" {
  description = "Đặt true để tắt hoàn toàn public endpoint của K8s API (chỉ truy cập được từ trong VPC/Self-hosted runner)."
  type        = bool
  default     = false
}

variable "master_ipv4_cidr_block" {
  description = "Dải CIDR /28 dành riêng cho GKE Control Plane."
  type        = string
  default     = "172.16.0.0/28"
}

variable "authorized_networks" {
  description = "Danh sách CIDR được phép truy cập Kubernetes API (ví dụ IP nhà Thắng/Hoàng dạng x.x.x.x/32). Tuyệt đối cấm 0.0.0.0/0."
  type = list(object({
    cidr_block   = string
    display_name = string
  }))
  default = []

  validation {
    condition     = alltrue([for n in var.authorized_networks : n.cidr_block != "0.0.0.0/0"])
    error_message = "Vi phạm quy tắc an toàn đồ án: tuyệt đối không cho phép mở 0.0.0.0/0 trong master_authorized_networks_config."
  }
}

variable "node_count" {
  description = "Số lượng worker nodes trong node pool chính."
  type        = number
  default     = 2
}

variable "node_machine_type" {
  description = "Loại máy Compute Engine cho worker nodes (e2-standard-2 đủ chạy Traefik + ESO + CNPG 1 instance + VLeague)."
  type        = string
  default     = "e2-standard-2"
}

variable "node_disk_size_gb" {
  description = "Dung lượng boot disk (GB) cho mỗi worker node."
  type        = number
  default     = 40
}
