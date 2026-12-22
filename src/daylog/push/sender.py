"""L'invio di una notifica: la cifra per il browser, la firma con VAPID e la manda."""

import json
from dataclasses import dataclass, field

import requests
from pywebpush import WebPushException, webpush

from daylog.db.models import PushSubscription

TIMEOUT_SECONDS = 10


class SubscriptionGone(Exception):
    """Il browser non è più iscritto (404 o 410): l'iscrizione va cancellata."""


class PushFailed(Exception):
    """La notifica non è partita, ma l'iscrizione può essere ancora buona."""


@dataclass(frozen=True)
class Vapid:
    """L'identità di daylog per i servizi push: la chiave che firma e un contatto (URL o mailto)."""

    # repr=False: la chiave non finisce per sbaglio in un log o in un errore
    private_key: str = field(repr=False)
    subject: str


def send(subscription: PushSubscription, message: dict[str, str], vapid: Vapid, ttl: int) -> None:
    """Manda la notifica. ttl: per quanti secondi tenerla se il telefono è spento."""
    try:
        webpush(
            subscription_info={
                "endpoint": subscription.endpoint,
                "keys": {"p256dh": subscription.p256dh, "auth": subscription.auth},
            },
            data=json.dumps(message),
            vapid_private_key=vapid.private_key,
            vapid_claims={"sub": vapid.subject},
            ttl=ttl,
            timeout=TIMEOUT_SECONDS,
        )
    except WebPushException as exc:
        if exc.status_code in (404, 410):
            raise SubscriptionGone from exc
        # Solo lo stato: il testo dell'errore può contenere l'indirizzo dell'iscrizione
        raise PushFailed(f"risposta {exc.status_code}") from exc
    except requests.RequestException as exc:
        raise PushFailed(type(exc).__name__) from exc
