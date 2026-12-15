"""Tests des pages : Daily Log, Monthly Log et fonctions de dates."""

from datetime import date, datetime, time

import pytest

from bujo.exceptions import InvalidDateError
from bujo.models import Event, Note, Signifier, Task
from bujo.pages import (
    DailyLog,
    Log,
    MonthlyLog,
    month_start,
    next_month,
    to_day,
)


def test_to_day_date_inchangee():
    """Une date est retournée telle quelle."""
    assert to_day(date(2026, 12, 10)) == date(2026, 12, 10)


def test_to_day_retire_l_heure():
    """Un datetime est ramené à son jour."""
    resultat = to_day(datetime(2026, 12, 10, 23, 59))
    assert resultat == date(2026, 12, 10)
    assert type(resultat) is date


@pytest.mark.parametrize("valeur", ["2026-12-10", 20261210, None])
def test_to_day_refuse_ce_qui_n_est_pas_une_date(valeur):
    """Une valeur qui n'est pas une date lève InvalidDateError."""
    with pytest.raises(InvalidDateError):
        to_day(valeur)


def test_month_start():
    """month_start donne le premier jour du mois."""
    assert month_start(date(2026, 12, 25)) == date(2026, 12, 1)
    assert month_start(datetime(2026, 2, 28, 8, 0)) == date(2026, 2, 1)


def test_next_month():
    """next_month passe au mois suivant, et à janvier après décembre."""
    assert next_month(date(2026, 11, 26)) == date(2026, 12, 1)
    assert next_month(date(2026, 12, 31)) == date(2027, 1, 1)


def test_log_est_abstraite():
    """On ne peut pas créer directement un Log."""
    with pytest.raises(TypeError):
        Log()


def test_daily_log_titre():
    """Le titre d'un Daily Log donne le jour de la semaine en français."""
    assert DailyLog(date(2026, 11, 26)).title() == "Jeudi 26 novembre 2026"
    assert DailyLog(date(2026, 12, 6)).title() == "Dimanche 6 décembre 2026"


def test_daily_log_jour_invalide():
    """Un Daily Log exige une vraie date."""
    with pytest.raises(InvalidDateError):
        DailyLog("2026-11-26")


def test_daily_log_garde_son_jour():
    """Le jour d'un Daily Log est accessible, sans heure."""
    log = DailyLog(datetime(2026, 11, 26, 10, 0))
    assert log.day == date(2026, 11, 26)


def test_monthly_log_titre_et_mois():
    """Le Monthly Log se ramène au 1er du mois et s'intitule « Mois année »."""
    log = MonthlyLog(date(2026, 12, 25))
    assert log.month == date(2026, 12, 1)
    assert log.title() == "Décembre 2026"


def test_monthly_log_mois_invalide():
    """Un Monthly Log exige une vraie date."""
    with pytest.raises(InvalidDateError):
        MonthlyLog("décembre")


def test_log_ajout_ordre_et_contenu():
    """Les entrées restent dans l'ordre d'écriture ; len et in fonctionnent."""
    log = DailyLog(date(2026, 11, 26))
    premiere = Task(5, "A")
    seconde = Note(2, "B")
    log.add(premiere)
    log.add(seconde)
    assert log.entries == (premiere, seconde)
    assert len(log) == 2
    assert 5 in log
    assert 99 not in log


def test_log_retrait():
    """Retirer une entrée la sort du log ; une entrée absente : sans effet."""
    log = DailyLog(date(2026, 11, 26))
    log.add(Task(1, "A"))
    log.remove(1)
    log.remove(1)
    assert len(log) == 0


def test_log_entries_est_une_copie():
    """On ne peut pas modifier le log en modifiant entries (encapsulation)."""
    log = DailyLog(date(2026, 11, 26))
    log.add(Task(1, "A"))
    with pytest.raises(AttributeError):
        log.entries.append(Task(2, "B"))
    assert len(log) == 1


def test_log_taches_et_taches_a_faire():
    """Les méthodes tasks et pending_tasks filtrent les tâches du log."""
    log = DailyLog(date(2026, 11, 26))
    faite = Task(1, "Faite")
    restante = Task(2, "Restante")
    log.add(faite)
    log.add(restante)
    log.add(Note(3, "Note"))
    faite.complete()
    assert log.tasks() == [faite, restante]
    assert log.pending_tasks() == [restante]


def test_daily_log_render_vide():
    """Un Daily Log vide l'indique."""
    texte = DailyLog(date(2026, 11, 26)).render()
    assert texte == (
        "Jeudi 26 novembre 2026\n"
        "======================\n"
        "(aucune entrée)"
    )


def test_daily_log_render_rapid_logging():
    """Le Daily Log affiche une entrée par ligne avec son symbole."""
    jour = date(2026, 11, 26)
    log = DailyLog(jour)
    faite = Task(1, "Courses")
    log.add(faite)
    log.add(Task(2, "Rapport", signifier=Signifier.PRIORITY))
    log.add(Note(3, "Idée", signifier=Signifier.IDEA))
    log.add(Event(4, "Réunion", jour, log_date=jour))
    faite.complete()
    assert log.render() == (
        "Jeudi 26 novembre 2026\n"
        "======================\n"
        "× Courses\n"
        "* • Rapport\n"
        "! - Idée\n"
        "○ Réunion"
    )


def test_monthly_log_calendrier_trie_et_filtre():
    """Le calendrier garde les événements du mois, triés date puis heure."""
    log = MonthlyLog(date(2026, 12, 1))
    tard = Event(1, "Tard", date(2026, 12, 20), event_time=time(18, 0))
    matin = Event(2, "Matin", date(2026, 12, 5), event_time=time(8, 0))
    journee = Event(3, "Journée", date(2026, 12, 5))
    autre_mois = Event(4, "Janvier", date(2027, 1, 3))
    resultat = log.calendar([tard, matin, journee, autre_mois])
    assert resultat == [journee, matin, tard]


def test_monthly_log_render_vide():
    """Un Monthly Log sans événement ni tâche l'indique."""
    texte = MonthlyLog(date(2027, 3, 1)).render()
    assert texte == (
        "Mars 2027\n"
        "=========\n"
        "Calendrier\n"
        "  (aucun événement)\n"
        "Tâches du mois\n"
        "  (aucune entrée)"
    )


def test_monthly_log_render_complet():
    """Le Monthly Log montre le calendrier puis les tâches du mois."""
    log = MonthlyLog(date(2026, 12, 1))
    log.add(Task(1, "Réviser", signifier=Signifier.PRIORITY))
    evenement = Event(2, "Partiel", date(2026, 12, 10),
                      event_time=time(9, 0), log_date=date(2026, 11, 26))
    assert log.render([evenement]) == (
        "Décembre 2026\n"
        "=============\n"
        "Calendrier\n"
        "  10 jeu ○ Partiel à 09:00\n"
        "Tâches du mois\n"
        "  * • Réviser"
    )
