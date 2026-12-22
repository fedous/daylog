"""Le iscrizioni alle notifiche push, provate via HTTP: il browser le manda, daylog le tiene.

Il permesso e l'iscrizione vera li gestisce il browser: si provano a mano in Chrome.
"""

import pytest
from easyauth import INTESTAZIONE

from daylog import push

ENDPOINT = "https://fcm.googleapis.com/fcm/send/telefono"


def iscrizione(endpoint: str = ENDPOINT, p256dh: str = "chiave", auth: str = "segreto") -> dict:
    """Quello che dà PushSubscription.toJSON() nel browser."""
    return {
        "endpoint": endpoint,
        "expirationTime": None,
        "keys": {"p256dh": p256dh, "auth": auth},
    }


def test_un_iscrizione_mandata_dal_browser_si_salva(client, sessione, io):
    risposta = client.post("/push/subscriptions", json=iscrizione())

    assert risposta.status_code == 204
    [salvata] = push.list_subscriptions(sessione, io.id)
    assert (salvata.endpoint, salvata.p256dh, salvata.auth) == (ENDPOINT, "chiave", "segreto")


def test_ripetere_l_iscrizione_aggiorna_le_chiavi_senza_doppioni(client, sessione, io):
    client.post("/push/subscriptions", json=iscrizione())

    risposta = client.post("/push/subscriptions", json=iscrizione(p256dh="nuova", auth="nuovo"))

    assert risposta.status_code == 204
    [salvata] = push.list_subscriptions(sessione, io.id)
    assert (salvata.p256dh, salvata.auth) == ("nuova", "nuovo")


def test_un_iscrizione_si_puo_togliere_e_le_altre_restano(client, sessione, io):
    computer = "https://fcm.googleapis.com/fcm/send/computer"
    client.post("/push/subscriptions", json=iscrizione())
    client.post("/push/subscriptions", json=iscrizione(computer))

    risposta = client.request("DELETE", "/push/subscriptions", json={"endpoint": ENDPOINT})

    assert risposta.status_code == 204
    assert [s.endpoint for s in push.list_subscriptions(sessione, io.id)] == [computer]


def test_non_si_toglie_l_iscrizione_di_un_altro_utente(client, sessione, altro):
    push.subscribe(sessione, altro.id, ENDPOINT, "chiave", "segreto")

    client.request("DELETE", "/push/subscriptions", json={"endpoint": ENDPOINT})

    assert len(push.list_subscriptions(sessione, altro.id)) == 1


@pytest.mark.parametrize("metodo", ["POST", "DELETE"])
def test_senza_login_le_iscrizioni_rispondono_401(client, metodo):
    del client.headers[INTESTAZIONE]

    risposta = client.request(metodo, "/push/subscriptions", json=iscrizione())

    assert risposta.status_code == 401
