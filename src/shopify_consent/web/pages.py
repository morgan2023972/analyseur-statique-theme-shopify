"""Pages HTML : produites par le code (aucun fichier statique), tout texte venu des données est échappé,
aucun JavaScript, aucune ressource externe, les URL de traceurs ne sont jamais des liens."""
import html
from urllib.parse import quote

from .. import cli
from ..settings import apps_cmp
from . import annotations, catalogue, client, fiches, outils, rendu_fiche, stockage, visite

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


def squelette(titre, corps, jeton, recharger=None):
    j = quote(jeton, safe="")
    entete = f'<meta http-equiv="refresh" content="{recharger}">\n' if recharger else ""
    return (f'<!doctype html>\n<html lang="fr">\n<head>\n<meta charset="utf-8">\n{entete}<title>{e(titre)}</title>\n'
            f'<style>{CSS}</style>\n</head>\n<body>\n'
            f'<nav><a href="/?jeton={j}">Rapports</a><a href="/nouveau?jeton={j}">Nouveau diagnostic</a></nav>\n'
            f'{corps}\n</body>\n</html>\n')


def url_rapport(client_dir, nom, jeton):
    return f"/rapport/{quote(client_dir, safe='')}/{quote(nom, safe='')}?jeton={quote(jeton, safe='')}"


def url_diagnostic(jeton):
    return f"/diagnostic?jeton={quote(jeton, safe='')}"


def url_video(client_dir, nom, jeton):
    return _base_dossier(client_dir, nom, jeton, "video")


def message(titre, texte, jeton):
    return squelette(titre, f"<h1>{e(titre)}</h1>\n<p class=\"erreur\">{e(texte)}</p>", jeton)


CONFIRMER = ('<label class="case"><input type="checkbox" name="confirmer" value="oui"> C\'est bien la même boutique (à '
             "cocher seulement si l'import a été refusé pour cette raison)</label>\n")
AIDE_ADRESSE = ("La visite part de ce PC et dure environ 4 min (4 pages et un ajout au panier). Elle n'aboutit que si la boutique vous voit "
                "depuis la France ; sinon, faites la visite depuis le serveur en France et importez-la.")
AIDE_IMPORT = "Le fichier direct.json (ou scan.json) écrit par le scanner sur le serveur en France."


def formulaire(jeton, erreur=None, valeurs=None):
    v = valeurs or {}
    avertissement = f'<p class="erreur">{e(erreur)}</p>\n' if erreur else ""
    corps = (
        "<h1>Nouveau diagnostic</h1>\n" + avertissement +
        f'<form method="post" action="/analyser?jeton={quote(jeton, safe="")}" enctype="multipart/form-data">\n'
        f'<label for="client">Client</label>\n<input type="text" id="client" name="client" value="{e(v.get("client", ""))}">\n'
        f'<label for="boutique">Boutique (nom ou URL)</label>\n'
        f'<input type="text" id="boutique" name="boutique" value="{e(v.get("boutique", ""))}">\n'
        '<p class="aide">Donnez le thème, la visite, ou les deux. Pour un prospect dont vous n\'avez pas les fichiers, la '
        "visite suffit.</p>\n"
        "<h2>Thème</h2>\n"
        '<p class="aide">Choisissez une seule source : un dossier OU un fichier zip. Le dossier à donner est celui qui '
        'contient layout, sections et snippets.</p>\n'
        f'<label for="chemin">Chemin d\'un dossier de thème (à coller depuis l\'Explorateur)</label>\n'
        f'<input type="text" id="chemin" name="chemin" value="{e(v.get("chemin", ""))}">\n'
        '<label for="zip">ou fichier zip du thème (bouton)</label>\n'
        '<input type="file" id="zip" name="zip" accept=".zip">\n'
        "<h2>Visite de la boutique</h2>\n"
        f'<label for="visite">Importer une visite déjà faite (bouton)</label>\n<p class="aide">{e(AIDE_IMPORT)}</p>\n'
        '<input type="file" id="visite" name="visite" accept=".json">\n' + CONFIRMER +
        f'<label for="adresse">ou adresse de la boutique, pour lancer la visite d\'ici</label>\n'
        f'<p class="aide">{e(AIDE_ADRESSE)}</p>\n'
        f'<input type="text" id="adresse" name="adresse" value="{e(v.get("adresse", ""))}">\n'
        '<button type="submit">Lancer le diagnostic</button>\n</form>')
    return squelette("Nouveau diagnostic", corps, jeton)


