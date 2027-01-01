"""Lecture d'une visite (scan.json du scanner de boutique) : contrôle de forme, table des noms, raisons d'échec.

Le scanner est un autre programme : rien n'est importé de lui. `lire` refuse toute forme inattendue en nommant la clé en
cause ; ce qui l'a passé peut être affiché sans autre contrôle (mais toujours échappé).
La table NOMS_SCANNER est la seule correspondance entre les noms du scanner et ceux de l'analyseur.
"""
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from urllib.parse import urlsplit

from ..model import BIBLIOTHEQUE, CMP_COOKIEBOT, CMP_ONETRUST, GOOGLE_ADS, GOOGLE_NON_IDENTIFIE, INCONNU
from . import catalogue, outils

ROLES = ("accueil", "collection", "produit", "panier")  # les pages
AJOUT = "ajout"  # V3.1f du scanner : un clic sur la fiche produit, une étape de la visite et non une page
ETAPES = ("accueil", "collection", "produit", AJOUT, "panier")  # ordre de la visite
LIBELLES_PAGES = {"accueil": "Accueil", "collection": "Collection", "produit": "Fiche produit", AJOUT: "Ajout au panier",
                  "panier": "Panier"}
PHASES = ("avant_consentement", "apres_refus")
ACCEPTATION, RETRAIT = "apres_acceptation", "apres_retrait"  # V3.1g du scanner : absentes d'une visite plus ancienne
BALISE_GOOGLE = "Google Tag Manager"  # le scanner nomme par l'hôte : cette balise sert aussi bien à GTM qu'à GA4
BANDEAUX = {"onetrust": "OneTrust", "pandectes": "Pandectes", "cookiebot": "Cookiebot",
            "shopify_natif": "bandeau de Shopify", "inconnu": "type non reconnu"}
CONSTATS = {
    "refus_absent_premier_niveau": "Le bandeau ne permet pas de refuser dès le premier écran (à vérifier).",
    "aucun_bandeau_pays": "Aucun bandeau n'est affiché aux visiteurs de ce pays, alors que des outils de suivi ou des "
                          "services extérieurs sont actifs.",
    "aucun_moyen_changer_avis": "Aucun moyen de changer d'avis n'a été trouvé sur l'accueil (à vérifier).",
}

# Nom donné par le scanner -> nom de l'analyseur, ou nom d'une entrée de catalogue.VISITE.
NOMS_SCANNER = {
    "Meta Pixel": "Meta Pixel",
    BALISE_GOOGLE: GOOGLE_NON_IDENTIFIE,  # précisé par le thème : voir noms_analyseur
    "Google Analytics": "GA4",
    "Google Ads": GOOGLE_ADS,
    "TikTok Pixel": "TikTok",
    "Microsoft Ads": "Microsoft UET",
    "Microsoft Clarity": "Clarity",
    "Contentsquare": "Contentsquare",
    "Klaviyo": "Klaviyo",
    **{nom: nom for nom in ("Criteo OneTag", "Hotjar", "Pinterest", "Reddit Pixel", "Snapchat Pixel", "Taboola Pixel")},
    INCONNU: INCONNU,
    "Cookiebot": CMP_COOKIEBOT,
    "OneTrust": CMP_ONETRUST,
    **{nom: nom for nom in catalogue.VISITE},
}


def noms_analyseur(nom, traceurs_theme):
    """Noms de l'analyseur pour un nom du scanner. La balise Google du thème donne son nom à celle de la visite ; si le
    thème a GTM et GA4, la visite ne dit pas laquelle elle a vue : elle vaut pour les deux lignes."""
    if nom == BALISE_GOOGLE:
        trouves = [t for t in ("GA4", "GTM") if t in traceurs_theme]
        if trouves:
            return trouves
        if GOOGLE_ADS in traceurs_theme:
            return [GOOGLE_ADS]
    return [NOMS_SCANNER.get(nom, nom)]


def nom_analyseur(nom, traceurs_theme):
    return noms_analyseur(nom, traceurs_theme)[0]


def entree(cle):
    """Entrée client (nom affiché, catégorie, description) d'un nom de l'analyseur ; repli : service non identifié."""
    return catalogue.entree(cle) or catalogue.Traceur(cle, "inconnu", catalogue.TRACEURS[INCONNU].description)


def entree_client(nom_scanner, traceurs_theme=frozenset()):
    return entree(nom_analyseur(nom_scanner, traceurs_theme))


# ---------- contrôle de forme ----------

class FormeInattendue(ValueError):
    """`str(e)` nomme la clé en cause : « clé »."""


