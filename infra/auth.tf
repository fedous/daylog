# Easy Auth: il login con Google davanti all'app
resource "azapi_resource" "auth" {
  type      = "Microsoft.App/containerApps/authConfigs@2025-01-01"
  name      = "current"
  parent_id = azurerm_container_app.daylog.id

  body = {
    properties = {
      platform = {
        enabled = true
      }
      globalValidation = {
        unauthenticatedClientAction = "RedirectToLoginPage"
        redirectToProvider          = "google"
        # Quello che serve senza login: la probe e i file della PWA
        excludedPaths = ["/healthz", "/sw.js", "/offline", "/static/*"]
      }
      httpSettings = {
        requireHttps = true
      }
      identityProviders = {
        google = {
          registration = {
            # Non è un segreto: compare nell'indirizzo della pagina di login
            clientId                = "64994702940-2ghqddcvijvl26mlab38fafnrfq7o80l.apps.googleusercontent.com"
            clientSecretSettingName = "google-client-secret"
          }
          login = {
            scopes = ["openid", "email", "profile"]
          }
        }
      }
      login = {
        preserveUrlFragmentsForLogins = false
      }
      encryptionSettings = {}
    }
  }

  # Senza, l'app resterebbe aperta a chiunque
  lifecycle {
    prevent_destroy = true
  }
}
