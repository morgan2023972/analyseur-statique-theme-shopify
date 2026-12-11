"""Critères V2.2 (campagne de terrain) : DA Google Ads, DB une balise Google = une trouvaille,
DE bibliothèques sur CDN public hors code 1, DC apps actives en app embed, DF app de bannière cookies,
DD createElement avec URL littérale, README et CLAUDE.md.

Chaque test écrit un mini-thème dans tmp_path (octets UTF-8, fins de ligne LF) et lit la sortie du CLI en octets
(UTF-8, CRLF ramenés à LF). Aucun ordre de trouvailles n'est supposé ; seule apps_actives est triée (DC1).
"""
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

from test_recette_v16 import _lignes_tableau_sources, erreurs_sources

ROOT = Path(__file__).resolve().parent.parent
INCONNU = "tiers non identifié"
NON_IDENTIFIE = "Google (balise non identifiée)"
BIBLIOTHEQUE = "bibliothèque (CDN public)"
GTAG = "https://www.googletagmanager.com/gtag/js"
GTM = "https://www.googletagmanager.com/gtm.js"
NC, C = "non_conditionne", "conditionne"
FBQ = "<script>\nfbq('init', '123');\nfbq('track', 'PageView');\n</script>"
CMP = "hulk-gdpr-cookie-consent-bar"
KLAVIYO = "klaviyo-email-marketing-sms"


# ---------- outils ----------

def page(*scripts):
    return ("<!doctype html>\n<html>\n<head>\n" + "\n".join(scripts)
            + "\n</head>\n<body>\n{{ content_for_layout }}\n</body>\n</html>\n")


def app(handle, disabled=False):
    return {"type": f"shopify://apps/{handle}/blocks/app-embed/0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0",
            "disabled": disabled, "settings": {}}


def reglages(*blocs, preset=False, entete=False):
    courant = {"blocks": {f"bloc{i}": b for i, b in enumerate(blocs)}}
    data = {"current": "Mon thème", "presets": {"Mon thème": courant}} if preset else {"current": courant}
    texte = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if entete:
        texte = ("/*\n * IMPORTANT: The contents of this file are auto-generated.\n"
                 " * This file may be updated by the Shopify admin theme editor.\n */\n" + texte)
    return texte


def theme(tmp_path, liquid, settings=None):
    racine = tmp_path / "theme"
    (racine / "layout").mkdir(parents=True)
    (racine / "layout" / "theme.liquid").write_bytes(liquid.encode("utf-8"))
    if settings is not None:
        (racine / "config").mkdir()
        (racine / "config" / "settings_data.json").write_bytes(settings.encode("utf-8"))
    return racine


def lancer(racine, *args):
    env = dict(os.environ)
    env.update(PYTHONPATH=str(ROOT / "src"), PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable, "-m", "shopify_consent", str(racine), *args],
                       capture_output=True, env=env, cwd=str(ROOT), timeout=120)
    return p.returncode, p.stdout.decode("utf-8").replace("\r\n", "\n")


def analyser(racine):
    code, sortie = lancer(racine, "--json")
    data = json.loads(sortie)
    assert data["code_sortie"] == code
    return code, data


def paires(data):
    return Counter((t["traceur"], t["statut"]) for t in data["trouvailles"])


# ---------- DA : Google Ads nommé à part ----------

def test_DA1_gtag_js_aw_donne_google_ads(tmp_path):
    url = f"{GTAG}?id=AW-123"
    code, data = analyser(theme(tmp_path, page(f'<script async src="{url}"></script>')))
    assert code == 1
    assert [(t["traceur"], t["statut"], t["url_ou_signature"]) for t in data["trouvailles"]] == [("Google Ads", NC, url)]


def test_DA2_gtm_js_aw_donne_google_ads(tmp_path):
    code, data = analyser(theme(tmp_path, page(f'<script async src="{GTM}?id=AW-123"></script>')))
    assert code == 1
    assert paires(data) == Counter({("Google Ads", NC): 1})


