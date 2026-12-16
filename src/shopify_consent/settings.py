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


def _lire_json(chemin, nom):
    """Lit un JSON de thème (UTF-8, BOM et commentaire de tête tolérés). Retourne (données, Unanalyzed ou None)."""
    try:
        texte = chemin.read_bytes().decode("utf-8")
    except UnicodeDecodeError as e:
        return None, Unanalyzed(nom, f"encodage invalide (UTF-8 attendu) : {e.reason} à l'octet {e.start}")
    except OSError as e:
        return None, Unanalyzed(nom, f"lecture impossible : {e.strerror or e}")
    texte = ENTETE_RE.sub("", texte.removeprefix("﻿"), count=1)
    try:
        return json.loads(texte), None
    except ValueError as e:
        return None, Unanalyzed(nom, f"JSON invalide : {e}")


def _handles_app(noeud, handles):
    """Parcourt une valeur `sections` : un objet `disabled: true` ferme tout son sous-arbre ; un `type`
    `shopify://apps/<handle>/blocks/…` donne une app en bloc."""
    if isinstance(noeud, dict):
        if noeud.get("disabled") is True:
            return
        type_ = noeud.get("type")
        m = APP_RE.match(type_) if isinstance(type_, str) else None
        if m:
            handles.add(m.group(1))
        for valeur in noeud.values():
            _handles_app(valeur, handles)
    elif isinstance(noeud, list):
        for valeur in noeud:
            _handles_app(valeur, handles)


def apps_blocs(root, settings_lisible):
    """Apps posées en bloc de section : `sections` des templates/**/*.json, sections/*.json et de
    current.sections (config/settings_data.json, relu seulement si apps_actives l'a lu sans erreur).
    Retourne (handles triés sans doublon, liste d'Unanalyzed)."""
    root = Path(root)
    handles, erreurs = set(), []
    fichiers = []
    if (root / "templates").is_dir():
        fichiers += [p for p in (root / "templates").rglob("*.json") if p.is_file()]
    if (root / "sections").is_dir():
        fichiers += [p for p in (root / "sections").glob("*.json") if p.is_file()]
    for chemin in sorted(fichiers, key=lambda p: p.relative_to(root).as_posix()):
        nom = chemin.relative_to(root).as_posix()
        data, erreur = _lire_json(chemin, nom)
        if erreur is not None:
            erreurs.append(erreur)
        elif not isinstance(data, dict):
            erreurs.append(Unanalyzed(nom, "structure inattendue : objet JSON attendu à la racine"))
        else:
            _handles_app(data.get("sections"), handles)
    if settings_lisible and (root / "config" / "settings_data.json").is_file():
        data, erreur = _lire_json(root / "config" / "settings_data.json", FICHIER)
        if erreur is None and isinstance(data, dict):
            courant = data.get("current")
            if isinstance(courant, str) and isinstance(data.get("presets"), dict):
                courant = data["presets"].get(courant)
            if isinstance(courant, dict) and "sections" in courant:
                if isinstance(courant["sections"], dict):
                    _handles_app(courant["sections"], handles)
                else:
                    erreurs.append(Unanalyzed(FICHIER, "structure inattendue : current.sections n'est pas un objet"))
    return sorted(handles), erreurs


def apps_cmp(apps):
    """Apps de bannière cookies : handle contenant cookie, gdpr, consent ou privacy (casse ignorée)."""
    return [a for a in apps if any(mot in a.lower() for mot in MOTS_CMP)]
