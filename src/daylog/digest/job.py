import logging
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import datetime

from sqlalchemy.orm import Session

from daylog import push, sources, users
from daylog.db.models import DigestHeadline
from daylog.deps import ROME
from daylog.digest.service import Reader, compose, headlines_of

logger = logging.getLogger(__name__)

# Il cron di Azure conosce solo UTC: il job parte alle 5 e alle 6, e una delle due sono le 7 a Roma
DIGEST_HOUR = 7
# Dalle 7 alle 19: più tardi la rassegna del mattino non è più una novità
TTL_SECONDS = 12 * 60 * 60


def run(
    open_session: Callable[[], AbstractContextManager[Session]],
    user_email: str,
    vapid: push.Vapid,
    now: datetime,
    read: Reader = sources.read,
    any_time: bool = False,
) -> bool:
    """Prepara la rassegna di oggi e avvisa i browser iscritti. False se un invio è fallito."""
    local = now.astimezone(ROME)
    if not any_time and local.hour != DIGEST_HOUR:
        logger.info("non è l'ora della rassegna")
        return True
    # Due sessioni, cioè due transazioni: se gli invii si rompono la rassegna è già salvata
    with open_session() as session:
        user_id = users.get_or_create(session, user_email).id
        if headlines_of(session, user_id, local.date()):
            logger.info("la rassegna di oggi c'è già")
            return True
        message = _message(compose(session, user_id, local.date(), now, read))
    if message is None:
        logger.info("nessun titolo nuovo: niente rassegna")
        return True
    with open_session() as session:
        return push.send_to_all(session, user_id, message, vapid, ttl=TTL_SECONDS)


def _message(headlines: list[DigestHeadline]) -> dict[str, str] | None:
    if not headlines:
        return None
    titles, topics = len(headlines), len({h.topic for h in headlines})
    body = (
        f"{titles} {'titolo' if titles == 1 else 'titoli'}"
        f" in {topics} {'argomento' if topics == 1 else 'argomenti'}"
    )
    # url e tag li legge sw.js: la pagina da aprire, e quale notifica vecchia sostituire
    return {"title": "Rassegna pronta", "body": body, "url": "/digest", "tag": "rassegna"}
