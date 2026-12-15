# Glossaire commun

| Terme | Définition simple | Dans le code |
|---|---|---|
| Entrée | Unité de base du journal. Trois types possibles. | Classe abstraite `Entry` |
| Tâche | Quelque chose à faire. Elle a un état. | `Task` |
| Événement | Quelque chose qui se passe à une date (et éventuellement une heure). | `Event` |
| Note | Une information à retenir, sans action ni date. | `Note` |
| État d'une tâche | À faire `•`, terminée `×`, migrée `>`, planifiée `<`, abandonnée (barrée). | `Enum` des états |
| Migration | Reporter une tâche non terminée vers un autre jour ou mois : l'originale passe à migrée `>`, une copie « à faire » est écrite dans le log d'arrivée. | `Journal.migrate_task`, `migrate_day`, `migrate_month` |
| Planifier | Envoyer une tâche sur un mois futur (état planifiée `<`) ; elle apparaît dans le Future Log. | `Journal.schedule_task`, `add_future_task` |
| Abandonner | Renoncer à une tâche devenue sans objet. | État de la tâche |
| Daily Log | Page d'un jour : ses entrées, ajoutées au fil de l'eau. | `DailyLog` |
| Monthly Log | Page d'un mois : calendrier et tâches du mois. | `MonthlyLog` |
| Future Log | Vue des mois à venir : pour chaque mois, ses événements et ses tâches. Calculée, pas stockée. | `FutureLog`, `Journal.render_future_log` |
| Collection | Page thématique libre (lectures, projet...) qui regroupe des entrées déjà écrites ailleurs. | `Collection`, `Journal.create_collection` |
| Index | Table des matières : Future Log, Monthly Logs, Daily Logs et collections. | `Journal.index`, `render_index` |
| Sauvegarde | Enregistrement du journal dans un fichier JSON (jamais pickle). | `bujo.storage` |
| Export | Copie d'un jour ou d'un mois au format Markdown. | `bujo.export` |
| Recherche | Filtre des entrées par type, état, signifiant, période et mot-clé. | `Journal.search` |
| Signifiant | Marque ajoutée à une entrée : `*` priorité, `!` idée. | `Signifier`, attribut `Entry.signifier` |
| Rapid logging | La notation courte par symboles. | `render_daily_log`, `render_monthly_log` |
| Identifiant unique | Numéro propre à chaque entrée, même si deux ont le même nom. | Attribut `id` |

## Décisions à prendre à deux

- Le mot « log » désigne les pages du journal (Daily Log, Monthly Log). Pour la journalisation technique, on dit « fichiers de logs ».
- Langue du code : identifiants en anglais, docstrings en français.
- Symbole de la tâche abandonnée : `~` (choix retenu).
- Une tâche mensuelle a pour date de log le 1er de son mois.