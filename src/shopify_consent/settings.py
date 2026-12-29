"""Apps lues dans les JSON du thème : app embeds actives et apps en bloc de section (lecture statique, aucune
exécution). Shopify accepte dans ces fichiers les commentaires et les virgules finales : ils sont tolérés ici."""
import json
import re
from pathlib import Path

from .model import Unanalyzed

FICHIER = "config/settings_data.json"
# Dans l'ordre : chaîne, commentaire fermé (// ou /* */), blancs, tout autre caractère.
JETON_RE = re.compile(r'(?P<chaine>"[^"\\]*(?:\\.[^"\\]*)*")|(?P<commentaire>//[^\r\n]*|/\*.*?\*/)|(?P<blanc>\s+)|.', re.S)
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


def _json_strict(texte):
    """Remplace par des espaces les commentaires et les virgules finales, hors chaînes. La longueur et les fins de ligne
    ne changent pas : les positions données par json.loads sont celles du fichier. Un commentaire non fermé lève
    JSONDecodeError ; tout autre défaut (deux virgules, virgule sans valeur) est laissé à json.loads."""
    morceaux = []
    precedent = ""  # dernier jeton utile (ni blanc ni commentaire)
    virgule = None  # rang de la virgule qui suit une valeur, tant qu'aucun autre jeton utile n'est venu
    for m in JETON_RE.finditer(texte):
        jeton = m.group()
        if m.lastgroup == "commentaire":
            morceaux.append(re.sub(r"[^\r\n]", " ", jeton))
            continue
        morceaux.append(jeton)
        if m.lastgroup == "blanc":
            continue
        if texte.startswith("/*", m.start()):
            raise json.JSONDecodeError("commentaire non fermé", texte, m.start())
        if jeton == '"':  # chaîne non fermée : json.loads la refuse, la suite n'a plus de sens
            morceaux.append(texte[m.end():])
            break
        if jeton in ("}", "]") and virgule is not None:
            morceaux[virgule] = " "
        virgule = len(morceaux) - 1 if jeton == "," and precedent not in ("", "{", "[", ",", ":") else None
        precedent = jeton
    return "".join(morceaux)


def apps_actives(root):
    """Retourne (handles des apps actives, triés et sans doublon ; Unanalyzed ou None)."""
    chemin = Path(root) / "config" / "settings_data.json"
    if not chemin.is_file():
        return [], None
    data, erreur = _lire_json(chemin, FICHIER)
    if erreur is not None:
        return [], erreur
    try:
        blocs = _blocs(data)
    except StructureInattendue as e:
        return [], Unanalyzed(FICHIER, f"structure inattendue : {e}")
    handles = set()
    for bloc in blocs:
        m = APP_RE.match(bloc.get("type") or "") if isinstance(bloc.get("type"), str) else None
        if m and not bloc.get("disabled", False):
            handles.add(m.group(1))
    return sorted(handles), None


def _lire_json(chemin, nom):
    """Lit un JSON de thème (UTF-8 ; BOM, commentaires et virgules finales tolérés). Retourne (données, Unanalyzed ou None)."""
    try:
        texte = chemin.read_bytes().decode("utf-8")
    except UnicodeDecodeError as e:
        return None, Unanalyzed(nom, f"encodage invalide (UTF-8 attendu) : {e.reason} à l'octet {e.start}")
    except OSError as e:
        return None, Unanalyzed(nom, f"lecture impossible : {e.strerror or e}")
    try:
        return json.loads(_json_strict(texte.removeprefix("﻿"))), None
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
