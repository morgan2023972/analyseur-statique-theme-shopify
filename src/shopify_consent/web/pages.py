"""Pages HTML : produites par le code (aucun fichier statique), tout texte venu des données est échappé,
aucun JavaScript, aucune ressource externe, les URL de traceurs ne sont jamais des liens."""
import html
from urllib.parse import quote

from .. import cli
from ..settings import apps_cmp
from . import catalogue, fiches, outils, rendu_fiche

CSS = """
body { font-family: system-ui, sans-serif; margin: 2rem auto; max-width: 70rem; padding: 0 1rem; color: #1b1b1b; }
nav a { margin-right: 1.2rem; }
table { border-collapse: collapse; width: 100%; margin: 0.5rem 0 1.5rem; }
th, td { border: 1px solid #bbb; padding: 0.3rem 0.6rem; text-align: left; vertical-align: top; }
th { background: #eee; }
td.url { word-break: break-all; font-family: ui-monospace, monospace; }
.bandeau { background: #fff3cd; border: 1px solid #e0b100; padding: 0.6rem 1rem; font-weight: bold; }
.erreur, .illisible { color: #8a1c1c; }
label { display: block; margin: 0.8rem 0 0.2rem; font-weight: bold; }
input[type=text] { width: 100%; max-width: 40rem; padding: 0.3rem; }
button { margin-top: 1rem; padding: 0.4rem 1.2rem; }
textarea { width: 100%; max-width: 40rem; min-height: 3.5rem; }
select { padding: 0.2rem; }
.outil { border: 1px solid #bbb; border-radius: 4px; padding: 0.4rem 1rem 0.8rem; margin: 1rem 0; }
.outil.barre h3 { text-decoration: line-through; color: #777; }
.aide { color: #555; font-size: 0.9rem; }
.alerte { color: #8a1c1c; font-weight: bold; }
.fiches { margin: 0.2rem 0; }
.revue-a-faire { color: #8a1c1c; font-weight: bold; }
.a-verifier { background: #fff3cd; padding: 0 0.2rem; }
.fiche pre { background: #f4f4f4; padding: 0.6rem; overflow-x: auto; }
.fiche code { font-family: ui-monospace, monospace; background: #f4f4f4; }
"""


def e(valeur):
    return html.escape(str(valeur))


def squelette(titre, corps, jeton):
    j = quote(jeton, safe="")
    return (f'<!doctype html>\n<html lang="fr">\n<head>\n<meta charset="utf-8">\n<title>{e(titre)}</title>\n'
            f'<style>{CSS}</style>\n</head>\n<body>\n'
            f'<nav><a href="/?jeton={j}">Rapports</a><a href="/nouveau?jeton={j}">Nouvelle analyse</a></nav>\n'
            f'{corps}\n</body>\n</html>\n')


def url_rapport(client_dir, nom, jeton):
    return f"/rapport/{quote(client_dir, safe='')}/{quote(nom, safe='')}?jeton={quote(jeton, safe='')}"


def message(titre, texte, jeton):
    return squelette(titre, f"<h1>{e(titre)}</h1>\n<p class=\"erreur\">{e(texte)}</p>", jeton)


def formulaire(jeton, erreur=None, valeurs=None):
    v = valeurs or {}
    avertissement = f'<p class="erreur">{e(erreur)}</p>\n' if erreur else ""
    corps = (
        "<h1>Nouvelle analyse</h1>\n" + avertissement +
        f'<form method="post" action="/analyser?jeton={quote(jeton, safe="")}" enctype="multipart/form-data">\n'
        f'<label for="client">Client</label>\n<input type="text" id="client" name="client" value="{e(v.get("client", ""))}">\n'
        f'<label for="boutique">Boutique (nom ou URL)</label>\n'
        f'<input type="text" id="boutique" name="boutique" value="{e(v.get("boutique", ""))}">\n'
        '<p class="aide">Choisissez une seule source : un dossier OU un fichier zip. Le dossier à donner est celui qui '
        'contient layout, sections et snippets.</p>\n'
        f'<label for="chemin">Chemin d\'un dossier de thème (à coller depuis l\'Explorateur)</label>\n'
        f'<input type="text" id="chemin" name="chemin" value="{e(v.get("chemin", ""))}">\n'
        '<label for="zip">ou fichier zip du thème (bouton)</label>\n'
        '<input type="file" id="zip" name="zip" accept=".zip">\n'
        '<button type="submit">Analyser</button>\n</form>')
    return squelette("Nouvelle analyse", corps, jeton)


