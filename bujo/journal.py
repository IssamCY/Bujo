"""Journal : entrées, logs, migration, Future Log, collections et index."""

import logging
from datetime import date, time, timedelta
from typing import Any

from bujo.exceptions import (
    BujoError,
    CollectionNotFoundError,
    DuplicateCollectionError,
    EntryNotFoundError,
    InvalidDateError,
    InvalidJournalFileError,
    InvalidTransitionError,
    LogNotFoundError,
)
from bujo.export import daily_log_to_markdown, month_to_markdown
from bujo.search import search_entries
from bujo.models import (
    Entry,
    Event,
    Note,
    Signifier,
    Task,
    TaskState,
    entry_from_dict,
)
from bujo.pages import (
    Collection,
    DailyLog,
    FutureLog,
    MonthlyLog,
    month_start,
    next_month,
    to_day,
)

logger = logging.getLogger(__name__)

# Une page du journal : un Daily Log ou un Monthly Log.
Page = DailyLog | MonthlyLog

# Version du format de sauvegarde : à augmenter si la structure change.
FORMAT_VERSION = 1


def count_text(count: int) -> str:
    """Retourne « 0 entrée », « 1 entrée » ou « n entrées »."""
    # En français, 0 et 1 sont au singulier.
    return f"{count} entrée" if count <= 1 else f"{count} entrées"


