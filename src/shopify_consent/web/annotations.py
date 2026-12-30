"""annotations.json : ce que Yann saisit à côté de analyse.json (jamais réécrit). Seules les valeurs modifiées par
rapport au défaut du catalogue sont stockées. Écriture atomique : fichier temporaire puis os.replace."""
import copy
import json
import os
import re
import secrets
from pathlib import Path

from . import catalogue, outils
from .archive import Refus
from .fiches import ID_RE as ID_FICHE_RE

FORMAT = "annotations-v1"
FICHIER = "annotations.json"
LIMITE_TEXTE = 5000
CHAMPS_OUTIL = ("verdict", "priorite", "nom", "pourquoi", "que_faire", "note_interne")
CHAMPS_RAPPORT = ("conclusion", "realise_par", "prochaine_etape")
CHAMPS_MANUELLE = ("id", "nom", "categorie", "situation", "pourquoi", "que_faire", "note_interne", "verdict", "priorite",
                   "fiche")
CATEGORIES_ESTIMEES = (*catalogue.CATEGORIES_MANUELLES, "bandeau")  # une estimation par famille
ID_RE = re.compile(r"m\d+")


def vide():
    return {"format": FORMAT, "rapport": {}, "outils": {}, "manuelles": [], "estimations": {}}


# ---------- lecture ----------

def _texte(valeur, nom):
    if not isinstance(valeur, str) or len(valeur) > LIMITE_TEXTE:
        raise ValueError(f"format inattendu : « {nom} » n'est pas un texte de {LIMITE_TEXTE} caractères au plus")
    return valeur


def _valeur_liste(valeur, nom, liste):
    if valeur not in liste:
        raise ValueError(f"format inattendu : « {nom} » vaut « {valeur} »")


def valider(d):
    """Lève ValueError si `d` n'est pas un annotations-v1 ; retourne la version complétée."""
    if not isinstance(d, dict) or d.get("format") != FORMAT:
        raise ValueError(f"format inattendu : « format » doit valoir « {FORMAT} »")
    res = vide()
    rapport = d.get("rapport", {})
    if not isinstance(rapport, dict) or set(rapport) - set(CHAMPS_RAPPORT):
        raise ValueError("format inattendu : « rapport » invalide")
    res["rapport"] = {k: _texte(v, k) for k, v in rapport.items()}
    tous = d.get("outils", {})
    if not isinstance(tous, dict):
        raise ValueError("format inattendu : « outils » invalide")
    for cle, o in tous.items():
        if not isinstance(o, dict) or set(o) - set(CHAMPS_OUTIL):
            raise ValueError(f"format inattendu : outil « {cle} » invalide")
        for k, v in o.items():
            _texte(v, k)
        if "verdict" in o:
            _valeur_liste(o["verdict"], "verdict", catalogue.VERDICTS)
        if "priorite" in o:
            _valeur_liste(o["priorite"], "priorite", catalogue.PRIORITES)
        res["outils"][cle] = dict(o)
    manuelles = d.get("manuelles", [])
    if not isinstance(manuelles, list):
        raise ValueError("format inattendu : « manuelles » invalide")
    for m in manuelles:
        if not isinstance(m, dict) or set(m) - set(CHAMPS_MANUELLE) or not isinstance(m.get("id"), str) \
                or not ID_RE.fullmatch(m["id"]):
            raise ValueError("format inattendu : outil manuel invalide")
        if not _texte(m.get("nom"), "nom").strip():
            raise ValueError("format inattendu : outil manuel sans nom")
        _valeur_liste(m.get("categorie"), "categorie", catalogue.CATEGORIES_MANUELLES)
        _valeur_liste(m.get("situation"), "situation", tuple(catalogue.SITUATIONS))
        for k in ("pourquoi", "que_faire", "note_interne"):
            _texte(m.get(k, ""), k)
        if "verdict" in m:
            _valeur_liste(m["verdict"], "verdict", catalogue.VERDICTS)
        if "priorite" in m:
            _valeur_liste(m["priorite"], "priorite", catalogue.PRIORITES)
        if "fiche" in m and not (isinstance(m["fiche"], str) and ID_FICHE_RE.fullmatch(m["fiche"])):
            raise ValueError("format inattendu : « fiche » invalide")
        res["manuelles"].append(dict(m))
    estimations = d.get("estimations", {})
    if not isinstance(estimations, dict) or set(estimations) - set(CATEGORIES_ESTIMEES):
        raise ValueError("format inattendu : « estimations » invalide")
    res["estimations"] = {k: _texte(v, k) for k, v in estimations.items()}
    return res


def lire(dossier):
    """(annotations, raison) : fichier absent -> défauts ; illisible -> défauts et raison."""
    chemin = Path(dossier) / FICHIER
    try:
        octets = chemin.read_bytes()
    except FileNotFoundError:
        return vide(), None
    except OSError as e:
        return vide(), f"lecture impossible ({e.strerror or e})"
    try:
        return valider(json.loads(octets.decode("utf-8"))), None
    except (UnicodeDecodeError, ValueError) as e:
        texte = str(e)
        return vide(), texte if texte.startswith("format inattendu") else f"n'est pas un JSON valide : {e}"


# ---------- écriture ----------

