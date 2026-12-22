# Il monitoraggio: i log conservati e gli avvisi via email. L'archivio dei log e il destinatario
# sono condivisi con altri progetti: esistono già, nel gruppo "base", e qui si usano soltanto.

# Solo per l'ID della sottoscrizione, che non sta nel codice
data "azurerm_client_config" "current" {}

locals {
  base_group   = "/subscriptions/${data.azurerm_client_config.current.subscription_id}/resourceGroups/base"
  log_archive  = "${local.base_group}/providers/Microsoft.OperationalInsights/workspaces/log-base"
  email_alerts = "${local.base_group}/providers/Microsoft.Insights/actionGroups/avvisi-email"
}

# I log di app e job. Restano fuori quelli HTTP, che registrerebbero ogni richiesta
resource "azurerm_monitor_diagnostic_setting" "logs" {
  name                       = "log-base"
  target_resource_id         = azurerm_container_app_environment.daylog.id
  log_analytics_workspace_id = local.log_archive

  # Quello che scrive il codice
  enabled_log {
    category = "ContainerAppConsoleLogs"
  }
  # Quello che scrive Azure: avvii, arresti, immagini non trovate
  enabled_log {
    category = "ContainerAppSystemLogs"
  }
}

# Un'esecuzione fallita di uno dei job
resource "azurerm_monitor_metric_alert" "job_failed" {
  for_each = {
    reminder = {
      job         = azurerm_container_app_job.reminder
      description = "Il promemoria serale è fallito: la notifica può non essere arrivata."
    }
    digest = {
      job         = azurerm_container_app_job.digest
      description = "La rassegna del mattino è fallita: può mancare la rassegna o la notifica."
    }
    migrate = {
      job         = azurerm_container_app_job.migrate
      description = "Le migrazioni sono fallite: il deploy si è fermato prima di aggiornare l'app."
    }
  }

  name                = "${each.value.job.name}-fallito"
  description         = each.value.description
  resource_group_name = local.resource_group
  scopes              = [each.value.job.id]
  severity            = 1
  frequency           = "PT5M"
  window_size         = "PT15M"

  criteria {
    metric_namespace = "Microsoft.App/jobs"
    metric_name      = "Executions"
    # Total e non Maximum: con Maximum la regola non è mai scattata, provato con un job che fallisce
    aggregation = "Total"
    operator    = "GreaterThan"
    threshold   = 0

    dimension {
      name     = "state"
      operator = "Include"
      values   = ["Failed"]
    }
  }

  action {
    action_group_id = local.email_alerts
  }

  tags = local.tags
}

# Con un solo utente anche un errore solo conta
resource "azurerm_monitor_metric_alert" "server_errors" {
  name                = "daylog-errori-5xx"
  description         = "L'app ha risposto con un errore 5xx."
  resource_group_name = local.resource_group
  scopes              = [azurerm_container_app.daylog.id]
  severity            = 2
  frequency           = "PT5M"
  window_size         = "PT15M"

  criteria {
    metric_namespace = "Microsoft.App/containerApps"
    metric_name      = "Requests"
    aggregation      = "Total"
    operator         = "GreaterThan"
    threshold        = 0

    dimension {
      name     = "statusCodeCategory"
      operator = "Include"
      values   = ["5xx"]
    }
  }

  action {
    action_group_id = local.email_alerts
  }

  tags = local.tags
}
