"""Version client du rapport : ce que le thème et la visite montrent, et pourquoi, jamais comment le corriger.

Trois cas : thème et visite, visite seule (prospect), thème seul. L'aperçu et l'export partagent le même <main> ; la page
est autonome (feuille de style, polices et logos intégrés), sans lien ni JavaScript."""
import html
import re

from . import catalogue, charte, outils, visite

MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre",
        "décembre")
SECTIONS = (("a-corriger", "À corriger"), ("a-confirmer", "À confirmer"), ("a-identifier", "À identifier"),
            ("deja-en-regle", "Ce qui fonctionne déjà"), ("annexe", "Annexe"))
ORDRE_FAMILLES = ("bandeau", "publicite", "audience", "emailing", "sessions", "balises", "video", "inconnu", "technique")
NOMS_PAGES = visite.LIBELLES_PAGES
GOOGLE = ("GA4", "GTM")  # les deux outils qu'une même balise Google peut désigner pendant la visite
NOMS_COURTS = {"Pixel Meta (Facebook, Instagram)": "Pixel Meta"}

# État d'un outil : libellé et apparence (0 : problème, 1 : en ordre, 2 : neutre). Le libellé dit toujours tout.
SANS_ATTENTE, ATTEND, CLIC = ("Présent, n'attend pas l'accord", 0), ("Présent, attend l'accord", 1), (
    "Se lance au clic du visiteur", 1)
A_VERIFIER, ABSENT = ("Présent, déclenchement à vérifier", 2), ("Pas dans le thème", 2)
ACTIF, PAS_OBSERVE = ("Actif", 0), ("Pas observé", 2)
REVIENT, DEPOSE = ("Redépose un cookie", 0), ("Dépose un cookie", 0)
CONTACTE, NE_REVIENT_PAS, NON_TESTE = ("Encore contacté, sans cookie", 0), ("Ne revient pas", 1), ("Non testé", 2)
ETATS_THEME = {"avant": SANS_ATTENTE, "attend": ATTEND, "clic": CLIC, "confirmer": A_VERIFIER, None: ABSENT}

COOKIE_REDEPOSE = "outil redépose un cookie", "outils redéposent un cookie"
COCHE = ('<svg class="ic" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 8.5l3.2 3.2L13 5" fill="none" '
         'stroke="currentColor" stroke-width="2"/></svg>')
TIRET = '<i class="tiret"></i>'
DESSIN_BANDEAU = '<div class="bandeau" aria-hidden="true"><i></i><i></i><span>Accepter</span><span>Refuser</span></div>'


# ---------- textes ----------

def typo(texte):
    """Texte échappé, avec les espaces insécables du français."""
    texte = html.escape(texte)
    texte = re.sub(r" ([:;?!»])", "\u00a0\\1", texte).replace("« ", "«\u00a0")
    return re.sub(r"(\d) (h|outils?|services?|pages?)\b", "\\1\u00a0\\2", texte)


def riche(texte):
    """Texte échappé ; ==mot== est surligné et **mot** est en gras."""
    texte = re.sub(r"==(.+?)==", r"<mark>\1</mark>", typo(texte))
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", texte)


def date_lettres(iso):
    """« 2026-12-16T10:00:00 » -> « 16 décembre 2026 » (sans dépendre de la locale du système)."""
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", iso)
    if not m:
        return iso
    annee, mois, jour = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not 1 <= mois <= 12:
        return iso
    return f"{'1er' if jour == 1 else jour} {MOIS[mois - 1]} {annee}"


def nom_boutique(rapport):
    """Adresse de la boutique telle qu'elle est affichée au client."""
    return re.sub(r"(?i)^https?://", "", rapport["boutique"].strip()).rstrip("/")


def _accord(n, un, plusieurs):
    return f"{n} {un if n == 1 else plusieurs}"


def _nom(nom):
    return f'<strong class="nom">{html.escape(nom)}</strong>'


def _p(classe, texte):
    return f'<p class="{classe}">{typo(texte)}</p>'


def _metas(*phrases):
    return "".join(_p("meta", p) for p in phrases if p)


# ---------- comptes : un « groupe » est la liste des lignes qui comptent pour un outil ----------

def _groupes(etats):
    """Une balise Google commune à GTM et GA4 compte pour un outil, et pour aucun si l'un des deux est vu à coup sûr."""
    ambigus = [e for e in etats if e.outil.visite and e.outil.visite.ambigue]
    groupes = [[e] for e in etats if e not in ambigus]
    if ambigus and not any(g[0].outil.traceur in GOOGLE for g in groupes):
        groupes.append(ambigus)
    return groupes


