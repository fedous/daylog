"""Quello che serve ai comandi dei Container Apps Job: configurazione, database e chiavi VAPID."""

from collections.abc import Callable, Generator
from contextlib import AbstractContextManager, contextmanager
from datetime import UTC, datetime

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from daylog import logs, push
from daylog.config import Settings

type OpenSession = Callable[[], AbstractContextManager[Session]]


def run_job(run: Callable[[OpenSession, str, push.Vapid, datetime], bool]) -> int:
    """Lancia il job adesso. Dà il codice di uscita: con 1 Azure segna l'esecuzione fallita."""
    logs.configure()
    settings = Settings()
    if settings.vapid_private_key is None or settings.vapid_subject is None:
        raise SystemExit("Servono DAYLOG_VAPID_PRIVATE_KEY e DAYLOG_VAPID_SUBJECT")
    # create_engine non si collega: la connessione parte solo alla prima query
    engine = create_engine(settings.database_url)

    @contextmanager
    def open_session() -> Generator[Session]:
        with Session(engine) as session, session.begin():
            yield session

    vapid = push.Vapid(settings.vapid_private_key.get_secret_value(), settings.vapid_subject)
    ok = run(open_session, settings.user_email, vapid, datetime.now(UTC))
    engine.dispose()
    return 0 if ok else 1
