"""Critères AD de la V3.1f du scanner (validés le 01/01/2027) : l'étape « Ajout au panier » et le panier rempli dans le
rapport technique, la version client et les données de la vidéo. Une visite d'avant la V3.1f garde son rapport."""
import re

import pytest

from test_web_rapport_client import ROLES, cookie, requete, visite
from test_web_v27 import get, s, txt  # noqa: F401
from test_web_v28 import base, ligne, page_client, page_technique, rapport_main, verifier_sans_jargon
from test_web_v40 import scan
from test_web_v41 import PD1, cartes, limites, prospect
from test_web_video import donnees, faux  # noqa: F401

AVEC_AJOUT = ("Le diagnostic visite la page d'accueil, une collection, une fiche produit et le panier, après y avoir ajouté "
              "un article, sans passer commande. Les traceurs qui ne se déclenchent qu'au paiement, dans le compte client ou "
              "sur d'autres pages ne sont pas couverts.")
ETAPES = ["accueil", "collection", "produit", "ajout", "panier"]


def avec_ajout(d, statut="fait", raison=None, avant=True, apres=True):
    """La même visite, faite par un scanner qui ajoute au panier."""
    etape = {"role": "ajout", "adresse": "https://exemple.fr/products/tasse", "statut": statut}
    if raison:
        etape["raison"] = raison
    d["pages_visitees"].insert(3, etape)
    d["pages_visitees"][4]["rempli"] = {"avant_consentement": avant, "apres_refus": apres}
    return d


def visite_ajout(**options):
    return avec_ajout(visite(
        [requete("connect.facebook.net", "Meta Pixel", ETAPES), requete("bat.bing.com", "Microsoft Ads", ROLES),
         requete("analytics.tiktok.com", "TikTok Pixel", ["ajout"]), requete("static.klaviyo.com", "Klaviyo", ["panier"])],
        [cookie("_ttp", "TikTok Pixel", ["ajout"])]), **options)


# ---------- AD2 : ajout réussi ----------

def test_AD2_page_par_page_ajout_entre_la_fiche_et_le_panier_rempli(s):
    page = page_client(s, prospect(s, visite_ajout()))
    vues = cartes(page, "pages")
    assert [nom for nom, _, _ in vues] == ["Accueil", "Collection", "Fiche produit", "Ajout au panier", "Panier rempli"]
    assert vues[3][1] == "2 outils" and "Pixel TikTok" in vues[3][2] and "Pixel Meta" in vues[3][2]
    assert "Klaviyo" in vues[4][2] and "Panier vide" not in txt(page)
    verifier_sans_jargon(page)


def test_AD2_l_ajout_n_est_pas_une_page(s):
    page = page_client(s, prospect(s, visite_ajout()))
    un, _, trois = cartes(page, "parcours")
    assert un[0] == "1 · Un visiteur parcourt 4 pages" and trois[0] == "3 · Il refuse et revoit les 4 pages"
    assert "5 pages" not in txt(page)
    assert ligne(page, "Balise Microsoft Advertising")["Avant l'accord"] == "Actif · Sur les 4 pages"
    assert ligne(page, "Pixel Meta (Facebook, Instagram)")["Avant l'accord"] == "Actif · Sur les 4 pages"
    assert ligne(page, "Pixel TikTok") == {"Avant l'accord": "Actif · Ajout au panier", "Après un refus": "Redépose un cookie"}
    assert "Accueil, collection, fiche produit et panier rempli, ouverts" in txt(page)


def test_AD2_rapport_technique(s):
    page = page_technique(s, prospect(s, visite_ajout()))
    table = re.search(r'<table class="pages">(.*?)</table>', page, re.S).group(1)
    lignes = [[txt(c) for c in re.findall(r"<td>(.*?)</td>", l, re.S)][:2] for l in re.findall(r"<tr>(.*?)</tr>", table, re.S)]
    assert lignes[1:] == [["Accueil", "visitée"], ["Collection", "visitée"], ["Fiche produit", "visitée"],
                          ["Ajout au panier", "fait"], ["Panier", "visité, rempli"]]
    lisible = txt(page)
    assert "Les 4 pages, Ajout au panier" in lisible and "Les 5 pages" not in lisible
    assert "Revient : cookie _ttp (Ajout au panier)" in lisible


# ---------- AD3 : ajout non abouti ----------

@pytest.mark.parametrize("statut,raison,phrase", [
    ("sans_objet", "produit épuisé ou option à choisir", "Le produit visité était épuisé, ou demandait de choisir une option."),
    ("sans_objet", "aucun bouton d'ajout reconnu", "Aucun bouton d'ajout n'a été reconnu sur la fiche produit."),
    ("sans_objet", "aucune fiche produit", "Aucune fiche produit n'a pu être ouverte."),
    ("sans_objet", "fiche produit non visitée", "Aucune fiche produit n'a pu être ouverte."),
    ("echec", "bouton recouvert", "Un élément de la page recouvrait le bouton, peut-être votre bandeau cookies."),
    ("echec", "raison <b>jamais vue</b>", "La boutique n'a pas confirmé l'ajout.")])
