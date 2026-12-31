"""Critères V4b : annotations des outils de la visite (VC), export client qui réunit le thème et la visite (VD), raison
d'une visite impossible dans l'export (D4, VA10). Attentes adaptées au rapport client unique (RG2).

Les visites viennent de tests/fixtures/visites_v4/ (écrites par le vrai scanner).
"""
import json
import re

import pytest

from test_web_v27 import FIXTURES, ROOT, analyse_type, ecrire_rapport, get, s, txt, vide  # noqa: F401
from test_web_v28 import (LIMITES_THEME, annoter, base, bloc_outil, cles_techniques, ligne, page_client, page_technique,
                          post_form, rapport_main, resume, sections, trouvaille, verifier_sans_jargon)
from test_web_v40 import GA4, GTM, fusionne, importer, octets, rapport_json, scan

BANDEAU = "constat:bandeau"
BALISE = "Google (balise non identifiée)"
META = trouvaille("Meta Pixel", "fbq(")
PD1 = ("Le diagnostic visite la page d'accueil, une collection, une fiche produit et le panier vide, sans rien ajouter au "
       "panier ni passer commande. Les traceurs qui ne se déclenchent qu'au paiement, après un ajout au panier, dans le "
       "compte client ou sur d'autres pages ne sont pas couverts.")
PIXELS = "Les pixels installés dans Shopify qui ne se sont pas déclenchés pendant la visite ne sont pas couverts."


# ---------- outils ----------

def prospect(s, visite=None, nom="prospect"):
    """Un rapport qui n'a que la visite."""
    d = fusionne(s, visite=visite, nom=nom)
    r = rapport_json(d)
    r["sources"] = [x for x in r["sources"] if x["type"] == "dynamique"]
    (d / "rapport.json").write_bytes(octets(r))
    (d / "analyse.json").unlink()
    return d


def theme_seul(s, trouvailles=(META,), non_analyses=(), nom="theme"):
    a = analyse_type(trouvailles)
    a["non_analyses"] = [{"fichier": f, "raison": "JSON invalide"} for f in non_analyses]
    return ecrire_rapport(s.donnees, "Client", f"2026-12-16_100000_{nom}", a, boutique="exemple.fr")


def sans_bandeau():
    d = scan()
    d["bandeau"].update(detecte=False, type=None, refus_premier_niveau=None, page=None, demande_par_shopify=None)
    d["constats"] = [{"code": "aucun_bandeau_pays", "texte": "aucun bandeau pour ce pays"}]
    d["phases"]["apres_refus"].update(statut="impossible", raison="aucun bandeau", trouvailles=[], hotes_contactes=[])
    return d


def refus_respecte(contactes=()):
    d = scan()
    d["phases"]["apres_refus"].update(trouvailles=[], hotes_contactes=list(contactes))
    return d


def rien_avant():
    d = refus_respecte()
    d["phases"]["avant_consentement"].update(trouvailles=[], hotes_contactes=[])
    return d


def annotations(d):
    return json.loads((d / "annotations.json").read_bytes())


def bloc_technique(page, cle):
    from html import escape
    m = re.search(rf'<section class="outil[^"]*" data-cle="{re.escape(escape(cle))}">.*?</section>', page, re.S)
    assert m, f"outil « {cle} » absent"
    return m.group(0)


def classe(page, nom):
    """Texte de l'élément <p> ou <ul> de cette classe, None s'il est absent."""
    m = re.search(rf'<(p|ul) class="{nom}">(.*?)</\1>', page, re.S)
    return txt(m.group(2)) if m else None


def cartes(page, classe):
    """[(intitulé, phrase principale, texte entier)] des étapes (« parcours ») ou des pages (« pages »)."""
    m = re.search(rf'<ol class="etapes {classe}">(.*?)</ol>', page, re.S)
    return [(txt(re.search(r'<p class="lab">(.*?)</p>', li, re.S).group(1)),
             txt(re.search(r'<p class="gros">(.*?)</p>', li, re.S).group(1)), " ".join(txt(li.replace("<", " <")).split()))
            for li in re.split(r'<li class="carte[^"]*">', m.group(1))[1:]] if m else []


