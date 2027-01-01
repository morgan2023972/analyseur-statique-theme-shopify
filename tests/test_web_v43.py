"""Critères AH de la V3.1g du scanner (validés le 01/01/2027) : « il accepte » et « il change d'avis » dans le rapport
technique, la version client et les données de la vidéo. Une visite d'avant la V3.1g garde son rapport.

`visites_v4/quatre_scenarios.json` est un vrai scan.json, écrit par le scanner devant sa boutique factice : deux outils
attendent l'accord, et l'un d'eux repose son cookie après le changement d'avis."""
import re

import pytest

from test_web_rapport_client import ROLES, cookie, requete, visite
from test_web_v27 import get, txt
from test_web_v28 import annoter, base, ligne, page_client, page_technique, resume, sections, verifier_sans_jargon
from test_web_v40 import GA4, GTM, fusionne, scan
from test_web_v41 import cartes, prospect
from test_web_video import donnees, faux, s  # noqa: F401

META = requete("connect.facebook.net", "Meta Pixel", ROLES)
TIKTOK = requete("analytics.tiktok.com", "TikTok Pixel", ROLES)
KLAVIYO = requete("static.klaviyo.com", "Klaviyo", ["produit"])
TTP = cookie("_ttp", "TikTok Pixel", ["produit"])
INCONNU = requete("widget-tchat.example", "tiers non identifié", ROLES)


def phase(trouvailles=(), hotes=(), **cles):
    return {"statut": "fait", "trouvailles": list(trouvailles), "hotes_contactes": list(hotes), "clics": 1,
            "pages_non_vues": [], **cles}


def impossible(raison):
    return {"statut": "impossible", "raison": raison, "trouvailles": [], "hotes_contactes": []}


def quatre(avant=(), accord=(TIKTOK, KLAVIYO), revient=(), contactes=(), **cles):
    """Une visite des quatre scénarios ; revient : cookies reposés après le changement d'avis."""
    d = visite(avant)
    d["phases"]["apres_acceptation"] = phase(accord, [t["hote"] for t in accord if t["type"] == "requete"])
    d["phases"]["apres_retrait"] = phase(revient, contactes, **{"clics": 2, "cookies_restants": [], **cles})
    return d


def parcours(page):
    return cartes(page, "parcours")


# ---------- AH1 : anciennes et nouvelles visites ----------

def test_AH1_une_visite_d_avant_garde_ses_trois_etapes(s):
    d = prospect(s, scan())
    assert [c[0][:1] for c in parcours(page_client(s, d))] == ["1", "2", "3"]
    assert "changement d'avis" not in txt(page_technique(s, d)) and "S'il change d'avis" not in page_client(s, d)


def test_AH1_la_visite_ecrite_par_le_scanner_est_lue(s):
    page = page_client(s, prospect(s, scan("quatre_scenarios.json")))
    quatre_, cinq = parcours(page)[3:]
    assert quatre_[1] == "2 outils attendaient son accord" and "Pixel TikTok" in quatre_[2] and "Klaviyo" in quatre_[2]
    assert cinq[1] == "1 outil redépose un cookie" and "Pixel TikTok" in cinq[2]
    assert sections(page)["a-corriger"] == ["Pixel TikTok"]
    verifier_sans_jargon(page, s.jeton)


@pytest.mark.parametrize("nom,cle,valeur,cause", [
    ("apres_acceptation", "clics", "deux", "clics"), ("apres_acceptation", "clics", True, "clics"),
    ("apres_acceptation", "pages_non_vues", [{"role": "ajout", "raison": ""}], "pages_non_vues"),
    ("apres_acceptation", "trouvailles", None, "trouvailles"),
    ("apres_retrait", "statut", "peut-être", "statut"),
    ("apres_retrait", "cookies_restants", [{"nom": "_ttp"}], "cookies_restants")])
def test_AH1_forme_inattendue_refusee(s, nom, cle, valeur, cause):
    d = quatre()
    d["phases"][nom][cle] = valeur
    assert f"visite illisible : « {cause} »" in get(s, base(prospect(s, d))).lisible


def test_AH1_un_scenario_sans_l_autre_est_refuse(s):
    d = quatre()
    del d["phases"]["apres_retrait"]
    assert "visite illisible : « apres_retrait »" in get(s, base(prospect(s, d))).lisible


# ---------- AH2 et AH3 : deux étapes de plus ; après l'accord, tout est normal ----------

def test_AH2_cinq_etapes(s):
    page = page_client(s, prospect(s, quatre([META])))
    assert [c[0] for c in parcours(page)] == [
        "1 · Un visiteur parcourt 4 pages", "2 · Votre bandeau s'affiche", "3 · Il refuse et revoit les 4 pages",
        "4 · Il accepte", "5 · Il change d'avis"]
    verifier_sans_jargon(page, s.jeton)


