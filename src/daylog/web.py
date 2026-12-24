"""Quello che serve a tutte le pagine: i template Jinja2."""

from collections.abc import Iterable
from datetime import date
from itertools import groupby
from pathlib import Path

from fastapi.templating import Jinja2Templates

CARTELLA = Path(__file__).parent

templates = Jinja2Templates(directory=CARTELLA / "templates")

# strftime usa la lingua del sistema, e nel container non c'è l'italiano
GIORNI = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
MESI = [
    "gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno",
    "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre",
]  # fmt: skip


def giorno(day: date) -> str:
    """Il giorno per esteso: "lunedì 16 novembre"."""
    return f"{GIORNI[day.weekday()]} {day.day} {MESI[day.month - 1]}"


def giorno_breve(day: date) -> str:
    """Il giorno in poco spazio: "lun 16"."""
    return f"{GIORNI[day.weekday()][:3]} {day.day}"


def per_mese(days: Iterable[date]) -> list[tuple[str, list[date]]]:
    """I giorni divisi per mese, nell'ordine in cui arrivano: [("dic", [...]), ("gen", [...])]."""
    mesi = groupby(days, key=lambda day: (day.year, day.month))
    return [(MESI[month - 1][:3], list(group)) for (_, month), group in mesi]


templates.env.filters["giorno"] = giorno
templates.env.filters["giorno_breve"] = giorno_breve
templates.env.filters["per_mese"] = per_mese
