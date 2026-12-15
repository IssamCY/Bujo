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
  ├── InvalidSignifierError     (niveau 2)
  ├── CollectionNotFoundError   (niveau 3)
  ├── DuplicateCollectionError  (niveau 3)
  └── InvalidJournalFileError   (niveau 3)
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

## Future Log, collections, sauvegarde, export et recherche (niveau 3)

```
FutureLog(start, months=6)        vue des mois à venir (pas une Log)
  months() / title() / render(monthly_logs, events)
Collection(name, description)     hérite de Log, nom en lecture seule

Entry.to_dict() / Task|Event|Note.from_dict(data) / entry_from_dict(data)

Journal (ajouts)
  add_future_task(name, month, ...)     tâche sur un mois à venir
  future_log(start, months) / render_future_log(start, months)
  create_collection / get_collection / collections / delete_collection
  add_to_collection / remove_from_collection / collections_of
  render_collection(name) / index() / render_index()
  export_daily_log_markdown(day) / export_month_markdown(month)
  search(entry_type, state, signifier, start, end, keyword)
  find_by_name(name)
  to_dict() / Journal.from_dict(data)

storage.py   save_journal(journal, path) / load_journal(path)
export.py    entry_to_markdown, daily_log_to_markdown, month_to_markdown,
             save_markdown
search.py    search_entries(entries, ...critères)
```

Choix de conception :
- **Future Log calculé.** Comme le calendrier d'un Monthly Log, il n'est pas
  stocké : il reprend, mois par mois, les tâches des Monthly Logs et les
  événements du mois. Planifier une tâche (`schedule_task`) ou en noter une
  pour plus tard (`add_future_task`) l'écrit dans le Monthly Log du mois
  choisi : elle apparaît donc toute seule dans le Future Log.
- **Collections = références.** Une collection garde un lien vers des entrées
  écrites dans les Daily/Monthly Logs, sans les copier. Une entrée peut être
  dans plusieurs collections ; la supprimer la retire de partout ; la copie
  d'une tâche migrée reste dans les mêmes collections. Les noms de
  collections sont uniques, sans tenir compte des majuscules.
- **Index** : quatre sections (Future Log, Monthly Logs, Daily Logs,
  Collections), pages triées par date avec leur nombre d'entrées.
- **Sauvegarde en JSON, jamais pickle** : relire un pickle peut exécuter du
  code. Le JSON n'est que des données, toutes vérifiées au chargement
  (types, dates, états, ids uniques, compteur). Toute anomalie lève
  `InvalidJournalFileError`. L'écriture passe par un fichier temporaire
  renommé ensuite (pas de fichier à moitié écrit), le fichier est privé
  (`0o600`) et sa taille est limitée à 10 Mo.
- **Le compteur d'ids est sauvegardé** : un id supprimé n'est jamais
  réattribué, même après rechargement. Les états sont remis tels quels
  (une tâche terminée reste terminée, sans repasser par les transitions).
- **Export Markdown** : symboles en code, tâche abandonnée barrée
  (`~~nom~~`), caractères spéciaux Markdown échappés. L'export d'un mois
  contient le calendrier, les tâches du mois puis chaque Daily Log du mois.
- **Recherche** : critères combinés (ET), chacun facultatif. La période
  compare la date du log, sauf pour un événement (jour où il a lieu). La
  recherche par nom (`find_by_name`) n'est qu'une facilité : c'est l'id
  qui identifie une entrée.

## Architecture des fichiers

```
bujo/
├── bujo/
│   ├── __init__.py
│   ├── exceptions.py       BujoError et ses filles
│   ├── models.py           TaskState, Signifier, Entry, Task, Event, Note
│   ├── pages.py            Log, DailyLog, MonthlyLog, Collection, FutureLog
│   ├── journal.py          Journal (niveaux 1, 2 et 3)
│   ├── storage.py          sauvegarde et rechargement JSON
│   ├── export.py           export Markdown
│   ├── search.py           recherche par critères
│   └── logging_config.py   configuration de logging (2 fichiers)
├── tests/
│   ├── test_models.py, test_journal.py        (niveau 1)
│   ├── test_pages.py, test_organisation.py    (logs)
│   ├── test_migration.py, test_signifiers.py
│   ├── test_display.py                        (rapid logging)
│   ├── test_future_log.py, test_collections.py (niveau 3)
│   ├── test_storage.py, test_export.py, test_search.py
│   └── test_journal_logs*.py, test_exceptions.py, ...
├── docs/
├── logs/
├── exemples/               journal.json et novembre-2026.md (démo)
├── .github/workflows/ci.yml
├── requirements.txt
├── README.md
└── .gitignore
```

Dépendances : exceptions <- models <- pages <- export, search <- journal <- storage ; logging_config utilisé par demo.py.
Les tests se lancent avec `python -m pytest`.