output "service_url" {
  description = "Internal Cloud Run v2 URL for the Family Holiday Concierge service."
  value       = google_cloud_run_v2_service.concierge.uri
}

output "service_account_email" {
  description = "Least-privilege runtime service account email."
  value       = google_service_account.concierge_runtime.email
}

output "artifact_registry_repository" {
  description = "Artifact Registry Docker repository ID."
  value       = google_artifact_registry_repository.concierge_repo.id
}

output "secret_name" {
  description = "Secret Manager resource name for GEMINI_API_KEY (populate version out-of-band)."
  value       = google_secret_manager_secret.gemini_api_key.name
}

output "state_bucket_name" {
  description = "Private versioned GCS state bucket name."
  value       = google_storage_bucket.concierge_state.name
}
