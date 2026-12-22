# Le migrazioni: le avvia la CD, prima di aggiornare l'app
resource "azurerm_container_app_job" "migrate" {
  name                         = "daylog-migrate"
  resource_group_name          = local.resource_group
  location                     = local.location
  container_app_environment_id = azurerm_container_app_environment.daylog.id
  workload_profile_name        = "Consumption"
  replica_timeout_in_seconds   = 300
  replica_retry_limit          = 0

  manual_trigger_config {
    parallelism              = 1
    replica_completion_count = 1
  }

  template {
    container {
      name    = "daylog-migrate"
      image   = local.initial_image
      cpu     = 0.25
      memory  = "0.5Gi"
      command = ["alembic"]
      args    = ["upgrade", "head"]

      # La connessione diretta a Neon, senza pooler
      env {
        name        = "DATABASE_URL"
        secret_name = "database-url-direct"
      }
    }
  }

  tags = local.tags

  lifecycle {
    ignore_changes = [secret, template[0].container[0].image]
  }
}

# Il promemoria serale. Il cron è in UTC: parte due volte, e il codice va avanti solo
# quando a Roma sono le 21
resource "azurerm_container_app_job" "reminder" {
  name                         = "daylog-reminder"
  resource_group_name          = local.resource_group
  location                     = local.location
  container_app_environment_id = azurerm_container_app_environment.daylog.id
  workload_profile_name        = "Consumption"
  replica_timeout_in_seconds   = 120
  # Un nuovo tentativo rimanderebbe la notifica a chi l'ha già ricevuta
  replica_retry_limit = 0

  schedule_trigger_config {
    cron_expression          = "0 19,20 * * *"
    parallelism              = 1
    replica_completion_count = 1
  }

  template {
    container {
      name    = "daylog-reminder"
      image   = local.initial_image
      cpu     = 0.25
      memory  = "0.5Gi"
      command = ["python"]
      args    = ["-mdaylog.reminders"]

      env {
        name        = "DATABASE_URL"
        secret_name = "database-url"
      }
      env {
        name        = "DAYLOG_VAPID_PRIVATE_KEY"
        secret_name = "vapid-private-key"
      }
      env {
        name  = "DAYLOG_VAPID_SUBJECT"
        value = "https://${azurerm_container_app.daylog.ingress[0].fqdn}"
      }
      env {
        name  = "DAYLOG_USER_EMAIL"
        value = var.user_email
      }
    }
  }

  tags = local.tags

  lifecycle {
    ignore_changes = [secret, template[0].container[0].image]
  }
}
