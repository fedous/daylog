import logging
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import asdict
from datetime import datetime

from sqlalchemy.orm import Session

from daylog import push, users
from daylog.deps import ROME
from daylog.reminders.schedule import is_reminder_time
from daylog.reminders.service import get_reminder

logger = logging.getLogger(__name__)

# Dalle 21 a mezzanotte: il giorno dopo il promemoria non serve più
TTL_SECONDS = 3 * 60 * 60


def run(
    open_session: Callable[[], AbstractContextManager[Session]],
    user_email: str,
    vapid: push.Vapid,
    now: datetime,
) -> bool:
    """Manda il promemoria di oggi a tutti i browser iscritti. False se un invio è fallito."""
    sent = gone = failed = 0
    if not is_reminder_time(now):
        logger.info("non è l'ora del promemoria")
        return True
    with open_session() as session:
        user = users.get_or_create(session, user_email)
        reminder = get_reminder(session, user.id, now.astimezone(ROME).date())
        if reminder is None:
            logger.info("nessuna abitudine mancante: niente promemoria")
            return True
        for subscription in push.list_subscriptions(session, user.id):
            try:
                push.send(subscription, asdict(reminder), vapid, ttl=TTL_SECONDS)
                sent += 1
            except push.SubscriptionGone:
                push.unsubscribe(session, user.id, subscription.endpoint)
                gone += 1
            except push.PushFailed as exc:
                logger.error("notifica non inviata", extra={"reason": str(exc)})
                failed += 1
    logger.info("promemoria inviato", extra={"sent": sent, "gone": gone, "failed": failed})
    return failed == 0
