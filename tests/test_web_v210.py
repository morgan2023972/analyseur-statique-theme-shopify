"""Critères V2.10 côté interface web (LC) : catégorie « vidéo », entrées du catalogue, situation « clic pour lire »,
sections du rapport client, fiche liée par traceur. Les thèmes sont écrits dans tmp_path ; sortie comparée en UTF-8 et LF.
"""
import pytest

from test_web_v27 import s, txt  # noqa: F401
from test_web_v28 import (RESUME_ZERO, analyser, ajouter, bloc_outil, page_client, page_technique, resume, sections,
                          theme, verifier_sans_jargon)
from test_web_v29 import VIDEO, bloc_technique, fiches_de, liens_fiches, poser

POURQUOI_VIDEO = ("Le lecteur vidéo d'un service extérieur (YouTube, Vimeo) peut déposer des cookies et suivre le "
                  "visiteur dès l'affichage de la page, avant son accord.")
QUE_FAIRE_VIDEO = "La vidéo ne doit se charger qu'après l'accord du visiteur ou lorsqu'il clique pour la lire."
SITUATION_CLIC = "Se lance seulement quand le visiteur clique"
SITUATION_CONFIRMER = "Probablement bloqué par votre bandeau, à confirmer"
SITUATION_AVANT = "Se déclenche avant le consentement"

YT = '<iframe src="https://www.youtube.com/embed/abc" width="560"></iframe>'
VIMEO = '<iframe src="https://player.vimeo.com/video/123" width="560"></iframe>'
EXTERNE = "{{ media | external_video_tag }}"
CLE_EXTERNE = "Vidéo externe (YouTube ou Vimeo)"
NOM_EXTERNE = "Vidéo YouTube ou Vimeo"


def layout(corps):
    return "<!doctype html>\n<html>\n<head>\n</head>\n<body>\n" + corps + "\n{{ content_for_layout }}\n</body>\n</html>\n"


def facade(contenu, avec_media=True):
    if avec_media:
        return "<deferred-media>\n<template>\n" + contenu + "\n</template>\n</deferred-media>"
    return "<template>\n" + contenu + "\n</template>"


# ---------- LC1, LC2 : catalogue ----------

def test_LC1_categorie_video():
    from shopify_consent.web import catalogue
    c = catalogue.CATEGORIES["video"]
    assert c.libelle == "Vidéo intégrée"
    assert c.pourquoi == POURQUOI_VIDEO
    assert c.que_faire == QUE_FAIRE_VIDEO
    assert "video" in catalogue.CATEGORIES_MANUELLES


def test_LC2_entrees_du_catalogue():
    from shopify_consent.web import catalogue
    t = catalogue.TRACEURS
    assert tuple(t["YouTube"]) == ("YouTube", "video", "Lecteur vidéo YouTube intégré à vos pages.")
    assert tuple(t["Vimeo"]) == ("Vimeo", "video", "Lecteur vidéo Vimeo intégré à vos pages.")
    assert tuple(t[CLE_EXTERNE]) == (NOM_EXTERNE, "video", "Lecteur vidéo YouTube ou Vimeo intégré à vos pages.")
    assert catalogue.SITUATIONS["clic"] == SITUATION_CLIC


def test_LC2_les_noms_sont_ceux_de_l_outil():
    from shopify_consent import detect, model
    assert detect.tracker_for_url("https://www.youtube.com/iframe_api") == "YouTube"
    assert detect.tracker_for_url("https://www.youtube.com/embed/abc") == "YouTube"
    assert detect.tracker_for_url("https://www.youtube-nocookie.com/embed/abc") == "YouTube"
    assert detect.tracker_for_url("https://player.vimeo.com/api/player.js") == "Vimeo"
    assert detect.tracker_for_url("https://player.vimeo.com/video/1") == "Vimeo"
    assert detect.tracker_for_url("https://i.vimeocdn.com/x.js") == model.INCONNU
    assert model.VIDEO_EXTERNE == CLE_EXTERNE


# ---------- LC3 : situation client ----------

def test_LC3_toutes_les_lignes_clic_pour_lire_deja_en_regle(s, tmp_path):
    page = page_client(s, analyser(s, theme(tmp_path, layout(facade(YT + "\n" + EXTERNE)))))
    assert {k: sorted(v) for k, v in sections(page).items()} == {"deja-en-regle": sorted([NOM_EXTERNE, "YouTube"])}
    for nom in ("YouTube", NOM_EXTERNE):
        assert SITUATION_CLIC in bloc_outil(page, nom)
    assert resume(page) == RESUME_ZERO
    verifier_sans_jargon(page, s.jeton)


