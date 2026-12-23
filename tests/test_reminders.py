"""Il promemoria serale (ADR-DAY-009): cosa dice, a che ora parte e a chi arriva."""

from datetime import UTC, datetime

import pytest

from daylog import days, habits, reminders


def test_il_promemoria_dice_quante_abitudini_mancano_e_quali(sessione, io, oggi, finestra):
    meditare = habits.create_habit(sessione, io.id, "Meditare", "boolean")
    habits.create_habit(sessione, io.id, "Leggere", "quantity", unit="minuti")
    habits.create_habit(sessione, io.id, "Camminare", "boolean")
    days.set_check(sessione, io.id, finestra, meditare.id, oggi)

    promemoria = reminders.get_reminder(sessione, io.id, oggi)

    assert promemoria.title == "Ti mancano 2 abitudini"
    assert promemoria.body == "Leggere, Camminare"


def test_con_una_sola_abitudine_mancante_il_titolo_e_al_singolare(sessione, io, oggi):
    habits.create_habit(sessione, io.id, "Meditare", "boolean")

    promemoria = reminders.get_reminder(sessione, io.id, oggi)

    assert promemoria.title == "Ti manca 1 abitudine"
    assert promemoria.body == "Meditare"


def test_se_le_abitudini_attive_sono_tutte_fatte_non_c_e_promemoria(sessione, io, oggi, finestra):
    meditare = habits.create_habit(sessione, io.id, "Meditare", "boolean")
    archiviata = habits.create_habit(sessione, io.id, "Correre", "boolean")
    habits.archive(sessione, io.id, archiviata.id)
    days.set_check(sessione, io.id, finestra, meditare.id, oggi)

    assert reminders.get_reminder(sessione, io.id, oggi) is None


def test_senza_abitudini_non_c_e_promemoria(sessione, io, oggi):
    assert reminders.get_reminder(sessione, io.id, oggi) is None


@pytest.mark.parametrize(
    ("adesso", "atteso"),
    [
        (datetime(2026, 7, 15, 19, 0, tzinfo=UTC), True),
        (datetime(2026, 7, 15, 20, 0, tzinfo=UTC), False),
        (datetime(2026, 12, 15, 19, 0, tzinfo=UTC), False),
        (datetime(2026, 12, 15, 20, 0, tzinfo=UTC), True),
        # Azure può avviare il job con qualche minuto di ritardo
        (datetime(2026, 12, 15, 20, 12, tzinfo=UTC), True),
    ],
    ids=["estate-19", "estate-20", "inverno-19", "inverno-20", "in-ritardo"],
)
def test_e_ora_del_promemoria_solo_alle_21_di_roma(adesso, atteso):
    # Il cron di Azure è in UTC e parte alle 19 e alle 20: una sola delle due sono le 21 a Roma
    assert reminders.is_reminder_time(adesso) is atteso