def lignes_pages(page):
    return [f"{nom} : {gros}" for nom, gros, _ in cartes(page, "pages")]


def limites(page):
    m = re.search(r'<section class="limites">(.*?)</section>', page, re.S)
    return [txt(x) for x in re.findall(r"<li>(.*?)</li>", m.group(1), re.S)]


# ---------- VC : annotations ----------

def test_VC1_visite_seule_ses_outils_s_annotent(s):
    d = prospect(s)
    page = page_technique(s, d)
    cles = set(cles_techniques(page))
    assert {"Meta Pixel", "Microsoft UET", "Klaviyo", BALISE, "tiers non identifié|tiers-inconnu.example", "CMP (OneTrust)",
            "bibliothèque (CDN public)|code.jquery.com"} <= cles
    assert "Fiche produit" in txt(bloc_technique(page, "Klaviyo")) and "Les 4 pages" in txt(bloc_technique(page, "Meta Pixel"))
    r = annoter(s, d, "Klaviyo", verdict="exempte", priorite="basse", note_interne="à revoir")
    assert r.status == 303
    assert annotations(d)["outils"] == {"Klaviyo": {"verdict": "exempte", "priorite": "basse", "note_interne": "à revoir"}}
    assert "Klaviyo" in sections(page_client(s, d))["deja-en-regle"]
    assert ligne(page_client(s, d), "Balise Google")["Avant l'accord"] == "Actif · Sur les 4 pages"


def test_VC1_visite_seule_ajouter_supprimer_exporter(s):
    d = prospect(s)
    assert post_form(s, d, "ajouter", nom="Outil vu à la main", categorie="publicite", situation="avant").status == 303
    assert "Outil vu à la main" in page_client(s, d)
    assert post_form(s, d, "supprimer", id="m1").status == 303
    assert "Outil vu à la main" not in page_client(s, d)
    assert post_form(s, d, "exporter").status == 303
    export, = (d / "exports").iterdir()
    assert rapport_main(export.read_text(encoding="utf-8")) == rapport_main(page_client(s, d))


def test_VC1_outil_du_theme_et_de_la_visite_une_seule_ligne_deux_preuves(s):
    d = fusionne(s, [GA4, META])
    cles = cles_techniques(page_technique(s, d))
    assert cles.count("GA4") == 1 and cles.count("Meta Pixel") == 1 and BALISE not in cles
    client = ligne(page_client(s, d), "Google Analytics 4")
    assert client["Dans le thème"] == "Présent, n'attend pas l'accord" and client["Avant l'accord"].startswith("Actif")
    client = ligne(page_client(s, d), "Klaviyo")
    assert client["Dans le thème"] == "Pas dans le thème" and client["Avant l'accord"].startswith("Actif")


def test_VC1_la_visite_prime_sur_le_statut_du_theme(s):
    attend = trouvaille("Meta Pixel", "fbq(", statut="conditionne")
    assert sections(page_client(s, theme_seul(s, [attend]))) == {"deja-en-regle": ["Pixel Meta (Facebook, Instagram)"]}
    d = fusionne(s, [attend])
    assert "Pixel Meta (Facebook, Instagram)" in sections(page_client(s, d))["a-corriger"]


def test_VC1_outil_du_theme_non_vu_pendant_la_visite_a_confirmer_ou_en_regle(s):
    d = fusionne(s, [trouvaille("Hotjar", "https://static.hotjar.com/c/x.js", statut="conditionne"),
                     trouvaille("Pinterest", "https://s.pinimg.com/ct/core.js")])
    page = page_client(s, d)
    assert "Hotjar" in sections(page)["deja-en-regle"] and "Balise Pinterest" in sections(page)["a-confirmer"]
    assert ligne(page, "Balise Pinterest")["Avant l'accord"] == "Pas observé"


