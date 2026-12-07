terraform {
  required_version = ">= 1.8.5"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }

  # Truyền bucket và prefix khi chạy init:
  # terraform -chdir=terraform/shared init \
  #   -backend-config="bucket=<PROJECT_ID>-tfstate" \
  #   -backend-config="prefix=vleague/shared"
  backend "gcs" {}
}
