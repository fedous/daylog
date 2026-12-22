"""La rassegna del mattino: i titoli nuovi delle fonti, divisi per argomento."""

from daylog.digest.job import run
from daylog.digest.service import compose, headlines_of, neighbours

__all__ = ["compose", "headlines_of", "neighbours", "run"]
