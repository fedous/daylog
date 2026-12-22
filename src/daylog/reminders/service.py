from dataclasses import dataclass
from datetime import date

from sqlalchemy.orm import Session

from daylog import days


@dataclass(frozen=True)
class Reminder:
    """Il testo della notifica: il titolo in grassetto e il corpo sotto."""

    title: str
    body: str


def get_reminder(session: Session, user_id: int, day: date) -> Reminder | None:
    """Il promemoria con le abitudini attive senza spunta in quel giorno; None se non ne manca."""
    missing = [row.habit.name for row in days.get_day(session, user_id, day).habits if not row.done]
    if not missing:
        return None
    title = "Ti manca 1 abitudine" if len(missing) == 1 else f"Ti mancano {len(missing)} abitudini"
    return Reminder(title=title, body=", ".join(missing))
