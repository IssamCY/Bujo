"""Tests de la migration et de la planification des tâches."""

from datetime import date, datetime

import pytest

from bujo.exceptions import (
    EntryNotFoundError,
    InvalidDateError,
    InvalidTransitionError,
    LogNotFoundError,
)
from bujo.journal import Journal
from bujo.models import Signifier, TaskState

JOUR = date(2026, 11, 26)
LENDEMAIN = date(2026, 11, 27)
MOIS = date(2026, 11, 1)
DECEMBRE = date(2026, 12, 1)


# ----------------------------------------------------------------------
# Migration d'une tâche d'un jour à un autre
# ----------------------------------------------------------------------

def test_migration_par_defaut_vers_le_lendemain():
    """Sans cible, la tâche migre vers le jour suivant."""
    journal = Journal()
    origine = journal.add_task("Courses", "Lait", log_date=JOUR)
    copie = journal.migrate_task(origine.id)
    assert origine.state == TaskState.MIGRATED
    assert copie.state == TaskState.TODO
    assert copie.log_date == LENDEMAIN
    assert journal.get_daily_log(LENDEMAIN).entries == (copie,)


def test_migration_garde_nom_description_et_origine():
    """La copie a le même nom, la même description et pointe vers l'origine."""
    journal = Journal()
    origine = journal.add_task("Courses", "Lait, pain", log_date=JOUR)
    copie = journal.migrate_task(origine.id)
    assert copie.id != origine.id
    assert copie.name == "Courses"
    assert copie.description == "Lait, pain"
    assert copie.origin_id == origine.id


def test_migration_l_origine_reste_dans_son_log():
    """La tâche migrée reste visible (symbole >) dans son log d'origine."""
    journal = Journal()
    origine = journal.add_task("Courses", log_date=JOUR)
    journal.migrate_task(origine.id)
    assert journal.get_daily_log(JOUR).entries == (origine,)
    assert str(origine) == "> Courses"


def test_migration_vers_un_jour_choisi():
    """La tâche peut migrer vers un jour précis, même lointain."""
    journal = Journal()
    origine = journal.add_task("Courses", log_date=JOUR)
    copie = journal.migrate_task(origine.id, date(2026, 12, 24))
    assert copie.log_date == date(2026, 12, 24)
    assert journal.get_daily_log(date(2026, 12, 24)).entries == (copie,)


def test_migration_cible_datetime():
    """Une cible donnée en datetime est ramenée au jour."""
    journal = Journal()
    origine = journal.add_task("Courses", log_date=JOUR)
    copie = journal.migrate_task(origine.id, datetime(2026, 11, 30, 8, 0))
    assert copie.log_date == date(2026, 11, 30)


def test_migration_conserve_le_signifiant():
    """Une tâche prioritaire reste prioritaire après migration."""
    journal = Journal()
    origine = journal.add_task("Rapport", log_date=JOUR,
                               signifier=Signifier.PRIORITY)
    copie = journal.migrate_task(origine.id)
    assert copie.signifier == Signifier.PRIORITY
    assert str(copie) == "* • Rapport"


def test_migrations_successives():
    """Une tâche peut migrer plusieurs jours de suite (chaîne d'origines)."""
    journal = Journal()
    premiere = journal.add_task("Courses", log_date=JOUR)
    seconde = journal.migrate_task(premiere.id)
    troisieme = journal.migrate_task(seconde.id)
    assert troisieme.origin_id == seconde.id
    assert seconde.origin_id == premiere.id
    assert troisieme.log_date == date(2026, 11, 28)
    assert journal.pending_tasks() == [troisieme]


@pytest.mark.parametrize("cible", [JOUR, date(2026, 11, 25)])
def test_migration_cible_pas_apres_la_source(cible):
    """Migrer vers le même jour ou vers le passé lève InvalidDateError."""
    journal = Journal()
    origine = journal.add_task("Courses", log_date=JOUR)
    with pytest.raises(InvalidDateError):
        journal.migrate_task(origine.id, cible)
    assert origine.state == TaskState.TODO
    assert len(journal.daily_logs()) == 1
    assert len(journal.pending_tasks()) == 1


