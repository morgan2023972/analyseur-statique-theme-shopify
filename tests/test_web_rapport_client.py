"""Critères du rapport client unique (validés le 28/12/2026) : réunion du thème et de la visite (RA), quatre pages (RP),
thème absent (RB), visite absente ou incomplète (RC), textes (RD), annotations (RE), présentation et export (RF),
non-régression (RG), noms Shopify de la V3.1e du scanner (5.4) et date de la visite en heure locale.

La boutique « Rive claire » reprend les données fictives de la maquette. Aucun test n'accède au réseau. Les tests marqués
`navigateur` ouvrent l'export dans Chromium (exécutés en CI).
"""
import hashlib
import json
import os
import re
import time
from datetime import timedelta, timezone

import pytest

from test_web_v27 import FIXTURES, ROOT, analyse_type, get, s, txt  # noqa: F401
from test_web_v28 import (annoter, base, bloc_outil, cles_techniques, corps_sections, ligne, noms, page_client, page_technique,
                          post_form, rapport_main, resume, sections, trouvaille, verifier_sans_jargon, visible)
from test_web_v40 import GA4, GTM, fusionne, octets, rapport_json, scan
from test_web_v41 import (BANDEAU, META, PD1, PIXELS, annotations, cartes, limites, prospect, refus_respecte, rien_avant,
                          sans_bandeau, theme_seul)

ROLES = ["accueil", "collection", "produit", "panier"]
NOM_META = "Pixel Meta (Facebook, Instagram)"
AVIS, TCHAT = "tiers non identifié|avis-clients.example", "tiers non identifié|widget-tchat.example"


# ---------- boutique de la maquette ----------

def requete(hote, traceur, pages, categorie="tiers"):
    return {"type": "requete", "hote": hote, "url": f"https://{hote}/a.js", "traceur": traceur, "categorie": categorie,
            "pages": list(pages)}


def cookie(nom, traceur, pages):
    return {"type": "cookie", "nom": nom, "domaine": ".exemple.fr", "traceur": traceur, "categorie": "tiers",
            "pages": list(pages)}


def visite(avant, revient=(), contactes=()):
    """Une visite des 4 pages ; avant : trouvailles ; revient : cookies reposés après le refus."""
    d = scan()
    d["phases"]["avant_consentement"].update(trouvailles=list(avant), hotes_contactes=sorted(
        {t["hote"] for t in avant if t["type"] == "requete"}))
    d["phases"]["apres_refus"].update(trouvailles=list(revient), hotes_contactes=list(contactes))
    return d


def visite_rive_claire():
    return visite(
        [requete("connect.facebook.net", "Meta Pixel", ROLES), requete("analytics.tiktok.com", "TikTok Pixel", ["produit"]),
         requete("www.google-analytics.com", "Google Analytics", ROLES),
         requete("static.klaviyo.com", "Klaviyo", ["produit", "panier"]),
         requete("avis-clients.example", "tiers non identifié", ["produit"]),
         requete("widget-tchat.example", "tiers non identifié", ROLES),
         requete("code.jquery.com", "jQuery", ROLES, "bibliotheque_cdn")],
        [cookie("_fbp", "Meta Pixel", ["accueil"]), cookie("_ga", "Google Analytics", ["accueil"])],
        ["widget-tchat.example"])


THEME_RIVE_CLAIRE = [
    META, dict(GA4), trouvaille("tiers non identifié", "https://avis-clients.example/a.js"),
    trouvaille("Hotjar", "https://static.hotjar.com/c/x.js"),
    trouvaille("Pinterest", "https://s.pinimg.com/ct/core.js", statut="conditionne"),
    trouvaille("Vimeo", "https://player.vimeo.com/video/1", statut="conditionne", condition="clic_pour_lire")]


def rive_claire(s, nom="rive"):
    return fusionne(s, THEME_RIVE_CLAIRE, visite=visite_rive_claire(), nom=nom)


def titres(page):
    """[(section, titre de la fiche)], dans l'ordre de la page."""
    return [(classe, txt(h)) for classe, corps in corps_sections(page) for h in re.findall(r"<h3>(.*?)</h3>", corps, re.S)]


def refus_du_serveur(s, d):
    """Texte du refus (409) de la version client et de l'export ; rien n'est écrit."""
    apercu, export = get(s, base(d) + "/client"), post_form(s, d, "exporter")
    assert (apercu.status, export.status) == (409, 409)
    assert not (d / "exports").exists()
    assert "Diagnostic cookies et traceurs" not in apercu.texte
    return apercu.lisible


# ---------- RA : réunion des sources ----------

def test_RA1_boutique_de_la_maquette(s):
    page = page_client(s, rive_claire(s))
    assert resume(page) == ("4 outils de suivi se déclenchent avant l'accord du visiteur. Après un refus, 2 redéposent un "
                            "cookie.")
    assert titres(page) == [("a-corriger", "Publicité et ciblage"), ("a-corriger", "Mesure d'audience"),
                            ("a-corriger", "Marketing par e-mail"), ("a-confirmer", "Enregistrement de sessions"),
                            ("a-identifier", "Services à identifier")]
    sec = sections(page)
    assert sec["a-corriger"] == [NOM_META, "Pixel TikTok", "Google Analytics 4", "Klaviyo"]
    assert sec["a-confirmer"] == ["Hotjar"]
    assert sec["a-identifier"] == ["avis-clients.example", "widget-tchat.example"]
    assert set(sec["deja-en-regle"]) == {"Votre bandeau cookies", "Balise Pinterest", "Vimeo"}
    assert sec["annexe"] == ["code.jquery.com"]


