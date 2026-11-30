"""Tests de l'organisation du journal en Daily Logs et Monthly Logs."""

from datetime import date, datetime

import pytest

from bujo.exceptions import InvalidDateError, LogNotFoundError
from bujo.journal import Journal
from bujo.models import Event, Note

JOUR = date(2026, 11, 26)


def test_tache_sans_date_va_dans_le_log_du_jour():
    """Sans date de log, la tâche va dans le Daily Log d'aujourd'hui."""
    journal = Journal()
    tache = journal.add_task("Courses")
    log = journal.get_daily_log(date.today())
    assert log.entries == (tache,)


def test_entrees_du_meme_jour_dans_le_meme_log():
    """Tâche, événement et note d'un même jour partagent leur Daily Log."""
    journal = Journal()
    tache = journal.add_task("Courses", log_date=JOUR)
    evenement = journal.add_event("Partiel", date(2026, 12, 10),
                                  log_date=JOUR)
    note = journal.add_note("Idée", log_date=JOUR)
    assert journal.get_daily_log(JOUR).entries == (tache, evenement, note)
    assert len(journal.daily_logs()) == 1


def test_types_d_entrees_dans_le_log():
    """Le Daily Log contient bien des objets des trois types."""
    journal = Journal()
    journal.add_task("Courses", log_date=JOUR)
    journal.add_event("Partiel", date(2026, 12, 10), log_date=JOUR)
    journal.add_note("Idée", log_date=JOUR)
    types = [type(e) for e in journal.get_daily_log(JOUR).entries]
    assert Event in types
    assert Note in types
    assert len(types) == 3


def test_jours_differents_logs_differents():
    """Chaque jour a son propre Daily Log, listés du plus ancien au récent."""
    journal = Journal()
    journal.add_task("B", log_date=date(2026, 11, 27))
    journal.add_task("A", log_date=date(2026, 11, 25))
    jours = [log.day for log in journal.daily_logs()]
    assert jours == [date(2026, 11, 25), date(2026, 11, 27)]


def test_log_date_datetime_meme_log():
    """Deux entrées du même jour à des heures différentes : même log."""
    journal = Journal()
    journal.add_task("A", log_date=datetime(2026, 11, 26, 8, 0))
    journal.add_task("B", log_date=datetime(2026, 11, 26, 22, 0))
    assert len(journal.daily_logs()) == 1


def test_log_date_invalide_refusee_sans_consommer_d_id():
    """Une date de log invalide est refusée et ne crée ni log ni id."""
    journal = Journal()
    with pytest.raises(InvalidDateError):
        journal.add_task("Courses", log_date="demain")
    assert journal.daily_logs() == []
    assert journal.add_task("Courses").id == 1


def test_tache_mensuelle_dans_le_monthly_log():
    """add_monthly_task range la tâche dans le Monthly Log du mois."""
    journal = Journal()
    tache = journal.add_monthly_task("Réviser", month=date(2026, 12, 18))
    log = journal.get_monthly_log(date(2026, 12, 1))
    assert log.entries == (tache,)
    assert tache.log_date == date(2026, 12, 1)
    assert journal.daily_logs() == []


def test_tache_mensuelle_sans_mois_mois_en_cours():
    """Sans mois, la tâche mensuelle va dans le mois en cours."""
    journal = Journal()
    tache = journal.add_monthly_task("Réviser")
    assert tache.log_date == date.today().replace(day=1)


def test_tache_mensuelle_mois_datetime():
    """Le mois peut être donné sous forme de datetime."""
    journal = Journal()
    tache = journal.add_monthly_task("Réviser",
                                     month=datetime(2026, 12, 5, 9, 0))
    assert tache.log_date == date(2026, 12, 1)


def test_tache_mensuelle_mois_invalide():
    """Un mois qui n'est pas une date lève InvalidDateError."""
    journal = Journal()
    with pytest.raises(InvalidDateError):
        journal.add_monthly_task("Réviser", month="décembre")
    assert journal.monthly_logs() == []


def test_monthly_logs_tries():
    """Les Monthly Logs sont listés du plus ancien au plus récent."""
    journal = Journal()
    journal.add_monthly_task("B", month=date(2027, 1, 1))
    journal.add_monthly_task("A", month=date(2026, 12, 1))
    mois = [log.month for log in journal.monthly_logs()]
    assert mois == [date(2026, 12, 1), date(2027, 1, 1)]


def test_tache_du_1er_et_tache_mensuelle_restent_separees():
    """Le Daily Log du 1er et le Monthly Log du même mois sont distincts."""
    journal = Journal()
    quotidienne = journal.add_task("Jour", log_date=date(2026, 12, 1))
    mensuelle = journal.add_monthly_task("Mois", month=date(2026, 12, 1))
    assert journal.get_daily_log(date(2026, 12, 1)).entries == (quotidienne,)
    assert journal.get_monthly_log(date(2026, 12, 1)).entries == (mensuelle,)


def test_get_daily_log_inconnu():
    """Un jour sans log lève LogNotFoundError."""
    journal = Journal()
    with pytest.raises(LogNotFoundError):
        journal.get_daily_log(JOUR)


def test_get_monthly_log_inconnu():
    """Un mois sans log lève LogNotFoundError."""
    journal = Journal()
    with pytest.raises(LogNotFoundError):
        journal.get_monthly_log(JOUR)


def test_get_log_date_invalide():
    """Demander un log avec autre chose qu'une date lève InvalidDateError."""
    journal = Journal()
    with pytest.raises(InvalidDateError):
        journal.get_daily_log("hier")
    with pytest.raises(InvalidDateError):
        journal.get_monthly_log("décembre")


def test_get_monthly_log_accepte_n_importe_quel_jour_du_mois():
    """Tout jour du mois désigne le même Monthly Log."""
    journal = Journal()
    journal.add_monthly_task("Réviser", month=date(2026, 12, 1))
    assert (journal.get_monthly_log(date(2026, 12, 31))
            is journal.get_monthly_log(date(2026, 12, 2)))


def test_suppression_retire_l_entree_du_log():
    """Supprimer une entrée la retire de son log."""
    journal = Journal()
    a_garder = journal.add_task("A", log_date=JOUR)
    a_supprimer = journal.add_task("B", log_date=JOUR)
    journal.delete_entry(a_supprimer.id)
    assert journal.get_daily_log(JOUR).entries == (a_garder,)


def test_log_vide_disparait_apres_suppression():
    """Un Daily Log sans entrée n'existe plus."""
    journal = Journal()
    tache = journal.add_task("A", log_date=JOUR)
    journal.delete_entry(tache.id)
    assert journal.daily_logs() == []
    with pytest.raises(LogNotFoundError):
        journal.get_daily_log(JOUR)


def test_monthly_log_vide_disparait_apres_suppression():
    """Un Monthly Log sans entrée n'existe plus."""
    journal = Journal()
    tache = journal.add_monthly_task("A", month=JOUR)
    journal.delete_entry(tache.id)
    assert journal.monthly_logs() == []


def test_pending_tasks_inclut_les_taches_mensuelles():
    """pending_tasks couvre les Daily Logs et les Monthly Logs."""
    journal = Journal()
    quotidienne = journal.add_task("Jour", log_date=JOUR)
    mensuelle = journal.add_monthly_task("Mois", month=JOUR)
    assert journal.pending_tasks() == [quotidienne, mensuelle]