def test_AH3_les_outils_qui_attendaient_l_accord_sont_normaux(s):
    d = prospect(s, quatre())
    page = page_client(s, d)
    accord, retrait = parcours(page)[3:]
    assert accord[1] == "2 outils attendaient son accord"
    assert "C'est normal : le visiteur a donné son accord." in accord[2]
    assert retrait[1] == "Aucun outil ne revient"
    assert sections(page).get("a-corriger", []) == [] and sections(page).get("a-confirmer", []) == []
    assert resume(page) == "Aucun outil de suivi ne s'est déclenché avant l'accord du visiteur sur les 4 pages visitées."


def test_AH3_un_outil_deja_actif_n_est_pas_dit_en_attente(s):
    page = page_client(s, prospect(s, quatre([META], accord=[META, TIKTOK])))
    accord = parcours(page)[3]
    assert accord[1] == "1 outil attendait son accord" and "Pixel TikTok" in accord[2] and "Pixel Meta" not in accord[2]
    seul = parcours(page_client(s, prospect(s, quatre([META], accord=[META]), nom="seul")))[3]
    assert seul[1] == "Aucun outil de plus"


def test_AH3_un_outil_du_theme_qui_attend_l_accord_reste_en_regle(s):
    theme = {"fichier": "layout/theme.liquid", "ligne": 3, "traceur": "TikTok",
             "url_ou_signature": "https://analytics.tiktok.com/a.js", "statut": "conditionne"}
    page = page_client(s, fusionne(s, [theme], visite=quatre()))
    assert "Pixel TikTok" in sections(page)["deja-en-regle"]


def test_AH3_services_exterieurs_comptes_a_part(s):
    accord = parcours(page_client(s, prospect(s, quatre(accord=[TIKTOK, INCONNU]))))[3]
    assert accord[1] == "1 outil attendait son accord" and "et 1 service extérieur de plus" in accord[2]


def test_AH3_la_balise_google_commune_compte_une_fois(s):
    balise = requete("www.googletagmanager.com", "Google Tag Manager", ROLES)
    accord = parcours(page_client(s, fusionne(s, [dict(GA4), dict(GTM)], visite=quatre(accord=[balise]))))[3]
    assert accord[1] == "1 outil attendait son accord" and "Balise Google" in accord[2]


# ---------- AH4 : un outil qui revient après le changement d'avis ----------

def test_AH4_il_est_a_corriger(s):
    d = prospect(s, quatre(revient=[TTP], contactes=["analytics.tiktok.com"]))
    page = page_client(s, d)
    assert sections(page)["a-corriger"] == ["Pixel TikTok"]
    assert parcours(page)[4][1] == "1 outil redépose un cookie"
    assert ligne(page, "Pixel TikTok") == {"Avant l'accord": "Pas observé", "S'il change d'avis": "Redépose un cookie"}
    assert resume(page).endswith("Après un changement d'avis, 1 outil redépose un cookie.")
    assert "Mais un outil redépose un cookie quand le visiteur change d'avis." in txt(page)
    verifier_sans_jargon(page, s.jeton)
    technique = txt(page_technique(s, d))
    assert "Changement d'avis non respecté : un outil dépose encore des cookies." in technique
    assert "Revient : cookie _ttp (Fiche produit)" in technique


def test_AH4_la_video_le_compte_dans_les_autres_points(s, faux):
    d = donnees(s, prospect(s, quatre(revient=[TTP])), faux)
    assert d["avant"] == [] and d["autres_a_corriger"] == 1 and d["apres_refus"]["reviennent"] == []


def test_AH4_un_outil_deja_montre_n_est_pas_compte_deux_fois(s, faux):
    d = donnees(s, prospect(s, quatre([TIKTOK], revient=[TTP])), faux)
    assert [x["nom"] for x in d["avant"]] == ["Pixel TikTok"] and d["autres_a_corriger"] == 0


def test_AH4_encore_contacte_sans_cookie_est_a_confirmer(s, faux):
    d = prospect(s, quatre(contactes=["analytics.tiktok.com"]))
    page = page_client(s, d)
    assert parcours(page)[4][1] == "1 outil est encore contacté, sans cookie" and "1 outil ne revient pas" in parcours(page)[4][2]
    assert sections(page)["a-confirmer"] == ["Pixel TikTok"] and sections(page).get("a-corriger", []) == []
    assert ligne(page, "Pixel TikTok")["S'il change d'avis"] == "Encore contacté, sans cookie"
    assert donnees(s, d, faux)["a_confirmer"] == 1


