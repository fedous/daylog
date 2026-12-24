"""La pagina delle fonti: elenco per argomento, aggiunta, modifica ed eliminazione."""

from collections.abc import Callable
from itertools import groupby
from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from daylog import sources
from daylog.deps import SessionDep, UserIdDep
from daylog.web import templates

router = APIRouter(prefix="/sources")

EMPTY_FIELD = "Il nome e l'argomento non possono essere vuoti."


def get_discover() -> Callable[[str], sources.FoundSource]:
    """La ricerca della fonte: una dependency, così i test la puntano ai siti finti."""
    return sources.discover


DiscoverDep = Annotated[Callable[[str], sources.FoundSource], Depends(get_discover)]


def back_to_list() -> RedirectResponse:
    return RedirectResponse("/sources", status_code=303)


def render_page(
    request: Request,
    session: Session,
    user_id: int,
    error: str | None = None,
    url: str = "",
    topic: str = "",
    wrong_source: int | None = None,
) -> HTMLResponse:
    """L'elenco; con un errore lo stato è 422, e il form tiene quello che era stato scritto.

    wrong_source: la fonte che si stava modificando. Senza, l'errore è del form per aggiungerne una.
    """
    found = sources.list_sources(session, user_id)
    context = {
        # La lista è già in ordine di argomento, come serve a groupby
        "topics": [(name, list(group)) for name, group in groupby(found, lambda s: s.topic)],
        "error": error,
        "url": url,
        "topic": topic,
        "wrong_source": wrong_source,
    }
    status_code = 422 if error else 200
    return templates.TemplateResponse(request, "sources.html", context, status_code=status_code)


@router.get("", response_class=HTMLResponse)
def sources_page(request: Request, session: SessionDep, user_id: UserIdDep):
    return render_page(request, session, user_id)


@router.post("")
def add(
    request: Request,
    session: SessionDep,
    user_id: UserIdDep,
    discover: DiscoverDep,
    url: Annotated[str, Form()],
    topic: Annotated[str, Form()],
):
    try:
        found = discover(url)
        sources.add(session, user_id, found.name, found.url, topic)
    except sources.SourceUnavailable as e:
        error = f"Non riesco a leggere questo indirizzo: {e}."
    except sources.NotASource:
        error = "Su questo sito non ho trovato un feed. Prova con l'indirizzo esatto del feed RSS."
    except sources.DuplicateSource:
        error = f"«{found.name}» è già tra le fonti."
    except sources.EmptySourceField:
        error = EMPTY_FIELD
    else:
        return back_to_list()
    return render_page(request, session, user_id, error, url, topic)


@router.post("/{source_id}")
def update(
    request: Request,
    session: SessionDep,
    user_id: UserIdDep,
    source_id: int,
    name: Annotated[str, Form()],
    topic: Annotated[str, Form()],
):
    try:
        sources.update(session, user_id, source_id, name=name, topic=topic)
    except sources.EmptySourceField:
        return render_page(request, session, user_id, EMPTY_FIELD, wrong_source=source_id)
    return back_to_list()


@router.post("/{source_id}/active")
def set_active(
    session: SessionDep, user_id: UserIdDep, source_id: int, active: Annotated[bool, Form()]
):
    sources.set_active(session, user_id, source_id, active)
    return back_to_list()


@router.post("/{source_id}/delete")
def delete(session: SessionDep, user_id: UserIdDep, source_id: int):
    sources.delete(session, user_id, source_id)
    return back_to_list()
