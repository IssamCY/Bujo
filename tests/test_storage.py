"""Tests de la conversion en dictionnaire et de la sauvegarde JSON."""

import json
import os
from datetime import date, datetime, time

import pytest

from bujo import storage
from bujo.exceptions import InvalidJournalFileError
from bujo.journal import Journal
from bujo.models import (
    Event,
    Note,
    Signifier,
    Task,
    TaskState,
    entry_from_dict,
)
from bujo.storage import load_journal, save_journal

JOUR = date(2026, 11, 26)
DECEMBRE = date(2026, 12, 1)


def journal_complet() -> Journal:
    """Retourne un journal qui utilise toutes les fonctionnalités."""
    journal = Journal()
    courses = journal.add_task("Courses", "Lait", log_date=JOUR,
                               signifier=Signifier.PRIORITY)
    cuisine = journal.add_task("Cuisine", log_date=JOUR)
    journal.add_note("Idée", "Un jeu", log_date=JOUR,
                     signifier=Signifier.IDEA)
    journal.add_event("Partiel", date(2026, 12, 10), event_time=time(9, 0),
                      log_date=JOUR)
    journal.add_event("Anniversaire", date(2026, 12, 12), log_date=JOUR)
    journal.add_monthly_task("Réviser", month=JOUR)
    journal.abandon_task(cuisine.id)
    journal.create_collection("Projet", "Le projet Python")
    journal.add_to_collection("Projet", courses.id)
    journal.migrate_task(courses.id)
    supprimee = journal.add_task("À supprimer", log_date=JOUR)
    journal.delete_entry(supprimee.id)
    return journal


# ----------------------------------------------------------------------
# Entrées <-> dictionnaires
# ----------------------------------------------------------------------

def test_tache_vers_dictionnaire():
    """Une tâche donne un dictionnaire lisible, dates au format ISO."""
    tache = Task(3, "Courses", "Lait", JOUR, origin_id=1,
                 signifier=Signifier.PRIORITY)
    tache.complete()
    donnees = tache.to_dict()
    assert donnees["type"] == "task"
    assert donnees["id"] == 3
    assert donnees["log_date"] == "2026-11-26"
    assert donnees["state"] == "terminee"
    assert donnees["origin_id"] == 1
    assert donnees["signifier"] == "priorite"


@pytest.mark.parametrize("entree", [
    Task(1, "Courses", "Lait", JOUR, signifier=Signifier.IDEA),
    Event(2, "Partiel", date(2026, 12, 10), "Amphi A", time(9, 30), JOUR),
    Event(3, "Fête", date(2026, 12, 31), log_date=JOUR),
    Note(4, "Idée", "Un jeu", JOUR),
])
def test_aller_retour_entree(entree):
    """Une entrée recréée depuis son dictionnaire est identique."""
    copie = entry_from_dict(entree.to_dict())
    assert type(copie) is type(entree)
    assert copie.to_dict() == entree.to_dict()
    assert copie.created_at == entree.created_at


def test_etat_restaure_sans_transition():
    """Une tâche abandonnée est rechargée abandonnée, sans erreur."""
    tache = Task(1, "Cuisine", log_date=JOUR)
    tache.abandon()
    copie = entry_from_dict(tache.to_dict())
    assert copie.state == TaskState.ABANDONED
    assert str(copie) == "~ Cuisine"


# ----------------------------------------------------------------------
# Journal <-> dictionnaire
# ----------------------------------------------------------------------

def test_aller_retour_journal():
    """Un journal recréé depuis son dictionnaire est identique."""
    journal = journal_complet()
    copie = Journal.from_dict(journal.to_dict())
    assert copie.to_dict() == journal.to_dict()
    assert copie.render_daily_log(JOUR) == journal.render_daily_log(JOUR)
    assert (copie.render_monthly_log(DECEMBRE)
            == journal.render_monthly_log(DECEMBRE))
    assert (copie.render_collection("Projet")
            == journal.render_collection("Projet"))


def test_compteur_d_ids_conserve():
    """Après rechargement, un id supprimé n'est jamais réattribué."""
    journal = journal_complet()
    copie = Journal.from_dict(journal.to_dict())
    nouvelle = copie.add_task("Nouvelle", log_date=JOUR)
    assert nouvelle.id == journal.to_dict()["next_id"]
    assert nouvelle.id not in [e["id"] for e in journal.to_dict()["entries"]]


def test_journal_recharge_utilisable():
    """On peut continuer à utiliser un journal rechargé."""
    copie = Journal.from_dict(journal_complet().to_dict())
    restante = copie.pending_tasks()[0]
    copie.complete_task(restante.id)
    assert restante.state == TaskState.DONE
    assert copie.get_monthly_log(JOUR).entries[0].name == "Réviser"


def donnees_valides() -> dict:
    """Retourne le dictionnaire d'un petit journal valide."""
    journal = Journal()
    journal.add_task("A", log_date=JOUR)
    journal.add_monthly_task("B", month=JOUR)
    journal.create_collection("C")
    journal.add_to_collection("C", 1)
    return journal.to_dict()