@pytest.mark.parametrize("ident, traceur", [
    ("G-ABC", "GA4"),
    ("GT-ABC", NON_IDENTIFIE),
    ("{{ x }}", NON_IDENTIFIE),
])
def test_DA3_autres_ids_de_gtag_js(tmp_path, ident, traceur):
    code, data = analyser(theme(tmp_path, page(f'<script async src="{GTAG}?id={ident}"></script>')))
    assert code == 1
    assert paires(data) == Counter({(traceur, NC): 1})


def test_DA4_prefixe_aw_sensible_a_la_casse(tmp_path):
    code, data = analyser(theme(tmp_path, page(f'<script async src="{GTAG}?id=aw-123"></script>')))
    assert code == 1
    assert len(data["trouvailles"]) == 1
    assert data["trouvailles"][0]["traceur"] != "Google Ads"


def test_DA5_tableau_des_sources_a_une_ligne_google_ads():
    rows = {r[0]: " ".join(r[1:]) for r in _lignes_tableau_sources()}
    assert "Google Ads" in rows
    assert erreurs_sources(rows, {"Google Ads"}) == []


# ---------- DB : une balise Google = une trouvaille ----------

BLOC_GTAG = ("<script>\nwindow.dataLayer = window.dataLayer || [];\nfunction gtag(){dataLayer.push(arguments);}\n"
             "gtag('js', new Date());\ngtag('config', 'G-X');\n</script>")


def test_DB1_src_et_bloc_gtag_donnent_une_trouvaille(tmp_path):
    url = f"{GTAG}?id=G-X"
    code, data = analyser(theme(tmp_path, page(f'<script async src="{url}"></script>', BLOC_GTAG)))
    assert code == 1
    assert len(data["trouvailles"]) == 1, data["trouvailles"]
    t = data["trouvailles"][0]
    assert (t["ligne"], t["url_ou_signature"], t["traceur"], t["statut"]) == (4, url, "GA4", NC)


def test_DB2_bloc_gtag_seul_reste_ga4(tmp_path):
    bloc = "<script>\ngtag('event', 'purchase', {value: 1});\n</script>"
    code, data = analyser(theme(tmp_path, page(bloc)))
    assert code == 1
    assert paires(data) == Counter({("GA4", NC): 1})


def test_DB3_bloc_gtag_et_fbq_garde_meta_pixel(tmp_path):
    bloc = "<script>\ngtag('config', 'G-X');\nfbq('init', '123');\n</script>"
    code, data = analyser(theme(tmp_path, page(f'<script async src="{GTAG}?id=G-X"></script>', bloc)))
    assert code == 1
    assert paires(data)[("Meta Pixel", NC)] == 1


def test_DB4_statuts_differents_pas_de_fusion(tmp_path):
    src = f'<script type="text/plain" data-category="analytics" src="{GTAG}?id=G-X"></script>'
    code, data = analyser(theme(tmp_path, page(src, BLOC_GTAG)))
    assert code == 1
    assert paires(data) == Counter({("GA4", C): 1, ("GA4", NC): 1})


# ---------- DE : bibliothèques sur CDN public ----------

JQUERY = '<script src="https://code.jquery.com/jquery-3.6.0.min.js"></script>'


def test_DE1_jquery_seul_code_0(tmp_path):
    code, data = analyser(theme(tmp_path, page(JQUERY)))
    assert code == 0
    assert paires(data) == Counter({(BIBLIOTHEQUE, NC): 1})


def test_DE1_sortie_texte_code_0(tmp_path):
    code, sortie = lancer(theme(tmp_path, page(JQUERY)))
    assert code == 0
    assert BIBLIOTHEQUE in sortie


def test_DE2_jquery_et_meta_pixel_code_1(tmp_path):
    code, data = analyser(theme(tmp_path, page(JQUERY, FBQ)))
    assert code == 1
    assert paires(data) == Counter({(BIBLIOTHEQUE, NC): 1, ("Meta Pixel", NC): 1})


