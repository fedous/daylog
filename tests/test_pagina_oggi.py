"""La pagina del giorno, provata via HTTP: stato delle abitudini, nota, finestra e spunte."""

import re
from datetime import timedelta

import pytest

from daylog import days, habits


def test_oggi_mostra_le_abitudini_attive_in_ordine(client, sessione, io):
    habits.create_habit(sessione, io.id, "Meditare", "boolean")
    habits.create_habit(sessione, io.id, "Leggere", "quantity", unit="minuti")
    correre = habits.create_habit(sessione, io.id, "Correre", "boolean")
    habits.archive(sessione, io.id, correre.id)

    risposta = client.get("/")

    assert risposta.status_code == 200
    assert risposta.text.index("Meditare") < risposta.text.index("Leggere")
    assert "Correre" not in risposta.text


def test_un_abitudine_si_no_spuntata_compare_come_fatta(client, sessione, io, oggi, finestra):
    meditare = habits.create_habit(sessione, io.id, "Meditare", "boolean")
    habits.create_habit(sessione, io.id, "Stretching", "boolean")
    days.set_check(sessione, io.id, finestra, meditare.id, oggi)

    pagina = client.get("/").text

    assert pagina.count("checked") == 1
    assert pagina.index("Meditare") < pagina.index("checked") < pagina.index("Stretching")


def test_un_abitudine_con_valore_mostra_il_valore_e_l_unita(client, sessione, io, oggi, finestra):
    lettura = habits.create_habit(sessione, io.id, "Leggere", "quantity", unit="minuti")
    days.set_check(sessione, io.id, finestra, lettura.id, oggi, value=30)

    pagina = client.get("/").text

    assert 'value="30"' in pagina
    assert "minuti" in pagina


def test_oggi_mostra_la_nota_del_giorno(client, sessione, io, oggi, finestra):
    days.set_note(sessione, io.id, finestra, oggi, "Dormito poco, ma ho letto")

    assert "Dormito poco, ma ho letto" in client.get("/").text


def test_un_giorno_passato_mostra_le_sue_spunte(client, sessione, io, oggi, finestra):
    meditare = habits.create_habit(sessione, io.id, "Meditare", "boolean")
    tre_giorni_fa = oggi - timedelta(days=3)
    days.set_check(sessione, io.id, finestra, meditare.id, tre_giorni_fa)

    risposta = client.get(f"/days/{tre_giorni_fa.isoformat()}")

    assert risposta.status_code == 200
    assert "checked" in risposta.text
    assert "checked" not in client.get("/").text


def test_un_giorno_nel_futuro_non_esiste(client, oggi):
    domani = oggi + timedelta(days=1)

    assert client.get(f"/days/{domani.isoformat()}").status_code == 404


def giorni_segnati(pagina: str) -> dict[str, bool]:
    """I quadratini dei giorni prima: la data di ognuno e se l'abitudine era fatta."""
    trovati = re.findall(r'<time datetime="([\d-]+)"( data-done)?[ >]', pagina)
    return {giorno: bool(fatto) for giorno, fatto in trovati}


def test_accanto_a_un_abitudine_ci_sono_i_giorni_prima(client, sessione, io, oggi, finestra):
    meditare = habits.create_habit(sessione, io.id, "Meditare", "boolean")
    for giorni_fa in (0, 1, 4):
        giorno = oggi - timedelta(days=giorni_fa)
        days.set_check(sessione, io.id, finestra, meditare.id, giorno)

    segnati = giorni_segnati(client.get("/").text)

    assert len(segnati) == 90
    assert dict(list(segnati.items())[-6:]) == {
        "2026-11-10": False,
        "2026-11-11": False,
        "2026-11-12": True,
        "2026-11-13": False,
        "2026-11-14": False,
        "2026-11-15": True,
    }


def numeri_del_calendario(pagina: str) -> list[tuple[str, str]]:
    """I numeri sopra le abitudini: l'indirizzo che aprono e il giorno del mese."""
    calendario = pagina.split('<nav aria-label="Giorni">')[1].split("</nav>")[0]
    return re.findall(
        r'<a href="([^"]+)" aria-label="[^"]+"(?: aria-current="date")?>(\d+)</a>', calendario
    )


def test_da_oggi_i_numeri_in_alto_aprono_i_giorni_prima(client):
    numeri = numeri_del_calendario(client.get("/").text)

    assert len(numeri) == 90
    assert numeri[-2:] == [("/days/2026-11-14", "14"), ("/days/2026-11-15", "15")]