def test_migration_cible_pas_une_date():
    """Une cible qui n'est pas une date lève InvalidDateError."""
    journal = Journal()
    origine = journal.add_task("Courses", log_date=JOUR)
    with pytest.raises(InvalidDateError):
        journal.migrate_task(origine.id, "demain")
    assert origine.state == TaskState.TODO


def test_migrer_une_tache_terminee_interdit():
    """Une tâche terminée ne migre pas ; aucun log vide n'est créé."""
    journal = Journal()
    origine = journal.add_task("Courses", log_date=JOUR)
    journal.complete_task(origine.id)
    with pytest.raises(InvalidTransitionError):
        journal.migrate_task(origine.id)
    assert origine.state == TaskState.DONE
    assert len(journal.daily_logs()) == 1


def test_migrer_une_tache_abandonnee_ou_migree_interdit():
    """Une tâche abandonnée ou déjà migrée ne migre plus."""
    journal = Journal()
    abandonnee = journal.add_task("A", log_date=JOUR)
    migree = journal.add_task("B", log_date=JOUR)
    journal.abandon_task(abandonnee.id)
    journal.migrate_task(migree.id)
    with pytest.raises(InvalidTransitionError):
        journal.migrate_task(abandonnee.id)
    with pytest.raises(InvalidTransitionError):
        journal.migrate_task(migree.id)


def test_migrer_une_note_interdit():
    """Une note ne peut pas être migrée."""
    journal = Journal()
    note = journal.add_note("Idée", log_date=JOUR)
    with pytest.raises(InvalidTransitionError):
        journal.migrate_task(note.id)


def test_migrer_un_evenement_interdit():
    """Un événement ne peut pas être migré."""
    journal = Journal()
    evenement = journal.add_event("Partiel", date(2026, 12, 10),
                                  log_date=JOUR)
    with pytest.raises(InvalidTransitionError):
        journal.migrate_task(evenement.id)


def test_migrer_id_inconnu():
    """Migrer une entrée inexistante lève EntryNotFoundError."""
    journal = Journal()
    with pytest.raises(EntryNotFoundError):
        journal.migrate_task(42)


# ----------------------------------------------------------------------
# Migration d'une journée entière
# ----------------------------------------------------------------------

def test_migrate_day_ne_migre_que_les_taches_a_faire():
    """Seules les tâches à faire migrent ; les autres entrées restent."""
    journal = Journal()
    restante = journal.add_task("Restante", log_date=JOUR)
    terminee = journal.add_task("Terminée", log_date=JOUR)
    abandonnee = journal.add_task("Abandonnée", log_date=JOUR)
    note = journal.add_note("Note", log_date=JOUR)
    journal.complete_task(terminee.id)
    journal.abandon_task(abandonnee.id)
    copies = journal.migrate_day(JOUR)
    assert [c.name for c in copies] == ["Restante"]
    assert restante.state == TaskState.MIGRATED
    assert terminee.state == TaskState.DONE
    assert abandonnee.state == TaskState.ABANDONED
    assert note in journal.get_daily_log(JOUR).entries
    assert journal.get_daily_log(LENDEMAIN).entries == tuple(copies)


def test_migrate_day_plusieurs_taches_meme_nom():
    """Deux tâches de même nom migrent en deux tâches distinctes."""
    journal = Journal()
    journal.add_task("Appeler Paul", log_date=JOUR)
    journal.add_task("Appeler Paul", log_date=JOUR)
    copies = journal.migrate_day(JOUR)
    assert len(copies) == 2
    assert copies[0].id != copies[1].id


def test_migrate_day_vers_un_jour_choisi():
    """migrate_day accepte un jour d'arrivée."""
    journal = Journal()
    journal.add_task("A", log_date=JOUR)
    copies = journal.migrate_day(JOUR, date(2026, 12, 1))
    assert copies[0].log_date == date(2026, 12, 1)


def test_migrate_day_sans_log_ne_fait_rien():
    """Un jour sans log n'a rien à migrer : liste vide, pas d'erreur."""
    journal = Journal()
    assert journal.migrate_day(JOUR) == []
    assert journal.daily_logs() == []


