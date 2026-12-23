"""Chi sta facendo la richiesta: l'utente che Easy Auth di Container Apps ha autenticato
(ADR-DAY-008).

Easy Auth fa il login con Google prima che la richiesta arrivi all'app, e passa l'utente
nell'intestazione X-MS-CLIENT-PRINCIPAL. L'app controlla che sia l'utente ammesso.
"""

import base64
import binascii
import json
import logging

from starlette.datastructures import Headers

logger = logging.getLogger(__name__)

INTESTAZIONE = "X-MS-CLIENT-PRINCIPAL"
# I nomi con cui può arrivare l'email: quello di Google e quello della mappatura di Easy Auth
EMAIL_CLAIMS = ("email", "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/emailaddress")


class NotAuthenticated(Exception):
    """Manca un utente autenticato da Easy Auth."""


class Forbidden(Exception):
    """L'utente è autenticato, ma non è quello ammesso."""


def authenticated_email(headers: Headers) -> str:
    """L'email dell'utente autenticato, letta dalle intestazioni di Easy Auth."""
    if INTESTAZIONE not in headers:
        raise NotAuthenticated
    # Un JSON in base64: {"auth_typ": "google", "claims": [{"typ": ..., "val": ...}], ...}
    try:
        principal = json.loads(base64.b64decode(headers[INTESTAZIONE], validate=True))
        claims = {claim["typ"]: claim["val"] for claim in principal["claims"]}
    # Un'intestazione rovinata vale come nessuna intestazione: 401, non 500.
    # binascii.Error: non è base64; ValueError: non è JSON (o non è UTF-8);
    # KeyError e TypeError: il JSON non ha la forma attesa
    except (binascii.Error, ValueError, KeyError, TypeError) as exc:
        raise NotAuthenticated from exc
    for tipo in EMAIL_CLAIMS:
        if tipo in claims:
            return claims[tipo]
    # Solo i nomi dei claim, mai i valori: nei log niente dati personali
    logger.warning("nessuna email tra i claim di Easy Auth", extra={"claim_types": list(claims)})
    raise NotAuthenticated


def check_allowed(email: str, allowed: str) -> None:
    """L'allowlist: un'email sola, quella dell'utente unico.

    Normalizzata come in users.get_or_create: "Io@Example.com" è lo stesso utente.
    """
    if email.strip().lower() != allowed.strip().lower():
        raise Forbidden