def test_VC1_balise_google_ambigue_n_accuse_pas_un_outil_en_regle(s):
    """GTM et GA4 sont dans le thème, un seul attend l'accord : la visite ne dit pas laquelle des deux balises elle a vue."""
    d = fusionne(s, [dict(GA4, statut="conditionne"), GTM])
    page = page_client(s, d)
    assert "Google Analytics 4" in sections(page)["deja-en-regle"] and "Google Tag Manager" in sections(page)["a-corriger"]


def test_VC1_balise_google_ambigue_les_deux_en_regle_a_confirmer(s):
    d = fusionne(s, [dict(GA4, statut="conditionne"), dict(GTM, statut="conditionne")])
    assert {"Google Analytics 4", "Google Tag Manager"} <= set(sections(page_client(s, d))["a-confirmer"])


@pytest.mark.parametrize("verdict, alerte", [("conforme", True), ("faux_positif", True), ("exempte", False),
                                             ("a_corriger", False)])
def test_VC1_verdict_contredit_par_la_visite_signale(s, verdict, alerte):
    d = prospect(s)
    assert annoter(s, d, "Klaviyo", verdict=verdict).status == 303
    assert ('class="alerte"' in bloc_technique(page_technique(s, d), "Klaviyo")) is alerte
    assert 'class="alerte"' not in page_client(s, d)


@pytest.mark.parametrize("visite, nom, section", [
    (sans_bandeau, "Bandeau cookies absent", "a-corriger"),
    (lambda: scan("sans_refus.json"), "Refus absent du premier écran du bandeau", "a-confirmer")])
def test_VC2_constat_du_bandeau_ligne_annotable(s, visite, nom, section):
    d = prospect(s, visite())
    assert cles_techniques(page_technique(s, d)).count(BANDEAU) == 1
    assert nom in sections(page_client(s, d))[section]
    texte = bloc_outil(page_client(s, d), nom)
    assert "Pourquoi c'est un risque" in texte and "Solution proposée" in texte and "Avant l'accord" not in texte
    assert annoter(s, d, BANDEAU, verdict="conforme", nom="Bandeau vu avec le client").status == 303
    assert "Bandeau vu avec le client" in sections(page_client(s, d))["deja-en-regle"]
    assert annotations(d)["outils"][BANDEAU] == {"verdict": "conforme", "nom": "Bandeau vu avec le client"}


def test_VC2_aucun_constat_aucune_ligne(s):
    d = prospect(s, refus_respecte())
    assert BANDEAU not in cles_techniques(page_technique(s, d))
    assert annoter(s, d, BANDEAU, verdict="conforme").status == 400
    assert BANDEAU not in cles_techniques(page_technique(s, theme_seul(s)))


def test_VC2_le_constat_n_est_pas_compte_comme_un_outil(s):
    sans_constat = scan("sans_refus.json")
    sans_constat["constats"] = []
    avec, sans = prospect(s, scan("sans_refus.json"), nom="avec"), prospect(s, sans_constat, nom="sans")
    assert BANDEAU in cles_techniques(page_technique(s, avec)) and BANDEAU not in cles_techniques(page_technique(s, sans))
    assert resume(page_client(s, avec)) == resume(page_client(s, sans))


def test_VC2_refus_ignore_dit_sans_fiche_ni_annotation(s):
    """RA1 fixe la liste des fiches : le refus ignoré est dit par le résumé et par chaque outil, pas par une fiche."""
    d = prospect(s)
    assert BANDEAU not in cles_techniques(page_technique(s, d))
    assert "Refus du visiteur non respecté" in txt(page_technique(s, d))
    assert "Après un refus, 1 redépose un cookie et 2 sont encore contactés." in resume(page_client(s, d))
    assert annoter(s, d, "Meta Pixel", verdict="exempte").status == 303  # seul outil dont un cookie revient
    assert "Refus du visiteur non respecté" not in txt(page_technique(s, d)) and "redépose" not in resume(page_client(s, d))