def _nettoyer(ann):
    res = {"format": FORMAT, "rapport": {k: v for k, v in ann["rapport"].items() if v},
           "outils": {}, "manuelles": ann["manuelles"]}
    for cle, o in ann["outils"].items():
        o = {k: o[k] for k in CHAMPS_OUTIL if o.get(k)}
        if o:
            res["outils"][cle] = o
    if ann["estimations"]:
        res["estimations"] = ann["estimations"]
    return res


def ecrire(dossier, ann):
    dossier = Path(dossier)
    octets = (json.dumps(_nettoyer(ann), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    tmp = dossier / f".annotations-{secrets.token_hex(4)}.tmp"
    try:
        with open(tmp, "wb") as f:
            f.write(octets)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, dossier / FICHIER)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


# ---------- modifications (copie : rien n'est écrit si une valeur est refusée) ----------

def _champ_texte(champs, nom):
    v = champs[nom].replace("\r\n", "\n").replace("\r", "\n").strip()
    if len(v) > LIMITE_TEXTE:
        raise Refus(f"champ « {nom} » : {LIMITE_TEXTE} caractères au plus")
    return v


def _champ_liste(champs, nom, liste):
    v = champs[nom].strip()
    if v and v not in liste:
        raise Refus(f"champ « {nom} » : valeur inconnue « {v} »")
    return v


def annoter(ann, analyse, champs, vue=None):
    """Applique le formulaire d'un outil ou du rapport (champs : nom -> texte, seuls les champs présents changent)."""
    ann = copy.deepcopy(ann)
    cible = champs.get("cible", "")
    if cible == "rapport":
        for nom in CHAMPS_RAPPORT:
            if nom in champs:
                v = _champ_texte(champs, nom)
                if not v or (nom == "prochaine_etape" and v in catalogue.PROCHAINES_ETAPES.values()):
                    ann["rapport"].pop(nom, None)
                else:
                    ann["rapport"][nom] = v
        return ann
    if cible == "estimations":
        for nom in CATEGORIES_ESTIMEES:
            if nom in champs:
                v = _champ_texte(champs, nom)
                if v:
                    ann["estimations"][nom] = v
                else:
                    ann["estimations"].pop(nom, None)
        return ann
    cibles = {e.outil.cle: e.outil for e in outils.etats(analyse, ann, vue)}
    if cible not in cibles:
        raise Refus("champ « cible » : outil inconnu dans ce rapport")
    o = cibles[cible]
    defauts = outils.defauts(o)
    cible_dict = next(m for m in ann["manuelles"] if m["id"] == cible) if o.manuelle else \
        ann["outils"].setdefault(cible, {})
    for nom in ("verdict", "priorite"):
        if nom in champs:
            v = _champ_liste(champs, nom, catalogue.VERDICTS if nom == "verdict" else catalogue.PRIORITES)
            if not v or v == defauts[nom]:
                cible_dict.pop(nom, None)
            else:
                cible_dict[nom] = v
    for nom in ("nom", "pourquoi", "que_faire"):
        if nom in champs:
            v = _champ_texte(champs, nom)
            if o.manuelle and nom == "nom":  # le nom d'un outil manuel est obligatoire, jamais « défaut »
                if not v:
                    raise Refus("champ « nom » : obligatoire")
                cible_dict["nom"] = v
            elif not v or v == defauts[nom]:
                cible_dict.pop(nom, None)
            else:
                cible_dict[nom] = v
    if "note_interne" in champs:
        v = _champ_texte(champs, "note_interne")
        if v:
            cible_dict["note_interne"] = v
        else:
            cible_dict.pop("note_interne", None)
    return ann


def ajouter(ann, champs, fiches_connues=()):
    """Ajoute un outil constaté à la main ; `fiche` (facultative) doit être l'id d'une fiche lisible."""
    ann = copy.deepcopy(ann)
    nom = _champ_texte(champs, "nom") if "nom" in champs else ""
    if not nom:
        raise Refus("champ « nom » : obligatoire")
    categorie = _champ_liste(champs, "categorie", catalogue.CATEGORIES_MANUELLES) if "categorie" in champs else ""
    if not categorie:
        raise Refus("champ « categorie » : obligatoire")
    situation = _champ_liste(champs, "situation", tuple(catalogue.SITUATIONS)) if "situation" in champs else ""
    if not situation:
        raise Refus("champ « situation » : obligatoire")
    nouveau = {"id": f"m{1 + max([int(m['id'][1:]) for m in ann['manuelles']] or [0])}", "nom": nom,
               "categorie": categorie, "situation": situation}
    for k in ("pourquoi", "que_faire", "note_interne"):
        v = _champ_texte(champs, k) if k in champs else ""
        if v:
            nouveau[k] = v
    fiche = champs.get("fiche", "").strip()
    if fiche:
        if fiche not in fiches_connues:
            raise Refus(f"champ « fiche » : fiche inconnue « {fiche} »")
        nouveau["fiche"] = fiche
    ann["manuelles"].append(nouveau)
    return ann


def supprimer(ann, champs):
    ann = copy.deepcopy(ann)
    ident = champs.get("id", "").strip()
    if ident not in {m["id"] for m in ann["manuelles"]}:
        raise Refus("champ « id » : outil ajouté à la main inconnu")
    ann["manuelles"] = [m for m in ann["manuelles"] if m["id"] != ident]
    return ann
