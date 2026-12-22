from datetime import datetime

from daylog.deps import ROME

REMINDER_HOUR = 21


def is_reminder_time(now: datetime) -> bool:
    """Se a Roma è l'ora del promemoria.

    Il cron di Azure conosce solo UTC, quindi il job parte alle 19 e alle 20 UTC: una delle due
    sono le 21 a Roma, quale dipende dall'ora legale.
    """
    return now.astimezone(ROME).hour == REMINDER_HOUR