def test_DE3_weglot_reste_tiers_non_identifie(tmp_path):
    code, data = analyser(theme(tmp_path, page('<script src="https://cdn.weglot.com/weglot.min.js"></script>')))
    assert code == 1
    assert paires(data) == Counter({(INCONNU, NC): 1})


@pytest.mark.parametrize("url, traceur, code_attendu", [
    ("https://code.jquery.com/jquery-3.6.0.min.js", BIBLIOTHEQUE, 0),
    ("https://cdnjs.cloudflare.com/ajax/libs/lodash.js/4.17.21/lodash.min.js", BIBLIOTHEQUE, 0),
    ("https://cdn.jsdelivr.net/npm/swiper@11/swiper-bundle.min.js", BIBLIOTHEQUE, 0),
    ("https://unpkg.com/vue@3/dist/vue.global.js", BIBLIOTHEQUE, 0),
    ("https://ajax.googleapis.com/ajax/libs/jquery/3.7.1/jquery.min.js", BIBLIOTHEQUE, 0),
    ("https://stackpath.bootstrapcdn.com/bootstrap/4.5.2/js/bootstrap.min.js", BIBLIOTHEQUE, 0),
    ("https://kit.fontawesome.com/abc123.js", BIBLIOTHEQUE, 0),
    ("https://CDN.JsDelivr.NET/npm/x/x.min.js", BIBLIOTHEQUE, 0),
    ("//code.jquery.com/jquery-3.6.0.min.js", BIBLIOTHEQUE, 0),
    ("https://cdn.jsdelivr.net.example.com/x.js", INCONNU, 1),
    ("https://evil-cdn.jsdelivr.net/x.js", INCONNU, 1),
])
def test_DE4_liste_fermee_hote_exact_casse_ignoree(tmp_path, url, traceur, code_attendu):
    code, data = analyser(theme(tmp_path, page(f'<script src="{url}"></script>')))
    assert code == code_attendu
    assert paires(data) == Counter({(traceur, NC): 1})


# ---------- DC : apps actives en app embed ----------

def test_DC1_apps_actives_triees_sans_doublon_code_inchange(tmp_path):
    sans = theme(tmp_path / "a", page(FBQ))
    avec = theme(tmp_path / "b", page(FBQ), reglages(app(KLAVIYO), app("zz-reviews"), app(KLAVIYO), app("aa-upsell")))
    code_sans, _ = analyser(sans)
    code, data = analyser(avec)
    assert code == code_sans == 1
    assert data["apps_actives"] == ["aa-upsell", KLAVIYO, "zz-reviews"]
    assert data["non_analyses"] == []


def test_DC1_sortie_texte(tmp_path):
    code, sortie = lancer(theme(tmp_path, page(FBQ), reglages(app(KLAVIYO))))
    assert code == 1
    assert f"apps actives (non analysées) : {KLAVIYO}" in sortie


def test_DC1_sans_trouvaille_code_0(tmp_path):
    code, data = analyser(theme(tmp_path, page(), reglages(app(KLAVIYO))))
    assert code == 0
    assert data["apps_actives"] == [KLAVIYO]


def test_DC2_bloc_desactive_non_liste(tmp_path):
    code, data = analyser(theme(tmp_path, page(), reglages(app(KLAVIYO, disabled=True), app("aa-upsell"))))
    assert code == 0
    assert data["apps_actives"] == ["aa-upsell"]


def test_DC2_sans_settings_data_liste_vide(tmp_path):
    code, data = analyser(theme(tmp_path, page()))
    assert code == 0
    assert data["apps_actives"] == []
    assert data["non_analyses"] == []


def test_DC2_current_sans_blocks_liste_vide(tmp_path):
    settings = json.dumps({"current": {"logo_width": 90}, "presets": {}}) + "\n"
    code, data = analyser(theme(tmp_path, page(), settings))
    assert code == 0
    assert data["apps_actives"] == []
    assert data["non_analyses"] == []


