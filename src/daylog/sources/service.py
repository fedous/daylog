"""Le fonti salvate: ogni utente ha le sue, con un nome e un argomento."""

from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from daylog.db.models import Source

UNIQUE_URL = "uq_sources_user_id_url"


class DuplicateSource(Exception):
    """L'utente segue già questa fonte."""


class EmptySourceField(Exception):
    """Il nome o l'argomento è vuoto, o fatto solo di spazi."""


class SourceNotFound(Exception):
    """La fonte non esiste, o è di un altro utente."""


def list_sources(session: Session, user_id: int, active_only: bool = False) -> list[Source]:
    """Le fonti in ordine alfabetico di argomento e poi di nome."""
    query = (
        select(Source)
        .where(Source.user_id == user_id)
        .order_by(func.lower(Source.topic), func.lower(Source.name), Source.id)
    )
    if active_only:
        query = query.where(Source.active)
    return list(session.scalars(query))


def get_source(session: Session, user_id: int, source_id: int) -> Source:
    query = select(Source).where(Source.id == source_id, Source.user_id == user_id)
    source = session.scalar(query)
    if source is None:
        raise SourceNotFound(source_id)
    return source


def add(session: Session, user_id: int, name: str, url: str, topic: str) -> Source:
    name, topic = _clean(name), _clean(topic)
    source = Source(
        user_id=user_id, name=name, url=url, topic=_same_topic(session, user_id, topic), active=True
    )
    with _unique_url(session):
        session.add(source)
    return source


def update(session: Session, user_id: int, source_id: int, *, name: str, topic: str) -> Source:
    source = get_source(session, user_id, source_id)
    name, topic = _clean(name), _clean(topic)
    source.topic = _same_topic(session, user_id, topic, other_than=source_id)
    source.name = name
    session.flush()
    return source


def set_active(session: Session, user_id: int, source_id: int, active: bool) -> None:
    """Una fonte spenta resta nell'elenco, ma la rassegna non la legge."""
    get_source(session, user_id, source_id).active = active
    session.flush()


def delete(session: Session, user_id: int, source_id: int) -> None:
    session.delete(get_source(session, user_id, source_id))
    session.flush()


def _clean(value: str) -> str:
    value = " ".join(value.split())
    if not value:
        raise EmptySourceField()
    return value


def _same_topic(session: Session, user_id: int, topic: str, other_than: int | None = None) -> str:
    """L'argomento com'è già scritto in un'altra fonte, se cambia solo per le maiuscole."""
    query = select(Source.topic).where(
        Source.user_id == user_id, func.lower(Source.topic) == func.lower(topic)
    )
    if other_than is not None:
        query = query.where(Source.id != other_than)
    return session.scalar(query.limit(1)) or topic


@contextmanager
def _unique_url(session: Session) -> Generator[None]:
    """SAVEPOINT: se la fonte c'è già, la transazione della richiesta resta usabile."""
    try:
        with session.begin_nested():
            yield
    except IntegrityError as e:
        if e.orig.diag.constraint_name == UNIQUE_URL:
            raise DuplicateSource() from e
        raise