def test_migrate_day_sans_tache_a_faire():
    """Un jour sans tâche à faire retourne une liste vide."""
    journal = Journal()
    journal.add_note("Note", log_date=JOUR)
    assert journal.migrate_day(JOUR) == []
    assert len(journal.daily_logs()) == 1


def test_migrate_day_cible_invalide_ne_modifie_rien():
    """Une cible invalide est refusée avant toute modification."""
    journal = Journal()
    tache = journal.add_task("A", log_date=JOUR)
    with pytest.raises(InvalidDateError):
        journal.migrate_day(JOUR, JOUR)
    assert tache.state == TaskState.TODO
    assert len(journal.pending_tasks()) == 1


def test_migrate_day_source_invalide():
    """Un jour source qui n'est pas une date lève InvalidDateError."""
    journal = Journal()
    with pytest.raises(InvalidDateError):
        journal.migrate_day("hier")


def test_migrate_day_deux_fois_ne_remigre_pas_l_origine():
    """Relancer migrate_day ne migre rien de plus (origines déjà migrées)."""
    journal = Journal()
    journal.add_task("A", log_date=JOUR)
    journal.migrate_day(JOUR)
    assert journal.migrate_day(JOUR) == []
    assert len(journal.pending_tasks()) == 1


# ----------------------------------------------------------------------
# Migration d'un mois
# ----------------------------------------------------------------------

def test_migration_mensuelle_par_defaut_mois_suivant():
    """Une tâche d'un Monthly Log migre vers le mois suivant."""
    journal = Journal()
    origine = journal.add_monthly_task("Réviser", month=MOIS)
    copie = journal.migrate_task(origine.id)
    assert origine.state == TaskState.MIGRATED
    assert copie.log_date == DECEMBRE
    assert copie.origin_id == origine.id
    assert journal.get_monthly_log(DECEMBRE).entries == (copie,)
    assert journal.daily_logs() == []


def test_migration_mensuelle_de_decembre_a_janvier():
    """Après décembre vient janvier de l'année suivante."""
    journal = Journal()
    origine = journal.add_monthly_task("Réviser", month=DECEMBRE)
    copie = journal.migrate_task(origine.id)
    assert copie.log_date == date(2027, 1, 1)


def test_migration_mensuelle_vers_un_mois_choisi():
    """Seuls l'année et le mois de la cible comptent."""
    journal = Journal()
    origine = journal.add_monthly_task("Réviser", month=MOIS)
    copie = journal.migrate_task(origine.id, date(2027, 3, 15))
    assert copie.log_date == date(2027, 3, 1)


@pytest.mark.parametrize("cible", [date(2026, 11, 30), date(2026, 10, 1)])
def test_migration_mensuelle_cible_pas_apres(cible):
    """Même mois ou mois passé : InvalidDateError, rien ne change."""
    journal = Journal()
    origine = journal.add_monthly_task("Réviser", month=MOIS)
    with pytest.raises(InvalidDateError):
        journal.migrate_task(origine.id, cible)
    assert origine.state == TaskState.TODO
    assert len(journal.monthly_logs()) == 1


def test_migrate_month():
    """migrate_month migre les tâches à faire du mois vers le suivant."""
    journal = Journal()
    restante = journal.add_monthly_task("Restante", month=MOIS)
    terminee = journal.add_monthly_task("Terminée", month=MOIS)
    journal.complete_task(terminee.id)
    copies = journal.migrate_month(date(2026, 11, 15))
    assert [c.name for c in copies] == ["Restante"]
    assert restante.state == TaskState.MIGRATED
    assert terminee.state == TaskState.DONE
    assert journal.get_monthly_log(DECEMBRE).entries == tuple(copies)


def test_migrate_month_vers_un_mois_choisi():
    """migrate_month accepte un mois d'arrivée."""
    journal = Journal()
    journal.add_monthly_task("A", month=MOIS)
    copies = journal.migrate_month(MOIS, date(2027, 2, 1))
    assert copies[0].log_date == date(2027, 2, 1)


def test_migrate_month_sans_log():
    """Un mois sans log n'a rien à migrer."""
    journal = Journal()
    assert journal.migrate_month(MOIS) == []
    assert journal.monthly_logs() == []