def test_DC3_entete_commentaire_et_preset_resolu(tmp_path):
    code, data = analyser(theme(tmp_path, page(), reglages(app(KLAVIYO), preset=True, entete=True)))
    assert code == 0
    assert data["apps_actives"] == [KLAVIYO]
    assert data["non_analyses"] == []


def test_DC4_json_invalide_non_analyse_code_2(tmp_path):
    code, data = analyser(theme(tmp_path, page(), '{"current": {"blocks": \n'))
    assert code == 2
    entrees = [u for u in data["non_analyses"] if u["fichier"] == "config/settings_data.json"]
    assert len(entrees) == 1 and entrees[0]["raison"].strip()
    code, sortie = lancer(theme(tmp_path / "t", page(), '{"current": {"blocks": \n'))
    assert code == 2
    assert "config/settings_data.json" in sortie


# ---------- DF : une app de bannière cookies vaut consentement, à vérifier ----------

def test_DF1_app_cmp_conditionne_a_verifier(tmp_path):
    racine = theme(tmp_path, page(FBQ), reglages(app(CMP)))
    code, data = analyser(racine)
    assert code == 0
    assert len(data["trouvailles"]) == 1
    t = data["trouvailles"][0]
    assert (t["traceur"], t["statut"], t.get("condition")) == ("Meta Pixel", C, "app_cmp_a_verifier")
    code, sortie = lancer(racine)
    assert code == 0
    assert f"[conditionné par app CMP {CMP} (à vérifier)]" in sortie


@pytest.mark.parametrize("handle", ["cookieyes-gdpr", "Pandectes-PRIVACY", "consentmo-app", "my-Cookie-bar", "gdpr-legal"])
def test_DF1_mots_du_handle_casse_ignoree(tmp_path, handle):
    code, data = analyser(theme(tmp_path, page(FBQ), reglages(app(handle))))
    assert code == 0
    assert [(t["statut"], t.get("condition")) for t in data["trouvailles"]] == [(C, "app_cmp_a_verifier")]


def test_DF2_app_cmp_desactivee_ne_conditionne_pas(tmp_path):
    code, data = analyser(theme(tmp_path, page(FBQ), reglages(app(CMP, disabled=True))))
    assert code == 1
    assert [(t["statut"], "condition" in t) for t in data["trouvailles"]] == [(NC, False)]


def test_DF3_app_sans_mot_cmp_ne_change_rien(tmp_path):
    code, data = analyser(theme(tmp_path, page(FBQ), reglages(app(KLAVIYO))))
    assert code == 1
    assert [(t["statut"], "condition" in t) for t in data["trouvailles"]] == [(NC, False)]


def test_DF4_deja_conditionne_par_le_code_sans_mention_app(tmp_path):
    privacy = ("<script>\nwindow.Shopify.customerPrivacy.analyticsProcessingAllowed();\nfbq('init', '123');\n</script>")
    plain = '<script type="text/plain" data-category="marketing" src="https://connect.facebook.net/en_US/fbevents.js"></script>'
    racine = theme(tmp_path, page(privacy, plain), reglages(app(CMP)))
    code, data = analyser(racine)
    assert code == 0
    assert len(data["trouvailles"]) == 2
    assert all(t["statut"] == C and "condition" not in t for t in data["trouvailles"])
    code, sortie = lancer(racine)
    assert "app CMP" not in sortie
    assert sortie.count("[conditionné]") == 2


def test_DF5_settings_illisible_aucune_app_cmp_code_2(tmp_path):
    illisible = '{"current": {"blocks": {"a": {"type": "shopify://apps/' + CMP + '/blocks/x/1", "disabled": false}\n'
    code, data = analyser(theme(tmp_path, page(FBQ), illisible))
    assert code == 2
    assert [(t["traceur"], t["statut"], "condition" in t) for t in data["trouvailles"]] == [("Meta Pixel", NC, False)]
    assert data["apps_actives"] == []


