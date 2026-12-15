"""Démonstration de la bibliothèque bujo (génère les fichiers de logs)."""

from datetime import date, time

from bujo.exceptions import BujoError
from bujo.journal import Journal
from bujo.logging_config import setup_logging
from bujo.export import save_markdown
from bujo.models import Signifier, Task
from bujo.storage import load_journal, save_journal

AUJOURD_HUI = date(2026, 11, 26)
DOSSIER_EXEMPLES = "exemples"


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


def niveau_3(journal: Journal) -> Journal:
    """Joue le scénario du niveau 3 et retourne le journal rechargé.

    Future Log, collections, index, recherche, export Markdown, puis
    sauvegarde et rechargement en JSON.
    """
    # Future Log : une tâche planifiée et une tâche notée pour plus tard.
    memoire = journal.add_task("Choisir un sujet de mémoire",
                               log_date=date(2026, 11, 27))
    journal.schedule_task(memoire.id, date(2027, 2, 1))
    journal.add_future_task("Réserver les vacances", date(2027, 6, 1),
                            signifier=Signifier.PRIORITY)
    journal.add_event("Soutenance", date(2027, 1, 20), event_time=time(14, 0),
                      log_date=AUJOURD_HUI)
    print("\n--- Future Log ---")
    print(journal.render_future_log(date(2026, 12, 1), 7))

    # Collections : on range des entrées existantes par thème.
    journal.create_collection("Études", "Tout ce qui concerne les cours")
    for entree in journal.search(keyword="partiel"):
        journal.add_to_collection("Études", entree.id)
    journal.add_to_collection("Études", memoire.id)
    print("\n--- Collection Études ---")
    print(journal.render_collection("Études"))

    print("\n--- Index ---")
    print(journal.render_index())

    print("\n--- Recherche : tâches prioritaires ---")
    for entree in journal.search(entry_type=Task,
                                 signifier=Signifier.PRIORITY):
        print(" ", entree, f"(id {entree.id}, {entree.log_date})")

    # Export Markdown et sauvegarde JSON, dans le dossier exemples/.
    save_markdown(journal.export_month_markdown(AUJOURD_HUI),
                  f"{DOSSIER_EXEMPLES}/novembre-2026.md")
    chemin = save_journal(journal, f"{DOSSIER_EXEMPLES}/journal.json")
    recharge = load_journal(chemin)
    print(f"\nJournal sauvegardé puis rechargé depuis {chemin} : "
          f"{len(recharge.search())} entrées")
    return recharge


def erreurs_volontaires(journal: Journal) -> None:
    """Provoque quelques erreurs pour remplir errors.log."""
    tentatives = [
        lambda: journal.complete_task(1),
        lambda: journal.get_entry(999),
        lambda: journal.add_task("   "),
        lambda: journal.migrate_task(1),
        lambda: journal.migrate_task(4, date(2026, 1, 1)),
        lambda: journal.get_daily_log(date(2000, 1, 1)),
        lambda: journal.create_collection("études"),
        lambda: journal.get_collection("Cuisine"),
        lambda: journal.add_future_task("Trop tard", date(2000, 1, 1)),
        lambda: load_journal(f"{DOSSIER_EXEMPLES}/absent.json"),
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
    journal = niveau_3(journal)
    erreurs_volontaires(journal)


if __name__ == "__main__":
    main()
