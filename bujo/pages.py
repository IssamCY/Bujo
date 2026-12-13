"""Pages du journal : Daily/Monthly Logs, Future Log et collections."""

import logging
from abc import ABC, abstractmethod
from collections.abc import Iterable, Mapping
from datetime import date, datetime, time

from bujo.exceptions import EmptyNameError, InvalidDateError
from bujo.models import Entry, Event, Task, TaskState

logger = logging.getLogger(__name__)

MONTH_NAMES = (
    "janvier", "février", "mars", "avril", "mai", "juin", "juillet",
    "août", "septembre", "octobre", "novembre", "décembre",
)
DAY_NAMES = (
    "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche",
)
DAY_ABBREVIATIONS = ("lun", "mar", "mer", "jeu", "ven", "sam", "dim")

NO_ENTRY_TEXT = "(aucune entrée)"


def to_day(value: date) -> date:
    """Retourne un jour sans heure ; lève InvalidDateError sinon."""
    if not isinstance(value, date):
        logger.error("Date refusée : %r n'est pas une date", value)
        raise InvalidDateError(f"{value!r} n'est pas une date")
    # Un datetime est aussi un date : on retire l'heure.
    if isinstance(value, datetime):
        return value.date()
    return value


def month_start(value: date) -> date:
    """Retourne le premier jour du mois de la date donnée."""
    return to_day(value).replace(day=1)


def next_month(value: date) -> date:
    """Retourne le premier jour du mois qui suit celui de la date donnée."""
    first = month_start(value)
    if first.month == 12:
        return date(first.year + 1, 1, 1)
    return date(first.year, first.month + 1, 1)


def month_title(first: date) -> str:
    """Retourne le nom du mois avec l'année, par exemple « Décembre 2026 »."""
    return f"{MONTH_NAMES[first.month - 1].capitalize()} {first.year}"


def calendar_line(event: Event) -> str:
    """Retourne la ligne de calendrier d'un événement : « 10 jeu ○ Nom »."""
    abbreviation = DAY_ABBREVIATIONS[event.event_date.weekday()]
    return (f"  {event.event_date.day:>2} {abbreviation} "
            f"{event.label()}{event.time_text()}")


class Log(ABC):
    """Page du journal (classe abstraite) : un ensemble d'entrées ordonnées.

    Les entrées sont gardées dans l'ordre où elles ont été écrites, comme
    sur une page de Bullet Journal remplie « au fil de l'eau ».
    """

    def __init__(self) -> None:
        """Crée une page vide."""
        self._entries: dict[int, Entry] = {}

    @property
    def entries(self) -> tuple[Entry, ...]:
        """Retourne les entrées de la page, dans l'ordre d'écriture."""
        return tuple(self._entries.values())

    def add(self, entry: Entry) -> None:
        """Écrit l'entrée à la suite de la page."""
        self._entries[entry.id] = entry

    def remove(self, entry_id: int) -> None:
        """Retire l'entrée de la page (sans effet si elle n'y est pas)."""
        self._entries.pop(entry_id, None)

    def tasks(self) -> list[Task]:
        """Retourne les tâches de la page, quel que soit leur état."""
        return [e for e in self._entries.values() if isinstance(e, Task)]

    def pending_tasks(self) -> list[Task]:
        """Retourne les tâches de la page qui sont encore à faire."""
        return [t for t in self.tasks() if t.state == TaskState.TODO]

    def __len__(self) -> int:
        """Retourne le nombre d'entrées de la page."""
        return len(self._entries)

    def __contains__(self, entry_id: object) -> bool:
        """Indique si l'entrée portant cet identifiant est sur la page."""
        return entry_id in self._entries

    @abstractmethod
    def title(self) -> str:
        """Retourne le titre de la page."""

    def render(self) -> str:
        """Retourne la page en rapid logging (une entrée par ligne)."""
        title = self.title()
        lines = [title, "=" * len(title)]
        if self._entries:
            lines.extend(str(entry) for entry in self._entries.values())
        else:
            lines.append(NO_ENTRY_TEXT)
        return "\n".join(lines)


class DailyLog(Log):
    """Journal d'un jour : entrées courtes, ajoutées au fil de l'eau."""

    def __init__(self, day: date) -> None:
        """Crée le Daily Log du jour donné (vide)."""
        super().__init__()
        self._day = to_day(day)

    @property
    def day(self) -> date:
        """Retourne le jour du log."""
        return self._day

    def title(self) -> str:
        """Retourne le titre, par exemple « Jeudi 26 novembre 2026 »."""
        day_name = DAY_NAMES[self._day.weekday()].capitalize()
        month_name = MONTH_NAMES[self._day.month - 1]
        return f"{day_name} {self._day.day} {month_name} {self._day.year}"


