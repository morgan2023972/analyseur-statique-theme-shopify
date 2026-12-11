"""Apps actives en app embed, lues dans config/settings_data.json (lecture statique, aucune exécution)."""
import json
import re
from pathlib import Path

from .model import Unanalyzed

FICHIER = "config/settings_data.json"
ENTETE_RE = re.compile(r"\A\s*/\*.*?\*/", re.S)  # commentaire ajouté par Shopify en tête du fichier
APP_RE = re.compile(r"\Ashopify://apps/([^/]+)/blocks/")
MOTS_CMP = ("cookie", "gdpr", "consent", "privacy")


class StructureInattendue(Exception):
    pass


def _blocs(data):
    if not isinstance(data, dict):
        raise StructureInattendue("objet JSON attendu à la racine")
    courant = data.get("current")
    if courant is None:
        return []
    if isinstance(courant, str):
        presets = data.get("presets")
        if not isinstance(presets, dict) or courant not in presets:
            raise StructureInattendue(f"preset « {courant} » introuvable dans presets")
        courant = presets[courant]
    if not isinstance(courant, dict):
        raise StructureInattendue("current n'est ni un objet ni un nom de preset")
    blocs = courant.get("blocks", {})
    if not isinstance(blocs, dict) or not all(isinstance(b, dict) for b in blocs.values()):
        raise StructureInattendue("current.blocks n'est pas un objet de blocs")
    return list(blocs.values())


def apps_actives(root):
    """Retourne (handles des apps actives, triés et sans doublon ; Unanalyzed ou None)."""
    chemin = Path(root) / "config" / "settings_data.json"
    if not chemin.is_file():
        return [], None
    try:
        texte = chemin.read_bytes().decode("utf-8")
    except UnicodeDecodeError as e:
        return [], Unanalyzed(FICHIER, f"encodage invalide (UTF-8 attendu) : {e.reason} à l'octet {e.start}")
    except OSError as e:
        return [], Unanalyzed(FICHIER, f"lecture impossible : {e.strerror or e}")
    texte = ENTETE_RE.sub("", texte.removeprefix("﻿"), count=1)
    try:
        blocs = _blocs(json.loads(texte))
    except ValueError as e:
        return [], Unanalyzed(FICHIER, f"JSON invalide : {e}")
    except StructureInattendue as e:
        return [], Unanalyzed(FICHIER, f"structure inattendue : {e}")
    handles = set()
    for bloc in blocs:
        m = APP_RE.match(bloc.get("type") or "") if isinstance(bloc.get("type"), str) else None
        if m and not bloc.get("disabled", False):
            handles.add(m.group(1))
    return sorted(handles), None


def apps_cmp(apps):
    """Apps de bannière cookies : handle contenant cookie, gdpr, consent ou privacy (casse ignorée)."""
    return [a for a in apps if any(mot in a.lower() for mot in MOTS_CMP)]
