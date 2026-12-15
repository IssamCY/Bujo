"""Tests des collections et de l'index."""

from datetime import date

import pytest

from bujo.exceptions import (
    CollectionNotFoundError,
    DuplicateCollectionError,
    EmptyNameError,
    EntryNotFoundError,
)
from bujo.journal import Journal
from bujo.pages import Collection

JOUR = date(2026, 11, 26)
LENDEMAIN = date(2026, 11, 27)


# ----------------------------------------------------------------------
# La classe Collection
# ----------------------------------------------------------------------

def test_collection_vide():
    """Une nouvelle collection est vide et porte son nom en titre."""
    collection = Collection("  Lectures ", "Livres à lire")
    assert collection.name == "Lectures"
    assert collection.description == "Livres à lire"
    assert collection.title() == "Lectures"
    assert len(collection) == 0


def test_collection_nom_vide():
    """Une collection sans nom est refusée."""
    with pytest.raises(EmptyNameError):
        Collection("   ")


def test_collection_nom_en_lecture_seule():
    """Le nom d'une collection ne se modifie pas directement."""
    collection = Collection("Lectures")
    with pytest.raises(AttributeError):
        collection.name = "Autre"


# ----------------------------------------------------------------------
# Création, recherche et suppression de collections
# ----------------------------------------------------------------------

def test_create_et_get_collection():
    """Une collection créée se retrouve par son nom, sans les majuscules."""
    journal = Journal()
    lectures = journal.create_collection("Lectures")
    assert journal.get_collection("lectures") is lectures
    assert journal.get_collection(" LECTURES ") is lectures


def test_collection_en_double():
    """Deux collections ne peuvent pas porter le même nom."""
    journal = Journal()
    journal.create_collection("Lectures")
    with pytest.raises(DuplicateCollectionError):
        journal.create_collection("lectures")


def test_collection_introuvable():
    """Une collection inconnue lève CollectionNotFoundError."""
    journal = Journal()
    with pytest.raises(CollectionNotFoundError):
        journal.get_collection("Inconnue")


def test_collections_dans_l_ordre_de_creation():
    """collections() les retourne dans l'ordre de création."""
    journal = Journal()
    projet = journal.create_collection("Projet")
    courses = journal.create_collection("Courses")
    assert journal.collections() == [projet, courses]


def test_delete_collection_garde_les_entrees():
    """Supprimer une collection ne supprime pas ses entrées."""
    journal = Journal()
    tache = journal.add_task("Lire Dune", log_date=JOUR)
    journal.create_collection("Lectures")
    journal.add_to_collection("Lectures", tache.id)
    journal.delete_collection("Lectures")
    assert journal.collections() == []
    assert journal.get_entry(tache.id) is tache
    with pytest.raises(CollectionNotFoundError):
        journal.delete_collection("Lectures")


# ----------------------------------------------------------------------
# Entrées dans les collections
# ----------------------------------------------------------------------

def test_add_to_collection():
    """Une entrée rangée reste aussi dans son Daily Log."""
    journal = Journal()
    tache = journal.add_task("Lire Dune", log_date=JOUR)
    journal.create_collection("Lectures")
    journal.add_to_collection("Lectures", tache.id)
    assert journal.get_collection("Lectures").entries == (tache,)
    assert journal.get_daily_log(JOUR).entries == (tache,)


def test_entree_dans_plusieurs_collections():
    """Une même entrée peut être dans plusieurs collections."""
    journal = Journal()
    note = journal.add_note("Idée d'appli", log_date=JOUR)
    projet = journal.create_collection("Projet")
    idees = journal.create_collection("Idées")
    journal.add_to_collection("Projet", note.id)
    journal.add_to_collection("Idées", note.id)
    assert journal.collections_of(note.id) == [projet, idees]


