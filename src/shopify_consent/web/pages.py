"""Pages HTML : produites par le code (aucun fichier statique), tout texte venu des données est échappé,
aucun JavaScript, aucune ressource externe, les URL de traceurs ne sont jamais des liens."""
import html
from urllib.parse import quote

from .. import cli
from ..settings import apps_cmp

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
        f'<label for="chemin">Dossier du thème (chemin)</label>\n'
        f'<input type="text" id="chemin" name="chemin" value="{e(v.get("chemin", ""))}">\n'
        '<label for="zip">ou fichier zip du thème</label>\n'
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
    parties = ["<h1>Rapports</h1>"]
    if not groupes:
        parties.append("<p>Aucun rapport pour l'instant.</p>")
    for client in sorted(groupes, key=lambda c: (c.casefold(), c)):
        lignes = sorted(groupes[client], key=lambda en: ((en.rapport or {}).get("date", ""), en.nom), reverse=True)
        parties.append(f'<h2 class="client">{e(client)}</h2>')
        parties.append('<table class="rapports">\n<thead><tr><th>Boutique</th><th>Date</th><th>Code de sortie</th>'
                       '<th>Trouvailles (code 1)</th></tr></thead>\n<tbody>')
        for en in lignes:
            lien = url_rapport(en.client_dir, en.nom, jeton)
            if en.rapport is None:
                parties.append(f'<tr class="rapport"><td class="boutique"><a href="{e(lien)}">{e(en.nom)}</a></td>'
                               f'<td class="illisible">illisible : {e(en.raison)}</td></tr>')
                continue
            compte = sum(cli.compte_json(t) for t in en.analyse["trouvailles"])
            parties.append(
                f'<tr class="rapport"><td class="boutique"><a href="{e(lien)}">{e(en.rapport["boutique"])}</a></td>'
                f'<td class="date">{e(_date(en.rapport))}</td><td class="code">{en.analyse["code_sortie"]}</td>'
                f'<td class="compte">{compte}</td></tr>')
        parties.append("</tbody>\n</table>")
    return squelette("Rapports", "\n".join(parties), jeton)


def _liste(classe, titre, items):
    if not items:
        return ""
    lis = "\n".join(f"<li>{e(i)}</li>" for i in items)
    return f'<h2>{e(titre)}</h2>\n<ul class="{classe}">\n{lis}\n</ul>'


def rapport(en, jeton):
    if en.rapport is None:
        corps = (f"<h1>Rapport illisible</h1>\n<p>{e(en.client_dir)} / {e(en.nom)}</p>\n"
                 f'<p class="illisible">illisible : {e(en.raison)}</p>')
        return squelette("Rapport illisible", corps, jeton)
    r, a = en.rapport, en.analyse
    source = r["sources"][0].get("theme", "") if r["sources"] else ""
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
    return squelette("Rapport", "\n".join(p for p in parties if p), jeton)