def test_RA1_etats_de_chaque_outil(s):
    page = page_client(s, rive_claire(s))
    assert ligne(page, NOM_META) == {"Dans le thème": "Présent, n'attend pas l'accord",
                                     "Avant l'accord": "Actif · Sur les 4 pages", "Après un refus": "Redépose un cookie"}
    assert ligne(page, "Pixel TikTok") == {"Dans le thème": "Pas dans le thème", "Avant l'accord": "Actif · Fiche produit",
                                           "Après un refus": "Ne revient pas"}
    assert ligne(page, "Hotjar") == {"Dans le thème": "Présent, n'attend pas l'accord", "Avant l'accord": "Pas observé"}
    assert "pas observé sur les 4 pages visitées. Il peut se déclencher sur une autre page." in bloc_outil(page, "Hotjar")
    assert "Pas observé avant l'accord sur les 4 pages." in bloc_outil(page, "Balise Pinterest")


def test_RA1_parcours_en_trois_temps(s):
    un, deux, trois = cartes(page_client(s, rive_claire(s)), "parcours")
    assert un[:2] == ("1 · Un visiteur parcourt 4 pages", "4 outils actifs")
    assert "Pixel Meta " in un[2] and "et 2 services extérieurs à identifier" in un[2]
    assert deux[:2] == ("2 · Votre bandeau s'affiche", "Le refus est proposé")
    assert trois[:2] == ("3 · Il refuse et revoit les 4 pages", "2 outils redéposent un cookie")
    assert "2 outils ne reviennent pas" in trois[2]


def test_RA2_un_outil_une_ligne_quel_que_soit_son_nom(s):
    paires = [("GA4", "Google Analytics", "www.google-analytics.com"), ("TikTok", "TikTok Pixel", "analytics.tiktok.com"),
              ("Microsoft UET", "Microsoft Ads", "bat.bing.com"), ("Clarity", "Microsoft Clarity", "www.clarity.ms"),
              ("Pinterest", "Pinterest", "s.pinimg.com"), ("Hotjar", "Hotjar", "static.hotjar.com")]
    d = fusionne(s, [trouvaille(t, "x") for t, _, _ in paires], visite=visite([requete(h, n, ROLES) for _, n, h in paires]))
    tous = [n for liste in sections(page_client(s, d)).values() for n in liste]
    assert len(tous) == len(set(tous)) == 7  # les 6 outils et le bandeau
    assert resume(page_client(s, d)).startswith("6 outils")


def test_RA2_chaque_nom_du_scanner_a_une_entree():
    from shopify_consent.web import visite as module
    d = json.loads((FIXTURES / "visites_v4" / "noms_scanner.json").read_bytes())
    assert {"Shopify (statistiques)", "Shopify (marketing)", "Pinterest", "Hotjar"} <= set(d["traceurs"])
    for nom in d["traceurs"]:
        categorie = module.entree_client(nom).categorie
        assert (categorie == "inconnu") is (nom == "tiers non identifié"), nom


@pytest.mark.parametrize("condition", [None, "app_cmp_a_verifier", "clic_pour_lire"])
def test_RA3_la_visite_l_emporte_meme_sur_une_seule_page(s, condition):
    attend = trouvaille("Meta Pixel", "fbq(", statut="conditionne", condition=condition)
    d = fusionne(s, [attend], visite=visite([requete("connect.facebook.net", "Meta Pixel", ["panier"])]))
    page = page_client(s, d)
    assert sections(page)["a-corriger"] == [NOM_META]
    assert ligne(page, NOM_META)["Avant l'accord"] == "Actif · Panier vide"
    assert ligne(page, NOM_META)["Dans le thème"] != "Présent, n'attend pas l'accord"  # le thème, lui, reste dit tel quel


def test_RA4_encore_contacte_sans_cookie(s):
    page = page_client(s, prospect(s, refus_respecte(["bat.bing.com"])))
    nom = "Balise Microsoft Advertising"
    assert ligne(page, nom)["Après un refus"] == "Encore contacté, sans cookie"
    assert resume(page).endswith(" Après un refus, 1 est encore contacté, sans cookie.")
    trois = cartes(page, "parcours")[2]
    assert trois[1] == "1 outil est encore contacté, sans cookie" and "redépose" not in trois[2]
    rang = next(l for l in re.findall(r"<tr>.*?</tr>", page, re.S) if nom in noms(l))
    assert "<svg" not in re.search(r'<td data-l="Après un refus">.*?</td>', rang, re.S).group(0)
    ol = re.search(r'<ol class="etapes parcours">.*?</ol>', page, re.S).group(0)
    puces = re.findall(r"<li class=\"(bon)?\">(.*?)</li>", ol.rsplit('<li class="carte', 1)[1], re.S)
    assert {txt(t): bool(bon) for bon, t in puces}[nom] is False
    assert {txt(t): bool(bon) for bon, t in puces}["Klaviyo"] is True


def test_RA4_encore_contacte_dit_meme_quand_un_autre_outil_revient(s):
    page = page_client(s, prospect(s))  # _fbp revient ; bat.bing.com et www.googletagmanager.com sont encore contactés
    assert "Après un refus, 1 redépose un cookie et 2 sont encore contactés." in resume(page)
    assert "2 outils sont encore contactés, sans cookie" in cartes(page, "parcours")[2][2]


def service(i, pages=("accueil",)):
    return {**cookie(f"_svc{i}", "tiers non identifié", pages), "domaine": f"s{i}.example"}


@pytest.mark.parametrize("n, phrase", [(1, "1 service à identifier redépose un cookie."),
                                       (2, "2 services à identifier redéposent un cookie.")])
def test_RA4_etape_3_service_a_identifier_qui_revient(s, n, phrase):
    services = [service(i) for i in range(n)]
    trois = cartes(page_client(s, prospect(s, visite(services, services))), "parcours")[2]
    assert trois[1] == "Aucun outil identifié ne revient" and phrase in trois[2]


@pytest.mark.parametrize("n, phrase", [(1, "1 service à identifier est encore contacté, sans cookie."),
                                       (2, "2 services à identifier sont encore contactés, sans cookie.")])