def test_add_to_collection_erreurs():
    """Collection ou entrée inconnue : l'ajout est refusé."""
    journal = Journal()
    tache = journal.add_task("A", log_date=JOUR)
    journal.create_collection("Projet")
    with pytest.raises(CollectionNotFoundError):
        journal.add_to_collection("Inconnue", tache.id)
    with pytest.raises(EntryNotFoundError):
        journal.add_to_collection("Projet", 42)


def test_remove_from_collection():
    """Retirer une entrée d'une collection la laisse dans son log."""
    journal = Journal()
    tache = journal.add_task("A", log_date=JOUR)
    journal.create_collection("Projet")
    journal.add_to_collection("Projet", tache.id)
    journal.remove_from_collection("Projet", tache.id)
    assert len(journal.get_collection("Projet")) == 0
    assert journal.get_entry(tache.id) is tache


def test_remove_from_collection_absente():
    """Retirer une entrée qui n'est pas dans la collection est refusé."""
    journal = Journal()
    tache = journal.add_task("A", log_date=JOUR)
    journal.create_collection("Projet")
    with pytest.raises(EntryNotFoundError):
        journal.remove_from_collection("Projet", tache.id)


def test_delete_entry_retire_des_collections():
    """Une entrée supprimée disparaît de ses collections."""
    journal = Journal()
    tache = journal.add_task("A", log_date=JOUR)
    journal.create_collection("Projet")
    journal.add_to_collection("Projet", tache.id)
    journal.delete_entry(tache.id)
    assert len(journal.get_collection("Projet")) == 0


def test_migration_garde_la_collection():
    """La copie d'une tâche migrée reste dans la même collection."""
    journal = Journal()
    tache = journal.add_task("Lire Dune", log_date=JOUR)
    journal.create_collection("Lectures")
    journal.add_to_collection("Lectures", tache.id)
    copie = journal.migrate_task(tache.id)
    assert journal.get_collection("Lectures").entries == (tache, copie)
    assert journal.render_collection("Lectures").splitlines() == [
        "Lectures",
        "========",
        "> Lire Dune",
        "• Lire Dune",
    ]


def test_collections_of_entree_inconnue():
    """collections_of refuse un identifiant inconnu."""
    journal = Journal()
    with pytest.raises(EntryNotFoundError):
        journal.collections_of(42)


def test_render_collection_vide():
    """Une collection vide s'affiche avec « (aucune entrée) »."""
    journal = Journal()
    journal.create_collection("Courses")
    assert journal.render_collection("Courses").splitlines()[-1] == (
        "(aucune entrée)"
    )


# ----------------------------------------------------------------------
# Index
# ----------------------------------------------------------------------

def test_index_vide():
    """Un journal vide a un index avec des sections vides."""
    journal = Journal()
    assert journal.index() == {
        "Future Log": ["Future Log"],
        "Monthly Logs": [],
        "Daily Logs": [],
        "Collections": [],
    }


def test_index_liste_les_pages_triees():
    """L'index liste les logs par date, avec le nombre d'entrées."""
    journal = Journal()
    journal.add_task("B", log_date=LENDEMAIN)
    journal.add_task("A", log_date=JOUR)
    journal.add_note("C", log_date=JOUR)
    journal.add_monthly_task("D", month=JOUR)
    journal.create_collection("Lectures")
    index = journal.index()
    assert index["Daily Logs"] == [
        "Jeudi 26 novembre 2026 (2 entrées)",
        "Vendredi 27 novembre 2026 (1 entrée)",
    ]
    assert index["Monthly Logs"] == ["Novembre 2026 (1 entrée)"]
    assert index["Collections"] == ["Lectures (0 entrée)"]


def test_render_index():
    """L'index en texte : sections puis pages, « (aucun) » si vide."""
    journal = Journal()
    journal.add_task("A", log_date=JOUR)
    assert journal.render_index().splitlines() == [
        "Index",
        "=====",
        "Future Log",
        "Monthly Logs",
        "  (aucun)",
        "Daily Logs",
        "  Jeudi 26 novembre 2026 (1 entrée)",
        "Collections",
        "  (aucun)",
    ]
