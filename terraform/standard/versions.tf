terraform {
  required_version = ">= 1.8.5"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }

  # Truyền bucket và prefix khi chạy init:
  # terraform -chdir=terraform/standard init \
  #   -backend-config="bucket=<PROJECT_ID>-tfstate" \
  #   -backend-config="prefix=vleague/standard"
  backend "gcs" {}
}