def _section(titre):
    t = (ROOT / "README.md").read_bytes().decode("utf-8")
    assert f"\n## {titre}\n" in t, titre
    return t.split(f"\n## {titre}\n", 1)[1].split("\n## ", 1)[0]


def test_DF6_readme_limites_app_de_banniere():
    limites = _section("Limites connues")
    assert "app de bannière" in limites
    assert "Customer Privacy" in limites
    assert "handle" in limites


# ---------- DD : createElement avec URL littérale ----------

def bloc_create(affectation):
    return ("<script>\n(function() {\n  var s = document.createElement('script');\n  s.async = true;\n"
            f"  {affectation}\n  document.head.appendChild(s);\n}})();\n</script>")


PAGEFLY = "https://cdn.pagefly.io/pagefly/core/analytics.js"


@pytest.mark.parametrize("affectation", [
    f's.src = "{PAGEFLY}";',
    f"s.setAttribute('src', '{PAGEFLY}');",
])
def test_DD1_DD2_url_litterale_tiers_non_identifie(tmp_path, affectation):
    code, data = analyser(theme(tmp_path, page(bloc_create(affectation))))
    assert code == 1
    assert [(t["traceur"], t["statut"], t["url_ou_signature"]) for t in data["trouvailles"]] == [(INCONNU, NC, PAGEFLY)]


@pytest.mark.parametrize("affectation", [
    "s.src = \"{{ 'x.js' | asset_url }}\";",
    's.src = "https://cdn.shopify.com/s/files/1/0001/x.js";',
])
def test_DD3_url_boutique_rien(tmp_path, affectation):
    code, data = analyser(theme(tmp_path, page(bloc_create(affectation))))
    assert code == 0
    assert data["trouvailles"] == []


def test_DD4_concatenation_gtm_reste_une_trouvaille_gtm(tmp_path):
    bloc = ("<script>\n(function(w, i) {\n  var j = document.createElement('script');\n"
            "  j.src = 'https://www.googletagmanager.com/gtm.js?id=' + i;\n  document.head.appendChild(j);\n"
            "})(window, 'GTM-ABC123');\n</script>")
    code, data = analyser(theme(tmp_path, page(bloc)))
    assert code == 1
    assert paires(data) == Counter({("GTM", NC): 1})


def test_DD4_concatenation_d_hote_rien(tmp_path):
    code, data = analyser(theme(tmp_path, page(bloc_create('s.src = "https://" + hote + "/a.js";'))))
    assert code == 0
    assert data["trouvailles"] == []


def test_DD5_traceur_deja_detecte_pas_de_seconde_trouvaille(tmp_path):
    bloc = ("<script>\nvar s = document.createElement('script');\n"
            "s.src = 'https://connect.facebook.net/en_US/fbevents.js';\ndocument.head.appendChild(s);\n"
            "fbq('init', '123');\n</script>")
    code, data = analyser(theme(tmp_path, page(bloc)))
    assert code == 1
    assert paires(data) == Counter({("Meta Pixel", NC): 1})


def test_DD6_url_litterale_vers_cdn_public_bibliotheque(tmp_path):
    code, data = analyser(theme(tmp_path, page(bloc_create('s.src = "https://code.jquery.com/jquery-3.6.0.min.js";'))))
    assert code == 0
    assert paires(data) == Counter({(BIBLIOTHEQUE, NC): 1})


# ---------- définition du code 1 (README, CLAUDE.md) ----------

def test_code_1_hors_bibliotheques_readme_et_claude_md():
    readme = (ROOT / "README.md").read_bytes().decode("utf-8")
    claude = (ROOT / "CLAUDE.md").read_bytes().decode("utf-8")
    assert "au moins un script non conditionné, hors bibliothèques sur CDN public" in readme
    codes = claude.split("## Codes de sortie", 1)[1].split("\n## ", 1)[0]
    assert "1 : au moins un script non conditionné, hors bibliothèques sur CDN public" in codes
