terraform {
  required_version = "~> 1.17"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 5.16"
    }
    # Solo per Easy Auth, che azurerm non gestisce
    azapi = {
      source  = "Azure/azapi"
      version = "~> 2.14"
    }
  }

  # Lo stato sta in uno Storage Account privato: si entra solo con il login di Azure
  backend "azurerm" {
    storage_account_name = "stfedoustfstate"
    container_name       = "daylog"
    key                  = "daylog.tfstate"
    use_azuread_auth     = true
  }
}

# La sottoscrizione arriva da ARM_SUBSCRIPTION_ID, le credenziali da az login o da OIDC
provider "azurerm" {
  features {}
  resource_provider_registrations = "none"
}

provider "azapi" {}