def _date(rapport):
    return rapport["date"].replace("T", " ")


def accueil(entrees, jeton):
    groupes = {}
    for en in entrees:
        client = en.rapport["client"] if en.rapport else en.client_dir
        groupes.setdefault(client, []).append(en)
    parties = ["<h1>Rapports</h1>",
               f'<p class="lien-fiches"><a href="/fiches?jeton={quote(jeton, safe="")}">Fiches de correction</a></p>']
    if not groupes:
        parties.append("<p>Aucun rapport pour l'instant.</p>")
    for client in sorted(groupes, key=lambda c: (c.casefold(), c)):
        lignes = sorted(groupes[client], key=lambda en: ((en.rapport or {}).get("date", ""), en.nom), reverse=True)
        parties.append(f'<h2 class="client">{e(client)}</h2>')
        parties.append('<table class="rapports">\n<thead><tr><th>Boutique</th><th>Date</th><th>Code de sortie</th>'
                       '<th>Trouvailles (code 1)</th><th>Sources</th></tr></thead>\n<tbody>')
        for en in lignes:
            lien = url_rapport(en.client_dir, en.nom, jeton)
            if en.rapport is None:
                parties.append(f'<tr class="rapport"><td class="boutique"><a href="{e(lien)}">{e(en.nom)}</a></td>'
                               f'<td class="illisible">illisible : {e(en.raison)}</td></tr>')
                continue
            compte = sum(cli.compte_json(t) for t in en.analyse["trouvailles"]) if en.analyse is not None else "—"
            parties.append(
                f'<tr class="rapport"><td class="boutique"><a href="{e(lien)}">{e(en.rapport["boutique"])}</a></td>'
                f'<td class="date">{e(_date(en.rapport))}</td><td class="code">{en.code}</td>'
                f'<td class="compte">{compte}</td><td class="sources">{e(_sources(en))}</td></tr>')
        parties.append("</tbody>\n</table>")
    return squelette("Rapports", "\n".join(parties), jeton)


def _sources(en):
    """« thème, boutique » : les sources présentes, puis les types non pris en charge (triés)."""
    noms = (["thème"] if en.statique else []) + (["boutique"] if en.dynamique else []) + en.inconnues
    return ", ".join(noms)


def _visite(en):
    """Bloc « Visite de la boutique » (source dynamique) puis une ligne par source de type non pris en charge."""
    parties = []
    d = en.dynamique
    if d is not None:
        pays = d["pays"] or "non déclaré"
        parties.append(
            '<section class="visite-boutique">\n<h2>Visite de la boutique</h2>\n'
            f'<p class="visite-url">URL : {e(d["url"])}</p>\n<p class="visite-pays">Pays déclaré : {e(pays)}</p>\n'
            f'<p class="visite-version">Version de l\'outil : {e(d["version_outil"])}</p>\n'
            f'<p class="visite-code">Code de la source : {d["code_sortie"]}</p>\n'
            f'<p class="code-global">Code global du rapport : {en.code}</p>\n'
            '<p class="aide">Affichage détaillé prévu en V4.</p>\n</section>')
    parties.extend(f'<p class="source-inconnue">source non prise en charge : {e(t)}</p>' for t in en.inconnues)
    return parties


def _liste(classe, titre, items):
    if not items:
        return ""
    lis = "\n".join(f"<li>{e(i)}</li>" for i in items)
    return f'<h2>{e(titre)}</h2>\n<ul class="{classe}">\n{lis}\n</ul>'