# ---------- visite : en cours, impossible, à ajouter ----------

def diagnostic_en_cours(v, jeton):
    corps = (f"<h1>Diagnostic en cours</h1>\n<p>Visite de {e(v.adresse)} pour {e(v.client)} ({e(v.boutique)}), commencée à "
             f"{e(v.debut.strftime('%H:%M'))}.</p>\n"
             "<p>La visite de 4 pages dure environ 4 min. Cette page se recharge seule et passe au rapport à la fin ; "
             "laissez l'interface ouverte.</p>"
             + ("\n<p>Le thème est déjà analysé et rangé.</p>" if v.dossier is not None else ""))
    return squelette("Diagnostic en cours", corps, jeton, recharger=5)


def video_du_rapport(v, client_dir, nom, dossier_voix, jeton):
    """Fabrication de la vidéo : en cours (la page se recharge seule), prête, ou impossible."""
    retour = f'<p><a href="{e(url_rapport(client_dir, nom, jeton))}">Revenir au rapport</a></p>'
    if v.en_cours:
        return squelette("Vidéo en cours", "<h1>Vidéo en cours</h1>\n<p>La fabrication dure une minute environ, et jusqu'à dix "
                         "minutes sur un ordinateur lent : pour l'accélérer, fermez les autres applications. Cette page se "
                         "recharge seule ; laissez l'interface ouverte.</p>", jeton, recharger=3)
    relancer = (f'<form method="post" action="{e(_base_dossier(client_dir, nom, jeton, "video"))}">'
                '<button type="submit">Recréer la vidéo</button></form>')
    if v.fichier is None:
        return squelette("Vidéo impossible", f'<h1>Vidéo impossible</h1>\n<p class="erreur">{e(v.message)}</p>\n{relancer}\n'
                         f"{retour}", jeton)
    lien = _base_dossier(client_dir, nom, jeton, f"export/{quote(v.fichier.name, safe='')}")
    parties = ["<h1>Vidéo prête</h1>", f'<p><a href="{e(lien)}" target="_blank" rel="noopener">Regarder la vidéo</a></p>',
               f"<p>Fichier à envoyer au client : {e(v.fichier)}</p>"]
    if v.sans_voix:
        parties.append('<p class="bandeau">Vidéo faite sans la voix, avec les sous-titres seuls : le dossier '
                       f"{e(dossier_voix)} n'existe pas.</p>")
    parties += [f'<p class="bandeau">{e(a)}</p>' for a in v.avertissements]
    return squelette("Vidéo prête", "\n".join(parties + [relancer, retour]), jeton)


def _bloc_echec(echec):
    return ('<section class="visite-impossible">\n<h2>Visite impossible</h2>\n'
            f'<p class="bandeau">{e(visite.phrase_echec(echec))}</p>\n'
            f'<p>Adresse : {e(echec["adresse"])} · Date : {e(echec["date"].replace("T", " "))}</p>\n'
            f'<p>Message du scanner : {e(echec["message"])}</p>\n</section>')


def diagnostic_sans_visite(v, jeton):
    """La visite est finie et aucun rapport ne la raconte : prospect sans visite, ou panne du scanner sur ce poste."""
    parties = ["<h1>Diagnostic sans visite</h1>"]
    parties.append(_bloc_echec(v.echec) if v.echec else f'<p class="erreur">{e(v.message)}</p>')
    if v.dossier is not None:
        parties.append("<p>Le rapport du thème est gardé : "
                       f'<a href="{e(url_rapport(v.dossier.parent.name, v.dossier.name, jeton))}">ouvrir le rapport</a>.</p>')
        action = _base_dossier(v.dossier.parent.name, v.dossier.name, jeton, "visiter")
        champs, type_ = "", ""
    else:
        parties.append("<p>Aucun rapport n'a été créé.</p>")
        action = f"/analyser?jeton={quote(jeton, safe='')}"
        champs = (f'<input type="hidden" name="client" value="{e(v.client)}">\n'
                  f'<input type="hidden" name="boutique" value="{e(v.boutique)}">\n')
        type_ = ' enctype="multipart/form-data"'
    parties.append(f'<form method="post" action="{e(action)}"{type_}>\n{champs}'
                   f'<input type="hidden" name="adresse" value="{e(v.adresse)}">\n'
                   '<button type="submit">Relancer la visite</button>\n</form>')
    return squelette("Diagnostic sans visite", "\n".join(parties), jeton)


