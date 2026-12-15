"""Tests du Future Log et des tâches futures."""

from datetime import date, time

import pytest

from bujo.exceptions import InvalidDateError
from bujo.journal import Journal
from bujo.models import Signifier, TaskState
from bujo.pages import FutureLog, MonthlyLog, next_month

JOUR = date(2026, 11, 26)
DECEMBRE = date(2026, 12, 1)
JANVIER = date(2027, 1, 1)
FEVRIER = date(2027, 2, 1)
LOINTAIN = date(2099, 7, 1)


# ----------------------------------------------------------------------
# La classe FutureLog
# ----------------------------------------------------------------------

def test_mois_de_la_vue():
    """La vue couvre le nombre de mois demandé, en passant l'année."""
    vue = FutureLog(date(2026, 11, 15), 3)
    assert vue.start == date(2026, 11, 1)
    assert vue.months() == [date(2026, 11, 1), DECEMBRE, JANVIER]


def test_six_mois_par_defaut():
    """Sans précision, la vue couvre six mois."""
    assert len(FutureLog(DECEMBRE).months()) == 6


def test_titre_sur_plusieurs_mois():
    """Le titre donne le premier et le dernier mois."""
    vue = FutureLog(DECEMBRE, 3)
    assert vue.title() == "Future Log : décembre 2026 à février 2027"


def test_titre_sur_un_mois():
    """Sur un seul mois, le titre ne donne que ce mois."""
    assert FutureLog(JANVIER, 1).title() == "Future Log : janvier 2027"


@pytest.mark.parametrize("mois", [0, -2, "3"])
def test_nombre_de_mois_invalide(mois):
    """Un nombre de mois nul, négatif ou qui n'est pas un entier est refusé."""
    with pytest.raises(InvalidDateError):
        FutureLog(DECEMBRE, mois)


def test_debut_invalide():
    """Un début qui n'est pas une date est refusé."""
    with pytest.raises(InvalidDateError):
        FutureLog("2026-12-01")


def test_rendu_mois_vides():
    """Un mois sans rien affiche « (rien de prévu) »."""
    texte = FutureLog(DECEMBRE, 2).render({}, [])
    assert texte.splitlines() == [
        "Future Log : décembre 2026 à janvier 2027",
        "=========================================",
        "Décembre 2026",
        "  (rien de prévu)",
        "Janvier 2027",
        "  (rien de prévu)",
    ]


def test_rendu_avec_taches_et_evenements():
    """Chaque mois montre ses événements (triés) puis ses tâches."""
    journal = Journal()
    journal.add_monthly_task("Réviser", month=JANVIER)
    soutenance = journal.add_event("Soutenance", date(2027, 1, 20),
                                   event_time=time(14, 0), log_date=JOUR)
    partiel = journal.add_event("Partiel", date(2027, 1, 14), log_date=JOUR)
    texte = FutureLog(JANVIER, 1).render(
        {JANVIER: journal.get_monthly_log(JANVIER)}, [soutenance, partiel])
    assert texte.splitlines()[2:] == [
        "Janvier 2027",
        "  14 jeu ○ Partiel",
        "  20 mer ○ Soutenance à 14:00",
        "  • Réviser",
    ]


def test_rendu_ignore_les_evenements_hors_periode():
    """Un événement d'un mois hors de la vue n'apparaît pas."""
    journal = Journal()
    hors = journal.add_event("Hors", date(2027, 5, 3), log_date=JOUR)
    texte = FutureLog(JANVIER, 2).render({}, [hors])
    assert "Hors" not in texte


# ----------------------------------------------------------------------
# Le Future Log dans le journal
# ----------------------------------------------------------------------

def test_future_log_commence_au_mois_suivant():
    """Sans début, la vue commence au mois qui suit le mois en cours."""
    journal = Journal()
    assert journal.future_log().start == next_month(date.today())


def test_planification_visible_dans_le_future_log():
    """Une tâche planifiée apparaît dans le mois choisi du Future Log."""
    journal = Journal()
    tache = journal.add_task("Rapport", log_date=JOUR)
    journal.schedule_task(tache.id, JANVIER)
    texte = journal.render_future_log(DECEMBRE, 3)
    lignes = texte.splitlines()
    assert lignes[lignes.index("Janvier 2027") + 1] == "  • Rapport"
    assert str(tache) == "< Rapport"


def test_evenement_visible_dans_le_future_log():
    """Un événement d'un mois à venir apparaît dans le Future Log."""
    journal = Journal()
    journal.add_event("Mariage", date(2027, 2, 6), log_date=JOUR)
    texte = journal.render_future_log(DECEMBRE, 3)
    assert "   6 sam ○ Mariage" in texte


def test_add_future_task():
    """Une tâche future est écrite dans le Monthly Log du mois choisi."""
    journal = Journal()
    tache = journal.add_future_task("Vacances", date(2099, 7, 14),
                                    "Réserver", Signifier.PRIORITY)
    assert tache.state == TaskState.TODO
    assert tache.log_date == LOINTAIN
    assert tache.description == "Réserver"
    assert journal.get_monthly_log(LOINTAIN).entries == (tache,)
    assert "* • Vacances" in journal.render_future_log(LOINTAIN, 1)


@pytest.mark.parametrize("mois", [date.today(), date(2000, 1, 1)])
def test_add_future_task_mois_passe_ou_courant(mois):
    """Une tâche future doit tomber après le mois en cours."""
    journal = Journal()
    with pytest.raises(InvalidDateError):
        journal.add_future_task("Trop tôt", mois)
    assert journal.monthly_logs() == []


def test_monthly_log_calendrier_inchange():
    """Le calendrier du Monthly Log garde son format après le refactoring."""
    journal = Journal()
    journal.add_event("Partiel", date(2026, 12, 10), event_time=time(9, 0),
                      log_date=JOUR)
    texte = journal.render_monthly_log(DECEMBRE)
    assert "  10 jeu ○ Partiel à 09:00" in texte.splitlines()
    assert MonthlyLog(DECEMBRE).title() == "Décembre 2026"