def rapport(en, jeton, ann=None, raison_ann=None, exports=(), etat_fiches=None, aujourdhui=None):
    if en.rapport is None:
        corps = (f"<h1>Rapport illisible</h1>\n<p>{e(en.client_dir)} / {e(en.nom)}</p>\n"
                 f'<p class="illisible">illisible : {e(en.raison)}</p>')
        return squelette("Rapport illisible", corps, jeton)
    r, a = en.rapport, en.analyse
    if a is None:  # rapport sans source statique (V2.12) : en-tête et visite, rien à annoter avant la V4
        parties = ["<h1>Rapport</h1>",
                   f"<dl>\n<dt>Client</dt><dd>{e(r['client'])}</dd>\n<dt>Boutique</dt><dd>{e(r['boutique'])}</dd>\n"
                   f"<dt>Date</dt><dd>{e(_date(r))}</dd>\n<dt>Code de sortie</dt><dd>{en.code}</dd>\n</dl>"]
        parties.extend(_visite(en))
        return squelette("Rapport", "\n".join(parties), jeton)
    source = en.statique["theme"]
    parties = [
        "<h1>Rapport</h1>",
        f"<dl>\n<dt>Client</dt><dd>{e(r['client'])}</dd>\n<dt>Boutique</dt><dd>{e(r['boutique'])}</dd>\n"
        f"<dt>Date</dt><dd>{e(_date(r))}</dd>\n<dt>Thème analysé</dt><dd>{e(source)}</dd>\n"
        f"<dt>Code de sortie</dt><dd>{a['code_sortie']}</dd>\n</dl>"]
    if a["code_sortie"] == 2:
        parties.append('<p class="bandeau">Analyse incomplète (code 2)</p>')
    if a["trouvailles"]:
        cmp_ = ", ".join(apps_cmp(a["apps_actives"]))
        lignes = "\n".join(
            f'<tr><td>{e(t["fichier"])}</td><td>{t["ligne"]}</td><td>{e(t["traceur"])}</td>'
            f'<td class="url">{e(t["url_ou_signature"])}</td><td>{e(cli.libelle(t, cmp_))}</td></tr>'
            for t in a["trouvailles"])
        parties.append('<table class="trouvailles">\n<thead><tr><th>Fichier</th><th>Ligne</th><th>Traceur</th>'
                       '<th>URL ou signature</th><th>Statut</th></tr></thead>\n<tbody>\n' + lignes
                       + "\n</tbody>\n</table>")
    else:
        parties.append("<p>Aucune trouvaille.</p>")
    parties.append(_liste("apps-actives", "Apps actives (non analysées)", a["apps_actives"]))
    parties.append(_liste("apps-blocs", "Apps en bloc (non analysées)", a["apps_blocs"]))
    parties.append(_liste("non-analyses", "Non analysés",
                          [f"{u['fichier']} : {u['raison']}" for u in a["non_analyses"]]))
    parties.append(f'<p class="resume">{e(cli.ligne_resume(a))}</p>')
    parties.extend(_visite(en))
    if ann is not None:
        parties.append(_annotations(en, a, jeton, ann, raison_ann, exports, etat_fiches, aujourdhui))
    return squelette("Rapport", "\n".join(p for p in parties if p), jeton)


def _options(valeurs, libelles, courant):
    return "".join(f'<option value="{e(v)}"{" selected" if v == courant else ""}>{e(libelles.get(v, v))}</option>'
                   for v in valeurs)


def _base(en, jeton, action):
    return (f"/rapport/{quote(en.client_dir, safe='')}/{quote(en.nom, safe='')}/{action}"
            f"?jeton={quote(jeton, safe='')}")


def _formulaire_outil(en, jeton, et):
    o = et.outil
    return (
        f'<form method="post" action="{e(_base(en, jeton, "annoter"))}">\n'
        f'<input type="hidden" name="cible" value="{e(o.cle)}">\n'
        f'<label>Verdict <select name="verdict">{_options(catalogue.VERDICTS, catalogue.LIBELLES_VERDICT, et.verdict)}'
        "</select></label>\n"
        f'<label>Priorité <select name="priorite">{_options(catalogue.PRIORITES, catalogue.LIBELLES_PRIORITE, et.priorite)}'
        "</select></label>\n"
        f'<label>Nom affiché <input type="text" name="nom" value="{e(et.nom)}"></label>\n'
        f'<label>Pourquoi c\'est un risque (texte client)<textarea name="pourquoi">{e(et.pourquoi)}</textarea></label>\n'
        f'<label>Ce qui doit changer (texte client)<textarea name="que_faire">{e(et.que_faire)}</textarea></label>\n'
        f'<label>Note interne (jamais montrée au client)<textarea name="note_interne">{e(et.note_interne)}'
        "</textarea></label>\n"
        '<button type="submit">Enregistrer</button>\n</form>')


def _url_fiche(ident, jeton):
    return f"/fiche/{quote(ident, safe='')}?jeton={quote(jeton, safe='')}"


def _revue(f, aujourdhui):
    return f"revue {f.revue.isoformat()}" + (" · revue à faire" if aujourdhui and fiches.a_revoir(f, aujourdhui) else "")