def test_AD3_ajout_non_fait_la_raison_est_dite_et_le_panier_est_vide(s, statut, raison, phrase):
    d = avec_ajout(visite([requete("connect.facebook.net", "Meta Pixel", ROLES)]), statut, raison, avant=False, apres=False)
    page = page_client(s, prospect(s, d))
    ajout, panier = cartes(page, "pages")[3:]
    assert ajout[:2] == ("Ajout au panier", "N'a pas pu être fait") and phrase in ajout[2]
    assert panier[0] == "Panier vide" and "Panier rempli" not in txt(page)
    assert limites(page)[1] == PD1 and AVEC_AJOUT not in limites(page)
    assert not any("non visitée" in l for l in limites(page))  # les 4 pages l'ont été
    assert "jamais vue" not in page


def test_AD3_technique_raison_du_scanner_echappee(s):
    d = avec_ajout(scan(), "echec", "raison <b>à part</b>", avant=False, apres=False)
    page = page_technique(s, prospect(s, d))
    assert "non fait : raison <b>à part</b>" in txt(page).replace("&lt;", "<").replace("&gt;", ">")
    assert "<b>à part</b>" not in page and "visité, vide" in txt(page)


def test_AD3_un_ajout_rate_ne_fait_pas_douter_du_bandeau(s):
    d = avec_ajout(visite([]), "echec", "bouton recouvert", avant=False, apres=None)
    d["bandeau"].update(detecte=False, type=None, refus_premier_niveau=None, page=None, demande_par_shopify=None)
    d["phases"]["apres_refus"].update(statut="impossible", raison="aucun bandeau")
    assert cartes(page_client(s, prospect(s, d)), "parcours")[1][1] == "Aucun bandeau affiché"


# ---------- AD4 : limites ----------

def test_AD4_phrase_des_limites_apres_un_ajout_reussi(s):
    portee = limites(page_client(s, prospect(s, visite_ajout())))
    assert portee[1] == AVEC_AJOUT and PD1 not in portee and not any("n'a pas pu être vérifié" in l for l in portee)


@pytest.mark.parametrize("avant,apres,statut,phrase", [
    (True, False, "echec", "L'ajout au panier n'a pas pu être vérifié après le refus."),
    (False, True, "echec", "L'ajout au panier n'a pas pu être vérifié avant l'accord du visiteur.")])
def test_AD4_ajout_reussi_dans_une_seule_phase_l_autre_est_dite(s, avant, apres, statut, phrase):
    page = page_client(s, prospect(s, visite_ajout(statut=statut, raison="bouton recouvert", avant=avant, apres=apres)))
    assert limites(page)[1:3] == [AVEC_AJOUT, phrase]
    assert cartes(page, "pages")[4][0] == ("Panier rempli" if avant else "Panier vide")
    if avant:  # l'ajout d'avant l'accord a réussi : sa carte montre ses outils
        assert cartes(page, "pages")[3][1] == "2 outils"


def test_AD4_refus_non_teste_rien_de_plus(s):
    d = visite_ajout(apres=None)
    d["bandeau"].update(refus_premier_niveau=False)
    d["phases"]["apres_refus"].update(statut="impossible", raison="refus absent", trouvailles=[], hotes_contactes=[])
    portee = limites(page_client(s, prospect(s, d)))
    assert portee[1] == AVEC_AJOUT and not any("n'a pas pu être vérifié" in l for l in portee)


def test_AD4_la_video_sait_si_un_article_a_ete_ajoute(s, faux):
    assert donnees(s, prospect(s, visite_ajout()), faux)["pages"] == {"visitees": 4, "non_visitees": [], "ajout": True}


def test_AD4_video_sans_ajout_reussi(s, faux):
    d = avec_ajout(scan(), "echec", "bouton recouvert", avant=False, apres=False)
    assert donnees(s, prospect(s, d), faux)["pages"] == {"visitees": 4, "non_visitees": []}


# ---------- AD1 : anciennes et nouvelles visites ----------

def test_AD1_une_visite_d_avant_garde_son_rapport(s):
    page = page_client(s, prospect(s, scan()))
    assert [nom for nom, _, _ in cartes(page, "pages")] == ["Accueil", "Collection", "Fiche produit", "Panier vide"]
    assert limites(page)[1] == PD1 and "Ajout au panier" not in rapport_main(page)


@pytest.mark.parametrize("rempli", ["oui", True, {"avant_consentement": "oui", "apres_refus": None},
                                    {"avant_consentement": True}])
def test_AD1_forme_inattendue_du_panier_refusee(s, rempli):
    d = visite_ajout()
    d["pages_visitees"][4]["rempli"] = rempli
    dossier = prospect(s, d)
    assert "visite illisible : « rempli »" in get(s, base(dossier)).lisible


def test_AD1_le_bandeau_n_est_jamais_sur_l_etape_ajout(s):
    d = visite_ajout()
    d["bandeau"]["page"] = "ajout"
    assert "visite illisible : « page »" in get(s, base(prospect(s, d))).lisible
