variable "project_id" {
  description = "Target Google Cloud project ID (supply via terraform.tfvars, never commit real IDs)."
  type        = string
}

variable "region" {
  description = "Google Cloud region for Artifact Registry, Cloud Run, and GCS state storage."
  type        = string
  default     = "europe-west2"
}

variable "service_name" {
  description = "Name for the Cloud Run service and Artifact Registry repository."
  type        = string
  default     = "family-holiday-concierge"
}

variable "image_uri" {
  description = "Full Artifact Registry container image URI built from the repository Dockerfile."
  type        = string
}

variable "gemini_api_key_secret_id" {
  description = "Secret Manager secret ID holding the Gemini API key (value added out-of-band)."
  type        = string
  default     = "gemini-api-key"
}

variable "state_bucket_name" {
  description = "Globally unique name for the private versioned GCS state bucket."
  type        = string
}
