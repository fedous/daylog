from typing import Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configurazione letta dalle variabili d'ambiente o dal file .env.

    Le variabili di daylog hanno il prefisso DAYLOG_ (es. DAYLOG_USER_EMAIL), tranne DATABASE_URL,
    il nome che usano le piattaforme gestite. I default sono quelli dello sviluppo in locale.
    """

    model_config = SettingsConfigDict(env_file=".env", env_prefix="DAYLOG_")

    # Il Postgres di compose.yaml. Con un alias il prefisso non si applica.
    database_url: str = Field(
        default="postgresql+psycopg://daylog:daylog@127.0.0.1:5432/daylog",
        validation_alias="DATABASE_URL",
    )
    # In fase 2 l'utente è uno solo, cercato o creato all'avvio (ADR-DAY-005)
    user_email: str = "io@example.com"
    # Fino a quanti giorni fa si cambiano spunte e note
    edit_window_days: int = Field(default=7, ge=0)
    # Solo in locale, dove Easy Auth non c'è: senza intestazione si entra come user_email
    # (ADR-DAY-008)
    dev_login: bool = False
    # Le chiavi VAPID con cui daylog si presenta ai servizi push (ADR-DAY-009). La pubblica la usa
    # la pagina per iscrivere il browser, la privata serve solo ai job.
    # subject è un contatto per chi gestisce il servizio push: mailto: o un URL senza percorso
    # (py_vapid rifiuta https://esempio.it/pagina)
    vapid_public_key: str | None = None
    vapid_private_key: SecretStr | None = None
    vapid_subject: str | None = None
    # Container Apps la imposta da sé in ogni container: dice che si è su Azure, non in locale
    container_app_name: str | None = Field(default=None, validation_alias="CONTAINER_APP_NAME")

    @model_validator(mode="after")
    def dev_login_solo_in_locale(self) -> Self:
        """Il dev login su Azure aprirebbe l'app a chiunque: meglio non partire."""
        if self.dev_login and self.container_app_name:
            raise ValueError("DAYLOG_DEV_LOGIN non si può usare dentro Container Apps")
        return self
