"""Recherche d'entrées par critères combinés (niveau 3)."""

import logging
from collections.abc import Iterable
from datetime import date

from bujo.exceptions import InvalidDateError, InvalidSignifierError
from bujo.models import Entry, Event, Signifier, Task, TaskState
from bujo.pages import to_day

logger = logging.getLogger(__name__)


def search_entries(entries: Iterable[Entry],
                   entry_type: type[Entry] | None = None,
                   state: TaskState | None = None,
                   signifier: Signifier | None = None,
                   start: date | None = None,
                   end: date | None = None,
                   keyword: str | None = None) -> list[Entry]:
    """Retourne les entrées qui respectent tous les critères donnés.

    Un critère laissé à None n'est pas appliqué ; sans aucun critère,
    toutes les entrées sont retournées. Les critères se combinent (ET).

    - entry_type : Task, Event ou Note.
    - state : état de tâche ; seules des tâches peuvent correspondre.
    - signifier : Signifier.PRIORITY ou Signifier.IDEA.
    - start / end : période, bornes comprises. La date comparée est la
      date du log, sauf pour un événement : c'est le jour où il a lieu.
    - keyword : mot cherché dans le nom ou la description, sans tenir
      compte des majuscules.

    Le résultat est trié par identifiant (ordre de création). Lève
    TypeError si entry_type ou state sont faux, InvalidSignifierError si
    le signifiant est faux et InvalidDateError si la période est fausse.
    """
    _check_criteria(entry_type, state, signifier)
    first = to_day(start) if start is not None else None
    last = to_day(end) if end is not None else None
    if first is not None and last is not None and first > last:
        logger.error("Recherche refusée : %s est après %s", first, last)
        raise InvalidDateError("Le début de la période est après la fin")
    word = keyword.strip().casefold() if keyword else ""

    found = []
    for entry in entries:
        if entry_type is not None and not isinstance(entry, entry_type):
            continue
        if state is not None and not (isinstance(entry, Task)
                                      and entry.state == state):
            continue
        if signifier is not None and entry.signifier != signifier:
            continue
        day = entry.event_date if isinstance(entry, Event) else entry.log_date
        if first is not None and day < first:
            continue
        if last is not None and day > last:
            continue
        if word and not _contains(entry, word):
            continue
        found.append(entry)
    found.sort(key=lambda entry: entry.id)
    logger.debug("Recherche : %d entrée(s) trouvée(s)", len(found))
    return found


def _contains(entry: Entry, word: str) -> bool:
    """Indique si le mot est dans le nom ou la description de l'entrée."""
    return (word in entry.name.casefold()
            or word in entry.description.casefold())


def _check_criteria(entry_type: type[Entry] | None,
                    state: TaskState | None,
                    signifier: Signifier | None) -> None:
    """Vérifie le type des critères ; lève une erreur s'ils sont faux."""
    if entry_type is not None and not (isinstance(entry_type, type)
                                       and issubclass(entry_type, Entry)):
        logger.error("Recherche refusée : type d'entrée %r", entry_type)
        raise TypeError("entry_type doit être Task, Event ou Note")
    if state is not None and not isinstance(state, TaskState):
        logger.error("Recherche refusée : état %r", state)
        raise TypeError("state doit être un TaskState")
    if signifier is not None and not isinstance(signifier, Signifier):
        logger.error("Recherche refusée : signifiant %r", signifier)
        raise InvalidSignifierError(
            "Le signifiant doit être Signifier.PRIORITY ou Signifier.IDEA"
        )