def casser(chemin: str, valeur):
    """Retourne une modification qui remplace la valeur à « chemin »."""
    def modifier(donnees: dict) -> dict:
        cible = donnees
        cles = chemin.split(".")
        for cle in cles[:-1]:
            cible = cible[int(cle)] if cle.isdigit() else cible[cle]
        derniere = cles[-1]
        if derniere.isdigit():
            cible[int(derniere)] = valeur
        else:
            cible[derniere] = valeur
        return donnees
    return modifier


@pytest.mark.parametrize("modification", [
    casser("format", 99),
    casser("next_id", 1),
    casser("next_id", "3"),
    casser("entries.0.type", "inconnu"),
    casser("entries.0.state", "fini"),
    casser("entries.0.signifier", "urgent"),
    casser("entries.0.log_date", "26/11/2026"),
    casser("entries.0.name", ""),
    casser("entries.0.name", 42),
    casser("entries.0.id", 0),
    casser("entries.1.id", 1),
    casser("entries.0.page", {"kind": "annuel", "date": "2026-11-26"}),
    casser("collections.0.entry_ids", [42]),
    casser("collections", [{"name": "C", "description": ""},
                           {"name": "c", "description": "",
                            "entry_ids": []}]),
])
def test_donnees_invalides(modification):
    """Un dictionnaire mal formé lève InvalidJournalFileError."""
    with pytest.raises(InvalidJournalFileError):
        Journal.from_dict(modification(donnees_valides()))


@pytest.mark.parametrize("donnees", [[], "journal", None, {}])
def test_donnees_qui_ne_sont_pas_un_journal(donnees):
    """Des données d'un autre type lèvent InvalidJournalFileError."""
    with pytest.raises(InvalidJournalFileError):
        Journal.from_dict(donnees)


def test_journal_vide():
    """Un journal vide se sauvegarde et se recharge."""
    copie = Journal.from_dict(Journal().to_dict())
    assert copie.to_dict() == Journal().to_dict()


# ----------------------------------------------------------------------
# Fichiers JSON
# ----------------------------------------------------------------------

def test_sauvegarde_et_rechargement(tmp_path):
    """Le journal relu depuis le fichier est identique à l'original."""
    journal = journal_complet()
    chemin = save_journal(journal, tmp_path / "sous" / "journal.json")
    assert chemin.exists()
    assert load_journal(chemin).to_dict() == journal.to_dict()


def test_fichier_en_json_lisible(tmp_path):
    """Le fichier est du JSON en UTF-8, accents non échappés."""
    chemin = save_journal(journal_complet(), tmp_path / "journal.json")
    texte = chemin.read_text(encoding="utf-8")
    assert "Réviser" in texte
    assert json.loads(texte)["format"] == 1


def test_sauvegarde_remplace_sans_fichier_temporaire(tmp_path):
    """Une seconde sauvegarde remplace la première, sans laisser de .tmp."""
    chemin = tmp_path / "journal.json"
    save_journal(Journal(), chemin)
    save_journal(journal_complet(), chemin)
    assert load_journal(chemin).get_entry(1).name == "Courses"
    assert list(tmp_path.iterdir()) == [chemin]


@pytest.mark.skipif(os.name != "posix", reason="droits Unix uniquement")
def test_fichier_prive(tmp_path):
    """Seul le propriétaire peut lire le fichier de sauvegarde."""
    chemin = save_journal(Journal(), tmp_path / "journal.json")
    assert chemin.stat().st_mode & 0o777 == 0o600


def test_fichier_absent(tmp_path):
    """Un fichier qui n'existe pas lève InvalidJournalFileError."""
    with pytest.raises(InvalidJournalFileError):
        load_journal(tmp_path / "absent.json")


@pytest.mark.parametrize("contenu", [b"{", b"\xff\xfe\x00", b"[1, 2]"])
def test_fichier_illisible(tmp_path, contenu):
    """Un fichier qui n'est pas un journal JSON est refusé."""
    chemin = tmp_path / "journal.json"
    chemin.write_bytes(contenu)
    with pytest.raises(InvalidJournalFileError):
        load_journal(chemin)


def test_fichier_trop_gros(tmp_path, monkeypatch):
    """Un fichier plus gros que la limite n'est pas lu."""
    chemin = save_journal(journal_complet(), tmp_path / "journal.json")
    monkeypatch.setattr(storage, "MAX_FILE_SIZE", 10)
    with pytest.raises(InvalidJournalFileError):
        load_journal(chemin)


def test_created_at_conserve(tmp_path):
    """La date de création des entrées survit au rechargement."""
    journal = Journal()
    tache = journal.add_task("A", log_date=JOUR)
    tache.created_at = datetime(2026, 11, 26, 8, 30)
    copie = load_journal(save_journal(journal, tmp_path / "j.json"))
    assert copie.get_entry(tache.id).created_at == datetime(2026, 11, 26,
                                                            8, 30)
