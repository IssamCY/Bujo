# Bujo : bibliothèque Python de Bullet Journal

Projet ING1 GIA, CY Tech. Bibliothèque qui modélise un Bullet Journal :
tâches, événements et notes, rangés en Daily Logs et Monthly Logs, avec
cycle de vie des tâches, migration, signifiants, affichage en rapid logging,
Future Log, collections, index, sauvegarde JSON, export Markdown, recherche,
journalisation (`logging`) et tests (`pytest`). Niveaux 1, 2 et 3 du sujet.

## Installation

```bash
conda create -n bujo python=3.12
conda activate bujo
pip install -r requirements.txt
```

## Exemple d'utilisation

```python
from datetime import date

from bujo.journal import Journal
from bujo.models import Signifier

journal = Journal()
jour = date(2026, 11, 26)

courses = journal.add_task("Faire les courses", "Lait, pain", log_date=jour)
journal.add_task("Rendre le rapport", log_date=jour,
                 signifier=Signifier.PRIORITY)
journal.add_note("Créer un jeu en Python", log_date=jour,
                 signifier=Signifier.IDEA)
journal.add_event("Partiel", date(2026, 12, 10), log_date=jour)
journal.add_monthly_task("Préparer le partiel", month=jour)

journal.complete_task(courses.id)
print(journal.render_daily_log(jour))
# Jeudi 26 novembre 2026
# ======================
# × Faire les courses
# * • Rendre le rapport
# ! - Créer un jeu en Python
# ○ Partiel le 10/12/2026

# Fin de journée : les tâches non terminées passent au lendemain.
journal.migrate_day(jour)

# Fin de mois : les tâches du mois passent au mois suivant.
journal.migrate_month(jour)
print(journal.render_monthly_log(date(2026, 12, 1)))
```

Suite de l'exemple avec le niveau 3 :

```python
from bujo.export import save_markdown
from bujo.models import Task
from bujo.storage import load_journal, save_journal

# Future Log : planifier une tâche, ou en noter une pour plus tard.
journal.add_future_task("Réserver les vacances", date(2027, 6, 1))
print(journal.render_future_log(date(2026, 12, 1), months=7))

# Collections et index.
journal.create_collection("Études", "Tout ce qui concerne les cours")
for entree in journal.search(keyword="partiel"):
    journal.add_to_collection("Études", entree.id)
print(journal.render_collection("Études"))
print(journal.render_index())

# Recherche par critères combinés.
journal.search(entry_type=Task, signifier=Signifier.PRIORITY,
               start=date(2026, 11, 1), end=date(2026, 11, 30))

# Export Markdown et sauvegarde JSON.
save_markdown(journal.export_month_markdown(jour), "novembre-2026.md")
save_journal(journal, "journal.json")
journal = load_journal("journal.json")
```

Un scénario complet est fourni : `python demo.py`. Il génère les fichiers
de logs dans `logs/`, ainsi qu'une sauvegarde JSON et un export Markdown
dans `exemples/`.

## Fonctionnalités

### Niveau 1 : le socle

