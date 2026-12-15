"""Tests de la recherche d'entrées."""

from datetime import date, datetime

import pytest

from bujo.exceptions import InvalidDateError, InvalidSignifierError
from bujo.journal import Journal
from bujo.models import Event, Note, Signifier, Task, TaskState

JOUR = date(2026, 11, 26)
LENDEMAIN = date(2026, 11, 27)


def journal_de_test() -> tuple[Journal, dict]:
    """Retourne un journal varié et ses entrées, rangées par nom court."""
    journal = Journal()
    entrees = {
        "rapport": journal.add_task("Rendre le rapport", "Projet Python",
                                    log_date=JOUR,
                                    signifier=Signifier.PRIORITY),
        "courses": journal.add_task("Courses", "Lait", log_date=JOUR),
        "idee": journal.add_note("Jeu vidéo", "Idée de rapport ?",
                                 log_date=JOUR, signifier=Signifier.IDEA),
        "partiel": journal.add_event("Partiel", date(2026, 12, 10),
                                     log_date=JOUR,
                                     signifier=Signifier.PRIORITY),
        "sport": journal.add_task("Sport", log_date=LENDEMAIN),
    }
    journal.complete_task(entrees["courses"].id)
    return journal, entrees


def test_sans_critere_tout_est_retourne():
    """Sans critère, toutes les entrées sont retournées, par id."""
    journal, entrees = journal_de_test()
    assert journal.search() == list(entrees.values())


@pytest.mark.parametrize("type_entree, attendus", [
    (Task, ["rapport", "courses", "sport"]),
    (Event, ["partiel"]),
    (Note, ["idee"]),
])
def test_par_type(type_entree, attendus):
    """Le critère entry_type ne garde que ce type d'entrée."""
    journal, entrees = journal_de_test()
    assert journal.search(entry_type=type_entree) == [
        entrees[nom] for nom in attendus
    ]


def test_par_etat():
    """Le critère state ne garde que les tâches dans cet état."""
    journal, entrees = journal_de_test()
    assert journal.search(state=TaskState.DONE) == [entrees["courses"]]
    assert journal.search(state=TaskState.TODO) == [
        entrees["rapport"], entrees["sport"]
    ]


def test_par_signifiant():
    """Le critère signifier fonctionne sur tous les types d'entrées."""
    journal, entrees = journal_de_test()
    assert journal.search(signifier=Signifier.PRIORITY) == [
        entrees["rapport"], entrees["partiel"]
    ]
    assert journal.search(signifier=Signifier.IDEA) == [entrees["idee"]]


def test_par_mot_cle_nom_et_description():
    """Le mot-clé est cherché dans le nom et la description, sans casse."""
    journal, entrees = journal_de_test()
    assert journal.search(keyword="RAPPORT") == [
        entrees["rapport"], entrees["idee"]
    ]
    assert journal.search(keyword="  lait ") == [entrees["courses"]]


def test_mot_cle_vide_ignore():
    """Un mot-clé vide n'est pas un critère."""
    journal, entrees = journal_de_test()
    assert journal.search(keyword="   ") == list(entrees.values())


def test_par_periode():
    """La période compare la date du log, bornes comprises."""
    journal, entrees = journal_de_test()
    assert journal.search(start=LENDEMAIN, end=LENDEMAIN) == [
        entrees["sport"]
    ]
    assert journal.search(end=JOUR) == [
        entrees["rapport"], entrees["courses"], entrees["idee"]
    ]


def test_periode_d_un_evenement():
    """Pour un événement, la période porte sur le jour où il a lieu."""
    journal, entrees = journal_de_test()
    decembre = journal.search(start=date(2026, 12, 1),
                              end=datetime(2026, 12, 31, 23, 59))
    assert decembre == [entrees["partiel"]]


def test_criteres_combines():
    """Plusieurs critères se combinent : il faut tous les respecter."""
    journal, entrees = journal_de_test()
    assert journal.search(entry_type=Task, signifier=Signifier.PRIORITY,
                          keyword="rapport", end=JOUR) == [entrees["rapport"]]
    assert journal.search(entry_type=Note, state=TaskState.TODO) == []


def test_aucun_resultat():
    """Une recherche sans correspondance retourne une liste vide."""
    journal, _ = journal_de_test()
    assert journal.search(keyword="introuvable") == []


def test_periode_inversee():
    """Un début après la fin lève InvalidDateError."""
    journal, _ = journal_de_test()
    with pytest.raises(InvalidDateError):
        journal.search(start=LENDEMAIN, end=JOUR)


def test_date_invalide():
    """Une borne qui n'est pas une date lève InvalidDateError."""
    journal, _ = journal_de_test()
    with pytest.raises(InvalidDateError):
        journal.search(start="2026-11-26")


@pytest.mark.parametrize("criteres", [
    {"entry_type": str},
    {"entry_type": "Task"},
    {"state": "terminee"},
])
def test_criteres_de_mauvais_type(criteres):
    """Un type d'entrée ou un état faux lève TypeError."""
    journal, _ = journal_de_test()
    with pytest.raises(TypeError):
        journal.search(**criteres)


def test_signifiant_invalide():
    """Un signifiant faux lève InvalidSignifierError."""
    journal, _ = journal_de_test()
    with pytest.raises(InvalidSignifierError):
        journal.search(signifier="*")


def test_find_by_name():
    """find_by_name retrouve toutes les entrées de même nom."""
    journal = Journal()
    premiere = journal.add_task("Appeler Paul", log_date=JOUR)
    copie = journal.migrate_task(premiere.id)
    journal.add_task("Appeler Marie", log_date=JOUR)
    assert journal.find_by_name("  appeler paul ") == [premiere, copie]
    assert journal.find_by_name("Personne") == []
