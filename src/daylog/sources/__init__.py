"""Le fonti della rassegna: siti e canali da cui prendere i titoli."""

from daylog.sources.discovery import FoundSource, discover
from daylog.sources.download import SourceUnavailable
from daylog.sources.reader import Headline, NotASource, read
from daylog.sources.service import (
    DuplicateSource,
    EmptySourceField,
    SourceNotFound,
    add,
    delete,
    list_sources,
    set_active,
    update,
)

__all__ = [
    "DuplicateSource",
    "EmptySourceField",
    "FoundSource",
    "Headline",
    "NotASource",
    "SourceNotFound",
    "SourceUnavailable",
    "add",
    "delete",
    "discover",
    "list_sources",
    "read",
    "set_active",
    "update",
]
