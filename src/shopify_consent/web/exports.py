"""Exports de la version client : exports/client-AAAA-MM-JJ_HHMMSS.html, figés (jamais réécrits)."""
import os
import re
import secrets
from pathlib import Path

NOM_RE = re.compile(r"client-\d{4}-\d{2}-\d{2}_\d{6}(?:-\d+)?\.html")


def exporter(dossier, document, date, verrou):
    """Écrit le document dans un nouveau fichier (suffixe -2, -3… en cas de collision) ; retourne son nom."""
    exports = Path(dossier) / "exports"
    exports.mkdir(exist_ok=True)
    base = f"client-{date.strftime('%Y-%m-%d_%H%M%S')}"
    with verrou:
        nom, n = f"{base}.html", 2
        while (exports / nom).exists():
            nom, n = f"{base}-{n}.html", n + 1
        tmp = exports / f".export-{secrets.token_hex(4)}.tmp"
        try:
            tmp.write_bytes(document.encode("utf-8"))
            os.replace(tmp, exports / nom)
        except BaseException:
            try:
                tmp.unlink()
            except OSError:
                pass
            raise
    return nom


def lister(dossier):
    exports = Path(dossier) / "exports"
    try:
        return sorted(p.name for p in exports.iterdir() if p.is_file() and NOM_RE.fullmatch(p.name))
    except OSError:
        return []


def lire(dossier, nom):
    """Octets d'un export, ou None si le nom n'est pas un nom d'export ou si le fichier n'existe pas."""
    if not NOM_RE.fullmatch(nom):
        return None
    try:
        return (Path(dossier) / "exports" / nom).read_bytes()
    except OSError:
        return None
