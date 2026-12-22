"""Il comando del Container Apps Job: python -m daylog.reminders (ADR-0012)."""

import sys
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from daylog import logs, push, reminders
from daylog.config import Settings


def main() -> int:
    """Il codice di uscita: con 1 Azure segna l'esecuzione come fallita."""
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
    ok = reminders.run(open_session, settings.user_email, vapid, datetime.now(UTC))
    engine.dispose()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
