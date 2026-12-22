"""Le iscrizioni alle notifiche push: le manda il JavaScript della pagina, in JSON."""

from fastapi import APIRouter
from pydantic import BaseModel

from daylog import push
from daylog.deps import SessionDep, UserIdDep

router = APIRouter()


class Keys(BaseModel):
    """Le chiavi del browser: con queste il server cifra la notifica, e solo lui la legge."""

    p256dh: str
    auth: str


class Subscription(BaseModel):
    """PushSubscription.toJSON() del browser; expirationTime non serve e si ignora."""

    endpoint: str
    keys: Keys


class Endpoint(BaseModel):
    """Per togliere un'iscrizione basta il suo indirizzo."""

    endpoint: str


@router.post("/push/subscriptions", status_code=204)
def post_subscription(session: SessionDep, user_id: UserIdDep, body: Subscription) -> None:
    push.subscribe(session, user_id, body.endpoint, body.keys.p256dh, body.keys.auth)


@router.delete("/push/subscriptions", status_code=204)
def delete_subscription(session: SessionDep, user_id: UserIdDep, body: Endpoint) -> None:
    push.unsubscribe(session, user_id, body.endpoint)
