import logging
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from functools import partial
from itertools import chain, groupby, islice, zip_longest

from sqlalchemy import select
from sqlalchemy.orm import Session

from daylog import sources
from daylog.db.models import DigestHeadline, Source
from daylog.sources import Headline

logger = logging.getLogger(__name__)

WINDOW = timedelta(days=1)
MAX_PER_TOPIC = 5
# Qualcuno in più del necessario: i titoli già usciti si scartano dopo la lettura
MAX_PER_SOURCE = 2 * MAX_PER_TOPIC
PARALLEL_READS = 4

type Reader = Callable[[str, datetime, datetime, int], list[Headline]]


def headlines_of(session: Session, user_id: int, day: date) -> list[DigestHeadline]:
    """La rassegna di un giorno, in ordine. Vuota se quel giorno non c'è stata."""
    query = (
        select(DigestHeadline)
        .where(DigestHeadline.user_id == user_id, DigestHeadline.day == day)
        .order_by(DigestHeadline.position)
    )
    return list(session.scalars(query))


def neighbours(session: Session, user_id: int, day: date) -> tuple[date | None, date | None]:
    """I giorni della rassegna precedente e della successiva: quelli senza si saltano."""
    days = select(DigestHeadline.day).where(DigestHeadline.user_id == user_id)
    before = days.where(DigestHeadline.day < day).order_by(DigestHeadline.day.desc())
    after = days.where(DigestHeadline.day > day).order_by(DigestHeadline.day)
    return session.scalar(before.limit(1)), session.scalar(after.limit(1))


def compose(
    session: Session, user_id: int, day: date, now: datetime, read: Reader = sources.read
) -> list[DigestHeadline]:
    """Prepara e salva la rassegna del giorno. Se c'è già, ridà quella senza leggere le fonti."""
    if existing := headlines_of(session, user_id, day):
        return existing
    followed = sources.list_sources(session, user_id, active_only=True)
    # In parallelo: una fonte lenta non fa aspettare le altre. La sessione resta fuori dai thread
    with ThreadPoolExecutor(PARALLEL_READS) as pool:
        read_one = partial(_read_or_skip, read, now)
        found = list(pool.map(read_one, [s.id for s in followed], [s.url for s in followed]))

    seen = _already_published(session, user_id, chain.from_iterable(found))
    chosen: list[DigestHeadline] = []
    # list_sources è già in ordine di argomento, come serve a groupby
    for topic, group in groupby(zip(followed, found, strict=True), lambda pair: pair[0].topic):
        for source, headline in islice(_alternate(group, seen), MAX_PER_TOPIC):
            chosen.append(
                DigestHeadline(
                    user_id=user_id,
                    day=day,
                    position=len(chosen) + 1,
                    topic=topic,
                    source_name=source.name,
                    title=headline.title,
                    url=headline.url,
                    published_at=headline.published,
                )
            )
    session.add_all(chosen)
    session.flush()
    return chosen


def _read_or_skip(read: Reader, now: datetime, source_id: int, url: str) -> list[Headline]:
    """I titoli della fonte, o nessuno se non si legge.

    Exception e non solo i nostri errori: un feed scritto male può rompere il parser in modi
    imprevisti, e non deve costare la rassegna intera.
    """
    try:
        return read(url, now - WINDOW, now, MAX_PER_SOURCE)
    except Exception as exc:
        logger.warning(
            "fonte non letta", extra={"source_id": source_id, "error": type(exc).__name__}
        )
        return []


def _already_published(session: Session, user_id: int, headlines: Iterable[Headline]) -> set[str]:
    """I link di questi titoli già usciti in una rassegna passata."""
    query = select(DigestHeadline.url).where(
        DigestHeadline.user_id == user_id, DigestHeadline.url.in_({h.url for h in headlines})
    )
    return set(session.scalars(query))


def _alternate(
    group: Iterable[tuple[Source, list[Headline]]], seen: set[str]
) -> Iterable[tuple[Source, Headline]]:
    """Un titolo per fonte a turno, saltando i link già visti e segnando quelli nuovi."""
    columns = [[(source, headline) for headline in headlines] for source, headlines in group]
    for pair in chain.from_iterable(zip_longest(*columns)):
        if pair and pair[1].url not in seen:
            seen.add(pair[1].url)
            yield pair