def test_RA4_etape_3_service_a_identifier_encore_contacte(s, n, phrase):
    hotes = [f"s{i}.example" for i in range(n)]
    vue = visite([requete(h, "tiers non identifié", ROLES) for h in hotes], [], hotes)
    trois = cartes(page_client(s, prospect(s, vue)), "parcours")[2]
    assert trois[1] == "Aucun outil ne revient" and phrase in trois[2]


def test_RA4_etape_3_service_a_identifier_qui_ne_revient_pas(s):
    trois = cartes(page_client(s, prospect(s, visite([service(0)]))), "parcours")[2]
    assert trois[1] == "Aucun outil ne revient" and "à identifier" not in trois[2]


def test_RA4_etape_3_un_outil_et_un_service_reviennent(s):
    """Les services restent comptés à part : le titre ne compte que l'outil."""
    vus = [cookie("_fbp", "Meta Pixel", ["accueil"]), service(0)]
    trois = cartes(page_client(s, prospect(s, visite(vus, vus))), "parcours")[2]
    assert trois[1] == "1 outil redépose un cookie" and "1 service à identifier redépose un cookie." in trois[2]


# ---------- retouches demandées par Yann le 31/12 ----------

def visite_encore_contactes():
    """Un outil redépose un cookie, deux sont encore contactés, un ne revient pas."""
    return visite([requete("connect.facebook.net", "Meta Pixel", ROLES), requete("bat.bing.com", "Microsoft Ads", ROLES),
                   requete("static.klaviyo.com", "Klaviyo", ["produit"]),
                   requete("analytics.tiktok.com", "TikTok Pixel", ROLES)],
                  [cookie("_fbp", "Meta Pixel", ["accueil"])], ["bat.bing.com", "static.klaviyo.com"])


def test_retouches_1_et_2_chaque_outil_sous_son_etat_apres_un_refus(s):
    page = page_client(s, prospect(s, visite_encore_contactes()))
    assert resume(page) == ("4 outils de suivi se déclenchent avant l'accord du visiteur. Après un refus, 1 redépose un cookie "
                            "et 2 sont encore contactés.")
    texte = cartes(page, "parcours")[2][2]
    reperes = ["1 outil redépose un cookie", "Pixel Meta", "2 outils sont encore contactés, sans cookie",
               "Balise Microsoft Advertising", "Klaviyo", "1 outil ne revient pas", "Pixel TikTok"]
    assert [texte.index(x) for x in reperes] == sorted(texte.index(x) for x in reperes)
    assert all(texte.count(x) == 1 for x in reperes)


def test_retouche_1_outil_vu_seulement_apres_le_refus_a_part(s):
    """Il ne « redépose » rien : il n'avait rien déposé avant."""
    vue = visite([cookie("_ttp", "TikTok Pixel", ["accueil"])], [cookie("_ttp", "TikTok Pixel", ["accueil"]),
                                                                 cookie("_fbp", "Meta Pixel", ["accueil"])])
    trois = cartes(page_client(s, prospect(s, vue)), "parcours")[2]
    assert trois[1] == "1 outil redépose un cookie"
    assert "1 outil dépose un cookie seulement après le refus" in trois[2]


def test_retouche_3_encore_contacte_est_marque_comme_un_probleme(s):
    page = page_client(s, prospect(s, visite_encore_contactes()))
    cellules = dict((txt(c), c) for c in re.findall(r'<td data-l="Après un refus">(.*?)</td>', page, re.S))
    assert set(cellules) == {"Redépose un cookie", "Encore contacté, sans cookie", "Ne revient pas"}

    def allure(etat):
        return re.search(r'class="e (e\d)"', cellules[etat]).group(1)

    assert allure("Encore contacté, sans cookie") == allure("Redépose un cookie") != allure("Ne revient pas")


def bandeau(page):
    return bloc_outil(page, "Votre bandeau cookies")


@pytest.mark.parametrize("vue, phrase", [
    (visite_encore_contactes, "Mais des outils restent actifs après un refus."),
    (lambda: refus_respecte(["bat.bing.com"]), "Mais un outil reste actif après un refus."),
    (lambda: visite([service(0)], [service(0)]), "Mais un service à identifier reste actif après un refus."),
    (lambda: visite([service(0), service(1)], [service(0), service(1)]),
     "Mais des services à identifier restent actifs après un refus."),
    (refus_respecte, None)])
def test_retouche_5_le_bandeau_ne_suffit_pas(s, vue, phrase):
    texte = bandeau(page_client(s, prospect(s, vue())))
    assert "propose « Refuser » dès le premier écran." in texte
    assert (phrase in texte) if phrase else ("Mais" not in texte)


def test_retouche_6_plus_d_explication_de_revient_dans_les_limites(s):
    page = page_client(s, rive_claire(s))
    assert len(limites(page)) == 3 and not [x for x in limites(page) if "refus" in x]
    assert "« revient »" not in txt(page)


def test_RA_outil_vu_seulement_apres_le_refus(s):
    d = visite([], [cookie("_fbp", "Meta Pixel", ["accueil"])])
    page = page_client(s, prospect(s, d))
    assert resume(page) == ("Aucun outil de suivi ne s'est déclenché avant l'accord du visiteur sur les 4 pages visitées. "
                            "1 outil apparaît seulement après un refus.")
    assert sections(page)["a-corriger"] == [NOM_META]
    assert ligne(page, NOM_META) == {"Avant l'accord": "Pas observé", "Après un refus": "Dépose un cookie"}
    assert cartes(page, "parcours")[0][1] == "Aucun outil actif"


def test_RA5_ordre_des_sources_sans_effet(s):
    d = rive_claire(s)
    normal = page_client(s, d)
    r = rapport_json(d)
    r["sources"].reverse()
    (d / "rapport.json").write_bytes(octets(r))
    assert page_client(s, d) == normal


def test_RA6_visite_illisible(s):
    casse = visite_rive_claire()
    del casse["bandeau"]
    message = refus_du_serveur(s, fusionne(s, [META], visite=casse))
    assert "scan.json" in message and "« bandeau »" in message