def visite_du_rapport(en, jeton, echec=(None, None), erreur=None, adresse=None):
    """Lancer ou importer la visite d'un rapport qui n'en a pas."""
    parties = ["<h1>Visite de la boutique</h1>",
               f'<p>Rapport : <a href="{e(url_rapport(en.client_dir, en.nom, jeton))}">{e(en.rapport["client"])}, '
               f'{e(en.rapport["boutique"])}</a></p>']
    if erreur:
        parties.append(f'<p class="erreur">{e(erreur)}</p>')
    if en.dynamique is not None:
        parties.append(f"<p>{e(stockage.DEJA_UNE_VISITE)}.</p>")
        return squelette("Visite de la boutique", "\n".join(parties), jeton)
    parties.extend(_visite_impossible(echec))
    if adresse is None:
        propose = visite.completer_adresse(en.rapport["boutique"])
        adresse = echec[0]["adresse"] if echec[0] else propose if visite.adresse_valide(propose) else ""
    parties.append(
        "<h2>Importer une visite</h2>\n"
        f'<form method="post" action="{e(_base(en, jeton, "importer"))}" enctype="multipart/form-data">\n'
        f'<label for="visite">Fichier de la visite</label>\n<p class="aide">{e(AIDE_IMPORT)}</p>\n'
        '<input type="file" id="visite" name="visite" accept=".json">\n' + CONFIRMER +
        '<button type="submit">Importer</button>\n</form>\n'
        "<h2>Lancer la visite d'ici</h2>\n"
        f'<form method="post" action="{e(_base(en, jeton, "visiter"))}">\n'
        f'<label for="adresse">Adresse de la boutique</label>\n<p class="aide">{e(AIDE_ADRESSE)}</p>\n'
        f'<input type="text" id="adresse" name="adresse" value="{e(adresse)}">\n'
        '<button type="submit">Lancer la visite</button>\n</form>')
    return squelette("Visite de la boutique", "\n".join(parties), jeton)


def _visite_impossible(echec):
    donnees, illisible = echec
    if donnees:
        return [_bloc_echec(donnees)]
    return [f'<p class="illisible">{e(illisible)}</p>'] if illisible else []


def _date(rapport):
    return rapport["date"].replace("T", " ")


def accueil(entrees, jeton, visite_en_cours=False):
    groupes = {}
    for en in entrees:
        client = en.rapport["client"] if en.rapport else en.client_dir
        groupes.setdefault(client, []).append(en)
    parties = ["<h1>Rapports</h1>",
               f'<p class="lien-fiches"><a href="/fiches?jeton={quote(jeton, safe="")}">Fiches de correction</a></p>']
    if visite_en_cours:
        parties.append(f'<p class="bandeau"><a href="{e(url_diagnostic(jeton))}">Diagnostic en cours</a></p>')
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


def _oui_non(valeur):
    return "non mesuré" if valeur is None else "oui" if valeur else "non"


def _tableau(classe, titres, lignes):
    tetes = "".join(f"<th>{e(t)}</th>" for t in titres)
    corps = "\n".join("<tr>" + "".join(f"<td>{e(c)}</td>" for c in l) + "</tr>" for l in lignes)
    return f'<table class="{classe}">\n<thead><tr>{tetes}</tr></thead>\n<tbody>\n{corps}\n</tbody>\n</table>'


