"""Tests de l'affichage des logs avec les symboles du rapid logging."""

from datetime import date, time

from bujo.journal import Journal
from bujo.models import Signifier

JOUR = date(2026, 11, 26)


def test_affichage_du_daily_log():
    """Le Daily Log montre chaque entrée avec son symbole et son signifiant."""
    journal = Journal()
    terminee = journal.add_task("Faire les courses", log_date=JOUR)
    journal.add_task("Rendre le rapport", log_date=JOUR,
                     signifier=Signifier.PRIORITY)
    migree = journal.add_task("Appeler Paul", log_date=JOUR)
    planifiee = journal.add_task("Passeport", log_date=JOUR)
    abandonnee = journal.add_task("Rénover la cuisine", log_date=JOUR)
    journal.add_event("Réunion", JOUR, event_time=time(14, 30),
                      log_date=JOUR)
    journal.add_note("Créer un jeu", log_date=JOUR,
                     signifier=Signifier.IDEA)
    journal.complete_task(terminee.id)
    journal.migrate_task(migree.id)
    journal.schedule_task(planifiee.id, date(2027, 1, 1))
    journal.abandon_task(abandonnee.id)
    assert journal.render_daily_log(JOUR) == (
        "Jeudi 26 novembre 2026\n"
        "======================\n"
        "× Faire les courses\n"
        "* • Rendre le rapport\n"
        "> Appeler Paul\n"
        "< Passeport\n"
        "~ Rénover la cuisine\n"
        "○ Réunion à 14:30\n"
        "! - Créer un jeu"
    )


def test_affichage_d_un_jour_sans_entree():
    """Un jour sans entrée s'affiche comme un log vide, sans erreur."""
    journal = Journal()
    assert journal.render_daily_log(date(2030, 1, 1)) == (
        "Mardi 1 janvier 2030\n"
        "====================\n"
        "(aucune entrée)"
    )
    assert journal.daily_logs() == []


def test_affichage_d_un_evenement_d_un_autre_jour():
    """Un événement futur écrit aujourd'hui rappelle sa date."""
    journal = Journal()
    journal.add_event("Partiel", date(2026, 12, 10), log_date=JOUR)
    assert "○ Partiel le 10/12/2026" in journal.render_daily_log(JOUR)


def test_affichage_du_monthly_log():
    """Le Monthly Log montre le calendrier trié puis les tâches du mois."""
    journal = Journal()
    journal.add_event("Soutenance", date(2026, 12, 18),
                      event_time=time(10, 0), log_date=JOUR)
    journal.add_event("Partiel", date(2026, 12, 10),
                      event_time=time(9, 0), log_date=JOUR,
                      signifier=Signifier.PRIORITY)
    journal.add_event("Rendu du projet", date(2026, 12, 10), log_date=JOUR)
    journal.add_event("Vacances", date(2027, 1, 4), log_date=JOUR)
    journal.add_monthly_task("Réviser", month=date(2026, 12, 1),
                             signifier=Signifier.PRIORITY)
    terminee = journal.add_monthly_task("Réserver le train",
                                        month=date(2026, 12, 1))
    journal.complete_task(terminee.id)
    assert journal.render_monthly_log(date(2026, 12, 20)) == (
        "Décembre 2026\n"
        "=============\n"
        "Calendrier\n"
        "  10 jeu ○ Rendu du projet\n"
        "  10 jeu * ○ Partiel à 09:00\n"
        "  18 ven ○ Soutenance à 10:00\n"
        "Tâches du mois\n"
        "  * • Réviser\n"
        "  × Réserver le train"
    )


def test_monthly_log_avec_seulement_des_evenements():
    """Le calendrier s'affiche même sans tâche mensuelle."""
    journal = Journal()
    journal.add_event("Partiel", date(2026, 12, 10), log_date=JOUR)
    assert journal.render_monthly_log(date(2026, 12, 1)) == (
        "Décembre 2026\n"
        "=============\n"
        "Calendrier\n"
        "  10 jeu ○ Partiel\n"
        "Tâches du mois\n"
        "  (aucune entrée)"
    )
    assert journal.monthly_logs() == []


def test_affichage_d_un_mois_vide():
    """Un mois sans rien s'affiche proprement."""
    journal = Journal()
    texte = journal.render_monthly_log(date(2027, 3, 1))
    assert "(aucun événement)" in texte
    assert "(aucune entrée)" in texte


def test_affichage_apres_migration_de_mois():
    """Après migration, les deux mois montrent > puis la copie à faire."""
    journal = Journal()
    journal.add_monthly_task("Réviser", month=date(2026, 11, 1))
    journal.migrate_month(date(2026, 11, 1))
    assert "  > Réviser" in journal.render_monthly_log(date(2026, 11, 1))
    assert "  • Réviser" in journal.render_monthly_log(date(2026, 12, 1))
