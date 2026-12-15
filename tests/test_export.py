"""Tests de l'export Markdown."""

from datetime import date, time

from bujo.export import (
    daily_log_to_markdown,
    entry_to_markdown,
    escape_markdown,
    save_markdown,
)
from bujo.journal import Journal
from bujo.models import Event, Note, Signifier, Task
from bujo.pages import DailyLog

JOUR = date(2026, 11, 26)
DECEMBRE = date(2026, 12, 1)


def test_echappement():
    """Les caractères spéciaux Markdown sont protégés."""
    assert escape_markdown("*urgent* _a_ [b] #1") == (
        "\\*urgent\\* \\_a\\_ \\[b\\] \\#1"
    )
    assert escape_markdown("Texte simple") == "Texte simple"


def test_tache_a_faire():
    """Une tâche devient un élément de liste avec son symbole en code."""
    assert entry_to_markdown(Task(1, "Courses", log_date=JOUR)) == (
        "- `•` Courses"
    )


def test_tache_abandonnee_barree():
    """Le nom d'une tâche abandonnée est barré."""
    tache = Task(1, "Cuisine", log_date=JOUR)
    tache.abandon()
    assert entry_to_markdown(tache) == "- `~` ~~Cuisine~~"


def test_signifiant_et_description():
    """Le signifiant précède le symbole ; la description suit le nom."""
    note = Note(1, "Idée", "Un *jeu*", JOUR, Signifier.IDEA)
    assert entry_to_markdown(note) == "- `! -` Idée — Un \\*jeu\\*"


def test_evenement_heure_et_date():
    """Un événement montre son heure, et sa date si elle diffère du log."""
    le_jour_meme = Event(1, "Réunion", JOUR, event_time=time(14, 0),
                         log_date=JOUR)
    plus_tard = Event(2, "Partiel", date(2026, 12, 10), log_date=JOUR)
    assert entry_to_markdown(le_jour_meme) == "- `○` Réunion à 14:00"
    assert entry_to_markdown(plus_tard) == "- `○` Partiel le 10/12/2026"


def test_daily_log_vide():
    """Un Daily Log vide affiche « (aucune entrée) » en italique."""
    assert daily_log_to_markdown(DailyLog(JOUR)) == (
        "# Jeudi 26 novembre 2026\n\n_(aucune entrée)_\n"
    )


def test_export_daily_log():
    """Le journal exporte un Daily Log complet."""
    journal = Journal()
    courses = journal.add_task("Courses", "Lait", log_date=JOUR)
    journal.add_note("Idée", log_date=JOUR)
    journal.complete_task(courses.id)
    assert journal.export_daily_log_markdown(JOUR) == (
        "# Jeudi 26 novembre 2026\n"
        "\n"
        "- `×` Courses — Lait\n"
        "- `-` Idée\n"
    )


def test_export_jour_sans_log():
    """Exporter un jour sans entrée ne lève pas d'erreur."""
    texte = Journal().export_daily_log_markdown(JOUR)
    assert "_(aucune entrée)_" in texte


def test_export_mois():
    """L'export d'un mois contient calendrier, tâches et Daily Logs."""
    journal = Journal()
    journal.add_event("Partiel", date(2026, 12, 10), event_time=time(9, 0),
                      log_date=JOUR)
    journal.add_monthly_task("Réviser", month=DECEMBRE,
                             signifier=Signifier.PRIORITY)
    journal.add_task("Acheter un cadeau", log_date=date(2026, 12, 3))
    journal.add_task("Hors du mois", log_date=JOUR)
    assert journal.export_month_markdown(DECEMBRE) == (
        "# Décembre 2026\n"
        "\n"
        "## Calendrier\n"
        "\n"
        "- **10 jeu** `○` Partiel à 09:00\n"
        "\n"
        "## Tâches du mois\n"
        "\n"
        "- `* •` Réviser\n"
        "\n"
        "## Jeudi 3 décembre 2026\n"
        "\n"
        "- `•` Acheter un cadeau\n"
    )


def test_export_mois_vide():
    """Un mois sans rien s'exporte avec des sections vides."""
    texte = Journal().export_month_markdown(DECEMBRE)
    assert "_(aucun événement)_" in texte
    assert "_(aucune entrée)_" in texte


def test_save_markdown(tmp_path):
    """save_markdown écrit le texte en UTF-8, dossier compris."""
    chemin = save_markdown("# Décembre\n", tmp_path / "export" / "mois.md")
    assert chemin.read_text(encoding="utf-8") == "# Décembre\n"
