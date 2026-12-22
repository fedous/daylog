# Da TF_VAR_user_email. sensitive: i log della CD sono pubblici, e lì l'email non deve comparire
variable "user_email" {
  description = "L'email dell'unico utente ammesso (DAYLOG_USER_EMAIL)."
  type        = string
  sensitive   = true
}

locals {
  # Scritti qui e non letti da Azure: la CD non ha il permesso di leggere il gruppo, e non le serve
  resource_group = "daylog"
  location       = "germanywestcentral"

  tags = { progetto = "daylog" }

  # Serve solo a creare le risorse da zero: poi l'immagine la cambia la CD, e Terraform la ignora
  initial_image = "mcr.microsoft.com/k8se/quickstart:latest"
}
