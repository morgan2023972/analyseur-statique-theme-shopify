"""Version client du rapport : ce qui se passe et pourquoi, jamais comment le corriger.
L'aperçu et l'export partagent le même <main> ; l'aperçu n'a aucun lien (jamais de jeton) ni JavaScript."""
import html
import re

from . import catalogue, outils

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


def _article(e):
    parties = [f"<h3>{html.escape(e.nom)}</h3>"]
    if e.description:
        parties.append(f'<p class="description">{html.escape(e.description)}</p>')
    if e.outil.manuelle:
        parties.append('<p class="manuel">Outil constaté manuellement</p>')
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


def document_client(entree, ann, avertissement=None, navigation=True):
    """Page client complète. navigation=False pour l'export : même <main>, sans le bandeau de l'aperçu."""
    r, a = entree.rapport, entree.analyse
    etats = [e for e in outils.etats(a, ann) if e.section != "faux"]
    par_section = {cle: [e for e in etats if e.section == cle] for cle, _ in SECTIONS}
    boutique = re.sub(r"(?i)^https?://", "", r["boutique"].strip()).rstrip("/")
    corps = ["<h1>Diagnostic cookies et traceurs</h1>"]
    if ann["rapport"].get("realise_par"):
        corps.append(f'<p class="realise">Réalisé par {html.escape(ann["rapport"]["realise_par"])}</p>')
    corps.append(f'<p class="boutique">{html.escape(boutique)}</p>')
    corps.append(f'<p class="date">Analyse du {date_lettres(r["date"])}</p>')
    corps.append(f'<p class="resume">{resume(len(par_section["a-corriger"]))}</p>')
    if ann["rapport"].get("conclusion"):
        corps.append(f'<p class="conclusion texte">{riche(ann["rapport"]["conclusion"])}</p>')
    for cle, titre in SECTIONS:
        if par_section[cle]:
            corps.append(f'<section class="{cle}">\n<h2>{titre}</h2>\n'
                         + "\n".join(_article(e) for e in par_section[cle]) + "\n</section>")
    etape = ann["rapport"].get("prochaine_etape") or catalogue.PROCHAINE_ETAPE
    corps.append(f'<section class="prochaine-etape">\n<h2>Prochaine étape</h2>\n<p class="texte">{riche(etape)}</p>\n'
                 "</section>")
    corps.append(f'<p class="portee">{html.escape(catalogue.PORTEE)}</p>')
    nav = ""
    if navigation:
        alerte = (f'\n<p class="alerte">annotations illisibles : {html.escape(avertissement)}</p>'
                  if avertissement else "")
        nav = f'<div class="ecran">\n<p>Fermez cet onglet pour revenir au rapport.</p>{alerte}\n</div>\n'
    return ('<!doctype html>\n<html lang="fr">\n<head>\n<meta charset="utf-8">\n'
            "<title>Diagnostic cookies et traceurs</title>\n"
            f"<style>{CSS}</style>\n</head>\n<body>\n{nav}<main>\n" + "\n".join(corps) + "\n</main>\n</body>\n</html>\n")