def _exiger(condition, cle):
    if not condition:
        raise FormeInattendue(f"« {cle} »")


def _texte(d, cle, vide=True, absent=False):
    v = d.get(cle)
    _exiger((absent and v is None) or (isinstance(v, str) and (vide or v)), cle)


def _parmi(d, cle, valeurs):
    v = d.get(cle)
    _exiger(any(v is x or (isinstance(v, str) and v == x) for x in valeurs), cle)


def _objets(d, cle, absent=False):
    v = d.get(cle)
    if absent and v is None:
        return []
    _exiger(isinstance(v, list) and all(isinstance(x, dict) for x in v), cle)
    return v


def _textes(d, cle):
    v = d.get(cle)
    _exiger(isinstance(v, list) and all(isinstance(x, str) for x in v), cle)


def _roles(d):
    _textes(d, "pages")
    _exiger(all(r in ETAPES for r in d["pages"]), "pages")


def _cookies(phase, cle):
    for c in _objets(phase, cle, absent=True):
        _exiger(isinstance(c.get("nom"), str) and isinstance(c.get("domaine"), str), cle)


def _phase(phases, nom):
    phase = phases.get(nom)
    _exiger(isinstance(phase, dict), nom)
    _parmi(phase, "statut", ("fait", "impossible", "echec"))
    _texte(phase, "raison", absent=True)
    for t in _objets(phase, "trouvailles"):
        _parmi(t, "type", ("requete", "cookie"))
        for cle in ("hote", "url") if t["type"] == "requete" else ("nom", "domaine"):
            _texte(t, cle)
        _texte(t, "traceur", vide=False)
        _parmi(t, "categorie", ("tiers", "cmp", "bibliotheque_cdn"))
        _roles(t)
    _textes(phase, "hotes_contactes")
    _cookies(phase, "cookies_shopify")
    _cookies(phase, "cookies_autres")


def _scenario(phases, nom):
    """Une phase de la V3.1g : les mêmes clés que les autres et, si elle a eu lieu, ses clics et ses pages en échec."""
    _phase(phases, nom)
    phase = phases[nom]
    if phase["statut"] != "fait":
        return
    _exiger(type(phase.get("clics")) is int and phase["clics"] >= 0, "clics")
    for p in _objets(phase, "pages_non_vues"):
        _exiger(p.get("role") in ROLES and isinstance(p.get("raison"), str), "pages_non_vues")
    if nom == RETRAIT:
        for c in _objets(phase, "cookies_restants"):
            _exiger(all(isinstance(c.get(cle), str) for cle in ("nom", "domaine", "traceur")), "cookies_restants")


def lire(scan):
    """Contrôle la forme d'un scan.json et le retourne ; lève FormeInattendue avec la clé en cause."""
    if not isinstance(scan, dict):
        raise FormeInattendue("le fichier n'est pas un objet JSON")
    for cle in ("url", "pays", "date", "region_mesuree"):
        _texte(scan, cle)
    _exiger(adresse_valide(scan["url"]), "url")
    _exiger(type(scan.get("code_sortie")) is int and scan["code_sortie"] in (0, 1, 2), "code_sortie")
    _textes(scan, "erreurs")
    _exiger(bool(scan["erreurs"]) or scan["code_sortie"] != 2, "erreurs")
    for p in _objets(scan, "pages_visitees"):
        _parmi(p, "role", ETAPES)
        _parmi(p, "statut", ("fait", "sans_objet", "echec"))
        _texte(p, "adresse", absent=True)
        _texte(p, "raison", absent=True)
        if "rempli" in p:
            _exiger(isinstance(p["rempli"], dict) and all(
                phase in p["rempli"] and p["rempli"][phase] in (True, False, None) for phase in PHASES), "rempli")
    roles = [p["role"] for p in scan["pages_visitees"]]
    _exiger(len(roles) == len(set(roles)) and (roles or scan["code_sortie"] == 2), "pages_visitees")
    bandeau = scan.get("bandeau")
    _exiger(isinstance(bandeau, dict), "bandeau")
    _parmi(bandeau, "statut", ("fait", "impossible"))
    for cle in ("detecte", "refus_premier_niveau", "demande_par_shopify"):
        _parmi(bandeau, cle, (True, False, None))
    for cle in ("type", "raison"):
        _texte(bandeau, cle, absent=True)
    _parmi(bandeau, "page", (None, *ROLES))
    for c in _objets(scan, "constats"):
        _exiger(isinstance(c.get("code"), str) and isinstance(c.get("texte"), str), "constats")
    _exiger(isinstance(scan.get("phases"), dict), "phases")
    _phase(scan["phases"], "avant_consentement")
    _phase(scan["phases"], "apres_refus")
    if ACCEPTATION in scan["phases"] or RETRAIT in scan["phases"]:  # l'une ne va pas sans l'autre
        _scenario(scan["phases"], ACCEPTATION)
        _scenario(scan["phases"], RETRAIT)
    return scan