@pytest.mark.parametrize("fichier", ["analyse.json", "scan.json"])
def test_RA6_fichier_de_source_qui_n_est_pas_du_json(s, fichier):
    d = rive_claire(s)
    (d / fichier).write_bytes(b"{")
    apercu, export = get(s, base(d) + "/client"), post_form(s, d, "exporter")
    assert export.status == 409
    for r in (apercu, export):
        assert fichier in r.lisible and "Diagnostic cookies et traceurs" not in r.texte
    assert not (d / "exports").exists()


def regle(s, trouvailles, vue, nom):
    page = page_client(s, fusionne(s, trouvailles, visite=vue))
    return next(classe for classe, liste in sections(page).items() if nom in liste)


@pytest.mark.parametrize("condition, vue, section", [
    ("app_cmp_a_verifier", refus_respecte, "deja-en-regle"), ("cmp_auto_a_verifier", refus_respecte, "deja-en-regle"),
    ("app_cmp_a_verifier", sans_bandeau, "a-confirmer"), ("chargement_differe_a_verifier", refus_respecte, "a-confirmer"),
    ("clic_pour_lire_a_verifier", refus_respecte, "a-confirmer"), ("clic_pour_lire", refus_respecte, "deja-en-regle")])
def test_regle_a_verifier(s, condition, vue, section):
    """Seule l'app de bandeau est prouvée par un bandeau affiché ; une vidéo « à vérifier » reste à confirmer."""
    assert regle(s, [trouvaille("Vimeo", "v", statut="conditionne", condition=condition)], vue(), "Vimeo") == section


def test_regle_a_verifier_causes_melangees(s):
    t = [trouvaille("Vimeo", "v", statut="conditionne", condition=c) for c in ("app_cmp_a_verifier",
                                                                               "clic_pour_lire_a_verifier")]
    assert regle(s, t, refus_respecte(), "Vimeo") == "a-confirmer"


def test_regle_a_verifier_sans_visite(s):
    t = trouvaille("Meta Pixel", "fbq(", statut="conditionne", condition="app_cmp_a_verifier")
    assert sections(page_client(s, theme_seul(s, [t]))) == {"a-confirmer": [NOM_META]}


def test_regle_service_non_identifie_du_theme_non_vu(s):
    t = trouvaille("tiers non identifié", "https://cdn.autre.example/a.js")
    assert regle(s, [t], refus_respecte(), "autre.example") == "a-identifier"


# ---------- RP : quatre pages ----------

def test_RP1_page_par_page(s):
    pages = cartes(page_client(s, rive_claire(s)), "pages")
    assert [p[:2] for p in pages] == [("Accueil", "2 outils"), ("Collection", "2 outils"), ("Fiche produit", "4 outils"),
                                      ("Panier vide", "3 outils")]
    assert "+ 1 à identifier" in pages[0][2] and "+ 2 à identifier" in pages[2][2]
    assert "Pixel TikTok" in pages[2][2] and "Pixel TikTok" not in pages[3][2] and "Klaviyo" in pages[3][2]


def test_RP2_ou_chaque_outil_a_ete_vu(s):
    page = page_client(s, rive_claire(s))
    assert ligne(page, "Google Analytics 4")["Avant l'accord"] == "Actif · Sur les 4 pages"
    assert ligne(page, "Klaviyo")["Avant l'accord"] == "Actif · Fiche produit, Panier vide"


def test_RP3_un_outil_sur_4_pages_compte_une_fois(s):
    page = page_client(s, prospect(s, visite([requete("connect.facebook.net", "Meta Pixel", ROLES)])))
    assert resume(page) == "1 outil de suivi se déclenche avant l'accord du visiteur."
    assert cartes(page, "parcours")[0][1] == "1 outil actif"


def test_RP4_outil_connu_par_un_cookie(s):
    page = page_client(s, prospect(s, visite([cookie("_ttp", "TikTok Pixel", ["collection"])])))
    assert [p[1] for p in cartes(page, "pages")] == ["Aucun outil de suivi observé", "1 outil",
                                                     "Aucun outil de suivi observé", "Aucun outil de suivi observé"]


@pytest.mark.parametrize("role, texte, nom", [("collection", "Aucune collection trouvée", "collection"),
                                              ("produit", "Aucune fiche produit trouvée", "fiche produit")])
def test_RP5_page_sans_objet(s, role, texte, nom):
    d = visite([requete("connect.facebook.net", "Meta Pixel", [r for r in ROLES if r != role])])
    d["pages_visitees"][ROLES.index(role)]["statut"] = "sans_objet"
    page = page_client(s, prospect(s, d))
    assert cartes(page, "pages")[ROLES.index(role)][1] == texte
    assert cartes(page, "parcours")[0][0] == "1 · Un visiteur parcourt 3 pages"
    assert ligne(page, NOM_META)["Avant l'accord"] == "Actif · Sur les 3 pages"
    assert "4 pages" not in txt(page) and "0 outil" not in txt(page)
    assert f"Page non visitée cette fois : {nom}." in limites(page) and limites(page)[1] == PD1


def test_RP6_page_sans_outil(s):
    page = page_client(s, prospect(s, visite([requete("a.example", "tiers non identifié", ["accueil"])])))
    pages = cartes(page, "pages")
    assert {p[1] for p in pages} == {"Aucun outil de suivi observé"} and "+ 1 à identifier" in pages[0][2]


def test_RP7_visite_d_avant_les_4_pages(s):
    for role in (prospect, lambda s, d: fusionne(s, [META], visite=d)):
        d = scan()
        del d["pages_visitees"]
        message = refus_du_serveur(s, role(s, d))
        assert "scan.json" in message and "visite à refaire : une seule page visitée" in message


