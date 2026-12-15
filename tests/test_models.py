"""Tests des modèles (niveau 1)."""

from datetime import date, datetime, time

import pytest

from bujo.exceptions import (
    EmptyNameError,
    InvalidDateError,
    InvalidTransitionError,
)
from bujo.models import Entry, Event, Note, Task, TaskState


def test_entry_est_abstraite():
    """On ne peut pas créer directement une Entry."""
    with pytest.raises(TypeError):
        Entry(1, "Test")


def test_nom_vide_refuse():
    """Un nom vide ou fait d'espaces lève EmptyNameError."""
    with pytest.raises(EmptyNameError):
        Task(1, "   ")


def test_tache_creee_a_faire():
    """Une nouvelle tâche est à faire, avec le symbole •."""
    tache = Task(1, "Courses", "Lait, pain")
    assert tache.state == TaskState.TODO
    assert tache.symbol() == "•"
    assert str(tache) == "• Courses"


def test_complete_termine_la_tache():
    """complete() fait passer la tâche à DONE."""
    tache = Task(1, "Courses")
    tache.complete()
    assert tache.state == TaskState.DONE
    assert tache.symbol() == "×"


def test_abandon_abandonne_la_tache():
    """abandon() fait passer la tâche à ABANDONED."""
    tache = Task(1, "Rénover la cuisine")
    tache.abandon()
    assert tache.state == TaskState.ABANDONED


def test_transition_interdite():
    """Terminer une tâche abandonnée est interdit et ne change rien."""
    tache = Task(1, "Courses")
    tache.abandon()
    with pytest.raises(InvalidTransitionError):
        tache.complete()
    assert tache.state == TaskState.ABANDONED


def test_double_complete_interdit():
    """Terminer deux fois la même tâche est interdit."""
    tache = Task(1, "Courses")
    tache.complete()
    with pytest.raises(InvalidTransitionError):
        tache.complete()


def test_state_en_lecture_seule():
    """On ne peut pas modifier state directement (encapsulation)."""
    tache = Task(1, "Courses")
    with pytest.raises(AttributeError):
        tache.state = TaskState.DONE


def test_evenement_valide():
    """Un événement garde sa date et a le symbole ○."""
    evenement = Event(1, "Partiel", date(2026, 12, 10))
    assert evenement.event_date == date(2026, 12, 10)
    assert evenement.event_time is None
    assert evenement.symbol() == "○"


def test_evenement_date_invalide():
    """Une date qui n'est pas de type date lève InvalidDateError."""
    with pytest.raises(InvalidDateError):
        Event(1, "Partiel", "2026-12-10")


def test_note_symbole():
    """Une note a le symbole -."""
    note = Note(1, "Idée", "Faire un jeu")
    assert note.symbol() == "-"
    assert str(note) == "- Idée"


def test_migrate_marque_la_tache_migree():
    """migrate() fait passer la tâche à MIGRATED, symbole >."""
    tache = Task(1, "Courses")
    tache.migrate()
    assert tache.state == TaskState.MIGRATED
    assert tache.symbol() == ">"
    assert str(tache) == "> Courses"


def test_schedule_marque_la_tache_planifiee():
    """schedule() fait passer la tâche à SCHEDULED, symbole <."""
    tache = Task(1, "Courses")
    tache.schedule()
    assert tache.state == TaskState.SCHEDULED
    assert tache.symbol() == "<"


def test_abandonnee_affichee_avec_tilde():
    """Une tâche abandonnée s'affiche avec le symbole ~."""
    tache = Task(1, "Courses")
    tache.abandon()
    assert str(tache) == "~ Courses"


def test_migrate_interdit_depuis_chaque_etat_final():
    """Une tâche déjà terminée, migrée, planifiée ou abandonnée est figée."""
    for action in ("complete", "abandon", "migrate", "schedule"):
        tache = Task(1, "Courses")
        getattr(tache, action)()
        etat = tache.state
        for transition in ("complete", "abandon", "migrate", "schedule"):
            with pytest.raises(InvalidTransitionError):
                getattr(tache, transition)()
        assert tache.state == etat


def test_origin_id_par_defaut_vide():
    """Une tâche créée directement n'a pas de tâche d'origine."""
    assert Task(1, "Courses").origin_id is None
    assert Task(2, "Courses", origin_id=1).origin_id == 1


def test_log_date_par_defaut_aujourd_hui():
    """Sans date de log, l'entrée est rangée au jour d'aujourd'hui."""
    assert Task(1, "Courses").log_date == date.today()


def test_log_date_invalide():
    """Une date de log qui n'est pas une date lève InvalidDateError."""
    with pytest.raises(InvalidDateError):
        Task(1, "Courses", log_date="2026-12-10")


def test_log_date_datetime_sans_heure():
    """Un datetime est ramené au jour : l'heure est retirée."""
    tache = Task(1, "Courses", log_date=datetime(2026, 12, 10, 18, 30))
    assert tache.log_date == date(2026, 12, 10)
    assert type(tache.log_date) is date


def test_event_date_datetime_sans_heure():
    """La date d'un événement donnée en datetime est ramenée au jour."""
    evenement = Event(1, "Partiel", datetime(2026, 12, 10, 9, 0))
    assert evenement.event_date == date(2026, 12, 10)
    assert type(evenement.event_date) is date


def test_evenement_affiche_son_heure():
    """Un événement avec heure l'affiche ; sans heure, rien."""
    jour = date(2026, 12, 10)
    avec = Event(1, "Partiel", jour, event_time=time(9, 5), log_date=jour)
    sans = Event(2, "Partiel", jour, log_date=jour)
    assert str(avec) == "○ Partiel à 09:05"
    assert avec.time_text() == " à 09:05"
    assert str(sans) == "○ Partiel"
    assert sans.time_text() == ""


def test_evenement_affiche_sa_date_si_autre_jour():
    """Si l'événement n'a pas lieu le jour du log, sa date est rappelée."""
    evenement = Event(1, "Partiel", date(2026, 12, 10),
                      log_date=date(2026, 11, 26))
    assert str(evenement) == "○ Partiel le 10/12/2026"