# ---------- adresses ----------

def hote(url):
    try:
        return (urlsplit(url).hostname or "").lower().removeprefix("www.")
    except ValueError:
        return ""


def adresse_valide(url):
    """Adresse http(s) avec un hôte, sans espace ni identifiants."""
    try:
        s = urlsplit(url)
        s.port  # lève ValueError si le port n'est pas un nombre
    except ValueError:
        return False
    return (s.scheme in ("http", "https") and bool(s.hostname) and s.username is None and s.password is None
            and not re.search(r"[\s\x00-\x1f\\]", url))


def completer_adresse(texte):
    """« exemple.fr » devient « https://exemple.fr » ; tout le reste est rendu tel quel."""
    texte = texte.strip()
    return "https://" + texte if re.fullmatch(r"[\w-]+(\.[\w-]+)+(/\S*)?", texte) else texte


def _lettres(texte):
    t = unicodedata.normalize("NFD", texte.casefold())
    return "".join(c for c in t if c.isalnum())


def meme_boutique(boutique, url):
    """La boutique saisie (nom ou adresse) peut-elle être celle de l'adresse visitée ? Une adresse doit avoir le même
    hôte (sans « www. ») ; un nom doit se retrouver dans l'hôte."""
    boutique = boutique.strip()
    if re.match(r"(?i)https?://", boutique) or adresse_valide(completer_adresse(boutique)):
        return hote(completer_adresse(boutique)) == hote(url)
    nom = _lettres(boutique)
    return bool(nom) and nom in _lettres(hote(url))


# ---------- date ----------

def date_locale(texte, importee, fuseau=None):
    """Date d'une visite à l'heure de ce poste (`fuseau` : pour les tests). Une date qui porte son décalage est
    convertie. Sans décalage, une visite importée vient du serveur, à l'heure UTC ; une visite lancée d'ici est déjà à
    l'heure du poste. Une date illisible est rendue telle quelle."""
    try:
        d = datetime.fromisoformat(texte)
        if d.tzinfo is None:
            if not importee:
                return texte
            d = d.replace(tzinfo=timezone.utc)
        return d.astimezone(fuseau).replace(tzinfo=None).isoformat(timespec="seconds")
    except (ValueError, OverflowError, OSError):
        return texte


# ---------- visite impossible ----------

RAISONS = {
    "protegee": "La boutique est protégée par un mot de passe : la visite se fera quand elle sera ouverte.",
    "injoignable": "La boutique n'a pas pu être jointe.",
    "anti_robot": "La boutique a refusé l'accès à la visite (protection contre les robots).",
    "delai": "La boutique a mis trop de temps à répondre.",
    "region_hors_pays": "La boutique ne vous voit pas depuis la France : lancez la visite depuis le serveur en France, "
                        "puis importez-la.",
    "incomplete": "La visite n'a pas pu aller au bout.",
}
_DEBUTS = (("région mesurée", "region_hors_pays"), ("boutique protégée", "protegee"), ("mot de passe", "protegee"),
           ("accès refusé", "anti_robot"), ("délai dépassé", "delai"), ("boutique injoignable", "injoignable"))
_PANNE_DU_POSTE = re.compile(r"\w+ absent \(|navigateur indisponible")  # « Chromium absent (commande d'installation) »


def raison(message):
    return next((r for debut, r in _DEBUTS if message.startswith(debut)), "incomplete")


def panne_du_poste(message):
    """Le scanner n'a pas pu démarrer ici : la boutique n'y est pour rien, rien n'est gardé dans le rapport."""
    return _PANNE_DU_POSTE.match(message) is not None


def echec(scan):
    """Contenu de visite-impossible.json pour un scan de code 2."""
    message = scan["erreurs"][0]
    return {"adresse": scan["url"], "pays": scan["pays"], "date": scan["date"], "raison": raison(message),
            "message": message}


def valider_echec(d):
    if not isinstance(d, dict):
        raise FormeInattendue("le fichier n'est pas un objet JSON")
    for cle in ("adresse", "pays", "date", "message"):
        _texte(d, cle)
    _parmi(d, "raison", tuple(RAISONS))
    return d