def nom_court(groupe):
    if len(groupe) > 1:
        return "Balise Google"
    return NOMS_COURTS.get(groupe[0].nom, groupe[0].nom)


def groupe_revient(groupe):
    return any(e.outil.revient for e in groupe)


def groupe_contacte(groupe):
    return not groupe_revient(groupe) and any(e.outil.visite and e.outil.visite.contacte for e in groupe)


def groupe_retrait(groupe):
    return any(e.outil.retrait for e in groupe)


class Rapport:
    """Ce que la page affiche, calculé une fois : cas, outils par section et comptes."""

    def __init__(self, entree, ann, vue, echec):
        self.entree, self.ann, self.vue = entree, ann, vue
        self.scan = vue.scan if vue is not None else None
        self.raison = echec["raison"] if echec and vue is None else None
        self.theme = entree.analyse is not None
        self.tous = outils.etats(entree.analyse, ann, vue)
        self.sections = {cle: [e for e in self.tous if e.section == cle] for cle, _ in SECTIONS}
        self.constat = next((e for e in self.tous if e.outil.constat), None)
        self.a_identifier = self.sections["a-identifier"]
        self.a_corriger = sorted((e for e in self.sections["a-corriger"] if not e.outil.constat),
                                 key=lambda e: ORDRE_FAMILLES.index(e.categorie))
        if self.scan is None:
            return
        self.pages = [p["role"] for p in visite.pages_de(self.scan) if p["statut"] == "fait"]
        self.rempli = {phase: visite.panier_rempli(self.scan, phase) for phase in visite.PHASES}
        self.noms_pages = {**NOMS_PAGES, "panier": "Panier rempli" if self.rempli["avant_consentement"] else "Panier vide"}
        self.refus_teste = self.scan["phases"]["apres_refus"]["statut"] == "fait"
        soumis = sorted((e for e in self.tous if outils.concerne(e)), key=lambda e: ORDRE_FAMILLES.index(e.categorie))
        self.vus = [e for e in soumis if e.outil.vu]
        self.actifs = _groupes(self.vus)
        self.seulement_apres = _groupes([e for e in soumis if e.outil.revient and not e.outil.vu])
        self.retraits = _groupes([e for e in soumis if e.outil.retrait])
        self.contactes_retrait = _groupes([e for e in soumis if e.outil.visite and e.outil.visite.contacte_retrait
                                           and not e.outil.retrait])
        # Vus après l'accord : des lignes à part, jamais un point à traiter. Un outil écarté ou exempté n'y est pas cité.
        ecartes = {e.outil.cle for e in self.tous if e.verdict in ("exempte", "faux_positif")}
        self.acceptes = [outils.etat(outils.Outil(l.cle, *l.cle.partition("|")[::2], visite=l), ann) for l in vue.acceptes
                         if l.cle not in ecartes]
        self.en_france = self.scan["region_mesuree"].startswith("FR")

    @property
    def cas(self):
        if self.scan is not None:
            return "complet" if self.theme else "prospect"
        return "protegee" if self.raison == "protegee" else "theme"

    @property
    def reste(self):
        if self.sections["a-corriger"]:
            return "corrections"
        return "points" if self.sections["a-confirmer"] or self.a_identifier else "rien"

    def nombre_de_pages(self):
        return _accord(len(self.pages), "page", "pages")

    def ou(self, roles):
        """« Sur les 4 pages », ou la liste des pages."""
        if len(self.pages) > 1 and set(roles) >= set(self.pages):
            return f"Sur les {len(self.pages)} pages"
        return ", ".join(self.noms_pages[r] for r in visite.ETAPES if r in roles)


# ---------- tête du rapport ----------

def _il_reste(r):
    confirmer, identifier = len(r.sections["a-confirmer"]), len(r.a_identifier)
    points = ([_accord(confirmer, "point à confirmer", "points à confirmer")] if confirmer else []) + (
        [_accord(identifier, "service à identifier", "services à identifier")] if identifier else [])
    return [f"Il reste {' et '.join(points)}."] if points else []


def _resume_theme(r):
    n = len(r.a_corriger)
    if not n:
        return " ".join([catalogue.RESUME_ZERO] + _il_reste(r))
    return _accord(n, "outil de suivi est prévu", "outils de suivi sont prévus") + (
        " pour se déclencher avant l'accord du visiteur.")