def test_RP8_bandeau_vu_ailleurs_que_sur_l_accueil(s):
    d = scan()
    d["bandeau"]["page"] = "produit"
    assert "Il est apparu sur la page « Fiche produit »" in cartes(page_client(s, prospect(s, d)), "parcours")[1][2]
    assert "Il est apparu sur la page" not in txt(page_client(s, prospect(s, scan(), nom="accueil")))


# ---------- RB : thème absent ----------

def test_RB1_RB2_RB3_prospect(s):
    d = prospect(s, visite_rive_claire())
    page = page_client(s, d)
    texte = txt(page)
    assert "Non examiné : je n'ai pas votre thème." in texte and 'data-l="Dans le thème"' not in page
    assert resume(page).startswith("4 outils de suivi se déclenchent")
    assert sections(page)["deja-en-regle"] == ["Votre bandeau cookies"]
    assert "Sans votre thème, je vois les outils qui se déclenchent, pas l'endroit d'où ils viennent." in limites(page)
    etape = txt(re.search(r'<section class="prochaine-etape">(.*?)</section>', page, re.S).group(1))
    assert "Avec votre thème, je peux trouver d'où vient chaque outil" in etape
    assert post_form(s, d, "exporter").status == 303


def test_RB2_prospect_sans_outil_aucune_phrase_sur_le_theme(s):
    texte = txt(page_client(s, prospect(s, rien_avant())))
    assert "dans le code de votre thème" not in texte and "Pas dans le thème" not in texte


# ---------- RC : visite absente ou incomplète ----------

def impossible(d, raison):
    (d / "visite-impossible.json").write_bytes(octets({
        "adresse": "https://exemple.fr/", "pays": "FR", "date": "2026-12-16T10:05:00", "raison": raison, "message": "m"}))
    return d


def test_RC1_theme_seul(s):
    d = theme_seul(s, THEME_RIVE_CLAIRE)
    page = page_client(s, d)
    assert resume(page) == "3 outils de suivi sont prévus pour se déclencher avant l'accord du visiteur."
    assert "se déclenchent" not in txt(rapport_main(page))
    assert [c[:2] for c in cartes(page, "parcours")] == [("Dans votre thème", "3 n'attendent pas"),
                                                         ("Dans votre thème", "2 attendent"),
                                                         ("Visite de la boutique", "Pas encore faite")]
    assert "et 1 service extérieur à identifier" in cartes(page, "parcours")[0][2]
    assert sections(page)["a-corriger"] == [NOM_META, "Google Analytics 4", "Hotjar"]
    assert cartes(page, "pages") == []


def test_RC2_visite_incomplete(s):
    page = page_client(s, impossible(theme_seul(s), "incomplete"))
    assert "Non faite" in txt(page) and "une page au moins n'a pas pu s'ouvrir" in txt(page)


def test_RC3_boutique_protegee(s):
    page = txt(page_client(s, impossible(theme_seul(s), "protegee")))
    assert "Je la visiterai dès son ouverture au public. Ne m'envoyez jamais votre mot de passe." in page
    assert "Non faite : boutique protégée par un mot de passe." in page


def test_RC4_refus_absent_du_premier_ecran(s):
    page = page_client(s, prospect(s, scan("sans_refus.json")))
    assert [c[1] for c in cartes(page, "parcours")][1:] == ["Le refus n'est pas visible dès le premier écran (à vérifier)",
                                                            "Non testé"]
    assert "Refus absent du premier écran du bandeau" in sections(page)["a-confirmer"]
    assert "Votre bandeau cookies" not in sections(page).get("deja-en-regle", [])
    assert ligne(page, NOM_META)["Après un refus"] == "Non testé"
    assert "refus" not in resume(page) and "jugé" not in txt(page)


def test_RC5_aucun_bandeau(s):
    page = page_client(s, prospect(s, sans_bandeau()))
    assert cartes(page, "parcours")[1][1] == "Aucun bandeau affiché"
    trois = cartes(page, "parcours")[2]
    assert trois[1] == "Non testé" and not re.search(r"\d", trois[2].replace(trois[0], ""))
    assert ligne(page, NOM_META)["Après un refus"] == "Non testé" and "Ne revient pas" not in txt(page)


def test_RC5_aucun_bandeau_mais_une_page_en_echec(s):
    d = sans_bandeau()
    d["constats"] = [{"code": "page_non_visitee", "texte": "panier non visité"}]
    d["pages_visitees"][3].update(statut="echec", raison="délai dépassé")
    for t in d["phases"]["avant_consentement"]["trouvailles"]:
        t["pages"] = [r for r in t["pages"] if r != "panier"]
    page = page_client(s, prospect(s, d))
    assert cartes(page, "parcours")[1][1] == "Aucun bandeau vu sur les pages visitées"
    assert "Aucun bandeau affiché" not in txt(page) and "délai dépassé" not in txt(page)


# ---------- RD : textes ----------

@pytest.mark.parametrize("fabrique", [rive_claire, lambda s: prospect(s, visite_rive_claire())])
def test_RD1_limites_exactes(s, fabrique):
    d = fabrique(s)
    assert annoter(s, d, "rapport", prochaine_etape="x", conclusion="y").status == 303
    assert limites(page_client(s, d))[:2] == [PIXELS, PD1]


@pytest.mark.parametrize("fabrique", [
    rive_claire, lambda s: prospect(s, visite_rive_claire()), lambda s: prospect(s, sans_bandeau()),
    lambda s: prospect(s, scan("sans_refus.json")), lambda s: theme_seul(s, THEME_RIVE_CLAIRE),
    lambda s: impossible(theme_seul(s), "region_hors_pays"), lambda s: fusionne(s, [GA4, GTM])])
def test_RD2_ni_jargon_ni_methode(s, fabrique):
    d = fabrique(s)
    verifier_sans_jargon(page_client(s, d), s.jeton)
    assert "layout/" not in visible(page_client(s, d)) and "fbq" not in visible(page_client(s, d))


