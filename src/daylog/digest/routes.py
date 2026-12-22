"""La pagina della rassegna: quella di oggi e quelle passate."""

from datetime import date
from itertools import groupby

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from daylog import digest, sources
from daylog.deps import ROME, SessionDep, TodayDep, UserIdDep
from daylog.web import templates

router = APIRouter(prefix="/digest")


def render_digest(
    request: Request, session: Session, user_id: int, day: date, today: date
) -> HTMLResponse:
    headlines = digest.headlines_of(session, user_id, day)
    previous, following = digest.neighbours(session, user_id, day)
    context = {
        "day": day,
        "today": today,
        # I titoli sono già in ordine di argomento, come serve a groupby
        "topics": [(name, list(group)) for name, group in groupby(headlines, lambda h: h.topic)],
        "previous": previous,
        "following": following,
        "has_sources": bool(sources.list_sources(session, user_id, active_only=True)),
        "rome": ROME,
    }
    return templates.TemplateResponse(request, "digest.html", context)


@router.get("", response_class=HTMLResponse)
def today_digest(request: Request, session: SessionDep, user_id: UserIdDep, today: TodayDep):
    return render_digest(request, session, user_id, today, today)


@router.get("/{day}", response_class=HTMLResponse)
def past_digest(
    request: Request, session: SessionDep, user_id: UserIdDep, today: TodayDep, day: date
):
    return render_digest(request, session, user_id, day, today)