def _ligne_fiches(jeton, et, etat_fiches, aujourdhui):
    """Vue technique seulement : les fiches liées à l'outil (jamais dans la version client ni dans l'export)."""
    if etat_fiches is None or not etat_fiches.existe:
        return ""
    liees, introuvable = fiches.liees(etat_fiches, et.outil)
    if introuvable:
        return f'<p class="fiches">Fiche introuvable : {e(introuvable)}</p>\n'
    if liees:
        liens = ", ".join(f'<a href="{e(_url_fiche(f.id, jeton))}">{e(f.titre)} ({e(_revue(f, aujourdhui))})</a>'
                          for f in liees)
        return f'<p class="fiches">Fiches : {liens}</p>\n'
    return "" if et.outil.annexe else '<p class="fiches">Aucune fiche pour cet outil</p>\n'


def _etat_fiches(etat_fiches):
    """Ligne(s) d'état du dossier des fiches en tête de la vue technique : absent, illisible, fiches illisibles."""
    if etat_fiches is None:
        return []
    if not etat_fiches.existe:
        return [f'<p class="fiches-etat">Aucun dossier de fiches ({e(etat_fiches.dossier)})</p>']
    if etat_fiches.erreur:
        return [f'<p class="illisible">Dossier de fiches illisible ({e(etat_fiches.dossier)}) : '
                f'{e(etat_fiches.erreur)}</p>']
    return [f'<p class="illisible">Fiche illisible : {e(i.nom_fichier)} : {e(i.raison)}</p>'
            for i in etat_fiches.illisibles]


def _bloc_outil(en, jeton, et, etat_fiches=None, aujourdhui=None):
    o = et.outil
    classe = "outil barre" if et.section == "faux" else "outil"
    situation = catalogue.SITUATIONS.get(et.situation, "Annexe")
    if o.manuelle:
        meta = f"Outil ajouté à la main · {situation}"
    else:
        meta = f"{situation} · {len(o.lignes)} ligne(s) · {o.traceur}"
    suppression = (f'<form method="post" action="{e(_base(en, jeton, "supprimer"))}">'
                   f'<input type="hidden" name="id" value="{e(o.cle)}"><button type="submit">Supprimer cet outil</button>'
                   "</form>\n") if o.manuelle else ""
    return (f'<section class="{classe}" data-cle="{e(o.cle)}">\n<h3>{e(et.nom)}</h3>\n'
            f'<p class="meta">{e(meta)} · verdict : {e(et.verdict)}</p>\n'
            + _ligne_fiches(jeton, et, etat_fiches, aujourdhui)
            + _formulaire_outil(en, jeton, et) + suppression + "</section>")