def _resume_visite(r):
    n = len(r.actifs)
    if n:
        phrases = [_accord(n, "outil de suivi se déclenche", "outils de suivi se déclenchent")
                   + " avant l'accord du visiteur."]
        revient, contacte = sum(map(groupe_revient, r.actifs)), sum(map(groupe_contacte, r.actifs))
        suites = [_accord(revient, "redépose un cookie", "redéposent un cookie")] if revient else []
        if contacte:
            suites.append(_accord(contacte, "est encore contacté", "sont encore contactés") + ("" if revient else ", sans cookie"))
        if r.refus_teste and suites:
            phrases.append(f"Après un refus, {' et '.join(suites)}.")
    else:
        ou = f"les {len(r.pages)} pages visitées" if len(r.pages) > 1 else "la page visitée"
        phrases = [f"Aucun outil de suivi ne s'est déclenché avant l'accord du visiteur sur {ou}."]
    if r.seulement_apres:
        phrases.append(_accord(len(r.seulement_apres), "outil apparaît", "outils apparaissent")
                       + " seulement après un refus.")
    if r.retraits:
        phrases.append(f"Après un changement d'avis, {_accord(len(r.retraits), *COOKIE_REDEPOSE)}.")
    non_vus = [e for e in r.a_corriger if not e.outil.vu and not e.outil.revient and not e.outil.retrait]
    manuels = sum(e.outil.manuelle is not None for e in non_vus)
    for combien, un, plusieurs in ((manuels, "constaté manuellement", "constatés manuellement"),
                                   (len(non_vus) - manuels, *["à corriger dans votre thème"] * 2)):
        if combien:
            debut = "S'y ajoute" if combien == 1 else "S'y ajoutent"
            phrases.append(f"{debut} {_accord(combien, 'outil ' + un, 'outils ' + plusieurs)}.")
    return " ".join(phrases + ([] if n else _il_reste(r)))


def _puces(groupes, bon=lambda g: False):
    if not groupes:
        return ""
    lis = "".join(f'<li class="{"bon" if bon(g) else ""}">{COCHE if bon(g) else ""}'
                  f"<span>{html.escape(nom_court(g))}</span></li>" for g in groupes)
    return f'<ul class="puces">{lis}</ul>'


def _carte(intitule, gros, corps=""):
    return f'<li class="carte">{_p("lab", intitule)}{_p("gros", gros)}{corps}</li>'


def _liste_cartes(classe, cartes):
    return f'<ol class="etapes {classe}">\n' + "\n".join(cartes) + "\n</ol>"


def _exterieurs(n):
    return "et " + _accord(n, "service extérieur", "services extérieurs") + " à identifier" if n else ""


def _carte_bandeau(r):
    bandeau, constat = r.scan["bandeau"], r.constat
    ecarte = constat is not None and constat.section not in ("a-corriger", "a-confirmer")
    if bandeau["statut"] != "fait" or bandeau["detecte"] is None or (ecarte and not bandeau["detecte"]):
        return "Vérifié à part" if ecarte else "Non testé", _metas("La visite n'a pas pu vérifier votre bandeau.")
    if not bandeau["detecte"]:
        if any(p["statut"] == "echec" for p in visite.pages_de(r.scan)):
            return "Aucun bandeau vu sur les pages visitées", _metas(
                "Une page au moins n'a pas pu s'ouvrir : le bandeau s'y affiche peut-être.")
        return "Aucun bandeau affiché", _metas("Le visiteur ne peut ni accepter ni refuser.")
    page = bandeau["page"]
    ou = f"Il est apparu sur la page « {r.noms_pages[page]} »." if page not in (None, "accueil") else ""
    if bandeau["refus_premier_niveau"]:
        return "Le refus est proposé", DESSIN_BANDEAU + _metas("« Refuser » est visible dès le premier écran.", ou)
    if bandeau["refus_premier_niveau"] is False and not ecarte:
        return "Le refus n'est pas visible dès le premier écran (à vérifier)", _metas(ou)
    return "Un bandeau s'affiche", _metas(ou)


def _carte_refus(r):
    if not r.refus_teste:
        if r.scan["bandeau"]["detecte"] is False:
            return "Non testé", _metas("Sans bandeau, la visite n'a pas pu refuser.")
        return "Non testé", _metas("La visite n'a pas pu refuser les cookies.")
    # Un groupe d'outils par état, chacun sous sa phrase : on lit d'un coup d'œil lequel reste actif.
    etats = [
        ([g for g in r.actifs if groupe_revient(g)], *COOKIE_REDEPOSE),
        (r.seulement_apres, "outil dépose un cookie seulement après le refus",
         "outils déposent un cookie seulement après le refus"),
        ([g for g in r.actifs if groupe_contacte(g)], "outil est encore contacté, sans cookie",
         "outils sont encore contactés, sans cookie")]
    calmes = [g for g in r.actifs if not groupe_revient(g) and not groupe_contacte(g)]
    return _bilan(etats, calmes, any(e.outil.revient for e in r.a_identifier), _services_apres(r))