def phrase_echec(e):
    if e["raison"] == "region_hors_pays" and (m := re.match(r"région mesurée (.+?), pays déclaré", e["message"])):
        return (f"La boutique vous voit depuis {m.group(1)}, pas depuis la France : lancez la visite depuis le serveur en "
                "France, puis importez-la.")
    return RAISONS[e["raison"]]


# ---------- ce que la page affiche ----------

@dataclass
class Ligne:
    """Un outil (ou un service à identifier) vu pendant la visite."""
    cle: str
    nom: str
    pages: list = field(default_factory=list)  # avant consentement, dans l'ordre de la visite
    hotes: list = field(default_factory=list)
    cookies: list = field(default_factory=list)
    theme: list = field(default_factory=list)  # « fichier:ligne »
    revient: list = field(default_factory=list)  # cookies reposés après le refus
    pages_apres: list = field(default_factory=list)
    contacte: bool = False  # un de ses hôtes est encore contacté après le refus
    retrait: list = field(default_factory=list)  # cookies reposés après le changement d'avis
    pages_retrait: list = field(default_factory=list)
    contacte_retrait: bool = False  # un de ses hôtes est encore contacté après le changement d'avis
    ambigue: bool = True  # vu seulement par une balise commune à plusieurs outils (GTM et GA4 du thème)

    @property
    def preuves(self):
        return self.hotes + [f"cookie {c}" for c in self.cookies]


@dataclass
class Vue:
    traceurs: list
    inconnus: list
    autres: list  # bandeaux et bibliothèques
    cookies: list  # (nom, domaine, outil, avant, après)
    scan: dict
    acceptes: list = field(default_factory=list)  # lignes vues après l'accord, à part : à ce moment-là, c'est permis

    @property
    def constats(self):
        return {c["code"] for c in self.scan["constats"]}


def du_rapport(en):
    """(Vue, None), (None, « clé » en cause) si la visite est illisible, (None, None) s'il n'y en a pas."""
    if en.dynamique is None:
        return None, None
    try:
        return construire(lire(en.scan), en.analyse), None
    except FormeInattendue as e:
        return None, str(e)


def _ajouter(liste, valeurs):
    liste.extend(v for v in valeurs if v not in liste)


def _cle_inconnu(t):
    d = outils.domaine("https://" + t["hote"]) if t["type"] == "requete" else outils.domaine(
        "https://" + t["domaine"].lstrip("."))
    return f"{INCONNU}|{d or t.get('hote') or t.get('domaine')}"


def _cles(t, traceurs_theme):
    if t["categorie"] == "bibliotheque_cdn":
        return [f"{BIBLIOTHEQUE}|{t.get('hote') or t.get('domaine')}"]
    if t["traceur"] == INCONNU:
        return [_cle_inconnu(t)]
    return noms_analyseur(t["traceur"], traceurs_theme)


def _nom(cle, t):
    if t["categorie"] == "bibliotheque_cdn":
        return entree(NOMS_SCANNER.get(t["traceur"], t["traceur"])).nom
    if t["traceur"] == INCONNU:
        return cle.partition("|")[2]
    return entree(cle).nom


