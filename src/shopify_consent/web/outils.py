"""Regroupement des lignes de analyse.json et de la visite en outils, situation, valeurs par défaut et ordre d'affichage.

La visite arrive ici sous la forme d'une `visite.Vue` : ses lignes portent déjà les clés de `cle_de`."""
import re
from dataclasses import dataclass, field

from .. import cli
from ..detect import _hote
from ..model import APP_CMP, BIBLIOTHEQUE, CLIC_POUR_LIRE, CMP_AUTO, CMPS, INCONNU
from . import catalogue

# Suffixes à deux niveaux les plus courants : « mercadopago.com.ar » reste « mercadopago.com.ar », pas « com.ar ».
SUFFIXES_DEUX_NIVEAUX = frozenset({
    "co.uk", "org.uk", "ac.uk", "gov.uk", "com.br", "com.ar", "com.au", "net.au", "co.jp", "co.nz", "com.mx",
    "co.in", "co.za", "com.tr", "com.cn", "com.sg", "com.co", "com.pe", "com.ve", "com.uy", "com.hk", "co.kr", "co.id",
})
RANG_SECTION = {"a-corriger": 0, "a-confirmer": 1, "a-identifier": 2, "deja-en-regle": 3, "annexe": 4, "faux": 5}
RANG_PRIORITE = {"haute": 0, "moyenne": 1, "basse": 2}
SECTION_DU_VERDICT = {"a_corriger": "a-corriger", "a_confirmer": "a-confirmer", "a_identifier": "a-identifier",
                      "conforme": "deja-en-regle", "exempte": "deja-en-regle", "faux_positif": "faux"}
VERDICT_DE_LA_SITUATION = {"avant": "a_corriger", "confirmer": "a_confirmer", "attend": "conforme", "clic": "conforme"}
CLE_BANDEAU = "constat:bandeau"  # la ligne du constat fait sur le bandeau pendant la visite
REGLE_PAR_LE_BANDEAU = (APP_CMP, CMP_AUTO)  # « à vérifier » que l'affichage du bandeau pendant la visite vérifie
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
    situation_theme: str | None = None  # la même, d'après le thème seul ; None si l'outil n'y est pas
    non_vu: bool = False  # sans attente dans le thème, mais pas observé pendant la visite
    manuelle: dict | None = None
    visite: object = None  # visite.Ligne : l'outil a été vu pendant la visite
    constat: str | None = None  # clé de catalogue.CONSTATS_BANDEAU

    @property
    def vu(self):
        """Vu pendant la visite avant l'accord du visiteur."""
        return bool(self.visite and self.visite.pages)

    @property
    def revient(self):
        """Un de ses cookies est posé après le refus."""
        return bool(self.visite and self.visite.revient)

    @property
    def retrait(self):
        """Un de ses cookies est posé après le changement d'avis."""
        return bool(self.visite and self.visite.retrait)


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


def grouper(analyse, vue=None):
    """Les outils d'un rapport (thème, visite, ou les deux : un même outil n'a qu'une ligne), dans l'ordre de première
    apparition. Ce que la visite a vu se déclencher prime sur ce que le code du thème laisse attendre."""
    outils = {}
    for t in analyse["trouvailles"] if analyse else ():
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
        o.situation_theme = o.situation
    if vue is not None:
        _joindre_visite(outils, vue)
    return list(outils.values())


def _joindre_visite(outils, vue):
    """Règle de réunion : ce que la visite a vu l'emporte ; ce qu'elle n'a pas vu n'est plus affirmé, seulement à
    confirmer ; un bandeau affiché confirme les outils dont seul le blocage par ce bandeau restait à vérifier."""
    for l in vue.traceurs + vue.inconnus + vue.autres:
        traceur, _, site = l.cle.partition("|")
        o = outils.setdefault(l.cle, Outil(l.cle, traceur, site))
        o.visite = l
        o.annexe = categorie_de(o) in ("technique", "bandeau")
        if not o.annexe and not l.ambigue and (l.pages or l.revient or l.retrait):
            o.situation = "avant"
    # Une balise Google commune à GTM et GA4 : l'un des deux au moins s'est déclenché, sans que l'on sache lequel.
    partagees = [o for o in outils.values() if o.visite and o.visite.ambigue]
    if partagees and not any(o.situation == "avant" for o in outils.values() if o.traceur in ("GA4", "GTM")):
        for o in partagees:
            o.situation = "confirmer"
    for o in outils.values():
        if o.annexe or o.vu or o.revient or o.retrait:
            continue
        if o.situation == "avant":
            o.non_vu = True
        elif o.situation == "confirmer" and vue.scan["bandeau"]["detecte"] and attend_le_bandeau(o):
            o.situation = "attend"
        if o.situation != "avant" and o.visite and o.visite.contacte_retrait:
            o.situation = "confirmer"  # encore contacté après un changement d'avis, sans cookie : à regarder


