"""Démonstration de la bibliothèque bujo (génère les fichiers de logs)."""

from datetime import date, time

from bujo.exceptions import BujoError
from bujo.journal import Journal
from bujo.logging_config import setup_logging
from bujo.models import Signifier

AUJOURD_HUI = date(2026, 11, 26)


def niveau_1(journal: Journal) -> None:
    """Joue le scénario du niveau 1 : ajouter, terminer, abandonner."""
    courses = journal.add_task("Faire les courses", "Lait, pain",
                               log_date=AUJOURD_HUI)
    journal.add_task("Rendre le rapport", log_date=AUJOURD_HUI)
    cuisine = journal.add_task("Rénover la cuisine", log_date=AUJOURD_HUI)
    journal.add_note("Idée", "Créer un jeu en Python", log_date=AUJOURD_HUI)
    journal.add_event("Partiel", date(2026, 12, 10), event_time=time(9, 0),
                      log_date=AUJOURD_HUI)

    journal.complete_task(courses.id)
    journal.abandon_task(cuisine.id)

    print("Tâches à faire :")
    for task in journal.pending_tasks():
        print(" ", task)


def niveau_2(journal: Journal) -> None:
    """Joue le scénario du niveau 2 : logs, signifiants, migration."""
    rapport = journal.pending_tasks()[0]
    journal.set_signifier(rapport.id, Signifier.PRIORITY)
    journal.add_note("Apprendre pytest", log_date=AUJOURD_HUI,
                     signifier=Signifier.IDEA)
    journal.add_monthly_task("Préparer le partiel", month=AUJOURD_HUI,
                             signifier=Signifier.PRIORITY)
    journal.add_monthly_task("Réserver le train de Noël", month=AUJOURD_HUI)

    print("\n--- Daily Log du soir, avant migration ---")
    print(journal.render_daily_log(AUJOURD_HUI))

    # Fin de journée : les tâches non terminées passent au lendemain.
    journal.migrate_day(AUJOURD_HUI)
    print("\n--- Daily Log d'origine, après migration ---")
    print(journal.render_daily_log(AUJOURD_HUI))
    print("\n--- Daily Log du lendemain ---")
    print(journal.render_daily_log(date(2026, 11, 27)))

    # Fin de mois : migration des tâches du mois vers le mois suivant.
    journal.migrate_month(AUJOURD_HUI)
    print("\n--- Monthly Log de novembre ---")
    print(journal.render_monthly_log(date(2026, 11, 1)))
    print("\n--- Monthly Log de décembre ---")
    print(journal.render_monthly_log(date(2026, 12, 1)))


def erreurs_volontaires(journal: Journal) -> None:
    """Provoque quelques erreurs pour remplir errors.log."""
    tentatives = [
        lambda: journal.complete_task(1),
        lambda: journal.get_entry(999),
        lambda: journal.add_task("   "),
        lambda: journal.migrate_task(1),
        lambda: journal.migrate_task(4, date(2026, 1, 1)),
        lambda: journal.get_daily_log(date(2000, 1, 1)),
    ]
    print("\n--- Erreurs attendues ---")
    for tentative in tentatives:
        try:
            tentative()
        except BujoError as erreur:
            print(f"{type(erreur).__name__} : {erreur}")


def main() -> None:
    """Joue un scénario complet d'utilisation du journal."""
    setup_logging("logs")
    journal = Journal()
    niveau_1(journal)
    niveau_2(journal)
    erreurs_volontaires(journal)


if __name__ == "__main__":
    main()
