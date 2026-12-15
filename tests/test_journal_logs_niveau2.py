"""Tests des messages de log émis par les fonctions du niveau 2."""

import logging
from datetime import date

import pytest

from bujo.exceptions import (
    InvalidDateError,
    InvalidSignifierError,
    InvalidTransitionError,
    LogNotFoundError,
)
from bujo.journal import Journal
from bujo.models import Signifier

JOUR = date(2026, 11, 26)


def test_creation_de_log_en_info(caplog):
    """Créer un Daily Log et un Monthly Log produit des messages INFO."""
    journal = Journal()
    with caplog.at_level(logging.INFO, logger="bujo"):
        journal.add_task("A", log_date=JOUR)
        journal.add_monthly_task("B", month=JOUR)
    assert "Daily Log créé" in caplog.text
    assert "Monthly Log créé" in caplog.text


def test_migration_refusee_en_error(caplog):
    """Une cible invalide produit un message ERROR."""
    journal = Journal()
    tache = journal.add_task("A", log_date=JOUR)
    with caplog.at_level(logging.ERROR, logger="bujo"):
        with pytest.raises(InvalidDateError):
            journal.migrate_task(tache.id, JOUR)
    assert "Migration refusée" in caplog.text
    assert caplog.records[0].levelname == "ERROR"


def test_migration_de_mois_refusee_en_error(caplog):
    """Un mois cible invalide produit un message ERROR."""
    journal = Journal()
    tache = journal.add_monthly_task("A", month=JOUR)
    with caplog.at_level(logging.ERROR, logger="bujo"):
        with pytest.raises(InvalidDateError):
            journal.migrate_task(tache.id, JOUR)
    assert "Migration refusée" in caplog.text


def test_planification_refusee_en_error(caplog):
    """Un mois de planification invalide produit un message ERROR."""
    journal = Journal()
    tache = journal.add_task("A", log_date=JOUR)
    with caplog.at_level(logging.ERROR, logger="bujo"):
        with pytest.raises(InvalidDateError):
            journal.schedule_task(tache.id, JOUR)
    assert "Planification refusée" in caplog.text


def test_migrer_une_note_en_error(caplog):
    """Migrer une note produit un message ERROR."""
    journal = Journal()
    note = journal.add_note("Idée", log_date=JOUR)
    with caplog.at_level(logging.ERROR, logger="bujo"):
        with pytest.raises(InvalidTransitionError):
            journal.migrate_task(note.id)
    assert "ne peut pas être migrée" in caplog.text


def test_log_introuvable_en_error(caplog):
    """Un log inconnu produit un message ERROR."""
    journal = Journal()
    with caplog.at_level(logging.ERROR, logger="bujo"):
        with pytest.raises(LogNotFoundError):
            journal.get_daily_log(JOUR)
        with pytest.raises(LogNotFoundError):
            journal.get_monthly_log(JOUR)
    assert "Daily Log introuvable" in caplog.text
    assert "Monthly Log introuvable" in caplog.text


def test_date_invalide_en_error(caplog):
    """Une date invalide produit un message ERROR."""
    journal = Journal()
    with caplog.at_level(logging.ERROR, logger="bujo"):
        with pytest.raises(InvalidDateError):
            journal.get_daily_log("hier")
    assert "n'est pas une date" in caplog.text


def test_signifiant_refuse_en_error(caplog):
    """Un signifiant invalide produit un message ERROR."""
    journal = Journal()
    tache = journal.add_task("A", log_date=JOUR)
    with caplog.at_level(logging.ERROR, logger="bujo"):
        with pytest.raises(InvalidSignifierError):
            journal.set_signifier(tache.id, "priorite")
    assert "Signifiant refusé" in caplog.text


def test_migration_de_journee_en_info(caplog):
    """Migrer une journée résume l'opération en INFO."""
    journal = Journal()
    journal.add_task("A", log_date=JOUR)
    with caplog.at_level(logging.INFO, logger="bujo"):
        journal.migrate_day(JOUR)
    assert "Migration du" in caplog.text
    assert "1 tâche(s)" in caplog.text


def test_migration_de_mois_en_info(caplog):
    """Migrer un mois résume l'opération en INFO."""
    journal = Journal()
    journal.add_monthly_task("A", month=JOUR)
    with caplog.at_level(logging.INFO, logger="bujo"):
        journal.migrate_month(JOUR)
    assert "Migration de 11/2026 vers 12/2026" in caplog.text


def test_rien_a_migrer_en_info(caplog):
    """Un log absent produit un INFO, pas une erreur."""
    journal = Journal()
    with caplog.at_level(logging.INFO, logger="bujo"):
        journal.migrate_day(JOUR)
        journal.migrate_month(JOUR)
    assert caplog.text.count("Rien à migrer") == 2
    assert "ERROR" not in [r.levelname for r in caplog.records]


def test_suppression_de_log_vide_en_info(caplog):
    """Supprimer la dernière entrée d'un log le retire, avec un INFO."""
    journal = Journal()
    tache = journal.add_task("A", log_date=JOUR)
    with caplog.at_level(logging.INFO, logger="bujo"):
        journal.delete_entry(tache.id)
    assert "Log vide supprimé" in caplog.text


def test_signifiant_modifie_en_info(caplog):
    """Mettre ou retirer un signifiant produit un message INFO."""
    journal = Journal()
    tache = journal.add_task("A", log_date=JOUR)
    with caplog.at_level(logging.INFO, logger="bujo"):
        journal.set_signifier(tache.id, Signifier.PRIORITY)
        journal.set_signifier(tache.id, None)
    assert "priorite" in caplog.text
    assert "aucun" in caplog.text
