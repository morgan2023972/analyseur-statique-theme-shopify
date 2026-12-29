"""Version client du rapport : ce qui se passe et pourquoi, jamais comment le corriger.
L'aperçu et l'export partagent le même <main> ; l'aperçu n'a aucun lien (jamais de jeton) ni JavaScript.
Sans visite, et si tout le thème a pu être lu, le document est celui de la V2.12, octet pour octet (VD4)."""
import html
import re

from . import catalogue, outils, visite

MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre",
        "décembre")
SECTIONS = (("a-corriger", "À corriger"), ("a-confirmer", "À confirmer"), ("deja-en-regle", "Déjà en règle"),
            ("annexe", "Annexe"))

CSS = """
body { font-family: Georgia, 'Times New Roman', serif; color: #1b1b1b; margin: 2rem auto; max-width: 48rem; padding: 0 1rem; line-height: 1.5; }
h1 { font-size: 1.8rem; margin-bottom: 0.2rem; }
h2 { margin-top: 2rem; border-bottom: 2px solid #1b1b1b; padding-bottom: 0.2rem; }
h3 { margin-bottom: 0.2rem; }
h4 { margin: 0.8rem 0 0.1rem; font-size: 0.95rem; }
.texte { white-space: pre-line; margin: 0.1rem 0; }
.outil { border: 1px solid #bbb; border-radius: 4px; padding: 0.6rem 1rem; margin: 0.8rem 0; break-inside: avoid; page-break-inside: avoid; }
.ecran { background: #eef3fa; border: 1px solid #9db3d3; padding: 0.4rem 1rem; margin-bottom: 1rem; font-family: sans-serif; }
.alerte { color: #8a1c1c; font-weight: bold; }
.portee { margin-top: 2rem; font-size: 0.9rem; color: #444; border-top: 1px solid #bbb; padding-top: 0.6rem; }
@media print {
  .ecran { display: none; }
  .outil { break-inside: avoid; page-break-inside: avoid; }
  body { margin: 0; }
}
"""


def riche(texte):
    """Texte échappé ; **mot** devient du gras."""
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html.escape(texte))


def date_lettres(iso):
    """« 2026-12-16T10:00:00 » -> « 16 décembre 2026 » (sans dépendre de la locale du système)."""
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", iso)
    if not m:
        return iso
    annee, mois, jour = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not 1 <= mois <= 12:
        return iso
    return f"{'1er' if jour == 1 else jour} {MOIS[mois - 1]} {annee}"


def _pages(roles, scan):
    return visite.libelle_pages(roles, scan).lower()


def _constate(o, scan):
    """Où l'outil a été constaté : le code du thème, la visite (et ses pages), ou les deux."""
    l = o.visite
    preuves = ["dans le code de votre thème"] if o.lignes else []
    if l and l.pages:
        preuves.append(f"pendant la visite ({_pages(l.pages, scan)}" + (", balise Google commune à plusieurs outils)"
                                                                       if l.ambigue else ")"))
    elif l and l.revient:
        preuves.append("pendant la visite, après un refus")
    elif o.lignes:
        return "dans le code de votre thème, sans s'être déclenché pendant la visite"
    return " et ".join(preuves)


def _article(e, scan=None):
    parties = [f"<h3>{html.escape(e.nom)}</h3>"]
    if e.description:
        parties.append(f'<p class="description">{html.escape(e.description)}</p>')
    if e.outil.manuelle:
        parties.append('<p class="manuel">Outil constaté manuellement</p>')
    elif scan is not None and not e.outil.annexe and not e.outil.constat:
        parties.append(f'<p class="constate">Constaté {html.escape(_constate(e.outil, scan))}.</p>')
    section = e.section
    if e.verdict == "exempte":
        parties.append(f'<p class="mention">{html.escape(catalogue.MENTION_EXEMPTE)}</p>')
    elif e.situation and section != "annexe":
        parties.append(f'<p class="situation">Situation : <strong>{html.escape(catalogue.SITUATIONS[e.situation])}'
                       "</strong></p>")
    if section in ("a-corriger", "a-confirmer"):
        parties.append(f'<p class="priorite">Priorité : {catalogue.LIBELLES_PRIORITE[e.priorite]}</p>')
        parties.append("<h4>Pourquoi c'est un risque</h4>")
        parties.append(f'<p class="texte">{riche(e.pourquoi)}</p>')
        parties.append("<h4>Ce qui doit changer</h4>")
        parties.append(f'<p class="texte">{riche(e.que_faire)}</p>')
    elif section == "deja-en-regle":
        if e.pourquoi_perso:
            parties.append(f'<p class="texte">{riche(e.pourquoi)}</p>')
        if e.que_faire_perso:
            parties.append("<h4>Ce qui doit changer</h4>")
            parties.append(f'<p class="texte">{riche(e.que_faire)}</p>')
    else:  # annexe
        parties.append(f'<p class="texte">{riche(e.pourquoi)}</p>')
    return '<article class="outil">\n' + "\n".join(parties) + "\n</article>"