def test_RD3_zero_avec_visite(s):
    page = page_client(s, fusionne(s, [], visite=rien_avant()))
    assert resume(page) == "Aucun outil de suivi ne s'est déclenché avant l'accord du visiteur sur les 4 pages visitées."
    assert limites(page)[:2] == [PIXELS, PD1] and "a-corriger" not in sections(page)
    assert "Ces corrections" not in txt(page)


def test_RD3_zero_mais_des_points_restent(s):
    vue = visite([requete("a.example", "tiers non identifié", ROLES), requete("b.example", "tiers non identifié", ROLES)])
    page = page_client(s, fusionne(s, [trouvaille("Hotjar", "h")], visite=vue))
    assert resume(page) == ("Aucun outil de suivi ne s'est déclenché avant l'accord du visiteur sur les 4 pages visitées. "
                            "Il reste 1 point à confirmer et 2 services à identifier.")


@pytest.mark.parametrize("n, attendu, actifs", [
    (0, "Aucun outil de suivi ne s'est déclenché avant l'accord du visiteur sur les 4 pages visitées.", "Aucun outil actif"),
    (1, "1 outil de suivi se déclenche avant l'accord du visiteur. Après un refus, 1 redépose un cookie.", "1 outil actif"),
    (2, "2 outils de suivi se déclenchent avant l'accord du visiteur. Après un refus, 2 redéposent un cookie.",
     "2 outils actifs")])
def test_RD4_accords(s, n, attendu, actifs):
    outils = [cookie("_fbp", "Meta Pixel", ["accueil"]), cookie("_ttp", "TikTok Pixel", ["accueil"])][:n]
    page = page_client(s, prospect(s, visite(outils, outils)))
    assert resume(page) == attendu and cartes(page, "parcours")[0][1] == actifs


@pytest.mark.parametrize("n, attendu", [(1, "1 outil de suivi est prévu pour se déclencher"),
                                        (2, "2 outils de suivi sont prévus pour se déclencher")])
def test_RD4_accords_theme_seul(s, n, attendu):
    page = page_client(s, theme_seul(s, [META, trouvaille("Hotjar", "h")][:n]))
    assert resume(page).startswith(attendu)
    assert cartes(page, "parcours")[0][1] == ("1 n'attend pas" if n == 1 else "2 n'attendent pas")


def test_RD5_textes_de_famille_pour_un_ou_plusieurs_outils():
    from shopify_consent.web import catalogue
    for cle, c in catalogue.CATEGORIES.items():
        assert "Cet outil" not in c.pourquoi + c.que_faire, cle


def test_RD6_30_services_une_seule_fiche(s):
    page = page_client(s, prospect(s, visite([requete(f"s{i:02}.example", "tiers non identifié", ROLES) for i in range(30)])))
    assert titres(page) == [("a-identifier", "Services à identifier")]
    assert len(sections(page)["a-identifier"]) == 30
    assert resume(page).endswith("Il reste 30 services à identifier.")
    assert "et 30 services extérieurs à identifier" in cartes(page, "parcours")[0][2]


# ---------- RE : annotations ----------

def test_RE1_texte_personnalise_fiche_a_part(s):
    d = rive_claire(s)
    assert annoter(s, d, "Meta Pixel", pourquoi="Mon texte à moi.").status == 303
    page = page_client(s, d)
    assert [t for c, t in titres(page) if c == "a-corriger"].count(NOM_META) == 1
    assert ("a-corriger", "Publicité et ciblage") in titres(page)
    assert "Mon texte à moi." in bloc_outil(page, NOM_META) and "Pixel TikTok" not in bloc_outil(page, NOM_META)
    assert "Mon texte à moi." not in bloc_outil(page, "Pixel TikTok")
    assert resume(page).startswith("4 outils")


def test_RE2_estimation_par_famille(s):
    d = rive_claire(s)
    assert "Estimation" not in page_client(s, d)
    assert post_form(s, d, "annoter", cible="estimations", publicite="2 h", audience="").status == 303
    assert annotations(d)["estimations"] == {"publicite": "2 h"}
    page = page_client(s, d)
    assert page.count("[ Estimation ]") == 1 and "2 h" in bloc_outil(page, "Pixel TikTok")
    assert "Estimation" not in bloc_outil(page, "Klaviyo")
    assert 'value="2 h"' in page_technique(s, d)
    assert post_form(s, d, "annoter", cible="estimations", publicite="").status == 303
    assert "estimations" not in annotations(d) and "Estimation" not in page_client(s, d)


def test_RE2_estimation_refusee(s):
    d = rive_claire(s)
    assert post_form(s, d, "annoter", cible="estimations", publicite="x" * 6000).status == 400
    (d / "annotations.json").write_bytes(octets({"format": "annotations-v1", "estimations": {"inexistante": "2 h"}}))
    assert "annotations illisibles" in txt(page_technique(s, d)) and post_form(s, d, "exporter").status == 409


def test_RE3_les_verdicts_s_appliquent_aux_outils_de_la_visite(s):
    d = rive_claire(s)
    assert annoter(s, d, "TikTok", verdict="faux_positif").status == 303
    assert annoter(s, d, "Klaviyo", verdict="exempte", pourquoi="Raison donnée.").status == 303
    assert annoter(s, d, "Hotjar", verdict="a_corriger", note_interne="SECRET-XYZ").status == 303
    page = page_client(s, d)
    assert "Pixel TikTok" not in [n for liste in sections(page).values() for n in liste]
    assert "Klaviyo" in sections(page)["deja-en-regle"] and "Raison donnée." in bloc_outil(page, "Klaviyo")
    assert "Pas observé" not in bloc_outil(page, "Klaviyo")
    assert "Hotjar" in sections(page)["a-corriger"] and "SECRET-XYZ" not in page
    assert resume(page) == ("2 outils de suivi se déclenchent avant l'accord du visiteur. Après un refus, 2 redéposent un cookie. "
                            "S'y ajoute 1 outil à corriger dans votre thème.")