def test_da_un_giorno_passato_i_numeri_arrivano_fino_a_oggi(client):
    pagina = client.get("/days/2026-10-30").text
    numeri = numeri_del_calendario(pagina)

    # Anche a cavallo del mese, prima e dopo il giorno aperto
    assert ("/days/2026-10-29", "29") in numeri
    assert numeri[-17:-14] == [
        ("/days/2026-10-31", "31"),
        ("/days/2026-11-01", "1"),
        ("/days/2026-11-02", "2"),
    ]
    assert numeri[-2:] == [("/days/2026-11-15", "15"), ("/", "16")]
    # Il giorno aperto è segnato, una volta sola
    assert re.findall(r'<a href="([^"]+)"[^>]* aria-current="date"', pagina) == ["/days/2026-10-30"]


def test_la_riga_di_un_giorno_passato_conserva_il_calendario_fino_a_oggi(client, sessione, io):
    meditare = habits.create_habit(sessione, io.id, "Meditare", "boolean")

    riga = client.put(f"/days/2026-11-12/checks/{meditare.id}").text

    segnati = giorni_segnati(riga)
    assert list(segnati)[-1] == "2026-11-16"
    # Anche il quadratino del giorno aperto si aggiorna
    assert segnati["2026-11-12"]


@pytest.mark.parametrize(
    ("pagina", "mesi"),
    [
        ("/", ["ago", "set", "ott", "nov"]),
        # A cavallo dell'anno: dicembre viene prima di gennaio
        ("/days/2026-02-10", "nov dic gen feb mar apr mag giu lug ago set ott nov".split()),
    ],
)
def test_sopra_i_numeri_c_e_ogni_mese_una_volta_sola(client, pagina, mesi):
    testo = client.get(pagina).text
    calendario = testo.split('<nav aria-label="Giorni">')[1].split("</nav>")[0]

    assert re.findall(r"<small>(\w+)</small>", calendario) == mesi


def test_quello_che_si_scrive_ogni_giorno_si_chiama_diario(client):
    pagina = client.get("/").text

    assert "<h2>Diario</h2>" in pagina
    assert "Nota" not in pagina


def test_da_oggi_si_va_a_ieri_ma_non_a_domani(client):
    pagina = client.get("/").text

    assert 'href="/days/2026-11-15"' in pagina
    assert "/days/2026-11-17" not in pagina


def test_da_un_giorno_passato_si_va_al_giorno_dopo(client):
    assert 'href="/days/2026-11-14"' in client.get("/days/2026-11-13").text


def test_da_ieri_il_giorno_dopo_e_oggi(client):
    # Con il testo del link: href="/" da solo c'è anche nel menu di ogni pagina
    assert 'href="/">giorno dopo' in client.get("/days/2026-11-15").text


def test_fuori_dalla_finestra_il_giorno_si_legge_e_basta(client, sessione, io, oggi):
    habits.create_habit(sessione, io.id, "Meditare", "boolean")
    otto_giorni_fa = oggi - timedelta(days=8)

    fuori = client.get(f"/days/{otto_giorni_fa.isoformat()}").text
    dentro = client.get("/").text

    assert "disabled" in fuori
    assert "non si può più modificare" in fuori
    assert "disabled" not in dentro


def test_spuntare_un_abitudine_si_no_la_segna_come_fatta(client, sessione, io, oggi):
    meditare = habits.create_habit(sessione, io.id, "Meditare", "boolean")

    risposta = client.put(f"/days/{oggi.isoformat()}/checks/{meditare.id}")

    assert risposta.status_code == 200
    # Un frammento: solo la riga dell'abitudine, che HTMX mette al posto di quella vecchia
    assert "<html" not in risposta.text
    assert "Meditare" in risposta.text
    [riga] = days.get_day(sessione, io.id, oggi).habits
    assert riga.done


@pytest.mark.parametrize("metodo", ["PUT", "DELETE"])
def test_la_riga_aggiornata_conserva_i_giorni_prima(client, sessione, io, oggi, finestra, metodo):
    meditare = habits.create_habit(sessione, io.id, "Meditare", "boolean")
    days.set_check(sessione, io.id, finestra, meditare.id, oggi - timedelta(days=2))
    prima = giorni_segnati(client.get("/").text)

    risposta = client.request(metodo, f"/days/{oggi.isoformat()}/checks/{meditare.id}")

    assert prima["2026-11-14"]
    assert giorni_segnati(risposta.text) == prima


def test_togliere_la_spunta_segna_l_abitudine_come_non_fatta(client, sessione, io, oggi, finestra):
    meditare = habits.create_habit(sessione, io.id, "Meditare", "boolean")
    days.set_check(sessione, io.id, finestra, meditare.id, oggi)

    risposta = client.delete(f"/days/{oggi.isoformat()}/checks/{meditare.id}")

    assert risposta.status_code == 200
    assert "Meditare" in risposta.text
    [riga] = days.get_day(sessione, io.id, oggi).habits
    assert not riga.done