class MonthlyLog(Log):
    """Journal d'un mois : calendrier des événements et tâches du mois.

    Les entrées stockées dans la page sont les tâches du mois. Le
    calendrier, lui, est fourni au moment de l'affichage (voir render) :
    il est formé des événements dont la date tombe dans le mois.
    """

    def __init__(self, month: date) -> None:
        """Crée le Monthly Log du mois contenant la date donnée (vide)."""
        super().__init__()
        self._month = month_start(month)

    @property
    def month(self) -> date:
        """Retourne le premier jour du mois du log."""
        return self._month

    def title(self) -> str:
        """Retourne le titre, par exemple « Décembre 2026 »."""
        return month_title(self._month)

    def calendar(self, events: Iterable[Event]) -> list[Event]:
        """Retourne les événements du mois, triés par date puis par heure.

        Un événement sans heure passe avant ceux de la même journée qui
        en ont une.
        """
        in_month = [e for e in events
                    if month_start(e.event_date) == self._month]
        return sorted(in_month,
                      key=lambda e: (e.event_date, e.event_time or time.min))

    def render(self, events: Iterable[Event] = ()) -> str:
        """Retourne le mois en rapid logging : calendrier puis tâches."""
        title = self.title()
        lines = [title, "=" * len(title), "Calendrier"]
        calendar = self.calendar(events)
        if calendar:
            lines.extend(calendar_line(event) for event in calendar)
        else:
            lines.append("  (aucun événement)")
        lines.append("Tâches du mois")
        if self._entries:
            lines.extend(f"  {entry}" for entry in self._entries.values())
        else:
            lines.append(f"  {NO_ENTRY_TEXT}")
        return "\n".join(lines)


class Collection(Log):
    """Collection : page thématique libre (lectures, projet, courses...).

    Une collection regroupe des entrées déjà écrites dans les Daily Logs
    ou les Monthly Logs : elle garde une référence vers elles, sans les
    copier. Une même entrée peut donc figurer dans plusieurs collections.
    """

    def __init__(self, name: str, description: str = "") -> None:
        """Crée une collection vide ; lève EmptyNameError si nom vide."""
        super().__init__()
        if name.strip() == "":
            logger.error("Collection refusée : nom vide")
            raise EmptyNameError(
                "Le nom d'une collection ne peut pas être vide"
            )
        self._name = name.strip()
        self.description = description

    @property
    def name(self) -> str:
        """Retourne le nom de la collection (lecture seule)."""
        return self._name

    def title(self) -> str:
        """Retourne le titre de la page : le nom de la collection."""
        return self._name


class FutureLog:
    """Future Log : vue des mois à venir, pour ce qui est prévu plus tard.

    Comme le calendrier d'un Monthly Log, cette vue n'est pas stockée :
    elle est calculée à l'affichage. Pour chaque mois de la période, elle
    reprend les tâches de son Monthly Log (tâches planifiées ou ajoutées
    sur ce mois) et les événements dont la date tombe dans ce mois.
    """

    def __init__(self, start: date, months: int = 6) -> None:
        """Crée la vue de « months » mois à partir du mois de start.

        Lève InvalidDateError si start n'est pas une date ou si months
        est inférieur à 1.
        """
        if not isinstance(months, int) or months < 1:
            logger.error("Future Log refusé : %r mois", months)
            raise InvalidDateError(
                "Le Future Log doit couvrir au moins un mois"
            )
        self._start = month_start(start)
        self._months = months

    @property
    def start(self) -> date:
        """Retourne le premier jour du premier mois de la vue."""
        return self._start

    def months(self) -> list[date]:
        """Retourne le premier jour de chaque mois de la vue, dans l'ordre."""
        firsts = [self._start]
        while len(firsts) < self._months:
            firsts.append(next_month(firsts[-1]))
        return firsts

    def title(self) -> str:
        """Retourne le titre, par exemple « Future Log : janvier 2027 »."""
        firsts = self.months()
        first_name = month_title(firsts[0]).lower()
        if len(firsts) == 1:
            return f"Future Log : {first_name}"
        last_name = month_title(firsts[-1]).lower()
        return f"Future Log : {first_name} à {last_name}"

    def render(self, monthly_logs: Mapping[date, MonthlyLog],
               events: Iterable[Event] = ()) -> str:
        """Retourne la vue en rapid logging, mois par mois.

        monthly_logs associe le premier jour d'un mois à son Monthly Log ;
        un mois sans log ni événement affiche « (rien de prévu) ».
        """
        events = list(events)
        title = self.title()
        lines = [title, "=" * len(title)]
        for first in self.months():
            lines.append(month_title(first))
            # On réutilise le calendrier du Monthly Log pour trier les
            # événements du mois de la même façon.
            calendar = MonthlyLog(first).calendar(events)
            log = monthly_logs.get(first)
            tasks = log.entries if log is not None else ()
            if not calendar and not tasks:
                lines.append("  (rien de prévu)")
                continue
            lines.extend(calendar_line(event) for event in calendar)
            lines.extend(f"  {entry}" for entry in tasks)
        return "\n".join(lines)