def attend_le_bandeau(o):
    causes = {t.get("condition") for t in o.lignes if t.get("condition") not in (None, CLIC_POUR_LIRE)}
    return bool(causes) and causes <= set(REGLE_PAR_LE_BANDEAU)


def outils_manuels(ann):
    return [Outil(m["id"], situation=m["situation"], manuelle=m) for m in ann["manuelles"]]


def categorie_de(o):
    if o.manuelle:
        return o.manuelle["categorie"]
    if o.constat:
        return "bandeau"
    return (catalogue.entree(o.traceur) or catalogue.TRACEURS[INCONNU]).categorie


def nom_defaut(o):
    if o.manuelle:
        return o.manuelle["nom"]
    if o.constat:
        return catalogue.CONSTATS_BANDEAU[o.constat].nom
    entree = catalogue.entree(o.traceur)
    if entree and entree.nom:
        return entree.nom
    return o.site or (o.visite.nom if o.visite else "") or "Service extérieur"


def description_defaut(o):
    if o.manuelle:
        return ""
    if o.constat:
        return catalogue.CONSTATS_BANDEAU[o.constat].description
    return (catalogue.entree(o.traceur) or catalogue.TRACEURS[INCONNU]).description


def verdict_defaut(o):
    if o.situation == "avant" and categorie_de(o) == "inconnu":
        return "a_identifier"
    return "a_confirmer" if o.non_vu else VERDICT_DE_LA_SITUATION.get(o.situation, "conforme")


def priorite_defaut(o):
    cat = categorie_de(o)
    if o.annexe:
        return "basse"
    if o.situation == "confirmer" or o.non_vu:
        return "moyenne"
    if cat in CATEGORIES_HAUTES or (cat in ("balises", "video") and o.situation == "avant"):
        return "haute"
    return "moyenne" if cat == "inconnu" else "basse"


def defauts(o):
    if o.constat:
        c = catalogue.CONSTATS_BANDEAU[o.constat]
        return {"verdict": c.verdict, "priorite": c.priorite, "nom": c.nom, "pourquoi": c.pourquoi, "que_faire": c.que_faire}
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


def concerne(e):
    """L'outil est soumis à l'accord du visiteur : ni écarté, ni exempté, ni en annexe."""
    return e.section in ("a-corriger", "a-confirmer") and not e.outil.constat


def refus_ignore(etats_):
    """Un outil soumis à l'accord dépose encore un cookie après le refus. Dit par chaque outil : ce n'est pas une ligne."""
    return any(concerne(e) and e.outil.revient for e in etats_)


def retrait_ignore(etats_):
    """La même chose après un changement d'avis."""
    return any(concerne(e) and e.outil.retrait for e in etats_)


def _constat_bandeau(vue):
    """Un constat au plus : sans bandeau, il n'y a pas de refus à chercher."""
    if "aucun_bandeau_pays" in vue.constats:
        return "aucun_bandeau"
    return "sans_refus" if "refus_absent_premier_niveau" in vue.constats else None


def etats(analyse, ann, vue=None):
    """Tous les outils (thème et visite, puis outils manuels) et le constat du bandeau, dans l'ordre d'affichage : section,
    priorité, nom (casse ignorée), clé."""
    res = [etat(o, ann) for o in grouper(analyse, vue) + outils_manuels(ann)]
    constat = _constat_bandeau(vue) if vue is not None else None
    if constat:
        res.append(etat(Outil(CLE_BANDEAU, constat=constat), ann))
    res.sort(key=lambda e: (RANG_SECTION[e.section], RANG_PRIORITE[e.priorite], e.nom.casefold(), e.outil.cle))
    return res
