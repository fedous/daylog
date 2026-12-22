import logging

from sqlalchemy.orm import Session

from daylog.push.sender import PushFailed, SubscriptionGone, Vapid, send
from daylog.push.service import list_subscriptions, unsubscribe

logger = logging.getLogger(__name__)


def send_to_all(
    session: Session, user_id: int, message: dict[str, str], vapid: Vapid, ttl: int
) -> bool:
    """Manda la notifica a tutti i browser dell'utente. False se un invio è fallito.

    Un errore su un browser non ferma gli altri; le iscrizioni scadute si cancellano.
    """
    sent = gone = failed = 0
    for subscription in list_subscriptions(session, user_id):
        try:
            send(subscription, message, vapid, ttl=ttl)
            sent += 1
        except SubscriptionGone:
            unsubscribe(session, user_id, subscription.endpoint)
            gone += 1
        except PushFailed as exc:
            logger.error("notifica non inviata", extra={"reason": str(exc)})
            failed += 1
    logger.info("notifiche inviate", extra={"sent": sent, "gone": gone, "failed": failed})
    return failed == 0
