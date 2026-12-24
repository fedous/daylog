"""I pannelli delle pagine: le righe che si aprono al tocco (<details>)."""

import re


def pannelli(pagina: str) -> dict[str, bool]:
    """I pannelli che si aprono al tocco: il titolo di ognuno, e se è già aperto."""
    trovati = re.findall(r"<details( open)?>\s*<summary>(.*?)</summary>", pagina, re.DOTALL)
    return {
        " ".join(re.sub(r"<[^>]+>", " ", titolo).split()): bool(aperto)
        for aperto, titolo in trovati
    }
