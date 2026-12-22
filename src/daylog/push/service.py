from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from daylog.db.models import PushSubscription


def subscribe(session: Session, user_id: int, endpoint: str, p256dh: str, auth: str) -> None:
    """Salva l'iscrizione di un browser. Se c'è già, ne aggiorna le chiavi."""
    upsert = insert(PushSubscription).values(
        endpoint=endpoint, user_id=user_id, p256dh=p256dh, auth=auth
    )
    upsert = upsert.on_conflict_do_update(
        index_elements=[PushSubscription.endpoint],
        set_={
            "user_id": upsert.excluded.user_id,
            "p256dh": upsert.excluded.p256dh,
            "auth": upsert.excluded.auth,
            "updated_at": func.now(),
        },
    )
    session.execute(upsert)


def unsubscribe(session: Session, user_id: int, endpoint: str) -> None:
    """Toglie l'iscrizione, se è dell'utente. Se non c'è, non fa niente."""
    session.execute(
        delete(PushSubscription).where(
            PushSubscription.endpoint == endpoint, PushSubscription.user_id == user_id
        )
    )


def list_subscriptions(session: Session, user_id: int) -> list[PushSubscription]:
    """I browser iscritti dell'utente, dal primo all'ultimo."""
    query = select(PushSubscription).where(PushSubscription.user_id == user_id)
    return list(session.scalars(query.order_by(PushSubscription.created_at)))
