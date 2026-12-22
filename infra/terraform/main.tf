locals {
  required_apis = toset([
    "artifactregistry.googleapis.com",
    "cloudtrace.googleapis.com",
    "dlp.googleapis.com",
    "logging.googleapis.com",
    "run.googleapis.com",
    "secretmanager.googleapis.com",
    "storage.googleapis.com",
  ])
}

resource "google_project_service" "required_apis" {
  for_each = local.required_apis

  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

resource "google_service_account" "concierge_runtime" {
  account_id   = "concierge-runtime"
  display_name = "Family Holiday Concierge Runtime Service Account"
  description  = "Least-privilege runtime identity for the Family Holiday Concierge Cloud Run service."

  depends_on = [google_project_service.required_apis]
}

resource "google_artifact_registry_repository" "concierge_repo" {
  location      = var.region
  repository_id = var.service_name
  description   = "Container images for Family Holiday Concierge."
  format        = "DOCKER"

  depends_on = [google_project_service.required_apis]
}

# Secret container only; populate the secret version out-of-band via gcloud or Console.
resource "google_secret_manager_secret" "gemini_api_key" {
  secret_id = var.gemini_api_key_secret_id

  replication {
    auto {}
  }

  depends_on = [google_project_service.required_apis]
}

resource "google_storage_bucket" "concierge_state" {
  name                        = var.state_bucket_name
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false

  versioning {
    enabled = true
  }

  depends_on = [google_project_service.required_apis]
}

resource "google_secret_manager_secret_iam_member" "runtime_secret_accessor" {
  project   = var.project_id
  secret_id = google_secret_manager_secret.gemini_api_key.secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.concierge_runtime.email}"
}

resource "google_project_iam_member" "runtime_log_writer" {
  project = var.project_id
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:${google_service_account.concierge_runtime.email}"
}

resource "google_project_iam_member" "runtime_trace_agent" {
  project = var.project_id
  role    = "roles/cloudtrace.agent"
  member  = "serviceAccount:${google_service_account.concierge_runtime.email}"
}

resource "google_storage_bucket_iam_member" "runtime_state_object_user" {
  bucket = google_storage_bucket.concierge_state.name
  role   = "roles/storage.objectUser"
  member = "serviceAccount:${google_service_account.concierge_runtime.email}"
}

resource "google_cloud_run_v2_service" "concierge" {
  name     = var.service_name
  location = var.region
  ingress  = "INGRESS_TRAFFIC_INTERNAL_ONLY"

  template {
    service_account = google_service_account.concierge_runtime.email

    containers {
      image = var.image_uri

      ports {
        container_port = 8080
      }

      env {
        name  = "GOOGLE_GENAI_USE_VERTEXAI"
        value = "FALSE"
      }

      env {
        name  = "GOOGLE_CLOUD_PROJECT"
        value = var.project_id
      }

      env {
        name  = "USE_SECRET_MANAGER"
        value = "true"
      }

      env {
        name  = "GEMINI_API_KEY_SECRET_NAME"
        value = google_secret_manager_secret.gemini_api_key.secret_id
      }

      env {
        name  = "LOG_LEVEL"
        value = "INFO"
      }

      env {
        name  = "ENABLE_CLOUD_TRACE"
        value = "true"
      }

      env {
        name  = "ENABLE_CLOUD_DLP"
        value = "false"
      }

      env {
        name = "GEMINI_API_KEY"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.gemini_api_key.secret_id
            version = "latest"
          }
        }
      }
    }
  }

  depends_on = [
    google_project_service.required_apis,
    google_secret_manager_secret_iam_member.runtime_secret_accessor,
    google_project_iam_member.runtime_log_writer,
    google_project_iam_member.runtime_trace_agent,
    google_storage_bucket_iam_member.runtime_state_object_user,
  ]
}