def _bilan(etats, calmes, service_revient, services):
    """Ce qui reste actif après un refus ou un changement d'avis, puis ce qui s'arrête."""
    blocs = [(_accord(len(groupes), un, plusieurs), _puces(groupes)) for groupes, un, plusieurs in etats if groupes]
    if blocs and calmes:
        blocs.append((_accord(len(calmes), "outil ne revient pas", "outils ne reviennent pas"), _puces(calmes, lambda g: True)))
    elif not blocs:
        identifie = " identifié" if service_revient else ""
        blocs = [(f"Aucun outil{identifie} ne revient", _puces(calmes, lambda g: True))]
    (gros, corps), *suite = blocs
    return gros, corps + "".join(_p("gros suite", t) + c for t, c in suite) + _metas(*services)


def _services_apres(r):
    """Les services à identifier sont comptés à part, mais dits : sinon l'étape rassurerait à tort."""
    revient = [e for e in r.a_identifier if e.outil.revient]
    redepose, nouveaux = sum(e.outil.vu for e in revient), sum(not e.outil.vu for e in revient)
    contacte = sum(groupe_contacte([e]) for e in r.a_identifier)
    return [_accord(n, "service à identifier " + un, "services à identifier " + plusieurs) + "."
            for n, un, plusieurs in ((redepose, "redépose un cookie", "redéposent un cookie"),
                                     (nouveaux, "dépose un cookie seulement après le refus",
                                      "déposent un cookie seulement après le refus"),
                                     (contacte, "est encore contacté, sans cookie", "sont encore contactés, sans cookie"))
            if n]


def _non_teste(r, phase):
    """La carte d'un scénario impossible, ou None s'il a eu lieu."""
    phase = r.scan["phases"][phase]
    if phase["statut"] == "fait":
        return None
    return "Non testé", _metas(catalogue.raison_scenario(phase.get("raison") or ""))


def _pages_non_vues(r, phase):
    noms = [visite.LIBELLES_PAGES[p["role"]].lower() for p in r.scan["phases"][phase]["pages_non_vues"]]
    return f"{'Page non vue' if len(noms) == 1 else 'Pages non vues'} à cette étape : {', '.join(noms)}." if noms else ""


def _carte_accord(r):
    if (carte := _non_teste(r, visite.ACCEPTATION)):
        return carte
    connus = [e for e in r.acceptes if e.categorie != "inconnu"]
    vus = {nom_court(g) for g in r.actifs}
    retenus = [g for g in _groupes(connus) if nom_court(g) not in vus]
    deja = {e.outil.cle for e in r.a_identifier if e.outil.vu}
    services = sum(e.categorie == "inconnu" and e.outil.cle not in deja for e in r.acceptes)
    normal = "C'est normal : le visiteur a donné son accord."
    if retenus:
        gros = _accord(len(retenus), "outil attendait son accord", "outils attendaient son accord")
    else:
        gros = "Aucun outil de plus" if r.actifs else "Aucun outil actif"
    plus = "et " + _accord(services, "service extérieur", "services extérieurs") + " de plus" if services else ""
    return gros, _puces(retenus, lambda g: True) + _metas(plus, normal if retenus or services else "",
                                                          _pages_non_vues(r, visite.ACCEPTATION))


def _carte_changement(r):
    if (carte := _non_teste(r, visite.RETRAIT)):
        return carte
    etats = [(r.retraits, *COOKIE_REDEPOSE),
             (r.contactes_retrait, "outil est encore contacté, sans cookie", "outils sont encore contactés, sans cookie")]
    restent = {nom_court(g) for groupes, *_ in etats for g in groupes}
    calmes = [g for g in _groupes([e for e in r.acceptes if e.categorie != "inconnu"]) if nom_court(g) not in restent]
    redeposent = {e.outil.cle for e in r.a_identifier if e.outil.retrait}
    contactes = {e.outil.cle for e in r.a_identifier + r.acceptes
                 if e.categorie == "inconnu" and e.outil.visite and e.outil.visite.contacte_retrait} - redeposent
    services = [_accord(len(cles), "service à identifier " + un, "services à identifier " + plusieurs) + "."
                for cles, un, plusieurs in ((redeposent, "redépose un cookie", "redéposent un cookie"),
                                            (contactes, "est encore contacté, sans cookie", "sont encore contactés, sans cookie"))
                if cles]
    return _bilan(etats, calmes, bool(redeposent), services + [_pages_non_vues(r, visite.RETRAIT)])


