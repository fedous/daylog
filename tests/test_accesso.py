"""L'allowlist (ADR-DAY-008): le pagine private rispondono solo all'utente autenticato da Easy Auth.

La fixture client manda già l'intestazione dell'utente dei test: qui la si toglie o la si cambia.
"""

import base64
import logging

import pytest
from easyauth import INTESTAZIONE, principal


def test_senza_intestazione_di_easy_auth_la_pagina_risponde_401(client):
    del client.headers[INTESTAZIONE]

    risposta = client.get("/")

    assert risposta.status_code == 401


def test_un_altro_account_google_riceve_403(client):
    client.headers[INTESTAZIONE] = principal("intruso@gmail.com")

    risposta = client.get("/")

    assert risposta.status_code == 403


def test_l_email_si_confronta_senza_maiuscole_e_spazi(client):
    # L'utente dei test è io@example.com
    client.headers[INTESTAZIONE] = principal(" Io@Example.COM ")

    risposta = client.get("/")

    assert risposta.status_code == 200


@pytest.mark.parametrize(
    "valore",
    [
        "non-base64!",
        base64.b64encode(b"non json").decode(),
        base64.b64encode(b'{"auth_typ": "google", "claims": []}').decode(),
    ],
    ids=["non-base64", "non-json", "senza-email"],
)
def test_un_intestazione_rovinata_o_senza_email_risponde_401(client, valore):
    client.headers[INTESTAZIONE] = valore

    risposta = client.get("/")

    assert risposta.status_code == 401


def test_l_email_vale_anche_con_il_nome_di_claim_della_mappatura_di_easy_auth(client):
    # Easy Auth può rinominare i claim: non è documentato quale nome arriva per Google
    tipo = "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/emailaddress"
    client.headers[INTESTAZIONE] = principal("io@example.com", tipo=tipo)

    risposta = client.get("/")

    assert risposta.status_code == 200


def test_senza_email_il_log_dice_quali_claim_sono_arrivati_ma_non_i_valori(client, caplog):
    # Serve al primo login vero: si vede come Easy Auth chiama i claim, senza dati personali
    caplog.set_level(logging.WARNING, logger="daylog.auth")
    client.headers[INTESTAZIONE] = principal("io@example.com", tipo="preferred_username")

    client.get("/")

    [record] = [r for r in caplog.records if r.name == "daylog.auth"]
    assert record.claim_types == ["sub", "preferred_username"]
    assert "io@example.com" not in caplog.text
    assert "112233445566778899000" not in caplog.text
