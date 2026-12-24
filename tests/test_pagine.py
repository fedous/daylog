import re

import pytest


def test_la_home_mostra_daylog_e_carica_htmx(client):
    risposta = client.get("/")

    assert risposta.status_code == 200
    assert risposta.headers["content-type"].startswith("text/html")
    assert "<title>daylog</title>" in risposta.text
    assert '<script src="/static/htmx.min.js"' in risposta.text


def test_htmx_viene_servito_come_file_statico(client):
    risposta = client.get("/static/htmx.min.js")

    assert risposta.status_code == 200
    assert "javascript" in risposta.headers["content-type"]
    assert risposta.text.startswith("var htmx=")


def test_la_home_carica_pico_e_poi_il_nostro_css(client):
    pagina = client.get("/").text

    pico = pagina.index('<link rel="stylesheet" href="/static/pico.classless.min.css">')
    nostro = pagina.index('<link rel="stylesheet" href="/static/style.css">')
    # Il nostro va dopo: a parità di selettore vince l'ultima regola letta
    assert pico < nostro


@pytest.mark.parametrize("file", ["pico.classless.min.css", "style.css"])
def test_i_css_vengono_serviti_come_file_statici(client, file):
    risposta = client.get(f"/static/{file}")

    assert risposta.status_code == 200
    assert risposta.headers["content-type"].startswith("text/css")


def voci_del_menu(pagina: str) -> dict[str, str | None]:
    """Le voci del menu: l'indirizzo di ognuna e il suo aria-current, se è quella in cui si è."""
    menu = pagina.split('<nav aria-label="Pagine">')[1].split("</nav>")[0]
    return {
        indirizzo: corrente or None
        for indirizzo, corrente in re.findall(r'<a href="([^"]+)"(?: aria-current="(\w+)")?>', menu)
    }


# "page" è la pagina stessa, "true" una pagina che si apre da lì
@pytest.mark.parametrize(
    ("pagina", "voce", "corrente"),
    [
        ("/", "/", "page"),
        ("/days/2026-11-15", "/", "true"),
        ("/habits", "/", "true"),
        ("/digest", "/digest", "page"),
        ("/sources", "/digest", "true"),
        ("/history", "/history", "page"),
    ],
)
def test_ogni_pagina_ha_il_menu_con_la_sua_voce_in_evidenza(client, pagina, voce, corrente):
    attese = {"/": None, "/digest": None, "/history": None, voce: corrente}

    assert voci_del_menu(client.get(pagina).text) == attese