def _parcours_visite(r):
    n, pages = len(r.actifs), r.nombre_de_pages()
    identifier = sum(e.outil.vu for e in r.a_identifier)
    revoit = f"les {pages}" if len(r.pages) > 1 else "la page"
    return _liste_cartes("parcours", [
        _carte(f"1 · Un visiteur parcourt {pages}", _accord(n, "outil actif", "outils actifs") if n else "Aucun outil actif",
               _puces(r.actifs) + _metas(_exterieurs(identifier))),
        _carte("2 · Votre bandeau s'affiche", *_carte_bandeau(r)),
        _carte(f"3 · Il refuse et revoit {revoit}", *_carte_refus(r))] + ([
            _carte("4 · Il accepte", *_carte_accord(r)),
            _carte("5 · Il change d'avis", *_carte_changement(r))] if visite.scenarios_testes(r.scan) else []))


def _parcours_theme(r):
    n = len(r.a_corriger)
    attendent = [e for e in r.sections["deja-en-regle"] if e.situation in ("attend", "clic") and e.verdict != "exempte"
                 and not e.outil.annexe]
    confirmer = len(r.sections["a-confirmer"])
    absente = catalogue.VISITE_ABSENTE[r.raison]
    return _liste_cartes("parcours", [
        _carte("Dans votre thème", _accord(n, "n'attend pas", "n'attendent pas") if n else "Aucun outil sans attente",
               _puces([[e] for e in r.a_corriger]) + _metas(_exterieurs(len(r.a_identifier)))),
        _carte("Dans votre thème", _accord(len(attendent), "attend", "attendent") if attendent else "Aucun outil en attente",
               _puces([[e] for e in attendent], lambda g: True)
               + _metas("et " + _accord(confirmer, "point", "points") + " à confirmer" if confirmer else "")),
        _carte("Visite de la boutique", "Pas encore faite", _metas(absente.etape))])


def _page_par_page(r):
    cartes = []
    for p in r.scan["pages_visitees"]:
        role, corps = p["role"], ""
        if p["statut"] == "fait" or (role == visite.AJOUT and r.rempli["avant_consentement"]):
            ici = _groupes([e for e in r.vus if role in e.outil.visite.pages])
            identifier = sum(e.outil.vu and role in e.outil.visite.pages for e in r.a_identifier)
            gros = _accord(len(ici), "outil", "outils") if ici else "Aucun outil de suivi observé"
            corps = _puces(ici) + _metas(f"+ {identifier} à identifier" if identifier else "")
        elif role == visite.AJOUT:
            gros, corps = "N'a pas pu être fait", _metas(catalogue.raison_ajout(p.get("raison") or ""))
        elif p["statut"] == "sans_objet" and role in ("collection", "produit"):
            gros = f"Aucune {NOMS_PAGES[role].lower()} trouvée"
        else:
            gros = "N'a pas pu être ouverte"
        cartes.append(_carte(r.noms_pages[role], gros, corps))
    return ('<section class="par-page">\n<h2>Avant son accord, page par page</h2>\n' + _liste_cartes("pages", cartes)
            + "\n</section>")


def _examine(r):
    def ligne(fait, titre, texte):
        return f"<li>{COCHE if fait else TIRET}<div><strong>{titre}</strong><span>{typo(texte)}</span></div></li>"

    if r.scan is None:
        visite_ = ligne(False, "Visite de la boutique", catalogue.VISITE_ABSENTE[r.raison].examen)
    else:
        noms = [r.noms_pages[p].lower() for p in r.pages]
        liste = " et ".join([", ".join(noms[:-1]), noms[-1]] if len(noms) > 1 else noms)
        lieu = " depuis la France" if r.en_france else ""
        visite_ = ligne(True, "Visite de la boutique",
                        f"{liste[:1].upper()}{liste[1:]}, ouvert{'s' if len(noms) > 1 else ''} le "
                        f"{date_lettres(r.entree.date_visite)}{lieu} comme un nouveau visiteur.")
    theme = ligne(r.theme, "Code du thème", "Examiné, tel que vous me l'avez transmis." if r.theme
                  else "Non examiné : je n'ai pas votre thème.")
    incomplet = ""
    if r.theme and (n := len(r.entree.analyse["non_analyses"])):
        incomplet = "\n" + _p("incomplet", (catalogue.INCOMPLET_UN if n == 1 else catalogue.INCOMPLET_PLUSIEURS).format(n=n))
    return (f'<section class="examine">\n<h2>Ce que j\'ai examiné</h2>\n<ul class="bons">{theme}{visite_}</ul>{incomplet}\n'
            "</section>")


