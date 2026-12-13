"""Export des pages du journal au format Markdown (niveau 3)."""

import logging
from collections.abc import Iterable
from datetime import date
from pathlib import Path

from bujo.models import SIGNIFIER_SYMBOLS, Entry, Event, Task, TaskState
from bujo.pages import (
    DAY_ABBREVIATIONS,
    NO_ENTRY_TEXT,
    DailyLog,
    MonthlyLog,
    month_title,
)

logger = logging.getLogger(__name__)

# Caractères qui ont un sens en Markdown : on les protège par « \ »
# pour qu'un nom comme « *urgent* » s'affiche tel quel.
MARKDOWN_SPECIAL = "\\`*_[]#~<>|"


def escape_markdown(text: str) -> str:
    """Retourne le texte avec les caractères spéciaux Markdown protégés."""
    return "".join(f"\\{c}" if c in MARKDOWN_SPECIAL else c for c in text)


def entry_to_markdown(entry: Entry) -> str:
    """Retourne l'entrée sous forme d'élément de liste Markdown."""
    return f"- {_entry_text(entry)}"


def _entry_text(entry: Entry, with_date: bool = True) -> str:
    """Retourne le texte Markdown d'une entrée, sans le tiret de liste.

    Le symbole est mis en code (`•`), le nom d'une tâche abandonnée est
    barré (~~nom~~) comme dans un Bullet Journal papier, et la
    description éventuelle suit après un tiret. with_date=False retire la
    date d'un événement (inutile dans un calendrier, qui l'affiche déjà).
    """
    symbol = entry.symbol()
    if entry.signifier is not None:
        symbol = f"{SIGNIFIER_SYMBOLS[entry.signifier]} {symbol}"
    name = escape_markdown(entry.name)
    if isinstance(entry, Task) and entry.state == TaskState.ABANDONED:
        name = f"~~{name}~~"
    line = f"`{symbol}` {name}"
    if isinstance(entry, Event):
        line += entry.time_text()
        if with_date and entry.event_date != entry.log_date:
            line += f" le {entry.event_date:%d/%m/%Y}"
    if entry.description:
        line += f" — {escape_markdown(entry.description)}"
    return line


def _entries_block(entries: Iterable[Entry]) -> list[str]:
    """Retourne les lignes Markdown d'une liste d'entrées."""
    lines = [entry_to_markdown(entry) for entry in entries]
    return lines if lines else [f"_{NO_ENTRY_TEXT}_"]


def daily_log_to_markdown(log: DailyLog, level: int = 1) -> str:
    """Retourne un Daily Log en Markdown (titre de niveau « level »)."""
    lines = [f"{'#' * level} {log.title()}", ""]
    lines.extend(_entries_block(log.entries))
    return "\n".join(lines) + "\n"


def month_to_markdown(month: date, monthly_log: MonthlyLog | None,
                      events: Iterable[Event],
                      daily_logs: Iterable[DailyLog]) -> str:
    """Retourne tout un mois en Markdown.

    Le document contient le calendrier des événements du mois, les
    tâches du Monthly Log, puis chaque Daily Log du mois. Les Daily Logs
    d'autres mois sont ignorés.
    """
    page = monthly_log if monthly_log is not None else MonthlyLog(month)
    lines = [f"# {month_title(page.month)}", "", "## Calendrier", ""]
    calendar = page.calendar(events)
    if calendar:
        for event in calendar:
            day = DAY_ABBREVIATIONS[event.event_date.weekday()]
            lines.append(f"- **{event.event_date.day} {day}** "
                         f"{_entry_text(event, with_date=False)}")
    else:
        lines.append("_(aucun événement)_")
    lines += ["", "## Tâches du mois", ""]
    lines.extend(_entries_block(page.entries))
    for log in daily_logs:
        if log.day.replace(day=1) == page.month:
            lines += ["", daily_log_to_markdown(log, level=2).rstrip("\n")]
    return "\n".join(lines) + "\n"


def save_markdown(text: str, path: str | Path) -> Path:
    """Écrit le texte Markdown dans un fichier et retourne son chemin."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    logger.info("Export Markdown écrit dans %s", target)
    return target