def resume(n):
    if n == 0:
        return html.escape(catalogue.RESUME_ZERO)
    return riche((catalogue.RESUME_UN if n == 1 else catalogue.RESUME_PLUSIEURS).format(n=n))


def _accord(n, un, plusieurs):
    return (un if n == 1 else plusieurs).format(n=n)


def _compter(etats):
    """Nombre d'outils ; une balise Google commune à GTM et GA4 ne compte qu'une fois, et pas si l'un des deux est vu."""
    surs = [e for e in etats if not e.outil.visite.ambigue]
    partagee = len(surs) < len(etats) and not any(e.outil.traceur in ("GA4", "GTM") for e in surs)
    return len(surs) + partagee


def _resume_visite(etats, vue):
    """Combien d'outils se sont déclenchés avant l'accord, puis ceux que la visite n'a pas vus (thème, à la main)."""
    if vue.scan["phases"]["avant_consentement"]["statut"] != "fait":
        phrases, vus, comptes = [catalogue.RESUME_VISITE_SANS_RELEVE], [], 0
    else:
        vus = [e for e in etats if outils.concerne(e) and e.outil.visite and e.outil.visite.pages]
        comptes = _compter(vus)
        phrases = [_accord(comptes, catalogue.RESUME_VISITE_UN, catalogue.RESUME_VISITE_PLUSIEURS) if comptes
                   else catalogue.RESUME_VISITE_ZERO]
    a_corriger = [e for e in etats if e.section == "a-corriger" and not e.outil.constat]
    manuels = sum(e.outil.manuelle is not None for e in a_corriger)
    theme = sum(bool(e.outil.lignes) and e not in vus for e in a_corriger)
    partages = [e for e in vus if e.outil.visite.ambigue]
    if partages:  # la balise commune a été comptée une fois au plus : les autres lignes restent celles du thème
        comptee = comptes - sum(not e.outil.visite.ambigue for e in vus)
        theme += max(0, sum(e.section == "a-corriger" for e in partages) - comptee)
    if theme:
        phrases.append(_accord(theme, catalogue.RESTE_THEME_UN, catalogue.RESTE_THEME_PLUSIEURS))
    if manuels:
        phrases.append(_accord(manuels, catalogue.RESTE_MANUEL_UN, catalogue.RESTE_MANUEL_PLUSIEURS))
    return riche(" ".join(phrases))


def _page_par_page(etats, scan):
    if scan["phases"]["avant_consentement"]["statut"] != "fait":
        return ""
    lignes = []
    for p in scan["pages_visitees"]:
        if p["statut"] == "fait":
            n = _compter([e for e in etats if outils.concerne(e) and e.outil.visite and p["role"] in e.outil.visite.pages])
            texte = f"{n} outil{'s' if n > 1 else ''}" if n else "aucun outil"
        elif p["statut"] == "sans_objet":
            texte = "aucune trouvée"
        else:
            texte = "non visité" if p["role"] == "panier" else "non visitée"
        lignes.append(f"<li>{visite.LIBELLES_PAGES[p['role']]} : {texte}</li>")
    return '<ul class="pages">\n' + "\n".join(lignes) + "\n</ul>"


def _refus(etats, vue):
    """Le refus est-il respecté ? None si le constat du bandeau a été écarté (faux positif)."""
    constat = next((e for e in etats if e.outil.constat), None)
    if constat and constat.section == "faux":
        return None
    bandeau, apres = vue.scan["bandeau"], vue.scan["phases"]["apres_refus"]
    if apres["statut"] != "fait":
        if bandeau["statut"] == "fait" and bandeau["detecte"] is False:
            return catalogue.REFUS_AUCUN_BANDEAU
        return catalogue.REFUS_ABSENT if constat and constat.outil.constat == "sans_refus" else catalogue.REFUS_NON_TESTE
    soumis = [e for e in etats if outils.concerne(e) and e.outil.visite]
    if n := _compter([e for e in soumis if e.outil.visite.revient]):
        return _accord(n, catalogue.REFUS_IGNORE_UN, catalogue.REFUS_IGNORE_PLUSIEURS)
    if n := _compter([e for e in soumis if e.outil.visite.contacte]):
        return _accord(n, catalogue.REFUS_CONTACT_UN, catalogue.REFUS_CONTACT_PLUSIEURS)
    return catalogue.REFUS_RESPECTE