def _nom_ligne(l):
    """Nom client, suivi du nom de l'analyseur quand il ajoute quelque chose."""
    if "|" in l.cle:  # service non identifié ou bibliothèque : le site et ses hôtes
        return l.nom if l.hotes in ([], [l.nom]) else f"{l.nom} ({', '.join(l.hotes)})"
    return l.nom if l.nom.casefold() == l.cle.casefold() else f"{l.nom} · {l.cle}"


def _etat_page(p):
    if p["role"] == visite.AJOUT:
        return "fait" if p["statut"] == "fait" else f'non fait : {p.get("raison") or "raison inconnue"}'
    masculin = p["role"] == "panier"
    if p["statut"] == "fait":
        rempli = p["rempli"]["avant_consentement"] if "rempli" in p else None
        return ("visité" if masculin else "visitée") + {True: ", rempli", False: ", vide"}.get(rempli, "")
    if p["statut"] == "sans_objet":
        return "aucune trouvée"
    return ("non visité : " if masculin else "non visitée : ") + (p.get("raison") or "raison inconnue")


def _etat_apres(l, scan):
    if l.revient:
        return f"Revient : cookie {', '.join(l.revient)} ({visite.libelle_pages(l.pages_apres, scan)})"
    return "Encore contacté, sans cookie" if l.contacte else "Ne revient pas"


def _etat_retrait(l, scan):
    if l.retrait:
        return f"Revient : cookie {', '.join(l.retrait)} ({visite.libelle_pages(l.pages_retrait, scan)})"
    return "Encore contacté, sans cookie" if l.contacte_retrait else "Ne revient pas"


def _scenarios(vue):
    """« Il accepte » et « il change d'avis » (V3.1g du scanner) : rien pour une visite plus ancienne."""
    scan = vue.scan
    if not visite.scenarios_testes(scan):
        return []

    def faite(phase):
        if phase["statut"] != "fait":
            return [f'<p>Non testé : {e(phase.get("raison") or "raison inconnue")}</p>']
        return [f'<p>Clics pour faire ce choix : {phase["clics"]}</p>'] + [
            f'<p>Page non vue : {e(visite.LIBELLES_PAGES[p["role"]])} ({e(p["raison"])})</p>' for p in phase["pages_non_vues"]]

    accord, retrait = scan["phases"][visite.ACCEPTATION], scan["phases"][visite.RETRAIT]
    parties = ["<h3>Traceurs après l'accord (pour information)</h3>", *faite(accord)]
    if vue.acceptes:
        parties.append(_tableau("accord", ("Outil", "Pages", "Vu par"), [
            (_nom_ligne(l), visite.libelle_pages(l.pages, scan), ", ".join(l.preuves)) for l in vue.acceptes]))
    elif accord["statut"] == "fait":
        parties.append("<p>Aucun traceur.</p>")
    parties += ["<h3>Traceurs après un changement d'avis</h3>", *faite(retrait)]
    lignes = {l.cle: l for l in vue.acceptes + vue.traceurs + vue.inconnus if l.retrait or l.contacte_retrait}
    if lignes:
        parties.append(_tableau("retrait", ("Outil", "Après le changement d'avis"), [
            (_nom_ligne(l), _etat_retrait(l, scan)) for l in lignes.values()]))
    elif retrait["statut"] == "fait":
        parties.append("<p>Aucun traceur ne reste après le changement d'avis.</p>")
    if retrait.get("cookies_restants"):
        noms = ", ".join(f'{c["nom"]} ({c["traceur"]})' for c in retrait["cookies_restants"])
        parties.append(f"<p>Cookies encore présents juste après le retrait, avant leur effacement par la visite : {e(noms)}</p>")
    return parties