- trois types d'entrées : tâche, événement, note
- identifiant unique pour chaque entrée
- cycle de vie des tâches : à faire, terminée, migrée, planifiée, abandonnée
  (seule une tâche à faire peut changer d'état)
- ajouter, terminer, abandonner, supprimer, lister les tâches à faire
- exceptions personnalisées (`BujoError` et ses filles)
- journalisation dans deux fichiers : `logs/debug.log` (tout) et
  `logs/errors.log` (erreurs uniquement)

### Niveau 2 : la méthode Bullet Journal

- **Daily Logs et Monthly Logs** : chaque entrée appartient à un log
  (`add_task`, `add_event`, `add_note` pour un jour ; `add_monthly_task`
  pour un mois ; `get_daily_log`, `get_monthly_log`, `daily_logs`,
  `monthly_logs`)
- **Migration** : `migrate_task` (une tâche), `migrate_day` (toute une
  journée vers un autre jour) et `migrate_month` (tout un mois vers le
  suivant). La tâche d'origine passe à « migrée » et une copie « à faire »
  est écrite dans le log d'arrivée (`origin_id` garde le lien)
- **Planification** : `schedule_task` envoie une tâche sur un mois futur
  (état « planifiée »)
- **Signifiants** : priorité `*` et idée `!`, à la création ou avec
  `set_signifier` ; ils sont conservés par la migration
- **Affichage en rapid logging** : `render_daily_log` et
  `render_monthly_log` (calendrier des événements + tâches du mois)

Règles de migration : une tâche d'un Daily Log migre vers un jour
**postérieur** (par défaut le lendemain) ; une tâche d'un Monthly Log vers
un mois **postérieur** (par défaut le mois suivant). Seule une tâche « à
faire » peut migrer ; une note ou un événement ne migre pas
(`InvalidTransitionError`). Une migration refusée ne modifie rien.

### Niveau 3 : pour aller plus loin

- **Future Log** : `render_future_log(start, months)` affiche les mois à
  venir avec leurs événements et leurs tâches ; `add_future_task` note une
  tâche sur un mois futur, `schedule_task` y envoie une tâche existante
- **Collections** : pages thématiques (`create_collection`,
  `add_to_collection`, `remove_from_collection`, `render_collection`...).
  Une collection référence des entrées existantes sans les copier
- **Index** : `index()` et `render_index()` listent Future Log, Monthly
  Logs, Daily Logs et collections
- **Sauvegarde JSON** : `save_journal` et `load_journal` (module
  `bujo.storage`). Pas de pickle ; fichier vérifié au chargement
  (`InvalidJournalFileError`), écriture atomique, fichier privé
- **Export Markdown** : `export_daily_log_markdown`,
  `export_month_markdown` et `save_markdown` (module `bujo.export`)
- **Recherche** : `search(entry_type, state, signifier, start, end,
  keyword)`, critères combinables ; `find_by_name` en complément
- **Couverture de tests** : 100 %, la CI échoue sous 90 %

## Symboles (rapid logging)

| Symbole | Signification |
|---|---|
| `•` | tâche à faire |
| `×` | tâche terminée |
| `>` | tâche migrée |
| `<` | tâche planifiée |
| `~` | tâche abandonnée |
| `○` | événement |
| `-` | note |
| `*` | signifiant : priorité (devant le symbole : `* •`) |
| `!` | signifiant : idée (devant le symbole : `! -`) |

Dans l'export Markdown, le nom d'une tâche abandonnée est en plus barré
(`~~nom~~`).

## Tests et qualité

```bash
python -m pytest --cov=bujo --cov-report=term-missing --cov-fail-under=90
flake8 bujo tests
```

Une intégration continue (GitHub Actions) lance ces vérifications à chaque
envoi : PEP 8, présence des docstrings, tests et couverture d'au moins 90 %.

## Structure du dépôt

```
bujo/        le package (exceptions, models, pages, journal, storage,
             export, search, logging_config)
tests/       les tests pytest
docs/        glossaire et conception
logs/        fichiers de logs produits par demo.py
exemples/    sauvegarde JSON et export Markdown produits par demo.py
demo.py      scénario de démonstration
```

## Équipe

Issam Dougarem

Ayoub Benmoualli

Ayman Yazid

## Sources

1.	[BuJo – Bullet Journal (partie 1)](https://christophethibierge.com/blogthib/2018/11/04/bujo-bullet-journal-1/), blog de Christophe Thibierge
2.	[BuJo (partie 2)](https://christophethibierge.com/blogthib/2018/11/06/bujo-2/), blog de Christophe Thibierge
3.	https://thibierge.net/index.html , Site web Christophe Thibierge
4.	[Comment faire un bullet journal](https://www.clairefontaine.com/fr/actualites/comment-faire-un-bullet-journal-n105), Clairefontaine

