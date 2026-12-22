# Le risorse di daylog, tutte nel gruppo "daylog". Il gruppo esiste già: lo crea, insieme
# all'identità della CD e ai suoi permessi, un'altra configurazione che la CD non può toccare.
#
# I segreti: qui ci sono solo i nomi. I valori si mettono con "az containerapp secret set"
# e Terraform li ignora (ignore_changes).

resource "azurerm_container_app_environment" "daylog" {
  name                = "daylog-env"
  resource_group_name = local.resource_group
  location            = local.location
  # Senza diagnostic settings i log non si salvano, quindi non costano
  logs_destination = "azure-monitor"

  # Solo il profilo a consumo, con la sua quota gratuita
  workload_profile {
    name                  = "Consumption"
    workload_profile_type = "Consumption"
  }

  tags = local.tags
}

resource "azurerm_container_app" "daylog" {
  name                         = "daylog"
  resource_group_name          = local.resource_group
  container_app_environment_id = azurerm_container_app_environment.daylog.id
  revision_mode                = "Single"
  workload_profile_name        = "Consumption"
  max_inactive_revisions       = 100

  ingress {
    external_enabled           = true
    allow_insecure_connections = false
    target_port                = 8000

    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  template {
    # Il tetto di spesa: da zero a una replica, della taglia più piccola
    min_replicas = 0
    max_replicas = 1

    container {
      name   = "daylog"
      image  = local.initial_image
      cpu    = 0.25
      memory = "0.5Gi"

      env {
        name        = "DATABASE_URL"
        secret_name = "database-url"
      }
      env {
        name  = "DAYLOG_USER_EMAIL"
        value = var.user_email
      }
      # Pubblica per natura: la pagina la dà al browser
      env {
        name  = "DAYLOG_VAPID_PUBLIC_KEY"
        value = "BOHdhAkU1mC_X8SJ7Wg2nIx1T9LBm-bAfoQJukIYgf0fPsMMR_1ipEWO_qou2keOJ_YcRfGATSHhfJrSPhg6yNE"
      }
    }
  }

  tags = local.tags

  lifecycle {
    ignore_changes = [secret, template[0].container[0].image]
  }
}
