"""L'intestazione che Easy Auth di Container Apps aggiunge alle richieste autenticate (ADR-DAY-008).

X-MS-CLIENT-PRINCIPAL è un JSON in base64 con i claim dell'utente:
https://learn.microsoft.com/azure/app-service/configure-authentication-user-identities
"""

import base64
import json

INTESTAZIONE = "X-MS-CLIENT-PRINCIPAL"


def principal(email: str, tipo: str = "email") -> str:
    """Il valore di X-MS-CLIENT-PRINCIPAL per un utente Google con questa email."""
    dati = {
        "auth_typ": "google",
        "claims": [
            {"typ": "sub", "val": "112233445566778899000"},
            {"typ": tipo, "val": email},
        ],
        "name_typ": "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name",
        "role_typ": "http://schemas.microsoft.com/ws/2008/06/identity/claims/role",
    }
    return base64.b64encode(json.dumps(dati).encode()).decode()