def _portee(theme, vue, echec):
    if vue is None:
        return catalogue.PORTEE + (" " + catalogue.PORTEE_SANS_VISITE[echec["raison"]] if echec else "")
    phrases = [catalogue.PORTEE_THEME_ET_VISITE if theme else catalogue.PORTEE_VISITE_SEULE, catalogue.PORTEE_PAGES]
    manquantes = [visite.LIBELLES_PAGES[p["role"]].lower() for p in vue.scan["pages_visitees"] if p["statut"] != "fait"]
    if manquantes:
        phrases.append(catalogue.PORTEE_PAGES_MANQUANTES.format(pages=", ".join(manquantes)))
    return " ".join(phrases + [catalogue.PORTEE_PIXELS, catalogue.PORTEE_JURIDIQUE])


def document_client(entree, ann, avertissement=None, navigation=True, vue=None, echec=None):
    """Page client complète. navigation=False pour l'export : même <main>, sans le bandeau de l'aperçu.
    `vue` : la visite, si elle est lisible ; `echec` : contenu de visite-impossible.json."""
    r, a = entree.rapport, entree.analyse
    scan = vue.scan if vue is not None else None
    tous = outils.etats(a, ann, vue)
    etats = [e for e in tous if e.section != "faux"]
    par_section = {cle: [e for e in etats if e.section == cle] for cle, _ in SECTIONS}
    boutique = re.sub(r"(?i)^https?://", "", r["boutique"].strip()).rstrip("/")
    corps = ["<h1>Diagnostic cookies et traceurs</h1>"]
    if ann["rapport"].get("realise_par"):
        corps.append(f'<p class="realise">Réalisé par {html.escape(ann["rapport"]["realise_par"])}</p>')
    corps.append(f'<p class="boutique">{html.escape(boutique)}</p>')
    corps.append(f'<p class="date">Analyse du {date_lettres(r["date"])}</p>')
    if vue is None:
        corps.append(f'<p class="resume">{resume(len(par_section["a-corriger"]))}</p>')
    else:
        lieu = ", vue depuis la France" if scan["region_mesuree"].startswith("FR") else ""
        corps.append(f'<p class="date-visite">Visite de la boutique du {html.escape(date_lettres(scan["date"]))}{lieu}</p>')
        corps.append(f'<p class="resume">{_resume_visite(etats, vue)}</p>')
        corps.append(_page_par_page(etats, scan))
        refus = _refus(tous, vue)
        if refus:
            corps.append(f'<p class="refus">{riche(refus)}</p>')
    if a is not None and a["non_analyses"]:
        texte = _accord(len(a["non_analyses"]), catalogue.INCOMPLET_UN, catalogue.INCOMPLET_PLUSIEURS)
        corps.append(f'<p class="incomplet">{html.escape(texte)}</p>')
    if ann["rapport"].get("conclusion"):
        corps.append(f'<p class="conclusion texte">{riche(ann["rapport"]["conclusion"])}</p>')
    for cle, titre in SECTIONS:
        if par_section[cle]:
            corps.append(f'<section class="{cle}">\n<h2>{titre}</h2>\n'
                         + "\n".join(_article(e, scan) for e in par_section[cle]) + "\n</section>")
    etape = ann["rapport"].get("prochaine_etape") or catalogue.PROCHAINE_ETAPE
    corps.append(f'<section class="prochaine-etape">\n<h2>Prochaine étape</h2>\n<p class="texte">{riche(etape)}</p>\n'
                 "</section>")
    corps.append(f'<p class="portee">{html.escape(_portee(a is not None, vue, echec))}</p>')
    nav = ""
    if navigation:
        alerte = (f'\n<p class="alerte">annotations illisibles : {html.escape(avertissement)}</p>'
                  if avertissement else "")
        nav = f'<div class="ecran">\n<p>Fermez cet onglet pour revenir au rapport.</p>{alerte}\n</div>\n'
    return ('<!doctype html>\n<html lang="fr">\n<head>\n<meta charset="utf-8">\n'
            "<title>Diagnostic cookies et traceurs</title>\n"
            f"<style>{CSS}</style>\n</head>\n<body>\n{nav}<main>\n" + "\n".join(c for c in corps if c) + "\n</main>\n</body>\n</html>\n")