def test_AH4_un_service_non_identifie_est_a_identifier(s):
    t = cookie("_tchat", "tiers non identifié", ["accueil"])
    t["domaine"] = ".widget-tchat.example"
    page = page_client(s, prospect(s, quatre(accord=[INCONNU], revient=[t])))
    assert sections(page)["a-identifier"] == ["widget-tchat.example"]
    assert parcours(page)[4][1] == "Aucun outil identifié ne revient"
    assert "1 service à identifier redépose un cookie." in parcours(page)[4][2]


def test_AH4_un_outil_exempte_n_est_plus_cite(s):
    d = prospect(s, quatre(revient=[TTP]))
    annoter(s, d, "TikTok", verdict="exempte")
    page = page_client(s, d)
    assert parcours(page)[4][1] == "Aucun outil ne revient" and sections(page).get("a-corriger", []) == []
    assert "changement d'avis" not in resume(page)


# ---------- AH5 : scénario impossible ----------

@pytest.mark.parametrize("raison,phrase", [
    ("aucun bandeau détecté depuis la localisation déclarée", "Sans bandeau, il n'y a pas de choix à faire."),
    ("bouton d'acceptation non reconnu avec certitude", "Le bouton pour accepter n'a pas été reconnu avec certitude."),
    ("choix non conservé après l'acceptation (bandeau réaffiché)", "Le bandeau est revenu malgré le choix du visiteur."),
    ("le clic sur l'acceptation a échoué", "Le clic de la visite n'a pas abouti."),
    ("raison <b>jamais vue</b>", "La visite n'a pas pu aller au bout de cette étape.")])
def test_AH5_acceptation_impossible(s, raison, phrase):
    d = quatre()
    d["phases"].update(apres_acceptation=impossible(raison), apres_retrait=impossible(raison))
    dossier = prospect(s, d)
    page = page_client(s, dossier)
    for carte in parcours(page)[3:]:
        assert carte[1] == "Non testé" and phrase in carte[2]
    assert "jamais vue" not in page and "<b>jamais vue</b>" not in page_technique(s, dossier)


@pytest.mark.parametrize("raison,phrase", [
    ("aucun moyen de changer d'avis trouvé",
     "Aucun lien pour changer d'avis n'a été trouvé sur la page d'accueil (à vérifier)."),
    ("refus global absent des réglages", "Les réglages s'ouvrent, mais sans bouton pour tout refuser d'un coup.")])
def test_AH5_retrait_impossible_l_acceptation_est_gardee(s, raison, phrase):
    d = quatre()
    d["phases"]["apres_retrait"] = impossible(raison)
    d["constats"].append({"code": "aucun_moyen_changer_avis", "texte": "aucun moyen de changer d'avis trouvé (à vérifier)"})
    dossier = prospect(s, d)
    accord, retrait = parcours(page_client(s, dossier))[3:]
    assert accord[1] == "2 outils attendaient son accord" and retrait[1] == "Non testé" and phrase in retrait[2]
    assert "Aucun moyen de changer d'avis n'a été trouvé sur l'accueil (à vérifier)." in txt(page_technique(s, dossier))


def test_AH5_une_page_en_echec_dans_un_scenario_est_dite(s):
    d = quatre()
    d["phases"]["apres_acceptation"]["pages_non_vues"] = [{"role": "panier", "raison": "délai dépassé"}]
    dossier = prospect(s, d)
    assert "Page non vue à cette étape : panier." in parcours(page_client(s, dossier))[3][2]
    assert "Page non vue : Panier (délai dépassé)" in txt(page_technique(s, dossier))


# ---------- rapport technique ----------

def test_technique_clics_et_cookies_restants(s):
    d = quatre(cookies_restants=[{"nom": "_ttp", "domaine": ".exemple.fr", "traceur": "TikTok Pixel"}])
    page = page_technique(s, prospect(s, d))
    lisible = txt(page)
    assert "Clics pour faire ce choix : 1" in lisible and "Clics pour faire ce choix : 2" in lisible
    assert "juste après le retrait" in lisible and "_ttp (TikTok Pixel)" in lisible
    assert re.search(r'<table class="accord">', page) and not re.search(r'<table class="retrait">', page)


# ---------- AH6 : la vidéo ne raconte pas les deux scénarios ----------

def test_AH6_la_video_garde_son_contrat(s, faux):
    avant = donnees(s, prospect(s, visite([META]), nom="avant"), faux)
    assert donnees(s, prospect(s, quatre([META]), nom="apres"), faux) == avant