def test_VC3_annotations_gardees_quand_la_visite_arrive(s):
    d = theme_seul(s, [META, GA4, trouvaille("tiers non identifié", "https://cdn.tiers-inconnu.example/a.js")])
    cles = cles_techniques(page_technique(s, d))
    for cle in cles:
        assert annoter(s, d, cle, verdict="a_confirmer", nom=f"Nom {cles.index(cle)}", note_interne="n").status == 303
    avant = (d / "annotations.json").read_bytes()
    assert importer(s, d, (FIXTURES / "visites_v4" / "complete.json").read_bytes()).status == 303
    assert (d / "annotations.json").read_bytes() == avant
    page = page_technique(s, d)
    assert set(cles) <= set(cles_techniques(page))
    for i, cle in enumerate(cles):
        assert f"Nom {i}" in txt(bloc_technique(page, cle)) and "a_confirmer" in txt(bloc_technique(page, cle))


# ---------- VD1 : un seul export ----------

def test_VD1_resume_et_pages(s):
    page = page_client(s, fusionne(s, [META, GA4, trouvaille("Pinterest", "https://s.pinimg.com/ct/core.js")]))
    texte = resume(page)
    # Meta, Microsoft, Klaviyo et Google Analytics 4 ; ni le service inconnu, ni le bandeau, ni jQuery, ni Pinterest (non vu)
    assert texte == ("4 outils de suivi se déclenchent avant l'accord du visiteur. Après un refus, 1 redépose un cookie et 2 sont "
                     "encore contactés.")
    assert lignes_pages(page) == ["Accueil : 3 outils", "Collection : 3 outils", "Fiche produit : 4 outils",
                                  "Panier vide : 3 outils"]
    assert ligne(page, "Klaviyo")["Avant l'accord"] == "Actif · Fiche produit"
    assert ligne(page, "Google Analytics 4")["Avant l'accord"] == "Actif · Sur les 4 pages"


def test_VD1_un_seul_outil_et_outil_ajoute_a_la_main(s):
    d = rien_avant()
    d["phases"]["avant_consentement"]["trouvailles"] = [
        t for t in scan()["phases"]["avant_consentement"]["trouvailles"] if t["traceur"] == "Klaviyo"]
    d = prospect(s, d)
    assert post_form(s, d, "ajouter", nom="Vu à la main", categorie="publicite", situation="avant").status == 303
    page = page_client(s, d)
    assert resume(page) == ("1 outil de suivi se déclenche avant l'accord du visiteur. S'y ajoute 1 outil constaté "
                            "manuellement.")
    assert "Fiche produit : 1 outil" in lignes_pages(page)
    assert "Accueil : Aucun outil de suivi observé" in lignes_pages(page)


def test_VD1_aucun_outil(s):
    page = page_client(s, prospect(s, rien_avant()))
    assert resume(page) == "Aucun outil de suivi ne s'est déclenché avant l'accord du visiteur sur les 4 pages visitées."


def test_VD1_outil_a_confirmer_mais_vu_reste_compte(s):
    """« Aucun outil ne s'est déclenché » serait faux si l'outil vu est seulement à confirmer."""
    d = rien_avant()
    d["phases"]["avant_consentement"]["trouvailles"] = [
        t for t in scan()["phases"]["avant_consentement"]["trouvailles"] if t["traceur"] == "Klaviyo"]
    d = prospect(s, d)
    assert annoter(s, d, "Klaviyo", verdict="a_confirmer").status == 303
    assert "1 outil de suivi se déclenche" in resume(page_client(s, d))
    assert annoter(s, d, "Klaviyo", verdict="exempte").status == 303
    assert "Aucun outil de suivi" in resume(page_client(s, d))