def _detail_visite(en, refus_ignore=False, retrait_ignore=False):
    """Détail d'un scan.json : tout y est échappé, une forme inattendue donne « visite illisible » et la clé."""
    vue, illisible = visite.du_rapport(en)
    if vue is None:
        reste = ("\n<p>La version client est bloquée tant que cette visite n'est pas lisible : réimportez-la dans un "
                 "nouveau rapport.</p>") if en.analyse is not None else ""
        return f'<p class="illisible">visite illisible : {e(illisible)}</p>{reste}'
    scan = vue.scan
    avant, apres, bandeau = scan["phases"]["avant_consentement"], scan["phases"]["apres_refus"], scan["bandeau"]
    parties = [f'<p>Région mesurée : {e(scan["region_mesuree"] or "non mesurée")}</p>',
               f'<p>Date de la visite : {e(en.date_visite.replace("T", " "))}</p>']
    if scan.get("acces") == "mot_de_passe":
        parties.append("<p>Boutique protégée, ouverte avec son mot de passe : elle n'est pas en ligne.</p>")
    parties.append("<h3>Bandeau</h3>")
    if bandeau["statut"] != "fait":
        parties.append(f'<p>Non testé : {e(bandeau.get("raison") or "raison inconnue")}</p>')
    elif bandeau["detecte"]:
        page = f' (page : {visite.LIBELLES_PAGES[bandeau["page"]].lower()})' if bandeau["page"] else ""
        type_ = visite.BANDEAUX.get(bandeau["type"], bandeau["type"] or "type non reconnu")
        parties.append(f"<p>Bandeau affiché : {e(type_)}{e(page)}</p>\n"
                       f'<p>Refus au premier niveau : {_oui_non(bandeau["refus_premier_niveau"])}</p>')
    else:
        parties.append("<p>Aucun bandeau affiché</p>")
    parties.append(f'<p>Bandeau demandé par Shopify : {_oui_non(bandeau["demande_par_shopify"])}</p>')
    constats = visite.constats(scan) + (["Refus du visiteur non respecté : un outil dépose encore des cookies."]
                                        if refus_ignore else []) + (
        ["Changement d'avis non respecté : un outil dépose encore des cookies."] if retrait_ignore else [])
    if constats:
        parties.append('<h3>Constats</h3>\n<ul class="constats">\n' + "\n".join(f"<li>{e(c)}</li>" for c in constats)
                       + "\n</ul>")
    parties.append("<h3>Page par page</h3>\n" + _tableau("pages", ("Page", "Statut", "Adresse"), [
        (visite.LIBELLES_PAGES[p["role"]], _etat_page(p), p["adresse"] or "—") for p in scan["pages_visitees"]]))
    theme = en.analyse is not None

    def ligne(l, *milieu):
        lieu = (", ".join(l.theme) or "pas trouvé dans le thème",) if theme else ()
        return (_nom_ligne(l), visite.libelle_pages(l.pages, scan), *milieu, ", ".join(l.preuves), *lieu)

    titre_theme = ("Dans le thème",) if theme else ()
    parties.append("<h3>Traceurs avant consentement</h3>")
    avant_ = [ligne(l) for l in vue.traceurs if l.pages]
    if avant["statut"] != "fait":
        parties.append(f'<p>Non testé : {e(avant.get("raison") or "visite non aboutie")}</p>')
    elif avant_:
        parties.append(_tableau("avant", ("Outil", "Pages", "Vu par", *titre_theme), avant_))
    else:
        parties.append("<p>Aucun traceur connu.</p>")
    parties.append("<h3>Traceurs après un refus</h3>")
    restes = [(_nom_ligne(l), _etat_apres(l, scan)) for l in vue.traceurs if l.revient or l.contacte]
    if apres["statut"] != "fait":
        parties.append(f'<p>Non testé : {e(apres.get("raison") or "raison inconnue")}</p>')
    elif restes:
        parties.append(_tableau("apres", ("Outil", "Après le refus"), restes))
    else:
        parties.append("<p>Aucun traceur connu ne reste après le refus.</p>")
    parties.extend(_scenarios(vue))
    if vue.inconnus:
        etat = (lambda l: _etat_apres(l, scan)) if apres["statut"] == "fait" else (lambda l: "Non testé")
        parties.append("<h3>Services tiers à identifier</h3>\n" + _tableau(
            "a-identifier", ("Service", "Pages", "Après le refus", "Vu par", *titre_theme),
            [ligne(l, etat(l)) for l in vue.inconnus]))
    if vue.autres:
        parties.append("<h3>Bandeau et bibliothèques (pour information)</h3>\n" + _tableau(
            "autres", ("Service", "Pages", "Vu par", *titre_theme), [ligne(l) for l in vue.autres]))
    if vue.cookies:
        parties.append("<h3>Cookies</h3>\n" + _tableau(
            "cookies", ("Nom", "Domaine", "Outil", "Avant consentement", "Après le refus"),
            [(*c[:3], c[3] or "—", c[4] or ("—" if apres["statut"] == "fait" else "non testé")) for c in vue.cookies]))
    return "\n".join(parties)