def test_RE3_un_verdict_sur_un_service_non_identifie_l_emporte(s):
    d = rive_claire(s)
    assert annoter(s, d, AVIS, verdict="a_corriger", nom="Avis Clients").status == 303
    assert annotations(d)["outils"][AVIS] == {"verdict": "a_corriger", "nom": "Avis Clients"}
    page = page_client(s, d)
    assert "Avis Clients" in sections(page)["a-corriger"] and sections(page)["a-identifier"] == ["widget-tchat.example"]
    assert resume(page).startswith("5 outils")
    assert annoter(s, d, TCHAT, verdict="a_identifier").status == 303  # la valeur par défaut n'est pas stockée
    assert TCHAT not in annotations(d)["outils"]


def test_RE4_annotations_illisibles(s):
    d = rive_claire(s)
    (d / "annotations.json").write_bytes(b"{")
    assert post_form(s, d, "exporter").status == 409
    assert (d / "annotations.json").read_bytes() == b"{" and not (d / "exports").exists()


# ---------- RF : présentation et export ----------

def exporte(s, d):
    assert post_form(s, d, "exporter").status == 303
    return sorted((d / "exports").iterdir())[-1]


def test_RF1_export_autonome(s):
    d = rive_claire(s)
    page = exporte(s, d).read_text(encoding="utf-8")
    assert "<script" not in page.lower() and "<link" not in page.lower() and "@import" not in page
    adresses = re.findall(r'(?:src|href|srcset)="([^"]*)"', page) + re.findall(r"url\(([^)]*)\)", page)
    assert len(adresses) == 6 and all(a.startswith("data:") for a in adresses)  # 4 polices, 2 logos
    assert not re.search(r"https?:|//", visible(page))
    politique = get(s, base(d) + "/client").headers["Content-Security-Policy"]
    assert "default-src 'none'" in politique and "font-src data:" in politique and "img-src data:" in politique


def test_RF4_valeurs_echappees(s):
    piege = "<script>alert(1)</script>"
    d = prospect(s, visite([requete(piege, "tiers non identifié", ROLES), requete("x.example", piege, ["accueil"])]))
    assert annoter(s, d, "rapport", realise_par=piege).status == 303
    assert post_form(s, d, "annoter", cible="estimations", inconnu=piege).status == 303
    page = page_client(s, d)
    assert "<script" not in page.lower() and "&lt;script&gt;" in page


def test_RF5_export_identique_a_l_octet(s):
    d = rive_claire(s)
    premier = exporte(s, d).read_bytes()
    s.horloge["t"] += timedelta(days=3)
    dernier = exporte(s, d)
    assert len(list((d / "exports").iterdir())) == 2 and dernier.read_bytes() == premier


LOGOS = {"amer-logo-horizontal-negatif.svg": "6f4c23308f3e4ae4f951cc56f3eb48fbb505d93259deb001ae80698c7ca632c7", "amer-logo-horizontal.svg": "15288e8eac7381e40c25c097b906f8dde968efaf0c03fa014636f5c7bc63329b"}


def test_RF6_logos_non_retouches_et_information_ecrite(s):
    import base64
    page = page_client(s, rive_claire(s))
    logos = {hashlib.sha256(base64.b64decode(b)).hexdigest()
             for b in re.findall(r'src="data:image/svg\+xml;base64,([^"]*)"', page)}
    assert logos == set(LOGOS.values())
    style = re.search(r"<style>(.*?)</style>", page, re.S).group(1)
    assert [x.strip() for x in re.findall(r"([^{}]*)\{[^{}]*var\(--balise\)", style)] == ["mark"]
    for cellule in re.findall(r"<td data-l=[^>]*>(.*?)</td>", page, re.S):
        assert txt(cellule)  # un état est toujours écrit, jamais seulement une couleur ou une coche


@pytest.fixture
def chromium():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        chemin = "/opt/pw-browsers/chromium"
        nav = p.chromium.launch(executable_path=chemin if os.path.exists(chemin) else None)
        yield nav
        nav.close()


@pytest.mark.navigateur
@pytest.mark.parametrize("fabrique", [rive_claire, lambda s: prospect(s, scan("sans_refus.json")), theme_seul])
def test_RF3_aucun_defilement_horizontal_a_390_px(s, chromium, fabrique):
    d = fabrique(s)
    assert annoter(s, d, "rapport", conclusion="mot" * 60, realise_par="Yann Morgan, Amer Web").status == 303
    page = chromium.new_page(viewport={"width": 390, "height": 844})
    page.goto(exporte(s, d).as_uri())
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    assert page.evaluate("[...document.querySelectorAll('body *')].filter(e => e.getBoundingClientRect().right > 391)"
                         ".map(e => e.outerHTML.slice(0, 80))") == []


@pytest.mark.navigateur
@pytest.mark.parametrize("largeur, media", [(971, "screen"), (1366, "screen"), (688, "print")])
def test_retouche_4_colonnes_alignees_d_un_tableau_a_l_autre(s, chromium, largeur, media):
    page = chromium.new_page(viewport={"width": largeur, "height": 900})
    page.goto(exporte(s, rive_claire(s)).as_uri())
    page.emulate_media(media=media)
    tableaux = page.evaluate("[...document.querySelectorAll('table')].map(t => [...t.querySelectorAll('thead th')]"
                             ".map(h => [h.textContent, Math.round(h.getBoundingClientRect().left)]))")
    assert len(tableaux) == 5
    for colonne in ("Outil", "Dans le thème", "Avant l'accord", "Après un refus"):
        assert len({x for t in tableaux for nom, x in t if nom == colonne}) == 1, colonne
    hauteurs = page.evaluate("[...document.querySelectorAll('td small')].filter(x => x.textContent.startsWith('Sur les'))"
                             ".map(x => x.getClientRects().length && x.offsetHeight / parseFloat(getComputedStyle(x)"
                             ".lineHeight))")
    assert hauteurs and all(round(h) == 1 for h in hauteurs)  # « Sur les 4 pages » tient sur une ligne


