# Conception du projet Bullet Journal

## Entrées (niveau 1)

```
Entry (abstraite)
  attributs : id, name, description, created_at, log_date
  méthode abstraite : symbol()
      ├── Task    + state (TaskState), origin_id
      │           méthodes : complete(), abandon()
      ├── Event   + event_date, event_time (optionnelle)
      └── Note    (rien de plus)

TaskState (Enum) : TODO, DONE, MIGRATED, SCHEDULED, ABANDONED

BujoError (mère)
  ├── EntryNotFoundError
  ├── EmptyNameError
  ├── InvalidDateError
  ├── InvalidTransitionError
  ├── LogNotFoundError          (niveau 2)
  └── InvalidSignifierError     (niveau 2)
```

Règle de transitions : seule une tâche `TODO` peut changer d'état.
`DONE`, `MIGRATED`, `SCHEDULED` et `ABANDONED` sont des états finaux.
Toute tentative de modification lève `InvalidTransitionError`.


## Journal (niveau 1)

```
Journal
  attributs privés : _entries (dictionnaire {id: entrée}), _next_id (compteur)
  add_task(name, description) / add_event(...) / add_note(...)
  get_entry(entry_id)       -> lève EntryNotFoundError si l'id n'existe pas
  complete_task(entry_id)   -> passe la tâche à DONE
  abandon_task(entry_id)    -> passe la tâche à ABANDONED
  delete_entry(entry_id)
  pending_tasks()           -> liste des tâches à l'état TODO
```

Choix de conception :
- Un dictionnaire `{id: entrée}` : on retrouve une entrée directement par son identifiant, sans parcourir une liste.
- Un compteur `_next_id` : on ajoute 1 à chaque nouvelle entrée, donc deux entrées n'ont jamais le même id.
- `_entries` est privé : on n'y touche que par les méthodes du journal (encapsulation).
- Les vérifications sont dans les classes : `Task` refuse les transitions interdites, `Journal` refuse les ids inconnus.


## Logs, signifiants et migration (niveau 2)

```
Signifier (Enum) : PRIORITY (*), IDEA (!)
Entry.signifier : propriété, None par défaut, validée (InvalidSignifierError)
Entry.label()   : « [signifiant] symbole nom », ex. « * • Rapport »

Task.migrate() / Task.schedule() : TODO -> MIGRATED / SCHEDULED

Log (abstraite)  : entrées ordonnées par écriture, render()
  ├── DailyLog(day)       titre « Jeudi 26 novembre 2026 »
  └── MonthlyLog(month)   titre « Décembre 2026 », calendrier + tâches

Journal (ajouts)
  add_monthly_task(...)           tâche dans un Monthly Log
  get_daily_log / get_monthly_log -> LogNotFoundError si absent
  daily_logs() / monthly_logs()   triés par date
  set_signifier(id, signifier)
  migrate_task(id, target=None)   jour ou mois selon le log d'origine
  migrate_day(source, target=None) / migrate_month(source, target=None)
  schedule_task(id, month)
  render_daily_log(day) / render_monthly_log(month)
```

Choix de conception :
- Chaque entrée appartient à **un seul** log. Le journal garde un dictionnaire
  `{id: log}` (`_homes`) pour retrouver la page d'une entrée sans parcourir
  tous les logs. Les logs sont indexés par date : le jour pour un Daily Log,
  le 1er du mois pour un Monthly Log.
- Le calendrier d'un Monthly Log n'est pas stocké : il est calculé à
  l'affichage à partir des événements dont la date tombe dans le mois.
  Un événement n'existe donc qu'une fois (dans le Daily Log où il a été écrit).
- **Migrer = copier.** L'originale passe à `MIGRATED` et reste visible dans son
  log (symbole `>`). Une nouvelle tâche (nouvel id, même nom, description et
  signifiant, `origin_id` = id d'origine) est écrite dans le log d'arrivée.
  Ainsi deux tâches de même nom ne sont jamais confondues.
- Une migration est **atomique** : la cible est vérifiée d'abord, puis l'état
  change, puis la copie est créée. Une erreur ne laisse aucune trace (pas de
  tâche à moitié migrée, pas de log vide).
- Cible d'une migration : strictement postérieure à la source (jour pour un
  Daily Log, mois pour un Monthly Log), sinon `InvalidDateError`.
- Migrer ou planifier une note ou un événement : `InvalidTransitionError`.
- Un log devenu vide (dernière entrée supprimée) disparaît du journal.
- `render_*` d'un jour ou mois sans log affiche un log vide au lieu de lever
  une erreur ; `get_*` lève `LogNotFoundError`.
- Dates : `datetime` accepté partout et ramené au jour (`to_day`).

## Architecture des fichiers

```
bujo/
├── bujo/
│   ├── __init__.py
│   ├── exceptions.py       BujoError et ses filles
│   ├── models.py           TaskState, Signifier, Entry, Task, Event, Note
│   ├── pages.py            Log, DailyLog, MonthlyLog, fonctions de dates
│   ├── journal.py          Journal (niveaux 1 et 2)
│   └── logging_config.py   configuration de logging (2 fichiers)
├── tests/
│   ├── test_models.py, test_journal.py        (niveau 1)
│   ├── test_pages.py, test_organisation.py    (logs)
│   ├── test_migration.py, test_signifiers.py
│   ├── test_display.py                        (rapid logging)
│   └── test_journal_logs*.py, test_exceptions.py, ...
├── docs/
├── logs/
├── .github/workflows/ci.yml
├── requirements.txt
├── README.md
└── .gitignore
```

Dépendances : exceptions <- models <- pages <- journal ; logging_config utilisé par demo.py.
Les tests se lancent avec `python -m pytest`.