def _visite(en, refus_ignore=False, retrait_ignore=False):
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
            + _detail_visite(en, refus_ignore, retrait_ignore) + "\n</section>")
    parties.extend(f'<p class="source-inconnue">source non prise en charge : {e(t)}</p>' for t in en.inconnues)
    return parties


def _liste(classe, titre, items):
    if not items:
        return ""
    lis = "\n".join(f"<li>{e(i)}</li>" for i in items)
    return f'<h2>{e(titre)}</h2>\n<ul class="{classe}">\n{lis}\n</ul>'


def rapport(en, jeton, ann=None, raison_ann=None, exports=(), etat_fiches=None, aujourdhui=None,
            echec=(None, None), vue=None):
    if en.rapport is None:
        corps = (f"<h1>Rapport illisible</h1>\n<p>{e(en.client_dir)} / {e(en.nom)}</p>\n"
                 f'<p class="illisible">illisible : {e(en.raison)}</p>')
        return squelette("Rapport illisible", corps, jeton)
    r, a = en.rapport, en.analyse
    etats = outils.etats(a, ann, vue) if vue is not None else []
    ignores = outils.refus_ignore(etats), outils.retrait_ignore(etats)
    if a is None:  # rapport sans source statique : en-tête, visite, et ses annotations si elle est lisible
        parties = ["<h1>Rapport</h1>",
                   f"<dl>\n<dt>Client</dt><dd>{e(r['client'])}</dd>\n<dt>Boutique</dt><dd>{e(r['boutique'])}</dd>\n"
                   f"<dt>Date</dt><dd>{e(_date(r))}</dd>\n<dt>Code de sortie</dt><dd>{en.code}</dd>\n</dl>"]
        parties.extend(_visite(en, *ignores))
        if ann is not None:
            parties.append(_annotations(en, a, jeton, ann, raison_ann, exports, etat_fiches, aujourdhui, vue,
                                        echec[0]))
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
    parties.extend(_visite(en, *ignores))
    if en.dynamique is None:
        parties.extend(_visite_impossible(echec))
    parties.append(f'<p class="lien-visite"><a href="{e(_base(en, jeton, "visite"))}">Gérer la visite (lancer ou importer)'
                   "</a></p>")
    if ann is not None:
        parties.append(_annotations(en, a, jeton, ann, raison_ann, exports, etat_fiches, aujourdhui, vue, echec[0]))
    return squelette("Rapport", "\n".join(p for p in parties if p), jeton)


def _options(valeurs, libelles, courant):
    return "".join(f'<option value="{e(v)}"{" selected" if v == courant else ""}>{e(libelles.get(v, v))}</option>'
                   for v in valeurs)


def _base_dossier(client_dir, nom, jeton, action):
    return f"/rapport/{quote(client_dir, safe='')}/{quote(nom, safe='')}/{action}?jeton={quote(jeton, safe='')}"


def _base(en, jeton, action):
    return _base_dossier(en.client_dir, en.nom, jeton, action)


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


def _meta(et, vue):
    """Ce qui a fait trouver l'outil : lignes du thème, pages de la visite, ce qu'il devient après un refus."""
    o = et.outil
    if o.constat:
        return "Constat de la visite"
    situation = catalogue.SITUATIONS.get(et.situation, "Annexe")
    if o.manuelle:
        return f"Outil ajouté à la main · {situation}"
    parties = [situation] + ([f"{len(o.lignes)} ligne(s)"] if o.lignes else [])
    if o.visite:
        parties.append(f"visite : {visite.libelle_pages(o.visite.pages, vue.scan)}"
                       + (" (balise Google commune à GTM et GA4)" if o.visite.ambigue else ""))
        if vue.scan["phases"]["apres_refus"]["statut"] == "fait" and not o.annexe:
            parties.append(f"après le refus : {_etat_apres(o.visite, vue.scan)}")
        if o.visite.retrait or o.visite.contacte_retrait:
            parties.append(f"après un changement d'avis : {_etat_retrait(o.visite, vue.scan)}")
    return " · ".join(parties + [o.traceur])