def test_VD1_balise_google_ambigue_comptee_une_fois(s):
    seule = resume(page_client(s, fusionne(s, [GA4], nom="une")))
    page = page_client(s, fusionne(s, [GA4, GTM], nom="deux"))
    assert seule.startswith("4 outils de suivi") and resume(page) == seule
    assert "Accueil : 3 outils" in lignes_pages(page)


def test_VD1_pages_non_visitees(s):
    page = page_client(s, prospect(s, scan("sans_refus.json")))
    lignes = lignes_pages(page)
    assert "Collection : Aucune collection trouvée" in lignes and "Panier vide : N'a pas pu être ouverte" in lignes
    assert "accès refusé" not in page  # la raison technique reste dans la vue technique


@pytest.mark.parametrize("visite, bandeau, refus", [
    (scan, "Le refus est proposé", "1 outil redépose un cookie"),
    (refus_respecte, "Le refus est proposé", "Aucun outil ne revient"),
    (lambda: refus_respecte(["bat.bing.com"]), "Le refus est proposé", "1 outil est encore contacté, sans cookie"),
    (lambda: scan("sans_refus.json"), "Le refus n'est pas visible dès le premier écran (à vérifier)", "Non testé"),
    (sans_bandeau, "Aucun bandeau affiché", "Non testé")])
def test_VD1_refus(s, visite, bandeau, refus):
    page = page_client(s, prospect(s, visite()))
    assert [gros for _, gros, _ in cartes(page, "parcours")][1:] == [bandeau, refus]


def test_VD1_bandeau_en_faux_positif_plus_de_phrase_qui_accuse(s):
    d = prospect(s, sans_bandeau())
    assert annoter(s, d, BANDEAU, verdict="faux_positif").status == 303
    page = page_client(s, d)
    assert "Aucun bandeau" not in page and "Bandeau cookies absent" not in page


@pytest.mark.parametrize("visite", [scan, sans_bandeau, lambda: scan("sans_refus.json")])
def test_VD1_ni_jargon_ni_methode(s, visite):
    for d in (prospect(s, visite()), fusionne(s, [META, GA4, GTM], visite=visite())):
        verifier_sans_jargon(page_client(s, d), s.jeton)


def test_VD1_valeurs_de_la_visite_echappees(s):
    d = scan()
    piege = "<script>alert(1)</script>"
    for t in d["phases"]["avant_consentement"]["trouvailles"]:
        if t["traceur"] in ("Klaviyo", "tiers non identifié"):
            t["traceur"] = t["hote"] = piege
    d["region_mesuree"] = d["bandeau"]["type"] = piege
    dossier = prospect(s, d)
    for page in (page_client(s, dossier), page_technique(s, dossier)):
        assert "<script" not in page.lower()


# ---------- VD2, VD3 : portée ----------

def test_VD2_VD3_portee_du_prospect(s):
    d = prospect(s)
    portee = limites(page_client(s, d))
    assert portee[:2] == [PIXELS, PD1]
    assert "Sans votre thème, je vois les outils qui se déclenchent, pas l'endroit d'où ils viennent." in portee
    assert portee[-1].endswith("Il ne constitue pas un avis juridique.")
    assert "Dans le thème" not in page_client(s, d)


def test_VD3_portee_theme_et_visite(s):
    portee = limites(page_client(s, fusionne(s, [META])))
    assert portee[:2] == [PIXELS, PD1] and portee[-1].endswith("Il ne constitue pas un avis juridique.")
    assert not [p for p in portee if "Sans votre thème" in p or "non visitée" in p]


def test_VD3_pages_manquantes_dites_dans_la_portee(s):
    portee = limites(page_client(s, prospect(s, scan("sans_refus.json"))))
    assert "Pages non visitées cette fois : collection, panier." in portee


def test_VD_date_de_la_visite(s):
    assert "ouverts le 29 décembre 2026 depuis la France comme un nouveau visiteur" in txt(page_client(s, prospect(s)))
    page = txt(page_client(s, prospect(s, scan("sans_refus.json"), nom="region")))  # région non mesurée
    assert "ouverts le 29 décembre 2026 comme un nouveau visiteur" in page and "depuis la France" not in page


