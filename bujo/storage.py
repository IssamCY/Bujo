"""Sauvegarde et rechargement du journal au format JSON (niveau 3).

Choix de sécurité :
- JSON et pas pickle : relire un fichier pickle peut exécuter du code
  caché dedans. Un fichier JSON ne contient que des données, que l'on
  vérifie ensuite une par une (voir Journal.from_dict).
- Écriture atomique : on écrit d'abord un fichier temporaire, puis on
  le renomme. Une coupure pendant l'écriture ne peut donc pas laisser
  une sauvegarde à moitié écrite à la place de l'ancienne.
- Fichier en lecture/écriture pour son seul propriétaire (0o600) : un
  journal personnel contient des données privées.
- Taille maximale à la lecture, pour ne pas charger un fichier énorme.
"""

import json
import logging
import os
from pathlib import Path

from bujo.exceptions import InvalidJournalFileError
from bujo.journal import Journal

logger = logging.getLogger(__name__)

# Taille maximale d'un fichier de sauvegarde accepté au chargement.
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 Mo


def save_journal(journal: Journal, path: str | Path) -> Path:
    """Enregistre le journal dans un fichier JSON et retourne son chemin.

    Le dossier parent est créé si besoin ; un fichier existant est
    remplacé.
    """
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(journal.to_dict(), ensure_ascii=False, indent=2)
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.chmod(temporary, 0o600)
    os.replace(temporary, target)
    logger.info("Journal sauvegardé dans %s", target)
    return target


def load_journal(path: str | Path) -> Journal:
    """Recharge un journal enregistré par save_journal.

    Lève InvalidJournalFileError si le fichier est absent, trop gros,
    n'est pas du JSON valide ou ne décrit pas un journal correct.
    """
    source = Path(path)
    try:
        size = source.stat().st_size
        if size > MAX_FILE_SIZE:
            raise InvalidJournalFileError(
                f"Fichier trop gros ({size} octets, maximum {MAX_FILE_SIZE})"
            )
        data = json.loads(source.read_text(encoding="utf-8"))
    except InvalidJournalFileError:
        logger.error("Chargement refusé : %s est trop gros", source)
        raise
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        logger.error("Chargement impossible de %s : %s", source, error)
        raise InvalidJournalFileError(
            f"Impossible de lire {source} : {error}"
        ) from error
    journal = Journal.from_dict(data)
    logger.info("Journal chargé depuis %s", source)
    return journal
