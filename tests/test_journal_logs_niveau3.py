"""Tests des messages de log émis par les fonctions du niveau 3."""

import logging
from datetime import date

import pytest

from bujo.exceptions import (
    CollectionNotFoundError,
    DuplicateCollectionError,
    InvalidDateError,
    InvalidJournalFileError,
)
from bujo.journal import Journal
from bujo.storage import load_journal, save_journal

JOUR = date(2026, 11, 26)


def test_collections_en_info(caplog):
    """Créer une collection et y ranger une entrée produit des INFO."""
    journal = Journal()
    tache = journal.add_task("A", log_date=JOUR)
    with caplog.at_level(logging.INFO, logger="bujo"):
        journal.create_collection("Projet")
        journal.add_to_collection("Projet", tache.id)
    assert "Collection créée : Projet" in caplog.text
    assert "rangée dans la collection Projet" in caplog.text


def test_collection_en_double_en_error(caplog):
    """Une collection en double produit un message ERROR."""
    journal = Journal()
    journal.create_collection("Projet")
    with caplog.at_level(logging.ERROR, logger="bujo"):
        with pytest.raises(DuplicateCollectionError):
            journal.create_collection("Projet")
    assert "Collection déjà existante" in caplog.text


def test_collection_introuvable_en_error(caplog):
    """Une collection inconnue produit un message ERROR."""
    journal = Journal()
    with caplog.at_level(logging.ERROR, logger="bujo"):
        with pytest.raises(CollectionNotFoundError):
            journal.get_collection("Inconnue")
    assert "Collection introuvable" in caplog.text
    assert caplog.records[0].levelname == "ERROR"


def test_tache_future_refusee_en_error(caplog):
    """Une tâche future dans le passé produit un message ERROR."""
    journal = Journal()
    with caplog.at_level(logging.ERROR, logger="bujo"):
        with pytest.raises(InvalidDateError):
            journal.add_future_task("A", date(2000, 1, 1))
    assert "Tâche future refusée" in caplog.text


def test_sauvegarde_et_chargement_en_info(caplog, tmp_path):
    """Sauvegarder puis recharger le journal produit des messages INFO."""
    journal = Journal()
    journal.add_task("A", log_date=JOUR)
    with caplog.at_level(logging.INFO, logger="bujo"):
        load_journal(save_journal(journal, tmp_path / "j.json"))
    assert "Journal sauvegardé" in caplog.text
    assert "Journal rechargé : 1 entrée(s)" in caplog.text
    assert "Journal chargé depuis" in caplog.text


def test_fichier_invalide_en_error(caplog, tmp_path):
    """Un fichier illisible produit un message ERROR."""
    chemin = tmp_path / "j.json"
    chemin.write_text("pas du json", encoding="utf-8")
    with caplog.at_level(logging.ERROR, logger="bujo"):
        with pytest.raises(InvalidJournalFileError):
            load_journal(chemin)
    assert "Chargement impossible" in caplog.text


def test_donnees_invalides_en_error(caplog):
    """Des données de journal invalides produisent un message ERROR."""
    with caplog.at_level(logging.ERROR, logger="bujo"):
        with pytest.raises(InvalidJournalFileError):
            Journal.from_dict({"format": 2})
    assert "Journal illisible" in caplog.text


def test_recherche_refusee_en_error(caplog):
    """Une période inversée produit un message ERROR."""
    journal = Journal()
    with caplog.at_level(logging.ERROR, logger="bujo"):
        with pytest.raises(InvalidDateError):
            journal.search(start=date(2026, 12, 2), end=date(2026, 12, 1))
    assert "Recherche refusée" in caplog.text


def test_usage_normal_sans_erreur(caplog, tmp_path):
    """Un usage normal du niveau 3 ne produit aucun message ERROR."""
    journal = Journal()
    with caplog.at_level(logging.DEBUG, logger="bujo"):
        tache = journal.add_task("A", log_date=JOUR)
        journal.create_collection("Projet")
        journal.add_to_collection("Projet", tache.id)
        journal.render_future_log(date(2026, 12, 1))
        journal.render_index()
        journal.export_month_markdown(JOUR)
        journal.search(keyword="a")
        load_journal(save_journal(journal, tmp_path / "j.json"))
    niveaux = [record.levelname for record in caplog.records]
    assert "ERROR" not in niveaux