# ---------- VD5 : thème seul (VD4, export identique à la V2.12, est remplacé par la nouvelle présentation) ----------


@pytest.mark.parametrize("fichiers, attendu", [
    (["templates/a.json"], "1 fichier de votre thème n'a pas pu être lu : ce diagnostic ne le couvre pas."),
    (["templates/a.json", "snippets/b.liquid"],
     "2 fichiers de votre thème n'ont pas pu être lus : ce diagnostic ne les couvre pas.")])
@pytest.mark.parametrize("avec_visite", [False, True])
def test_VD5_fichiers_non_lus(s, fichiers, attendu, avec_visite):
    d = theme_seul(s, non_analyses=fichiers)
    if avec_visite:
        assert importer(s, d, (FIXTURES / "visites_v4" / "complete.json").read_bytes()).status == 303
    page = page_client(s, d)
    assert classe(page, "incomplet") == attendu
    assert "templates/a.json" not in page and "JSON invalide" not in page


def test_VD5_theme_lu_en_entier(s):
    assert classe(page_client(s, theme_seul(s)), "incomplet") is None
    assert classe(page_client(s, prospect(s)), "incomplet") is None


# ---------- D4, VA10 : visite impossible ----------

@pytest.mark.parametrize("raison, extrait", [
    ("protegee", "protégée par un mot de passe"), ("injoignable", "n'a pas répondu"),
    ("anti_robot", "a refusé l'accès"), ("delai", "trop de temps"), ("region_hors_pays", "depuis la France"),
    ("incomplete", "n'est pas allée au bout")])
def test_D4_la_portee_dit_pourquoi_la_visite_manque(s, raison, extrait):
    d = theme_seul(s)
    normal = page_client(s, d)
    (d / "visite-impossible.json").write_bytes(octets({
        "adresse": "https://exemple.fr/", "pays": "FR", "date": "2026-12-16T10:05:00", "raison": raison,
        "message": "message technique du scanner"}))
    page = page_client(s, d)
    assert tuple(limites(page)) == LIMITES_THEME
    assert extrait in cartes(page, "parcours")[2][2] and "Non faite" in txt(page)
    assert "message technique" not in page and "serveur en France" not in page
    assert sections(page_client(s, d)) == sections(normal) and resume(page_client(s, d)) == resume(normal)
    assert post_form(s, d, "exporter").status == 303
    export, = (d / "exports").iterdir()
    assert extrait in txt(export.read_text(encoding="utf-8"))


def test_VA10_fichier_d_echec_illisible_version_client_refusee(s):
    d = theme_seul(s)
    (d / "visite-impossible.json").write_bytes(b"{")
    for r in (get(s, base(d) + "/client"), post_form(s, d, "exporter")):
        assert r.status == 409 and "visite-impossible.json illisible" in r.lisible
    assert not (d / "exports").exists()


# ---------- visite illisible ----------

def test_visite_illisible_version_client_refusee_et_la_vue_technique_le_dit(s):
    casse = scan()
    del casse["phases"]
    d = fusionne(s, [META], visite=casse)
    for r in (get(s, base(d) + "/client"), post_form(s, d, "exporter")):
        assert r.status == 409 and "scan.json" in r.lisible and "« phases »" in r.lisible
    page = txt(page_technique(s, d))
    assert "visite illisible : « phases »" in page and "La version client est bloquée" in page
    assert annoter(s, d, "Meta Pixel", note_interne="n").status == 303  # le thème reste annotable


def test_README_V4b():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    limites = readme.split("## Limites connues", 1)[1].split("\n## ", 1)[0]
    for mot in ("constat:bandeau", "version client"):
        assert mot in readme, mot
    assert "avant la V4b" not in readme and "ni annotée ni exportée" not in readme
    assert "pixels" in limites and "balise Google" in limites
