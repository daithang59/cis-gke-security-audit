variable "project_id" {
  description = "GCP Project ID dùng cho bài lab CIS GKE Security Audit."
  type        = string
}

variable "region" {
  description = "GCP Region tạo GCS bucket lưu Terraform remote state."
  type        = string
  default     = "asia-southeast1"
}

variable "state_bucket_name" {
  description = "Tên GCS bucket lưu Terraform remote state (mặc định: <project_id>-tfstate)."
  type        = string
  default     = ""
}

variable "force_destroy" {
  description = "Cho phép xóa bucket kể cả khi còn object (chỉ bật khi muốn dọn hoàn toàn sau đồ án)."
  type        = bool
  default     = false
}