def test_un_abitudine_con_valore_si_spunta_con_il_valore(client, sessione, io, oggi):
    lettura = habits.create_habit(sessione, io.id, "Leggere", "quantity", unit="minuti")

    url = f"/days/{oggi.isoformat()}/checks/{lettura.id}"
    risposta = client.put(url, data={"value": "30"})

    assert risposta.status_code == 200
    assert 'value="30"' in risposta.text
    [riga] = days.get_day(sessione, io.id, oggi).habits
    assert (riga.done, riga.value) == (True, 30)


def test_svuotare_il_valore_toglie_la_spunta(client, sessione, io, oggi, finestra):
    lettura = habits.create_habit(sessione, io.id, "Leggere", "quantity", unit="minuti")
    days.set_check(sessione, io.id, finestra, lettura.id, oggi, value=30)

    risposta = client.put(f"/days/{oggi.isoformat()}/checks/{lettura.id}", data={"value": ""})

    assert risposta.status_code == 200
    assert 'value=""' in risposta.text
    [riga] = days.get_day(sessione, io.id, oggi).habits
    assert not riga.done


@pytest.mark.parametrize("valore", ["0", "-5"], ids=["zero", "negativo"])
def test_senza_un_valore_positivo_la_riga_torna_con_un_errore(client, sessione, io, oggi, valore):
    lettura = habits.create_habit(sessione, io.id, "Leggere", "quantity", unit="minuti")

    url = f"/days/{oggi.isoformat()}/checks/{lettura.id}"
    risposta = client.put(url, data={"value": valore})

    assert risposta.status_code == 422
    assert "Scrivi un numero maggiore di zero" in risposta.text
    [riga] = days.get_day(sessione, io.id, oggi).habits
    assert not riga.done


@pytest.mark.parametrize("metodo", ["PUT", "DELETE"])
def test_fuori_dalla_finestra_le_spunte_non_si_cambiano(client, sessione, io, oggi, metodo):
    meditare = habits.create_habit(sessione, io.id, "Meditare", "boolean")
    otto_giorni_fa = oggi - timedelta(days=8)

    url = f"/days/{otto_giorni_fa.isoformat()}/checks/{meditare.id}"
    risposta = client.request(metodo, url)

    assert risposta.status_code == 403
    [riga] = days.get_day(sessione, io.id, otto_giorni_fa).habits
    assert not riga.done


@pytest.mark.parametrize("metodo", ["PUT", "DELETE"])
def test_la_spunta_di_un_abitudine_di_un_altro_utente_non_si_trova(
    client, sessione, altro, oggi, metodo
):
    sua = habits.create_habit(sessione, altro.id, "Correre", "boolean")

    risposta = client.request(metodo, f"/days/{oggi.isoformat()}/checks/{sua.id}")

    assert risposta.status_code == 404


def test_un_abitudine_si_no_non_si_spunta_con_un_valore(client, sessione, io, oggi):
    meditare = habits.create_habit(sessione, io.id, "Meditare", "boolean")

    url = f"/days/{oggi.isoformat()}/checks/{meditare.id}"
    risposta = client.put(url, data={"value": "5"})

    assert risposta.status_code == 422
    assert "si spunta senza valore" in risposta.text
    [riga] = days.get_day(sessione, io.id, oggi).habits
    assert not riga.done


def test_la_nota_si_salva_dal_form(client, sessione, io, oggi):
    url = f"/days/{oggi.isoformat()}/note"
    risposta = client.put(url, data={"text": "Dormito poco, ma ho letto"})

    assert risposta.status_code == 200
    assert "<html" not in risposta.text
    assert "Salvata" in risposta.text
    assert days.get_day(sessione, io.id, oggi).note == "Dormito poco, ma ho letto"


def test_svuotare_la_nota_la_cancella(client, sessione, io, oggi, finestra):
    days.set_note(sessione, io.id, finestra, oggi, "Da cancellare")

    risposta = client.put(f"/days/{oggi.isoformat()}/note", data={"text": ""})

    assert risposta.status_code == 200
    assert days.get_day(sessione, io.id, oggi).note is None


def test_fuori_dalla_finestra_la_nota_non_si_cambia(client, sessione, io, oggi):
    otto_giorni_fa = oggi - timedelta(days=8)

    url = f"/days/{otto_giorni_fa.isoformat()}/note"
    risposta = client.put(url, data={"text": "Troppo tardi"})

    assert risposta.status_code == 403
    assert days.get_day(sessione, io.id, otto_giorni_fa).note is None


def test_senza_abitudini_oggi_dice_come_cominciare(client, sessione, io):
    assert "Nessuna abitudine ancora" in client.get("/").text

    habits.create_habit(sessione, io.id, "Meditare", "boolean")

    assert "Nessuna abitudine ancora" not in client.get("/").text


def test_da_oggi_si_arriva_alle_abitudini_anche_quando_ce_ne_sono_gia(client, sessione, io):
    habits.create_habit(sessione, io.id, "Meditare", "boolean")

    assert '<a href="/habits">' in client.get("/").text.split("<main>")[1]