def test_LC3_a_verifier_a_confirmer(s, tmp_path):
    page = page_client(s, analyser(s, theme(tmp_path, layout(facade(VIMEO, avec_media=False)))))
    assert sections(page) == {"a-confirmer": ["Vimeo"]}
    bloc = bloc_outil(page, "Vimeo")
    assert SITUATION_CONFIRMER in bloc and "Moyenne" in bloc
    assert resume(page) == RESUME_ZERO


def test_LC3_chargement_differe_a_confirmer(s, tmp_path):
    page = page_client(s, analyser(s, theme(tmp_path, layout('<iframe data-src="https://www.youtube.com/embed/abc"></iframe>'))))
    assert sections(page) == {"a-confirmer": ["YouTube"]}


def test_LC3_iframe_nue_a_corriger_priorite_haute(s, tmp_path):
    page = page_client(s, analyser(s, theme(tmp_path, layout(YT))))
    assert sections(page) == {"a-corriger": ["YouTube"]}
    bloc = bloc_outil(page, "YouTube")
    assert SITUATION_AVANT in bloc and "Haute" in bloc
    assert POURQUOI_VIDEO in bloc and QUE_FAIRE_VIDEO in bloc
    assert "Lecteur vidéo YouTube intégré à vos pages." in bloc
    assert resume(page) == "Sur votre thème, 1 outil se déclenche avant que le visiteur ait donné son accord."
    verifier_sans_jargon(page, s.jeton)


def test_LC3_un_seul_script_non_conditionne_suffit_a_corriger(s, tmp_path):
    # l'iframe nue est dans un fichier sans façade : dans un fichier qui en contient une, elle serait « à vérifier » (LB2b)
    page = page_client(s, analyser(s, theme(tmp_path, layout(facade(YT)), **{"snippets/nue.liquid": YT.replace("abc", "nue") + "\n"})))
    assert sections(page) == {"a-corriger": ["YouTube"]}


def test_LC3_clic_pour_lire_et_a_verifier_ensemble_a_confirmer(s, tmp_path):
    corps = facade(YT) + "\n" + facade(YT.replace("abc", "autre"), avec_media=False)
    page = page_client(s, analyser(s, theme(tmp_path, layout(corps))))
    assert sections(page) == {"a-confirmer": ["YouTube"]}


@pytest.mark.parametrize("avec_media, libelle", [(True, "conditionné (clic pour lire)"),
                                                 (False, "conditionné (clic pour lire, à vérifier)")])
def test_LC3_vue_technique_libelle_cli(s, tmp_path, avec_media, libelle):
    page = page_technique(s, analyser(s, theme(tmp_path, layout(facade(YT, avec_media)))))
    assert libelle in txt(page)


def test_LC3_outil_manuel_video_et_clic(s, tmp_path):
    dossier = analyser(s, theme(tmp_path, layout("")))
    assert ajouter(s, dossier, nom="Vidéo de la page d'accueil", categorie="video", situation="clic").status == 303
    page = page_client(s, dossier)
    assert "Vidéo de la page d'accueil" in sections(page)["deja-en-regle"]
    assert SITUATION_CLIC in bloc_outil(page, "Vidéo de la page d'accueil")


# ---------- LC4 : fiche liée par traceur ----------

def test_LC4_fiche_video_integree_liee_aux_trois_outils(s, tmp_path):
    corps = facade(YT + "\n" + VIMEO.replace("123", "9") + "\n" + EXTERNE)
    dossier = analyser(s, theme(tmp_path, layout(corps)))
    poser(fiches_de(s), VIDEO)
    page = page_technique(s, dossier)
    for cle in ("YouTube", "Vimeo", CLE_EXTERNE):
        assert liens_fiches(bloc_technique(page, cle)) == ["video-integree"], cle


def test_LC4_la_fiche_du_depot_de_test_s_applique_aux_trois_traceurs():
    from shopify_consent.web import fiches
    from test_web_v29 import FIX
    f = fiches.lire_fichier(FIX / "video-integree.md", FIX.resolve())
    assert f.s_applique_a == ("YouTube", "Vimeo", CLE_EXTERNE)