def _contredit(et):
    """Un verdict qui innocente l'outil, alors que la visite l'a vu se déclencher avant l'accord."""
    v = et.outil.visite
    if not v or v.ambigue or et.outil.annexe or not v.pages or et.verdict not in ("conforme", "faux_positif"):
        return ""
    return ('<p class="alerte">Verdict à revoir : pendant la visite, cet outil s\'est déclenché avant l\'accord du visiteur.'
            "</p>\n")


def _bloc_outil(en, jeton, et, etat_fiches=None, aujourdhui=None, vue=None):
    o = et.outil
    classe = "outil barre" if et.section == "faux" else "outil"
    suppression = (f'<form method="post" action="{e(_base(en, jeton, "supprimer"))}">'
                   f'<input type="hidden" name="id" value="{e(o.cle)}"><button type="submit">Supprimer cet outil</button>'
                   "</form>\n") if o.manuelle else ""
    return (f'<section class="{classe}" data-cle="{e(o.cle)}">\n<h3>{e(et.nom)}</h3>\n'
            f'<p class="meta">{e(_meta(et, vue))} · verdict : {e(et.verdict)}</p>\n'
            + _contredit(et) + _ligne_fiches(jeton, et, etat_fiches, aujourdhui)
            + _formulaire_outil(en, jeton, et) + suppression + "</section>")


def _annotations(en, analyse, jeton, ann, raison_ann, exports, etat_fiches=None, aujourdhui=None, vue=None, echec=None):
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
    etats = outils.etats(analyse, ann, vue)
    for et in etats:
        parties.append(_bloc_outil(en, jeton, et, etat_fiches, aujourdhui, vue))
    r = ann["rapport"]
    parties.append(
        "<h2>Rapport client</h2>\n"
        f'<form method="post" action="{e(_base(en, jeton, "annoter"))}">\n<input type="hidden" name="cible" value="rapport">\n'
        f'<label>Réalisé par <input type="text" name="realise_par" value="{e(r.get("realise_par", ""))}"></label>\n'
        f'<label>Conclusion (affichée sous le résumé)<textarea name="conclusion">{e(r.get("conclusion", ""))}</textarea></label>\n'
        f'<label>Prochaine étape<textarea name="prochaine_etape">'
        f'{e(r.get("prochaine_etape") or client.etape_par_defaut(en, ann, vue, echec))}</textarea></label>\n'
        '<button type="submit">Enregistrer</button>\n</form>')
    familles = [c for c in annotations.CATEGORIES_ESTIMEES if c in ann["estimations"] or any(
        et.categorie == c and et.section in ("a-corriger", "a-confirmer", "a-identifier") for et in etats)]
    if familles:
        champs = "\n".join(f'<label>{e(catalogue.CATEGORIES[c].libelle)} <input type="text" name="{c}" '
                           f'value="{e(ann["estimations"].get(c, ""))}"></label>' for c in familles)
        parties.append(
            "<h2>Estimations (facultatives)</h2>\n<p>Exemple : 2 h. Affichée sur la première fiche de la famille ; vide : rien "
            f'n\'est affiché.</p>\n<form method="post" action="{e(_base(en, jeton, "annoter"))}">\n'
            f'<input type="hidden" name="cible" value="estimations">\n{champs}\n'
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
        f'<form method="post" action="{e(_base(en, jeton, "video"))}"><button type="submit">Créer la vidéo</button></form>\n'
        '<p class="aide">Une vidéo d\'une minute environ, faite sur ce poste d\'après le rapport tel qu\'il est maintenant. '
        "Si vous changez une annotation, enregistrez de nouveau la version client et la vidéo.</p>\n"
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
