output "tfstate_bucket_name" {
  description = "Tên GCS bucket dùng cho -backend-config của shared và standard."
  value       = google_storage_bucket.tfstate.name
}

output "tfstate_bucket_url" {
  description = "Đường dẫn gs:// của GCS state bucket."
  value       = google_storage_bucket.tfstate.url
}