class Journal:
    """Journal qui range les entrées dans des logs et les retrouve par id.

    Chaque entrée appartient à exactement un log : un Daily Log (une
    journée) ou un Monthly Log (un mois). Les entrées sont indexées par
    identifiant, car deux entrées peuvent avoir le même nom (et une tâche
    migrée réapparaît sous le même nom d'un jour à l'autre).
    """

    def __init__(self) -> None:
        """Crée un journal vide."""
        self._entries: dict[int, Entry] = {}
        self._next_id = 1
        # Les logs sont indexés par leur date : le jour pour un Daily Log,
        # le premier jour du mois pour un Monthly Log.
        self._daily_logs: dict[date, DailyLog] = {}
        self._monthly_logs: dict[date, MonthlyLog] = {}
        # Associe l'id d'une entrée au log qui la contient : on retrouve
        # sa page directement, sans chercher dans tous les logs.
        self._homes: dict[int, Page] = {}
        # Collections indexées par nom en minuscules : « Lectures » et
        # « lectures » désignent la même collection.
        self._collections: dict[str, Collection] = {}

    # ------------------------------------------------------------------
    # Ajout d'entrées
    # ------------------------------------------------------------------

    def add_task(self, name: str, description: str = "",
                 log_date: date | None = None,
                 signifier: Signifier | None = None) -> Task:
        """Ajoute une tâche à faire dans le Daily Log du jour et la retourne.

        Sans log_date, le jour est aujourd'hui.
        """
        task = Task(self._next_id, name, description, log_date,
                    signifier=signifier)
        self._register(task, self._daily_log(task.log_date))
        return task

    def add_monthly_task(self, name: str, description: str = "",
                         month: date | None = None,
                         signifier: Signifier | None = None) -> Task:
        """Ajoute une tâche à faire dans le Monthly Log du mois.

        Seuls l'année et le mois de « month » comptent ; sans month, le mois
        est le mois en cours. La date du log de la tâche est le premier
        jour du mois. Retourne la tâche créée.
        """
        first = month_start(month if month is not None else date.today())
        task = Task(self._next_id, name, description, first,
                    signifier=signifier)
        self._register(task, self._monthly_log(first))
        return task

    def add_future_task(self, name: str, month: date, description: str = "",
                        signifier: Signifier | None = None) -> Task:
        """Note une tâche dans le Future Log, sur un mois à venir.

        La tâche est écrite dans le Monthly Log de ce mois, qui doit être
        postérieur au mois en cours (sinon InvalidDateError). Retourne la
        tâche créée.
        """
        first = month_start(month)
        if first <= month_start(date.today()):
            logger.error("Tâche future refusée : %s n'est pas à venir",
                         f"{first:%m/%Y}")
            raise InvalidDateError(
                "Le mois d'une tâche future doit être après le mois en cours"
            )
        return self.add_monthly_task(name, description, first, signifier)

    def add_event(self, name: str, event_date: date, description: str = "",
                  event_time: time | None = None,
                  log_date: date | None = None,
                  signifier: Signifier | None = None) -> Event:
        """Ajoute un événement dans le Daily Log du jour et le retourne.

        L'événement apparaît aussi dans le calendrier du Monthly Log du
        mois de sa date (voir render_monthly_log).
        """
        event = Event(self._next_id, name, event_date, description,
                      event_time, log_date, signifier)
        self._register(event, self._daily_log(event.log_date))
        return event

    def add_note(self, name: str, description: str = "",
                 log_date: date | None = None,
                 signifier: Signifier | None = None) -> Note:
        """Ajoute une note dans le Daily Log du jour et la retourne."""
        note = Note(self._next_id, name, description, log_date,
                    signifier=signifier)
        self._register(note, self._daily_log(note.log_date))
        return note

    # ------------------------------------------------------------------
    # Consultation et modification d'une entrée
    # ------------------------------------------------------------------

    def get_entry(self, entry_id: int) -> Entry:
        """Retourne l'entrée ; lève EntryNotFoundError si elle n'existe pas."""
        if entry_id not in self._entries:
            logger.error("Entrée introuvable : id=%d", entry_id)
            raise EntryNotFoundError(
                f"Aucune entrée avec l'identifiant {entry_id}"
            )
        return self._entries[entry_id]

    def complete_task(self, entry_id: int) -> None:
        """Termine la tâche correspondant à l'identifiant."""
        self._get_task(entry_id).complete()

    def abandon_task(self, entry_id: int) -> None:
        """Abandonne la tâche correspondant à l'identifiant."""
        self._get_task(entry_id).abandon()

    def set_signifier(self, entry_id: int,
                      signifier: Signifier | None) -> None:
        """Met un signifiant sur l'entrée (None pour le retirer).

        Lève EntryNotFoundError si l'entrée n'existe pas et
        InvalidSignifierError si le signifiant n'existe pas.
        """
        entry = self.get_entry(entry_id)
        entry.signifier = signifier
        logger.info("Signifiant de l'entrée %d : %s", entry_id,
                    signifier.value if signifier else "aucun")

    def delete_entry(self, entry_id: int) -> None:
        """Supprime l'entrée ; lève EntryNotFoundError si elle n'existe pas.

        Un log devenu vide disparaît du journal.
        """
        self.get_entry(entry_id)
        del self._entries[entry_id]
        home = self._homes.pop(entry_id)
        home.remove(entry_id)
        self._drop_if_empty(home)
        # Une entrée supprimée disparaît aussi des collections.
        for collection in self._collections.values():
            collection.remove(entry_id)
        logger.info("Entrée supprimée : id=%d", entry_id)

    def search(self, entry_type: type[Entry] | None = None,
               state: TaskState | None = None,
               signifier: Signifier | None = None,
               start: date | None = None, end: date | None = None,
               keyword: str | None = None) -> list[Entry]:
        """Retourne les entrées qui respectent tous les critères donnés.

        Exemple : search(entry_type=Task, signifier=Signifier.PRIORITY,
        start=date(2026, 12, 1), keyword="rapport"). Voir
        bujo.search.search_entries pour le détail des critères.
        """
        return search_entries(self._entries.values(), entry_type, state,
                              signifier, start, end, keyword)

    def find_by_name(self, name: str) -> list[Entry]:
        """Retourne les entrées qui portent exactement ce nom.

        Facilité secondaire : plusieurs entrées peuvent avoir le même nom,
        c'est l'identifiant qui reste la référence. Les majuscules et les
        espaces autour du nom ne comptent pas.
        """
        wanted = name.strip().casefold()
        return [e for e in self._entries.values()
                if e.name.casefold() == wanted]

    def pending_tasks(self) -> list[Task]:
        """Retourne les tâches à faire, dans l'ordre de création."""
        pending = []
        for entry in self._entries.values():
            if isinstance(entry, Task) and entry.state == TaskState.TODO:
                pending.append(entry)
        logger.debug("%d tâche(s) à faire", len(pending))
        return pending

    # ------------------------------------------------------------------
    # Daily Logs et Monthly Logs
    # ------------------------------------------------------------------

    def get_daily_log(self, day: date) -> DailyLog:
        """Retourne le Daily Log du jour ; lève LogNotFoundError sinon."""
        day = to_day(day)
        if day not in self._daily_logs:
            logger.error("Daily Log introuvable : %s", day)
            raise LogNotFoundError(f"Aucun Daily Log pour le {day}")
        return self._daily_logs[day]

    def get_monthly_log(self, month: date) -> MonthlyLog:
        """Retourne le Monthly Log du mois ; lève LogNotFoundError sinon."""
        first = month_start(month)
        if first not in self._monthly_logs:
            logger.error("Monthly Log introuvable : %s", first)
            raise LogNotFoundError(
                f"Aucun Monthly Log pour {first:%m/%Y}"
            )
        return self._monthly_logs[first]

    def daily_logs(self) -> list[DailyLog]:
        """Retourne tous les Daily Logs, du plus ancien au plus récent."""
        return [self._daily_logs[day] for day in sorted(self._daily_logs)]

    def monthly_logs(self) -> list[MonthlyLog]:
        """Retourne tous les Monthly Logs, du plus ancien au plus récent."""
        return [self._monthly_logs[month]
                for month in sorted(self._monthly_logs)]

    # ------------------------------------------------------------------
    # Migration et planification
    # ------------------------------------------------------------------

    def migrate_task(self, entry_id: int, target: date | None = None) -> Task:
        """Migre une tâche à faire et retourne sa nouvelle copie.

        La tâche d'origine passe à l'état « migrée » et reste dans son log ;
        une nouvelle tâche « à faire » (même nom, même description, même
        signifiant, origin_id = id d'origine) est écrite dans le log cible.

        - Tâche d'un Daily Log : target est le jour d'arrivée (par défaut
          le lendemain). Il doit être postérieur au jour du log.
        - Tâche d'un Monthly Log : seuls l'année et le mois de target
          comptent (par défaut le mois suivant). Ce mois doit être
          postérieur au mois du log.

        Lève InvalidTransitionError si l'entrée n'est pas une tâche à faire,
        InvalidDateError si la cible est invalide et EntryNotFoundError
        si l'id est inconnu. En cas d'erreur, rien n'est modifié.
        """
        task = self._get_movable_task(entry_id, "migrée")
        home = self._homes[entry_id]
        # Ordre voulu : 1) vérifier la cible, 2) changer l'état (peut être
        # refusé), 3) créer le log et la copie. Ainsi une migration refusée
        # ne modifie rien, pas même en créant un log vide.
        if isinstance(home, DailyLog):
            destination = self._target_day(home, target)
            task.migrate()
            destination_log: Page = self._daily_log(destination)
        else:
            destination = self._target_month(home, target)
            task.migrate()
            destination_log = self._monthly_log(destination)
        return self._copy_task(task, destination, destination_log)

    def migrate_day(self, source: date,
                    target: date | None = None) -> list[Task]:
        """Migre toutes les tâches à faire d'un Daily Log vers un autre jour.

        Retourne les nouvelles tâches. Si le jour n'a pas de log, il n'y
        a rien à migrer : la liste retournée est vide. Lève InvalidDateError
        si le jour cible n'est pas postérieur au jour source (rien n'est
        alors modifié).
        """
        day = to_day(source)
        log = self._daily_logs.get(day)
        if log is None:
            logger.info("Rien à migrer : aucun Daily Log le %s", day)
            return []
        destination = self._target_day(log, target)
        migrated = [self.migrate_task(task.id, destination)
                    for task in log.pending_tasks()]
        logger.info("Migration du %s vers le %s : %d tâche(s)",
                    day, destination, len(migrated))
        return migrated

    def migrate_month(self, source: date,
                      target: date | None = None) -> list[Task]:
        """Migre toutes les tâches à faire d'un Monthly Log vers un autre mois.

        Retourne les nouvelles tâches. Sans target, le mois d'arrivée est le
        mois suivant. Si le mois n'a pas de log, la liste retournée est
        vide. Lève InvalidDateError si le mois cible n'est pas postérieur
        au mois source (rien n'est alors modifié).
        """
        first = month_start(source)
        log = self._monthly_logs.get(first)
        if log is None:
            logger.info("Rien à migrer : aucun Monthly Log en %s",
                        f"{first:%m/%Y}")
            return []
        destination = self._target_month(log, target)
        migrated = [self.migrate_task(task.id, destination)
                    for task in log.pending_tasks()]
        logger.info("Migration de %s vers %s : %d tâche(s)",
                    f"{first:%m/%Y}", f"{destination:%m/%Y}", len(migrated))
        return migrated

    def schedule_task(self, entry_id: int, month: date) -> Task:
        """Planifie une tâche à faire sur un mois futur et retourne sa copie.

        La tâche d'origine passe à l'état « planifiée » ; une nouvelle
        tâche « à faire » est écrite dans le Monthly Log du mois choisi,
        qui doit être postérieur au mois de la tâche d'origine.

        Mêmes erreurs que migrate_task.
        """
        task = self._get_movable_task(entry_id, "planifiée")
        first = month_start(month)
        if first <= month_start(task.log_date):
            logger.error("Planification refusée : %s n'est pas après %s",
                         f"{first:%m/%Y}", f"{task.log_date:%m/%Y}")
            raise InvalidDateError(
                "Le mois de planification doit être postérieur au mois "
                "de la tâche"
            )
        task.schedule()
        return self._copy_task(task, first, self._monthly_log(first))

    # ------------------------------------------------------------------
    # Affichage
    # ------------------------------------------------------------------

    def render_daily_log(self, day: date) -> str:
        """Retourne le Daily Log du jour en rapid logging.

        Un jour sans entrée s'affiche comme un log vide (pas d'erreur).
        """
        day = to_day(day)
        log = self._daily_logs.get(day)
        if log is None:
            log = DailyLog(day)
        return log.render()

    def render_monthly_log(self, month: date) -> str:
        """Retourne le Monthly Log du mois en rapid logging.

        Le calendrier liste les événements du mois, même si aucune tâche
        n'a été écrite dans le Monthly Log.
        """
        first = month_start(month)
        log = self._monthly_logs.get(first)
        if log is None:
            log = MonthlyLog(first)
        events = [e for e in self._entries.values() if isinstance(e, Event)]
        return log.render(events)

    def future_log(self, start: date | None = None,
                   months: int = 6) -> FutureLog:
        """Retourne la vue Future Log de « months » mois.

        Sans start, la vue commence au mois suivant le mois en cours.
        """
        if start is None:
            start = next_month(date.today())
        return FutureLog(start, months)

    def render_future_log(self, start: date | None = None,
                          months: int = 6) -> str:
        """Retourne le Future Log en rapid logging (voir future_log)."""
        events = [e for e in self._entries.values() if isinstance(e, Event)]
        view = self.future_log(start, months)
        logger.debug("Affichage du Future Log à partir de %s",
                     f"{view.start:%m/%Y}")
        return view.render(self._monthly_logs, events)

    def export_daily_log_markdown(self, day: date) -> str:
        """Retourne le Daily Log du jour en Markdown.

        Un jour sans entrée donne un log vide (pas d'erreur).
        """
        day = to_day(day)
        log = self._daily_logs.get(day)
        logger.info("Export Markdown du Daily Log du %s", day)
        return daily_log_to_markdown(log if log is not None
                                     else DailyLog(day))

    def export_month_markdown(self, month: date) -> str:
        """Retourne tout le mois en Markdown : calendrier, tâches, jours."""
        first = month_start(month)
        events = [e for e in self._entries.values() if isinstance(e, Event)]
        logger.info("Export Markdown du mois %s", f"{first:%m/%Y}")
        return month_to_markdown(first, self._monthly_logs.get(first),
                                 events, self.daily_logs())

    # ------------------------------------------------------------------
    # Collections et index
    # ------------------------------------------------------------------

    def create_collection(self, name: str,
                          description: str = "") -> Collection:
        """Crée une collection vide et la retourne.

        Lève EmptyNameError si le nom est vide et DuplicateCollectionError
        si une collection porte déjà ce nom (sans tenir compte des
        majuscules).
        """
        collection = Collection(name, description)
        key = collection.name.lower()
        if key in self._collections:
            logger.error("Collection déjà existante : %s", collection.name)
            raise DuplicateCollectionError(
                f"La collection « {collection.name} » existe déjà"
            )
        self._collections[key] = collection
        logger.info("Collection créée : %s", collection.name)
        return collection

    def get_collection(self, name: str) -> Collection:
        """Retourne la collection ; lève CollectionNotFoundError sinon."""
        key = name.strip().lower()
        if key not in self._collections:
            logger.error("Collection introuvable : %s", name)
            raise CollectionNotFoundError(
                f"Aucune collection nommée « {name} »"
            )
        return self._collections[key]

    def collections(self) -> list[Collection]:
        """Retourne les collections, dans l'ordre de création."""
        return list(self._collections.values())

    def delete_collection(self, name: str) -> None:
        """Supprime la collection ; ses entrées restent dans leurs logs."""
        collection = self.get_collection(name)
        del self._collections[collection.name.lower()]
        logger.info("Collection supprimée : %s", collection.name)

    def add_to_collection(self, name: str, entry_id: int) -> None:
        """Range une entrée existante dans la collection.

        Lève CollectionNotFoundError ou EntryNotFoundError.
        """
        collection = self.get_collection(name)
        collection.add(self.get_entry(entry_id))
        logger.info("Entrée %d rangée dans la collection %s",
                    entry_id, collection.name)

    def remove_from_collection(self, name: str, entry_id: int) -> None:
        """Retire une entrée de la collection (elle reste dans son log)."""
        collection = self.get_collection(name)
        if entry_id not in collection:
            logger.error("L'entrée %d n'est pas dans la collection %s",
                         entry_id, collection.name)
            raise EntryNotFoundError(
                f"L'entrée {entry_id} n'est pas dans « {collection.name} »"
            )
        collection.remove(entry_id)
        logger.info("Entrée %d retirée de la collection %s",
                    entry_id, collection.name)

    def collections_of(self, entry_id: int) -> list[Collection]:
        """Retourne les collections qui contiennent l'entrée."""
        self.get_entry(entry_id)
        return [c for c in self._collections.values() if entry_id in c]

    def render_collection(self, name: str) -> str:
        """Retourne la collection en rapid logging."""
        return self.get_collection(name).render()

    def index(self) -> dict[str, list[str]]:
        """Retourne la table des matières : section -> titres des pages.

        Les sections sont, dans l'ordre : Future Log, Monthly Logs,
        Daily Logs et Collections. Les logs sont triés par date ; chaque
        titre est suivi du nombre d'entrées de la page.
        """
        return {
            "Future Log": ["Future Log"],
            "Monthly Logs": [f"{log.title()} ({count_text(len(log))})"
                             for log in self.monthly_logs()],
            "Daily Logs": [f"{log.title()} ({count_text(len(log))})"
                           for log in self.daily_logs()],
            "Collections": [f"{c.title()} ({count_text(len(c))})"
                            for c in self._collections.values()],
        }

    def render_index(self) -> str:
        """Retourne l'index en texte : une section puis ses pages."""
        lines = ["Index", "====="]
        for section, titles in self.index().items():
            lines.append(section)
            if section == "Future Log":
                continue
            lines.extend(f"  {title}" for title in titles or ["(aucun)"])
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Conversion en dictionnaire (sauvegarde)
    # ------------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """Retourne tout le journal sous forme de dictionnaire.

        Chaque entrée indique sa page (« daily » ou « monthly » et sa
        date) ; les collections gardent la liste des ids qu'elles
        contiennent. Le compteur d'ids est sauvegardé pour qu'un id
        supprimé ne soit jamais réattribué après rechargement.
        """
        entries = []
        for entry in self._entries.values():
            data = entry.to_dict()
            home = self._homes[entry.id]
            if isinstance(home, DailyLog):
                data["page"] = {"kind": "daily",
                                "date": home.day.isoformat()}
            else:
                data["page"] = {"kind": "monthly",
                                "date": home.month.isoformat()}
            entries.append(data)
        collections = [
            {"name": c.name, "description": c.description,
             "entry_ids": [entry.id for entry in c.entries]}
            for c in self._collections.values()
        ]
        return {"format": FORMAT_VERSION, "next_id": self._next_id,
                "entries": entries, "collections": collections}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Journal":
        """Recrée un journal à partir de to_dict.

        Lève InvalidJournalFileError si le dictionnaire est mal formé
        (clé manquante, mauvais type, date invalide, id en double...).
        Rien n'est exécuté : les données sont seulement lues et vérifiées.
        """
        try:
            journal = cls._build_from_dict(data)
        except (KeyError, TypeError, ValueError, AttributeError,
                BujoError) as error:
            logger.error("Journal illisible : %s (%s)",
                         type(error).__name__, error)
            raise InvalidJournalFileError(
                f"Données de journal invalides : {error!r}"
            ) from error
        logger.info("Journal rechargé : %d entrée(s), %d collection(s)",
                    len(journal._entries), len(journal._collections))
        return journal

    @classmethod
    def _build_from_dict(cls, data: dict[str, Any]) -> "Journal":
        """Construit le journal ; les erreurs sont traitées par from_dict."""
        if data["format"] != FORMAT_VERSION:
            raise ValueError(f"format inconnu : {data['format']!r}")
        journal = cls()
        for entry_data in data["entries"]:
            entry = entry_from_dict(entry_data)
            if not isinstance(entry.id, int) or entry.id < 1:
                raise ValueError(f"id invalide : {entry.id!r}")
            if entry.id in journal._entries:
                raise ValueError(f"id en double : {entry.id}")
            journal._place(entry, journal._page_from_dict(entry_data["page"]))
        next_id = data["next_id"]
        if not isinstance(next_id, int) or next_id <= max(journal._entries,
                                                          default=0):
            raise ValueError(f"compteur d'ids invalide : {next_id!r}")
        journal._next_id = next_id
        for collection_data in data["collections"]:
            collection = journal.create_collection(
                collection_data["name"], collection_data["description"])
            for entry_id in collection_data["entry_ids"]:
                collection.add(journal.get_entry(entry_id))
        return journal

    def _page_from_dict(self, page: dict[str, Any]) -> Page:
        """Retourne (et crée si besoin) la page décrite par un dictionnaire."""
        day = date.fromisoformat(page["date"])
        if page["kind"] == "daily":
            return self._daily_log(day)
        if page["kind"] == "monthly":
            return self._monthly_log(month_start(day))
        raise ValueError(f"type de page inconnu : {page['kind']!r}")

    # ------------------------------------------------------------------
    # Méthodes privées
    # ------------------------------------------------------------------

    def _daily_log(self, day: date) -> DailyLog:
        """Retourne le Daily Log du jour, après l'avoir créé si besoin."""
        if day not in self._daily_logs:
            self._daily_logs[day] = DailyLog(day)
            logger.info("Daily Log créé : %s", day)
        return self._daily_logs[day]

    def _monthly_log(self, first: date) -> MonthlyLog:
        """Retourne le Monthly Log du mois, après l'avoir créé si besoin."""
        if first not in self._monthly_logs:
            self._monthly_logs[first] = MonthlyLog(first)
            logger.info("Monthly Log créé : %s", f"{first:%m/%Y}")
        return self._monthly_logs[first]

    def _drop_if_empty(self, log: Page) -> None:
        """Retire du journal un log qui n'a plus aucune entrée."""
        if len(log) > 0:
            return
        if isinstance(log, DailyLog):
            del self._daily_logs[log.day]
        else:
            del self._monthly_logs[log.month]
        logger.info("Log vide supprimé : %s", log.title())

    def _register(self, entry: Entry, log: Page) -> None:
        """Range l'entrée dans le log et prépare l'identifiant suivant."""
        self._place(entry, log)
        self._next_id += 1
        logger.info("Entrée ajoutée : id=%d, type=%s, nom=%s",
                    entry.id, type(entry).__name__, entry.name)

    def _place(self, entry: Entry, log: Page) -> None:
        """Écrit l'entrée dans le log et l'indexe par son identifiant."""
        log.add(entry)
        self._entries[entry.id] = entry
        self._homes[entry.id] = log

    def _copy_task(self, task: Task, log_date: date, log: Page) -> Task:
        """Écrit dans le log une copie « à faire » de la tâche et la retourne.

        La copie garde le nom, la description, le signifiant et les
        collections ; son origin_id permet de remonter à la tâche d'origine.
        """
        copy = Task(self._next_id, task.name, task.description, log_date,
                    origin_id=task.id, signifier=task.signifier)
        self._register(copy, log)
        # La copie reste rangée dans les mêmes collections que l'origine.
        for collection in self._collections.values():
            if task.id in collection:
                collection.add(copy)
        return copy

    def _get_task(self, entry_id: int) -> Task:
        """Retourne la tâche ; lève EntryNotFoundError si ce n'en est pas."""
        entry = self.get_entry(entry_id)
        if not isinstance(entry, Task):
            logger.error("L'entrée %d n'est pas une tâche", entry_id)
            raise EntryNotFoundError(
                f"L'entrée {entry_id} n'est pas une tâche"
            )
        return entry

    def _get_movable_task(self, entry_id: int, action: str) -> Task:
        """Retourne la tâche à migrer ou à planifier.

        Seule une tâche peut l'être : migrer une note ou un événement est
        une transition interdite (InvalidTransitionError).
        """
        entry = self.get_entry(entry_id)
        if not isinstance(entry, Task):
            logger.error("L'entrée %d (%s) ne peut pas être %s",
                         entry_id, type(entry).__name__, action)
            raise InvalidTransitionError(
                f"Seule une tâche peut être {action} "
                f"(entrée {entry_id} : {type(entry).__name__})"
            )
        return entry

    @staticmethod
    def _target_day(home: DailyLog, target: date | None) -> date:
        """Retourne le jour d'arrivée d'une migration ; vérifie qu'il suit."""
        if target is None:
            return home.day + timedelta(days=1)
        day = to_day(target)
        if day <= home.day:
            logger.error("Migration refusée : le %s n'est pas après le %s",
                         day, home.day)
            raise InvalidDateError(
                "Le jour cible doit être postérieur au jour du log"
            )
        return day

    @staticmethod
    def _target_month(home: MonthlyLog, target: date | None) -> date:
        """Retourne le mois d'arrivée d'une migration ; vérifie qu'il suit."""
        if target is None:
            return next_month(home.month)
        first = month_start(target)
        if first <= home.month:
            logger.error("Migration refusée : %s n'est pas après %s",
                         f"{first:%m/%Y}", f"{home.month:%m/%Y}")
            raise InvalidDateError(
                "Le mois cible doit être postérieur au mois du log"
            )
        return first