# ---------- fiches ----------

def _cellule(colonne, etat, precision=""):
    mot, genre = etat
    signe = {0: "<i></i>", 1: COCHE, 2: ""}[genre]
    petit = f"<small>{typo(precision)}</small>" if precision else ""
    return (f'<td data-l="{html.escape(colonne)}"><span class="e e{genre}">{signe}<span>{typo(mot)}</span></span>{petit}'
            "</td>")


def _etat_avant(o):
    if o.manuelle:
        return {"avant": ACTIF, "confirmer": ("À vérifier", 2), "attend": ("Attend l'accord", 1), "clic": CLIC}[o.situation]
    return ACTIF if o.vu else PAS_OBSERVE


def _etat_apres(o, r):
    if not r.refus_teste or o.manuelle:
        return NON_TESTE
    if o.revient:
        return REVIENT if o.vu else DEPOSE
    if not o.vu:
        return PAS_OBSERVE
    return CONTACTE if o.visite.contacte else NE_REVIENT_PAS


def _etat_retrait(o, r):
    if o.manuelle or r.scan["phases"][visite.RETRAIT]["statut"] != "fait":
        return NON_TESTE
    if o.retrait:
        return REVIENT
    if not o.visite:
        return PAS_OBSERVE
    return CONTACTE if o.visite.contacte_retrait else NE_REVIENT_PAS


def _ligne_outil(e, r, avec_refus, avec_retrait):
    o = e.outil
    a_la_main = "constaté manuellement" if o.manuelle else ""
    description = f"<small>{typo(e.description)}</small>" if e.description else ""
    cellules = []
    if r.theme:
        sans_visite = r.scan is None
        etat = ETATS_THEME[o.situation if o.manuelle and sans_visite else o.situation_theme]
        cellules.append(_cellule("Dans le thème", etat, a_la_main if sans_visite else ""))
    if r.scan is not None:
        cellules.append(_cellule("Avant l'accord", _etat_avant(o), a_la_main or (r.ou(o.visite.pages) if o.vu else "")))
        if avec_refus:
            cellules.append(_cellule("Après un refus", _etat_apres(o, r)))
        if avec_retrait:
            cellules.append(_cellule("S'il change d'avis", _etat_retrait(o, r)))
    return f'<tr><th scope="row">{_nom(e.nom)}{description}</th>{"".join(cellules)}</tr>'


def _tableau(etats, r):
    avec_refus = r.scan is not None and any(e.outil.vu or e.outil.revient for e in etats)
    # Une colonne de plus seulement si elle a quelque chose à montrer : un outil que le changement d'avis n'arrête pas.
    avec_retrait = r.scan is not None and any(
        e.outil.retrait or (e.outil.visite and e.outil.visite.contacte_retrait) for e in etats)
    titres = ["Outil"] + (["Dans le thème"] if r.theme else []) + (["Avant l'accord"] if r.scan is not None else []) + (
        ["Après un refus"] if avec_refus else []) + (["S'il change d'avis"] if avec_retrait else [])
    tetes = "".join(f'<th scope="col">{html.escape(t)}</th>' for t in titres)
    lignes = "\n".join(_ligne_outil(e, r, avec_refus, avec_retrait) for e in etats)
    notes = []
    if r.scan is not None and any(e.outil.non_vu for e in etats):
        ou = "les " + r.nombre_de_pages() + " visitées" if len(r.pages) > 1 else "la page visitée"
        notes.append(f"Présent dans votre thème, mais pas observé sur {ou}. Il peut se déclencher sur une autre page.")
    if any(e.outil.visite and e.outil.visite.ambigue and e.outil.vu for e in etats):
        notes.append("Google Tag Manager et Google Analytics 4 partagent la même balise Google : la visite ne dit pas "
                     "lequel des deux elle a vu.")
    classe = "quatre-etats" if len(titres) > 4 else "trois-etats" if r.theme and r.scan is not None else "etats"
    return f'<table class="{classe}">\n<thead><tr>{tetes}</tr></thead>\n<tbody>\n{lignes}\n</tbody>\n</table>' + _metas(*notes)


