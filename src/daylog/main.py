import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from daylog import auth, days, habits, logs, pwa, sources, users
from daylog.config import Settings
from daylog.days import routes as days_routes
from daylog.digest import routes as digest_routes
from daylog.habits import routes as habits_routes
from daylog.history import routes as history_routes
from daylog.push import routes as push_routes
from daylog.sources import routes as sources_routes
from daylog.web import CARTELLA

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    """Gira una volta all'avvio (prima di yield) e una allo spegnimento (dopo)."""
    # Per primo: da qui in poi tutti i log, anche quelli di uvicorn, escono in JSON su stdout
    logs.configure()
    settings = Settings()
    engine = create_engine(settings.database_url)
    with Session(engine) as session, session.begin():
        # Id ed email vanno letti qui: dopo il commit gli attributi dell'oggetto scadono
        user = users.get_or_create(session, settings.user_email)
        user_id, user_email = user.id, user.email
    app.state.engine = engine
    app.state.user_id = user_id
    # L'allowlist (ADR-DAY-008): l'email già normalizzata da get_or_create
    app.state.user_email = user_email
    app.state.edit_window_days = settings.edit_window_days
    app.state.dev_login = settings.dev_login
    app.state.vapid_public_key = settings.vapid_public_key
    # L'id e non l'email: nei log niente dati personali
    logger.info(
        "daylog avviato",
        extra={"user_id": user_id, "edit_window_days": settings.edit_window_days},
    )
    yield
    engine.dispose()


app = FastAPI(title="daylog", lifespan=lifespan)
app.middleware("http")(logs.access_log)
app.mount("/static", StaticFiles(directory=CARTELLA / "static"), name="static")
app.include_router(days_routes.router)
app.include_router(digest_routes.router)
app.include_router(habits_routes.router)
app.include_router(history_routes.router)
app.include_router(pwa.router)
app.include_router(push_routes.router)
app.include_router(sources_routes.router)


@app.get("/healthz", response_class=PlainTextResponse, include_in_schema=False)
def healthz() -> str:
    """Per le probe di Container Apps: nessuna dependency, così una probe non risveglia Neon."""
    return "ok"


@app.exception_handler(auth.NotAuthenticated)
def not_authenticated(request: Request, exc: auth.NotAuthenticated) -> PlainTextResponse:
    """In produzione Easy Auth manda al login prima: un 401 lo vede solo chi lo aggira."""
    return PlainTextResponse("Accesso non autenticato", status_code=401)


@app.exception_handler(auth.Forbidden)
def forbidden(request: Request, exc: auth.Forbidden) -> PlainTextResponse:
    """Un account Google diverso da quello ammesso (DAYLOG_USER_EMAIL)."""
    return PlainTextResponse("Questo account non può usare daylog", status_code=403)


@app.exception_handler(habits.HabitNotFound)
def habit_not_found(request: Request, exc: habits.HabitNotFound) -> HTMLResponse:
    """Vale per tutte le route: un'abitudine che non c'è, o di un altro utente, è un 404.

    L'eccezione è già uscita dalla route, quindi get_session ha fatto rollback.
    """
    return HTMLResponse("Abitudine non trovata", status_code=404)


@app.exception_handler(sources.SourceNotFound)
def source_not_found(request: Request, exc: sources.SourceNotFound) -> HTMLResponse:
    return HTMLResponse("Fonte non trovata", status_code=404)


@app.exception_handler(days.OutsideEditWindow)
def outside_edit_window(request: Request, exc: days.OutsideEditWindow) -> HTMLResponse:
    """Un giorno troppo indietro (o nel futuro): si legge, ma non si cambia."""
    return HTMLResponse("Questo giorno non si può più modificare", status_code=403)