def _annotations(en, analyse, jeton, ann, raison_ann, exports, etat_fiches=None, aujourdhui=None):
    base = f"/rapport/{quote(en.client_dir, safe='')}/{quote(en.nom, safe='')}"
    parties = ["<h2>Outils et version client</h2>",
               f'<p><a href="{e(base)}/client" target="_blank" rel="noopener">Ouvrir la version client '
               "(nouvel onglet)</a></p>"]
    parties.extend(_etat_fiches(etat_fiches))
    if raison_ann:
        parties.append(f'<p class="alerte">annotations illisibles : {e(raison_ann)}</p>\n'
                       "<p>Les annotations et l'export sont désactivés tant que le fichier annotations.json n'est pas "
                       "réparé ou supprimé.</p>")
        return "\n".join(parties)
    for et in outils.etats(analyse, ann):
        parties.append(_bloc_outil(en, jeton, et, etat_fiches, aujourdhui))
    r = ann["rapport"]
    parties.append(
        "<h2>Rapport client</h2>\n"
        f'<form method="post" action="{e(_base(en, jeton, "annoter"))}">\n<input type="hidden" name="cible" value="rapport">\n'
        f'<label>Réalisé par <input type="text" name="realise_par" value="{e(r.get("realise_par", ""))}"></label>\n'
        f'<label>Conclusion (affichée sous le résumé)<textarea name="conclusion">{e(r.get("conclusion", ""))}</textarea></label>\n'
        f'<label>Prochaine étape<textarea name="prochaine_etape">'
        f'{e(r.get("prochaine_etape") or catalogue.PROCHAINE_ETAPE)}</textarea></label>\n'
        '<button type="submit">Enregistrer</button>\n</form>')
    categories = {c: catalogue.CATEGORIES[c].libelle for c in catalogue.CATEGORIES_MANUELLES}
    choix_fiche = ""
    if etat_fiches is not None and etat_fiches.existe:
        options = "".join(f'<option value="{e(f.id)}">{e(f.titre)}</option>'
                          for f in sorted(etat_fiches.fiches, key=lambda f: (f.titre.casefold(), f.id)))
        choix_fiche = (f'<label>Fiche (facultative) <select name="fiche"><option value="" selected>(aucune)</option>'
                       f"{options}</select></label>\n")
    parties.append(
        "<h2>Ajouter un outil constaté</h2>\n"
        f'<form method="post" action="{e(_base(en, jeton, "ajouter"))}">\n'
        '<label>Nom affiché <input type="text" name="nom" value=""></label>\n'
        f'<label>Catégorie <select name="categorie">{_options(catalogue.CATEGORIES_MANUELLES, categories, "publicite")}'
        "</select></label>\n"
        f'<label>Situation <select name="situation">{_options(tuple(catalogue.SITUATIONS), catalogue.SITUATIONS, "avant")}'
        "</select></label>\n"
        + choix_fiche +
        '<label>Pourquoi (vide : texte de la catégorie)<textarea name="pourquoi"></textarea></label>\n'
        '<label>Ce qui doit changer (vide : texte de la catégorie)<textarea name="que_faire"></textarea></label>\n'
        '<label>Note interne<textarea name="note_interne"></textarea></label>\n'
        '<button type="submit">Ajouter</button>\n</form>')
    liens = "\n".join(f'<li><a href="{e(base)}/export/{quote(n, safe="")}">{e(n)}</a></li>' for n in exports)
    parties.append(
        "<h2>Exports</h2>\n"
        f'<form method="post" action="{e(_base(en, jeton, "exporter"))}"><button type="submit">'
        "Enregistrer la version client</button></form>\n"
        + (f'<ul class="exports">\n{liens}\n</ul>' if liens else "<p>Aucun export pour l'instant.</p>"))
    return "\n".join(parties)


# ---------- fiches de correction (vue technique seulement) ----------

def _liste_texte(valeurs):
    return ", ".join(valeurs) if valeurs else "—"


def fiche(f, jeton, aujourdhui):
    a_faire = ('<p class="revue-a-faire">revue à faire</p>\n' if fiches.a_revoir(f, aujourdhui) else "")
    corps = (f"<h1>{e(f.titre)}</h1>\n<p class=\"revue\">Revue : {e(f.revue.isoformat())}</p>\n{a_faire}"
             f"<p>S'applique à : {e(_liste_texte(f.s_applique_a))}</p>\n<p>Hôtes : {e(_liste_texte(f.hotes))}</p>\n"
             '<p class="aide">Fiche interne : jamais montrée au client.</p>\n'
             f'<div class="fiche">\n{rendu_fiche.rendu(f.corps)}\n</div>')
    return squelette(f.titre, corps, jeton)


def liste_fiches(etat, jeton, aujourdhui):
    parties = ["<h1>Fiches de correction</h1>"]
    if not etat.existe:
        parties.append(f"<p>Aucun dossier de fiches ({e(etat.dossier)})</p>")
        return squelette("Fiches de correction", "\n".join(parties), jeton)
    if etat.erreur:
        parties.append(f'<p class="illisible">Dossier de fiches illisible ({e(etat.dossier)}) : {e(etat.erreur)}</p>')
    elif not etat.fiches and not etat.illisibles:
        parties.append("<p>Aucune fiche pour l'instant.</p>")
    if etat.fiches:
        lignes = "\n".join(
            f'<tr class="fiche-ligne"><td><a href="{e(_url_fiche(f.id, jeton))}">{e(f.titre)}</a></td>'
            f"<td>{e(_revue(f, aujourdhui))}</td><td>{e(_liste_texte(f.s_applique_a))}</td>"
            f"<td>{e(_liste_texte(f.hotes))}</td></tr>" for f in etat.fiches)
        parties.append('<table class="fiches">\n<thead><tr><th>Titre</th><th>Revue</th><th>Traceurs</th><th>Hôtes</th>'
                       f"</tr></thead>\n<tbody>\n{lignes}\n</tbody>\n</table>")
    parties.extend(f'<p class="illisible">Fiche illisible : {e(i.nom_fichier)} : {e(i.raison)}</p>'
                   for i in etat.illisibles)
    return squelette("Fiches de correction", "\n".join(parties), jeton)