def _fiche(numero, etats, r, estimation):
    e = etats[0]
    if e.outil.constat:
        titre, detection = e.nom, f"<p>{_nom(e.nom)}</p>\n<p>{typo(e.description)}</p>"
    else:
        titre = e.nom if _a_part(e) else catalogue.CATEGORIES[e.categorie].libelle
        detection = _tableau(etats, r)
    blocs = [("Pourquoi c'est un risque", f'<p class="texte">{riche(e.pourquoi)}</p>'),
             ("Solution proposée", f'<p class="texte">{riche(e.que_faire)}</p>')]
    if estimation:
        blocs.append(("Estimation", _p("stat", estimation) + _metas("Mise en place et vérification finale.")))
    corps = "".join(f'<div>{_p("lab", f"[ {t} ]")}{c}</div>' for t, c in blocs)
    priorite = catalogue.LIBELLES_PRIORITE[e.priorite].lower()
    return (f'<article class="outil feuille">\n<header><h3>{html.escape(titre)}</h3>'
            f'<p class="lab">Point {numero:02} · Priorité {priorite}</p></header>\n{_p("lab", "[ Détection ]")}\n{detection}\n'
            f'<div class="blocs{" trois" if estimation else ""}">{corps}</div>\n</article>')


def _a_part(e):
    """Un texte personnalisé ne vaut que pour son outil : il a sa propre fiche."""
    return e.pourquoi_perso or e.que_faire_perso


def _en_fiches(etats):
    """Une fiche par famille et par priorité ; le constat du bandeau d'abord."""
    fiches = {}
    for e in etats:
        cle = (e.outil.constat is None, outils.RANG_PRIORITE[e.priorite], ORDRE_FAMILLES.index(e.categorie), _a_part(e),
               e.outil.cle if _a_part(e) else "")
        fiches.setdefault(cle, []).append(e)
    return [fiches[cle] for cle in sorted(fiches)]


def _ligne_en_regle(e, r):
    o = e.outil
    if e.verdict == "exempte":
        phrases = [catalogue.MENTION_EXEMPTE]
    elif o.constat or o.annexe:
        phrases = []
    else:
        etat = o.situation if o.manuelle else o.situation_theme
        phrases = [ETATS_THEME[etat][0] + (", constaté manuellement" if o.manuelle else "")] if etat in (
            "attend", "clic", "confirmer") else []
        if r.scan is not None and not o.manuelle and not o.visite:
            ou = f"les {r.nombre_de_pages()}" if len(r.pages) > 1 else "la page visitée"
            phrases.append(f"Pas observé avant l'accord sur {ou}")
    textes = "".join(f"<span>{typo(p)}.</span>" for p in phrases)
    if e.pourquoi_perso:
        textes += f'<span class="texte">{riche(e.pourquoi)}</span>'
    if e.que_faire_perso:
        textes += f'<span class="texte">{riche(e.que_faire)}</span>'
    return f"<li>{COCHE}<div>{_nom(e.nom)}{textes}</div></li>"


def _bandeau_en_ordre(r):
    if r.scan is None or not (r.scan["bandeau"]["detecte"] and r.scan["bandeau"]["refus_premier_niveau"]):
        return []
    lieu = "pour un visiteur en France " if r.en_france else ""
    mais = ""
    if r.refus_teste:  # un refus proposé ne suffit pas s'il n'arrête pas les outils
        outils_ = sum(groupe_revient(g) or groupe_contacte(g) for g in r.actifs) + len(r.seulement_apres)
        services = sum(e.outil.revient or groupe_contacte([e]) for e in r.a_identifier)
        if outils_:
            mais = " Mais un outil reste actif" if outils_ == 1 else " Mais des outils restent actifs"
        elif services:
            mais = (" Mais un service à identifier reste actif" if services == 1
                    else " Mais des services à identifier restent actifs")
        mais += " après un refus." if mais else ""
    if not mais and r.retraits:
        mais = (" Mais un outil redépose" if len(r.retraits) == 1 else " Mais des outils redéposent") + (
            " un cookie quand le visiteur change d'avis.")
    return [f"<li>{COCHE}<div>{_nom('Votre bandeau cookies')}<span>"
            + typo(f"Il s'affiche {lieu}et propose « Refuser » dès le premier écran.{mais}") + "</span></div></li>"]


def _ligne_annexe(e):
    fin = "Rien à faire." if e.categorie == "bandeau" else "Rien d'obligatoire."
    texte = riche(e.pourquoi) if e.pourquoi_perso else typo(e.description)
    return f'<p class="technique">{_nom(e.nom)}{typo(" :")} {texte} {fin}</p>'


def _sections(r):
    numero, estimees, res = 0, set(), []
    for cle, titre in SECTIONS:
        etats = r.sections[cle]
        if cle == "deja-en-regle":
            lignes = _bandeau_en_ordre(r) + [_ligne_en_regle(e, r) for e in etats]
            corps = '<ul class="bons">\n' + "\n".join(lignes) + "\n</ul>" if lignes else ""
        elif cle == "annexe":
            corps = "\n".join(map(_ligne_annexe, etats))
        else:
            fiches = []
            for groupe in _en_fiches(etats):
                numero, famille = numero + 1, groupe[0].categorie
                estimation = r.ann["estimations"].get(famille) if famille not in estimees else None
                estimees.add(famille)
                fiches.append(_fiche(numero, groupe, r, estimation))
            corps = "\n".join(fiches)
        res.append(f'<section class="{cle}">\n<h2>{titre}</h2>\n{corps}\n</section>' if corps else "")
    return res