@pytest.mark.navigateur
def test_RF2_impression_fond_blanc_logo_clair_fiches_entieres(s, chromium):
    page = chromium.new_page(viewport={"width": 1120, "height": 900})
    page.goto(exporte(s, rive_claire(s)).as_uri())
    page.emulate_media(media="print")
    style = "getComputedStyle(document.querySelector('{}')).{}"
    assert page.evaluate(style.format("body", "backgroundColor")) == "rgb(255, 255, 255)"
    assert page.evaluate(style.format("body", "color")) == "rgb(16, 40, 58)"
    assert page.evaluate(style.format(".logo .nuit", "display")) == "none"
    assert page.evaluate(style.format(".logo .jour", "display")) == "block"
    assert set(page.evaluate("[...document.querySelectorAll('article')].map(a => getComputedStyle(a).breakInside)")) == {"avoid"}
    assert page.pdf(format="A4").startswith(b"%PDF")


# ---------- RG : non-régression ----------

def test_RG1_sources_jamais_modifiees(s):
    d = rive_claire(s)
    noms_ = ("analyse.json", "scan.json", "rapport.json")
    avant = [(d / n).read_bytes() for n in noms_]
    page_client(s, d)
    annoter(s, d, "Meta Pixel", verdict="a_confirmer")
    post_form(s, d, "annoter", cible="estimations", publicite="1 h")
    exporte(s, d)
    assert [(d / n).read_bytes() for n in noms_] == avant


# ---------- 5.4 (V3.1e du scanner) : cookies de Shopify ----------

STATS, MARKETING = "Shopify (statistiques)", "Shopify (marketing)"


def test_54_cookies_de_shopify_nommes(s):
    vue = visite([cookie("_shopify_analytics", STATS, ["accueil"]), cookie("_shopify_marketing", MARKETING, ["accueil"])])
    page = page_client(s, prospect(s, vue))
    assert titres(page) == [("a-corriger", "Publicité et ciblage"), ("a-corriger", "Mesure d'audience")]
    assert sections(page)["a-corriger"] == [MARKETING, STATS]
    puces = cartes(page, "parcours")[0][2]
    assert STATS in puces and MARKETING in puces


def test_54_aucun_bandeau_et_seulement_des_cookies_de_shopify(s):
    d = sans_bandeau()
    d["phases"]["avant_consentement"].update(trouvailles=[cookie("_shopify_analytics", STATS, ["accueil"])],
                                             hotes_contactes=[])
    dossier = prospect(s, d)
    fiche = bloc_outil(page_client(s, dossier), "Bandeau cookies absent")
    assert "alors que des outils de suivi ou des services extérieurs étaient actifs" in fiche
    assert "services extérieurs étaient contactés" not in fiche
    assert "services tiers sont contactés" not in txt(page_technique(s, dossier))
    assert BANDEAU in cles_techniques(page_technique(s, dossier))


# ---------- date de la visite en heure locale ----------

CARACAS, PARIS = timezone(timedelta(hours=-4)), timezone(timedelta(hours=1))


@pytest.mark.parametrize("texte, importee, fuseau, attendu", [
    ("2026-12-30T01:30:00", True, CARACAS, "2026-12-29T21:30:00"),  # serveur en UTC : la veille au soir, ici
    ("2026-12-29T23:30:00", True, PARIS, "2026-12-30T00:30:00"),
    ("2026-12-29T21:30:00", False, CARACAS, "2026-12-29T21:30:00"),  # visite lancée d'ici : déjà en heure locale
    ("2026-12-30T01:30:00+00:00", False, CARACAS, "2026-12-29T21:30:00"),
    ("2026-12-30T02:30:00+01:00", True, CARACAS, "2026-12-29T21:30:00"),
    ("hier", True, CARACAS, "hier"), ("", True, CARACAS, ""), ("0001-01-01T00:00:00", True, CARACAS, "0001-01-01T00:00:00")])
def test_date_conversion(texte, importee, fuseau, attendu):
    from shopify_consent.web import visite as module
    assert module.date_locale(texte, importee, fuseau) == attendu


@pytest.mark.skipif(not hasattr(time, "tzset"), reason="le fuseau du système ne se change pas sous Windows")
def test_date_visite_importee_un_soir(s, monkeypatch):
    monkeypatch.setenv("TZ", "CAR4")
    time.tzset()
    try:
        d = scan()
        d["date"] = "2026-12-30T01:30:00"
        dossier = prospect(s, d)
        r = rapport_json(dossier)
        for version, jour, brut in (("inconnue", "29 décembre 2026", "2026-12-29 21:30:00"),
                                    ("0.1.0", "30 décembre 2026", "2026-12-30 01:30:00")):
            r["sources"][0]["version_outil"] = version
            (dossier / "rapport.json").write_bytes(octets(r))
            assert f"ouverts le {jour} depuis la France" in txt(page_client(s, dossier))
            assert f"Date de la visite : {brut}" in txt(page_technique(s, dossier))
    finally:
        monkeypatch.undo()
        time.tzset()


# ---------- documentation ----------

def test_README_rapport_client():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    web = readme.split("## Interface web\n", 1)[1].split("\n## ", 1)[0]
    limites_ = readme.split("## Limites connues", 1)[1].split("\n## ", 1)[0]
    for mot in ("À identifier", "a_identifier", "estimations", "==mot=="):
        assert mot in web, mot
    for mot in ("heure locale", "UTC", "pixels"):
        assert mot in limites_, mot
    assert "identique à celui de la V2.12" not in readme


def test_polices_licence_jointe():
    texte = (ROOT / "src" / "shopify_consent" / "web" / "charte.py").read_text(encoding="utf-8")
    for mot in ("SIL OPEN FONT LICENSE", "Inter", "Space Grotesk", "IBM Plex Mono"):
        assert mot in texte, mot