def test_migrate_month_cible_invalide_ne_modifie_rien():
    """Une cible invalide est refusée avant toute modification."""
    journal = Journal()
    tache = journal.add_monthly_task("A", month=MOIS)
    with pytest.raises(InvalidDateError):
        journal.migrate_month(MOIS, MOIS)
    assert tache.state == TaskState.TODO


def test_migrate_month_ne_touche_pas_aux_daily_logs():
    """Les tâches des Daily Logs du mois ne sont pas migrées avec le mois."""
    journal = Journal()
    quotidienne = journal.add_task("Jour", log_date=JOUR)
    journal.add_monthly_task("Mois", month=MOIS)
    journal.migrate_month(MOIS)
    assert quotidienne.state == TaskState.TODO


# ----------------------------------------------------------------------
# Planification
# ----------------------------------------------------------------------

def test_schedule_task_vers_un_mois_futur():
    """La tâche passe à « planifiée » et sa copie va au mois cible."""
    journal = Journal()
    origine = journal.add_task("Passeport", log_date=JOUR)
    copie = journal.schedule_task(origine.id, date(2027, 3, 10))
    assert origine.state == TaskState.SCHEDULED
    assert str(origine) == "< Passeport"
    assert copie.state == TaskState.TODO
    assert copie.log_date == date(2027, 3, 1)
    assert copie.origin_id == origine.id
    assert journal.get_monthly_log(date(2027, 3, 1)).entries == (copie,)


def test_schedule_task_depuis_un_monthly_log():
    """Une tâche mensuelle peut être planifiée sur un mois plus lointain."""
    journal = Journal()
    origine = journal.add_monthly_task("Passeport", month=MOIS)
    copie = journal.schedule_task(origine.id, date(2027, 1, 1))
    assert copie.log_date == date(2027, 1, 1)


def test_schedule_task_conserve_le_signifiant():
    """La copie planifiée garde le signifiant."""
    journal = Journal()
    origine = journal.add_task("A", log_date=JOUR,
                               signifier=Signifier.IDEA)
    copie = journal.schedule_task(origine.id, DECEMBRE)
    assert copie.signifier == Signifier.IDEA


@pytest.mark.parametrize("mois", [date(2026, 11, 28), date(2026, 5, 1)])
def test_schedule_task_mois_pas_apres(mois):
    """Planifier sur le même mois ou un mois passé est refusé."""
    journal = Journal()
    origine = journal.add_task("A", log_date=JOUR)
    with pytest.raises(InvalidDateError):
        journal.schedule_task(origine.id, mois)
    assert origine.state == TaskState.TODO
    assert journal.monthly_logs() == []


def test_schedule_task_mois_pas_une_date():
    """Un mois qui n'est pas une date lève InvalidDateError."""
    journal = Journal()
    origine = journal.add_task("A", log_date=JOUR)
    with pytest.raises(InvalidDateError):
        journal.schedule_task(origine.id, "décembre")


def test_schedule_task_terminee_interdit():
    """Une tâche terminée ne se planifie pas ; aucun log vide n'est créé."""
    journal = Journal()
    origine = journal.add_task("A", log_date=JOUR)
    journal.complete_task(origine.id)
    with pytest.raises(InvalidTransitionError):
        journal.schedule_task(origine.id, DECEMBRE)
    assert journal.monthly_logs() == []


def test_schedule_note_interdit():
    """Une note ne peut pas être planifiée."""
    journal = Journal()
    note = journal.add_note("Idée", log_date=JOUR)
    with pytest.raises(InvalidTransitionError):
        journal.schedule_task(note.id, DECEMBRE)


def test_schedule_id_inconnu():
    """Planifier une entrée inexistante lève EntryNotFoundError."""
    journal = Journal()
    with pytest.raises(EntryNotFoundError):
        journal.schedule_task(42, DECEMBRE)


def test_un_log_supprime_n_est_plus_trouvable_apres_migration():
    """Après suppression de la copie, son log disparaît (origine intacte)."""
    journal = Journal()
    origine = journal.add_task("A", log_date=JOUR)
    copie = journal.migrate_task(origine.id)
    journal.delete_entry(copie.id)
    with pytest.raises(LogNotFoundError):
        journal.get_daily_log(LENDEMAIN)
    assert origine.state == TaskState.MIGRATED