# ---------- fin du rapport ----------

def etape_par_defaut(entree, ann, vue, echec):
    """Texte proposé pour « Prochaine étape », selon les sources du rapport et ce qu'il reste à faire."""
    r = Rapport(entree, ann, vue, echec)
    return catalogue.PROCHAINES_ETAPES[r.cas, r.reste]


def _prochaine_etape(r):
    texte = r.ann["rapport"].get("prochaine_etape") or catalogue.PROCHAINES_ETAPES[r.cas, r.reste]
    paragraphes = "\n".join(f"<p>{riche(l)}</p>" for l in texte.split("\n") if l.strip())
    return f'<section class="prochaine-etape">\n<h2>Prochaine étape</h2>\n{paragraphes}\n</section>'


def _limites(r):
    if r.scan is None:
        phrases = list(catalogue.LIMITES_THEME)
    else:
        phrases = [catalogue.LIMITE_PIXELS]
        if any(r.rempli.values()):  # un article a été ajouté au moins une fois : ne jamais dire le contraire
            phrases += [catalogue.LIMITE_PAGES_AJOUT] + [
                catalogue.LIMITE_AJOUT[phase] for phase in visite.PHASES if r.rempli[phase] is False]
        else:
            phrases.append(catalogue.LIMITE_PAGES)
        manquantes = [NOMS_PAGES[p["role"]].lower() for p in visite.pages_de(r.scan) if p["statut"] != "fait"]
        if manquantes:
            modele = catalogue.LIMITE_PAGE_MANQUANTE if len(manquantes) == 1 else catalogue.LIMITE_PAGES_MANQUANTES
            phrases.append(modele.format(pages=", ".join(manquantes)))
        if not r.theme:
            phrases.append(catalogue.LIMITE_SANS_THEME)
    lis = "\n".join(f"<li>{typo(p)}</li>" for p in phrases + [catalogue.LIMITE_JURIDIQUE])
    return f'<section class="limites">\n<h2>Ce que ce diagnostic ne couvre pas</h2>\n<ul>\n{lis}\n</ul>\n</section>'


def document_client(entree, ann, avertissement=None, navigation=True, vue=None, echec=None):
    """Page client complète. navigation=False pour l'export : même <main>, sans le bandeau de l'aperçu.
    `vue` : la visite, si elle est lisible ; `echec` : contenu de visite-impossible.json."""
    r = Rapport(entree, ann, vue, echec)
    rapport, textes = entree.rapport, ann["rapport"]
    boutique = nom_boutique(rapport)
    intro = ["<h1>Diagnostic cookies et traceurs</h1>", _p("resume", _resume_theme(r) if vue is None else _resume_visite(r))]
    if textes.get("conclusion"):
        intro.append(f'<p class="conclusion texte">{riche(textes["conclusion"])}</p>')
    if textes.get("realise_par"):
        intro.append(_p("realise", f"Réalisé par {textes['realise_par']}"))
    *points, annexe = _sections(r)
    corps = [
        f'<header class="tete">{charte.LOGO}<p class="lab"><span class="boutique">{html.escape(boutique)}</span><br>'
        f"{date_lettres(rapport['date'])}</p></header>",
        '<div class="intro">\n' + "\n".join(intro) + "\n</div>",
        _parcours_theme(r) if vue is None else _parcours_visite(r) + "\n" + _page_par_page(r),
        _examine(r), *points, _prochaine_etape(r), _limites(r), annexe,
        "<footer><p>Amer Web. L'analyse qui fait le point sur votre boutique.</p></footer>"]
    nav = ""
    if navigation:
        alerte = (f'\n<p class="alerte">annotations illisibles : {html.escape(avertissement)}</p>'
                  if avertissement else "")
        nav = f'<div class="ecran">\n<p>Fermez cet onglet pour revenir au rapport.</p>{alerte}\n</div>\n'
    return ('<!doctype html>\n<html lang="fr">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            "<title>Diagnostic cookies et traceurs</title>\n"
            f"<style>\n{charte.CSS}</style>\n</head>\n<body>\n{nav}<main>\n" + "\n".join(c for c in corps if c)
            + "\n</main>\n</body>\n</html>\n")