def construire(scan, analyse=None):
    """Regroupe les trouvailles d'un scan contrôlé par `lire`, avec l'endroit du thème si l'outil y est aussi."""
    trouvailles_theme = analyse["trouvailles"] if analyse else []
    traceurs_theme = {t["traceur"] for t in trouvailles_theme}
    lieux = {}
    for t in trouvailles_theme:
        _ajouter(lieux.setdefault(outils.cle_de(t), []), [f"{t['fichier']}:{t['ligne']}"])
    groupes = {"tiers": {}, "inconnu": {}, "autre": {}}
    avant, apres = scan["phases"]["avant_consentement"], scan["phases"]["apres_refus"]

    def lignes_de(t, groupes=groupes):
        genre = "autre" if t["categorie"] != "tiers" else "inconnu" if t["traceur"] == INCONNU else "tiers"
        cles = _cles(t, traceurs_theme)
        for cle in cles:
            l = groupes[genre].setdefault(cle, Ligne(cle, _nom(cle, t), theme=lieux.get(cle, [])))
            l.ambigue = l.ambigue and len(cles) > 1
            yield l

    cookies = {}

    def noter(nom, domaine, outil, phase, valeur):
        cookies.setdefault((nom, domaine), [outil, "", ""])[phase] = valeur

    for t in avant["trouvailles"]:
        for l in lignes_de(t):
            _ajouter(l.pages, t["pages"])
            _ajouter(*((l.hotes, [t["hote"]]) if t["type"] == "requete" else (l.cookies, [t["nom"]])))
    for t in apres["trouvailles"]:
        if t["type"] == "cookie":
            for l in lignes_de(t):
                _ajouter(l.revient, [t["nom"]])
                _ajouter(l.pages_apres, t["pages"])
    # Les deux scénarios de la V3.1g. Ce qui est vu après l'accord reste à part ; ce qui revient après le retrait rejoint
    # les autres lignes, comme ce qui revient après un refus.
    acceptation, retrait = (scan["phases"].get(nom, {"trouvailles": [], "hotes_contactes": []})
                            for nom in (ACCEPTATION, RETRAIT))
    permis = {"tiers": {}, "inconnu": {}, "autre": {}}
    for t in acceptation["trouvailles"]:
        for l in lignes_de(t, permis):
            _ajouter(l.pages, t["pages"])
            _ajouter(*((l.hotes, [t["hote"]]) if t["type"] == "requete" else (l.cookies, [t["nom"]])))
    for t in retrait["trouvailles"]:
        if t["type"] == "cookie":
            for l in lignes_de(t):
                _ajouter(l.retrait, [t["nom"]])
                _ajouter(l.pages_retrait, t["pages"])
    encore = set(retrait["hotes_contactes"])
    for cle, l in permis["tiers"].items():  # un outil que seul l'accord a lancé, et que le retrait n'arrête pas
        if encore & set(l.hotes) and cle not in groupes["tiers"]:
            groupes["tiers"][cle] = Ligne(cle, l.nom, theme=l.theme, ambigue=l.ambigue)
    for genre, groupe in groupes.items():
        for cle, l in groupe.items():
            vus = l.hotes + (permis[genre][cle].hotes if cle in permis[genre] else [])
            l.contacte_retrait = bool(encore & set(vus))
    for l in permis["inconnu"].values():
        l.contacte_retrait = bool(encore & set(l.hotes))

    for i, phase in ((1, avant), (2, apres)):
        for t in phase["trouvailles"]:
            if t["type"] == "cookie":
                noms = " / ".join(entree(c).nom or "non identifié" for c in
                                  ([INCONNU] if t["traceur"] == INCONNU else noms_analyseur(t["traceur"], traceurs_theme)))
                noter(t["nom"], t["domaine"], noms, i, libelle_pages(t["pages"], scan))
        for cle, outil in (("cookies_shopify", "Shopify"), ("cookies_autres", "autre cookie de la boutique")):
            for c in phase.get(cle) or []:
                noter(c["nom"], c["domaine"], outil, i, "présent")
    contactes = set(apres["hotes_contactes"])
    for groupe in (*groupes.values(), *permis.values()):
        for l in groupe.values():
            l.contacte = bool(contactes & set(l.hotes))
            for pages in (l.pages, l.pages_apres, l.pages_retrait):
                pages.sort(key=ETAPES.index)

    def tri(groupe):
        return sorted(groupe.values(), key=lambda l: (l.nom.casefold(), l.cle))

    return Vue(tri(groupes["tiers"]), tri(groupes["inconnu"]), tri(groupes["autre"]),
               [(n, d, *v) for (n, d), v in sorted(cookies.items())], scan,
               tri(permis["tiers"]) + tri(permis["inconnu"]))


def scenarios_testes(scan):
    """La visite comprend « il accepte » et « il change d'avis » (V3.1g du scanner)."""
    return ACCEPTATION in scan["phases"]


def pages_de(scan):
    """Les pages de la visite, sans l'étape d'ajout au panier."""
    return [p for p in scan["pages_visitees"] if p["role"] != AJOUT]


def ajout_de(scan):
    """L'étape d'ajout au panier, ou None pour une visite qui ne l'a pas tentée."""
    return next((p for p in scan["pages_visitees"] if p["role"] == AJOUT), None)


def panier_rempli(scan, phase):
    """True si un article était dans le panier pendant cette phase, False sinon, None si rien ne le dit."""
    return next((p["rempli"][phase] for p in scan["pages_visitees"] if "rempli" in p), None)


def libelle_pages(roles, scan):
    """« Les 4 pages », ou la liste des étapes dans l'ordre de la visite."""
    if not roles:
        return "—"
    pages = {p["role"] for p in pages_de(scan)}
    if len(roles) > 1 and set(roles) >= pages:
        return f"Les {len(pages)} pages" + (f", {LIBELLES_PAGES[AJOUT]}" if AJOUT in roles else "")
    return ", ".join(LIBELLES_PAGES[r] for r in ETAPES if r in roles)


def constats(scan):
    return [CONSTATS.get(c["code"], c["texte"][:1].upper() + c["texte"][1:]) for c in scan["constats"]]
