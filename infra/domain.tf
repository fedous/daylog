# L'indirizzo pubblico: https://daylog.fedous.com. Il DNS sta fuori da Terraform, dal registrar:
#   CNAME  daylog        -> il fqdn dell'app (azurecontainerapps.io)
#   TXT    asuid.daylog  -> il codice di verifica dell'app (customDomainVerificationId)
# I record devono esistere prima dell'apply, o Azure rifiuta il dominio.

resource "azurerm_container_app_custom_domain" "daylog" {
  name             = "daylog.fedous.com"
  container_app_id = azurerm_container_app.daylog.id
  # Non basta a collegare il certificato: la prima volta, quando è pronto, si fa a mano con
  # az containerapp hostname bind -n daylog -g daylog --environment daylog-env \
  #   --hostname daylog.fedous.com --certificate daylog-fedous-com
  certificate_binding_type = "Auto"

  # Cambiano con il collegamento: senza ignore_changes il dominio verrebbe ricreato
  lifecycle {
    ignore_changes = [certificate_binding_type, container_app_environment_certificate_id]
  }
}

# Gratuito, e Azure lo rinnova finché il CNAME punta direttamente all'app
resource "azurerm_container_app_environment_managed_certificate" "daylog" {
  name                         = "daylog-fedous-com"
  container_app_environment_id = azurerm_container_app_environment.daylog.id
  subject_name                 = azurerm_container_app_custom_domain.daylog.name
  # Con HTTP il controllo passerebbe dall'app, che sta dietro il login
  domain_control_validation = "CNAME"

  tags = local.tags
}
