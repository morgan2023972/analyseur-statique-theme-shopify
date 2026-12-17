"""Regroupement des lignes de analyse.json en outils, situation, valeurs par défaut et ordre d'affichage."""
import re
from dataclasses import dataclass, field

from .. import cli
from ..detect import _hote
from ..model import BIBLIOTHEQUE, CLIC_POUR_LIRE, CMPS, INCONNU
from . import catalogue

# Suffixes à deux niveaux les plus courants : « mercadopago.com.ar » reste « mercadopago.com.ar », pas « com.ar ».
SUFFIXES_DEUX_NIVEAUX = frozenset({
    "co.uk", "org.uk", "ac.uk", "gov.uk", "com.br", "com.ar", "com.au", "net.au", "co.jp", "co.nz", "com.mx",
    "co.in", "co.za", "com.tr", "com.cn", "com.sg", "com.co", "com.pe", "com.ve", "com.uy", "com.hk", "co.kr", "co.id",
})
RANG_SECTION = {"a-corriger": 0, "a-confirmer": 1, "deja-en-regle": 2, "annexe": 3, "faux": 4}
RANG_PRIORITE = {"haute": 0, "moyenne": 1, "basse": 2}
SECTION_DU_VERDICT = {"a_corriger": "a-corriger", "a_confirmer": "a-confirmer", "conforme": "deja-en-regle",
                      "exempte": "deja-en-regle", "faux_positif": "faux"}
VERDICT_DE_LA_SITUATION = {"avant": "a_corriger", "confirmer": "a_confirmer", "attend": "conforme", "clic": "conforme"}
CATEGORIES_HAUTES = ("publicite", "audience", "sessions", "emailing")


def domaine(url):
    """Domaine principal de l'hôte d'une URL (deux derniers segments, trois pour co.uk, com.br…) ; "" si introuvable."""
    h = _hote(url)
    if not h or ":" in h or re.fullmatch(r"[\d.]+", h):
        return h
    parties = h.split(".")
    if len(parties) <= 2:
        return h
    n = 3 if ".".join(parties[-2:]) in SUFFIXES_DEUX_NIVEAUX else 2
    return ".".join(parties[-n:])


def cle_de(t):
    """Clé du groupe d'une trouvaille : le traceur ; avec le site pour « tiers non identifié » (domaine principal) et
    « bibliothèque (CDN public) » (hôte exact : la liste des CDN est fermée)."""
    if t["traceur"] == INCONNU:
        return f"{INCONNU}|{domaine(t['url_ou_signature'])}"
    if t["traceur"] == BIBLIOTHEQUE:
        return f"{BIBLIOTHEQUE}|{_hote(t['url_ou_signature'])}"
    return t["traceur"]


@dataclass
class Outil:
    cle: str
    traceur: str = ""
    site: str = ""
    lignes: list = field(default_factory=list)
    annexe: bool = False
    situation: str | None = None  # avant, confirmer, attend, clic (None en annexe)
    manuelle: dict | None = None


@dataclass
class Etat:
    """Valeurs effectives d'un outil : annotation, sinon défaut du catalogue."""
    outil: Outil
    nom: str
    description: str
    categorie: str
    situation: str | None
    verdict: str
    priorite: str
    pourquoi: str
    que_faire: str
    note_interne: str
    section: str
    pourquoi_perso: bool
    que_faire_perso: bool


def grouper(analyse):
    """Les outils d'un rapport, dans l'ordre de première apparition."""
    outils = {}
    for t in analyse["trouvailles"]:
        o = outils.setdefault(cle_de(t), Outil(cle_de(t), t["traceur"], cle_de(t).partition("|")[2]))
        o.lignes.append(t)
    for o in outils.values():
        o.annexe = o.traceur == BIBLIOTHEQUE or o.traceur in CMPS
        if o.annexe:
            continue
        if any(cli.compte_json(t) for t in o.lignes):
            o.situation = "avant"
        elif any(t.get("condition") not in (None, CLIC_POUR_LIRE) for t in o.lignes):
            o.situation = "confirmer"  # app CMP, Cookiebot auto, « clic pour lire (à vérifier) », chargement différé
        elif all(t.get("condition") == CLIC_POUR_LIRE for t in o.lignes):
            o.situation = "clic"  # le lecteur ne se charge qu'au clic du visiteur
        else:
            o.situation = "attend"
    return list(outils.values())


def outils_manuels(ann):
    return [Outil(m["id"], situation=m["situation"], manuelle=m) for m in ann["manuelles"]]


def categorie_de(o):
    if o.manuelle:
        return o.manuelle["categorie"]
    return catalogue.TRACEURS.get(o.traceur, catalogue.TRACEURS[INCONNU]).categorie


def nom_defaut(o):
    if o.manuelle:
        return o.manuelle["nom"]
    entree = catalogue.TRACEURS.get(o.traceur)
    if entree and entree.nom:
        return entree.nom
    return o.site or "Service extérieur"


def description_defaut(o):
    if o.manuelle:
        return ""
    return catalogue.TRACEURS.get(o.traceur, catalogue.TRACEURS[INCONNU]).description


def verdict_defaut(o):
    return VERDICT_DE_LA_SITUATION.get(o.situation, "conforme")


def priorite_defaut(o):
    cat = categorie_de(o)
    if o.annexe:
        return "basse"
    if o.situation == "confirmer":
        return "moyenne"
    if cat in CATEGORIES_HAUTES or (cat in ("balises", "video") and o.situation == "avant"):
        return "haute"
    return "moyenne" if cat == "inconnu" else "basse"


def defauts(o):
    cat = catalogue.CATEGORIES[categorie_de(o)]
    return {"verdict": verdict_defaut(o), "priorite": priorite_defaut(o), "nom": nom_defaut(o),
            "pourquoi": cat.pourquoi, "que_faire": cat.que_faire}


def etat(o, ann):
    d = defauts(o)
    a = o.manuelle if o.manuelle else ann["outils"].get(o.cle, {})
    verdict = a.get("verdict") or d["verdict"]
    if verdict == "faux_positif":
        section = "faux"
    elif o.annexe and not a.get("verdict"):
        section = "annexe"
    else:
        section = SECTION_DU_VERDICT[verdict]
    return Etat(
        outil=o, nom=a.get("nom") or d["nom"], description=description_defaut(o), categorie=categorie_de(o),
        situation=o.situation, verdict=verdict, priorite=a.get("priorite") or d["priorite"],
        pourquoi=a.get("pourquoi") or d["pourquoi"], que_faire=a.get("que_faire") or d["que_faire"],
        note_interne=a.get("note_interne", ""), section=section,
        pourquoi_perso=bool(a.get("pourquoi")), que_faire_perso=bool(a.get("que_faire")))


def etats(analyse, ann):
    """Tous les outils (lignes de l'analyse, puis outils manuels), dans l'ordre d'affichage : section, priorité,
    nom (casse ignorée), clé."""
    res = [etat(o, ann) for o in grouper(analyse) + outils_manuels(ann)]
    res.sort(key=lambda e: (RANG_SECTION[e.section], RANG_PRIORITE[e.priorite], e.nom.casefold(), e.outil.cle))
    return res
