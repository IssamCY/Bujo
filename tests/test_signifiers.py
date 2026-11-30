"""Tests des signifiants : priorité (*) et idée (!)."""

from datetime import date

import pytest

from bujo.exceptions import EntryNotFoundError, InvalidSignifierError
from bujo.journal import Journal
from bujo.models import Event, Note, Signifier, Task


def test_pas_de_signifiant_par_defaut():
    """Une entrée n'a aucun signifiant tant qu'on n'en met pas."""
    assert Task(1, "Courses").signifier is None
    assert Note(2, "Idée").signifier is None


def test_priorite_s_affiche_avec_une_etoile():
    """Le signifiant priorité s'affiche * devant le symbole."""
    tache = Task(1, "Rendre le rapport", signifier=Signifier.PRIORITY)
    assert str(tache) == "* • Rendre le rapport"


def test_idee_s_affiche_avec_un_point_d_exclamation():
    """Le signifiant idée s'affiche ! devant le symbole."""
    note = Note(1, "Jeu en Python", signifier=Signifier.IDEA)
    assert str(note) == "! - Jeu en Python"


def test_signifiant_sur_un_evenement():
    """Un événement peut aussi porter un signifiant."""
    jour = date(2026, 12, 10)
    evenement = Event(1, "Partiel", jour, log_date=jour,
                      signifier=Signifier.PRIORITY)
    assert str(evenement) == "* ○ Partiel"


def test_signifiant_suit_l_etat_de_la_tache():
    """Le signifiant reste devant le symbole, quel que soit l'état."""
    tache = Task(1, "Courses", signifier=Signifier.PRIORITY)
    tache.complete()
    assert str(tache) == "* × Courses"


def test_changer_puis_retirer_le_signifiant():
    """Le signifiant se change et se retire en le mettant à None."""
    tache = Task(1, "Courses")
    tache.signifier = Signifier.IDEA
    assert tache.signifier == Signifier.IDEA
    tache.signifier = Signifier.PRIORITY
    assert tache.signifier == Signifier.PRIORITY
    tache.signifier = None
    assert tache.signifier is None
    assert str(tache) == "• Courses"


def test_signifiant_invalide_refuse_a_la_creation():
    """Un signifiant inconnu lève InvalidSignifierError à la création."""
    with pytest.raises(InvalidSignifierError):
        Task(1, "Courses", signifier="*")


def test_signifiant_invalide_ne_change_rien():
    """Un signifiant refusé laisse l'ancien signifiant en place."""
    tache = Task(1, "Courses", signifier=Signifier.IDEA)
    with pytest.raises(InvalidSignifierError):
        tache.signifier = "priorite"
    assert tache.signifier == Signifier.IDEA


def test_journal_ajout_avec_signifiant():
    """Les méthodes add_* du journal acceptent un signifiant."""
    journal = Journal()
    tache = journal.add_task("A", signifier=Signifier.PRIORITY)
    mensuelle = journal.add_monthly_task("B", signifier=Signifier.IDEA)
    evenement = journal.add_event("C", date(2026, 12, 10),
                                  signifier=Signifier.PRIORITY)
    note = journal.add_note("D", signifier=Signifier.IDEA)
    assert tache.signifier == Signifier.PRIORITY
    assert mensuelle.signifier == Signifier.IDEA
    assert evenement.signifier == Signifier.PRIORITY
    assert note.signifier == Signifier.IDEA


def test_journal_set_signifier():
    """set_signifier met, change et retire le signifiant d'une entrée."""
    journal = Journal()
    tache = journal.add_task("Courses")
    journal.set_signifier(tache.id, Signifier.PRIORITY)
    assert tache.signifier == Signifier.PRIORITY
    journal.set_signifier(tache.id, None)
    assert tache.signifier is None


def test_journal_set_signifier_id_inconnu():
    """set_signifier sur un id inconnu lève EntryNotFoundError."""
    journal = Journal()
    with pytest.raises(EntryNotFoundError):
        journal.set_signifier(42, Signifier.PRIORITY)


def test_journal_set_signifier_invalide():
    """set_signifier refuse un signifiant inconnu."""
    journal = Journal()
    tache = journal.add_task("Courses")
    with pytest.raises(InvalidSignifierError):
        journal.set_signifier(tache.id, "idee")
    assert tache.signifier is None
