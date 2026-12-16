"""Critères V2.4 (consentement Shopify réel) : GA API Customer Privacy (fonctions, écouteur
visitorConsentCollected, saleOfDataAllowed), GD script de la CMP elle-même, README et CLAUDE.md.

Chaque test écrit un mini-thème dans tmp_path (octets UTF-8, fins de ligne LF) et lit la sortie du CLI en octets
(UTF-8, CRLF ramenés à LF). Aucun ordre de trouvailles n'est supposé : comparaison par Counter de (traceur, statut).
Les blocs de code sont des reproductions minimales écrites pour ces tests, jamais du code copié d'un thème tiers.
"""
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

from test_recette_v16 import erreurs_sources

ROOT = Path(__file__).resolve().parent.parent
INCONNU = "tiers non identifié"
BIBLIOTHEQUE = "bibliothèque (CDN public)"
COOKIEBOT = "CMP (Cookiebot)"
ONETRUST = "CMP (OneTrust)"
NC, C = "non_conditionne", "conditionne"
CMP_APP = "hulk-gdpr-cookie-consent-bar"
JQUERY = '<script src="https://code.jquery.com/jquery-3.6.0.min.js"></script>'
FBQ_NU = "<script>\nfbq('init', '123');\n</script>"
COOKIEBOT_SCRIPT = '<script id="Cookiebot" src="https://consent.cookiebot.com/uc.js" data-cbid="x"></script>'
ONETRUST_SCRIPT = ('<script src="https://cdn.cookielaw.org/scripttemplates/otSDKStub.js" '
                   'data-domain-script="x"></script>')

FONCTION = "function initPixel() {\n  fbq('init', '1');\n  fbq('track', 'PageView');\n}"
TEST_A = "if (window.Shopify.customerPrivacy.analyticsProcessingAllowed()) {\n  initPixel();\n}"


# ---------- outils ----------

def page(*scripts):
    return ("<!doctype html>\n<html>\n<head>\n" + "\n".join(scripts)
            + "\n</head>\n<body>\n{{ content_for_layout }}\n</body>\n</html>\n")


def bloc(*lignes):
    return "<script>\n" + "\n".join(lignes) + "\n</script>"


def app(handle):
    return {"type": f"shopify://apps/{handle}/blocks/app-embed/0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0",
            "disabled": False, "settings": {}}


def reglages(*blocs):
    courant = {"blocks": {f"bloc{i}": b for i, b in enumerate(blocs)}}
    return json.dumps({"current": courant}, ensure_ascii=False, indent=2) + "\n"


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


def resume(racine):
    code, sortie = lancer(racine)
    lignes = [l for l in sortie.split("\n") if l.strip()]
    return code, lignes[-1]


def verifie(tmp_path, script, attendu, code_attendu):
    code, data = analyser(theme(tmp_path, page(script)))
    assert code == code_attendu
    assert paires(data) == attendu


# ---------- GA : API Customer Privacy ----------

def test_GA1_fonction_declaree_avant_appelee_apres_le_test(tmp_path):
    verifie(tmp_path, bloc(FONCTION, TEST_A), Counter({("Meta Pixel", C): 1}), 0)


def test_GA2_appel_de_la_fonction_avant_le_test(tmp_path):
    verifie(tmp_path, bloc(FONCTION, "initPixel();", TEST_A), Counter({("Meta Pixel", NC): 1}), 1)


def test_GA3_fonction_jamais_appelee(tmp_path):
    test = "if (window.Shopify.customerPrivacy.analyticsProcessingAllowed()) {\n  autre();\n}"
    verifie(tmp_path, bloc(FONCTION, test), Counter({("Meta Pixel", NC): 1}), 1)


def test_GA4_trace_nu_avant_le_test(tmp_path):
    verifie(tmp_path, bloc(FONCTION, "fbq('track', 'X');", TEST_A), Counter({("Meta Pixel", NC): 1}), 1)


def test_GA5_ecouteur_visitorConsentCollected_lit_marketingAllowed(tmp_path):
    ecouteur = ('document.addEventListener("visitorConsentCollected", function (event) {\n'
                "  if (event.detail.marketingAllowed) { fbq('init', '1'); }\n});")
    verifie(tmp_path, bloc(ecouteur), Counter({("Meta Pixel", C): 1}), 0)


@pytest.mark.parametrize("corps", [
    # écouteur sans aucune lecture
    ['document.addEventListener("visitorConsentCollected", function (event) {', "  fbq('init', '1');", "});"],
    # lecture placée APRÈS le traceur
    ['document.addEventListener("visitorConsentCollected", function (event) {', "  fbq('init', '1');",
     "  var ok = event.detail.marketingAllowed;", "});"],
    # seulement la finalité « préférences »
    ['document.addEventListener("visitorConsentCollected", function (event) {',
     "  if (event.detail.preferencesAllowed) { fbq('init', '1'); }", "});"],
    # lecture .detail.* hors d'un bloc qui contient visitorConsentCollected
    ["document.addEventListener('autreEvenement', function (event) {",
     "  if (event.detail.marketingAllowed) { fbq('init', '1'); }", "});"],
])
def test_GA6_ecouteur_sans_lecture_valable_avant_le_traceur(tmp_path, corps):
    verifie(tmp_path, bloc(*corps), Counter({("Meta Pixel", NC): 1}), 1)


def test_GA7_saleOfDataAllowed_conditionne(tmp_path):
    test = "if (window.Shopify.customerPrivacy.saleOfDataAllowed()) { fbq('init', '1'); }"
    verifie(tmp_path, bloc(test), Counter({("Meta Pixel", C): 1}), 0)


def test_GA8_preferencesProcessingAllowed_ne_conditionne_pas(tmp_path):
    test = "if (window.Shopify.customerPrivacy.preferencesProcessingAllowed()) { fbq('init', '1'); }"
    verifie(tmp_path, bloc(test), Counter({("Meta Pixel", NC): 1}), 1)


KLAVIYO_FONCTION = ("function startKl() {\n  var script = document.createElement('script');\n  script.async = true;\n"
                    "  script.src = 'https://static.klaviyo.com/onsite/js/klaviyo.js?company_id={{ settings.x }}';\n"
                    "  document.head.appendChild(script);\n}")
ECOUTEUR_KL = ('document.addEventListener("visitorConsentCollected", function (event) {\n'
               "  if (event.detail.marketingAllowed) { startKl(); }\n});")
TEST_KL = "if (window.Shopify.customerPrivacy.marketingAllowed()) { startKl(); }"


def test_GA9_motif_klaviyo_une_seule_trouvaille_conditionnee(tmp_path):
    verifie(tmp_path, bloc(KLAVIYO_FONCTION, ECOUTEUR_KL, TEST_KL), Counter({("Klaviyo", C): 1}), 0)


def test_GA9_klaviyo_appelee_aussi_avant_le_consentement(tmp_path):
    verifie(tmp_path, bloc(KLAVIYO_FONCTION, "startKl();", TEST_KL), Counter({("Klaviyo", NC): 1}), 1)


def test_GA9b_url_createElement_inconnue_dans_une_fonction(tmp_path):
    fonction = ("function charger() {\n  var s = document.createElement('script');\n"
                "  s.src = 'https://cdn.example-tracker.com/t.js';\n  document.head.appendChild(s);\n}")
    test = "if (window.Shopify.customerPrivacy.marketingAllowed()) { charger(); }"
    verifie(tmp_path, bloc(fonction, test), Counter({(INCONNU, C): 1}), 0)
    verifie(tmp_path / "b", bloc(fonction, "charger();", test), Counter({(INCONNU, NC): 1}), 1)


def test_GA10_traceur_dans_un_else_reste_conditionne_limite_connue(tmp_path):
    test = ("if (window.Shopify.customerPrivacy.analyticsProcessingAllowed()) {\n  var ok = 1;\n} else {\n"
            "  fbq('init', '1');\n}")
    verifie(tmp_path, bloc(test), Counter({("Meta Pixel", C): 1}), 0)


def test_GA11_tout_le_bloc_dans_une_iife_anonyme(tmp_path):
    iife = "(function() {\n'use strict';\n" + FONCTION + "\n" + TEST_A + "\n})();"
    verifie(tmp_path, bloc(iife), Counter({("Meta Pixel", C): 1}), 0)


def test_GA12_accolades_commentaires_chaines_et_liquid(tmp_path):
    fonction = ("function initPixel() {\n  var a = '}';\n  // }\n  /* { */\n  var b = \"{\";\n"
                "  fbq('init', '{{ settings.pixel }}');\n  {% if settings.x %}fbq('track', 'X');{% endif %}\n}")
    leurres = "// initPixel();\n/* initPixel(); */\nvar s = \"initPixel()\";"
    verifie(tmp_path, bloc(fonction, leurres, TEST_A), Counter({("Meta Pixel", C): 1}), 0)


def test_GA12_appel_dans_une_chaine_ou_un_commentaire_apres_le_test_ne_compte_pas(tmp_path):
    # le seul « appel » après le test est dans un commentaire : la fonction n'est jamais appelée
    test = "if (window.Shopify.customerPrivacy.analyticsProcessingAllowed()) {\n  // initPixel();\n}"
    verifie(tmp_path, bloc(FONCTION, test), Counter({("Meta Pixel", NC): 1}), 1)


def test_GA13_appel_precede_d_un_point_compte(tmp_path):
    verifie(tmp_path, bloc(FONCTION, "window.initPixel();", TEST_A), Counter({("Meta Pixel", NC): 1}), 1)


def test_GA14_fonction_declaree_apres_le_test_jugee_par_ses_appels(tmp_path):
    declaration = "function initPixel() {\n  fbq('init', '1');\n}"
    verifie(tmp_path, bloc("initPixel();", TEST_A, declaration), Counter({("Meta Pixel", NC): 1}), 1)


@pytest.mark.parametrize("consentement", [
    "// window.Shopify.customerPrivacy.analyticsProcessingAllowed();",
    "/* window.Shopify.customerPrivacy.marketingAllowed(); */",
    "var s = 'window.Shopify.customerPrivacy.saleOfDataAllowed()';",
])
def test_GA15_appel_de_consentement_dans_un_commentaire_ou_une_chaine(tmp_path, consentement):
    verifie(tmp_path, bloc(consentement, "fbq('init', '1');"), Counter({("Meta Pixel", NC): 1}), 1)


def test_GA15_lecture_detail_dans_un_commentaire(tmp_path):
    ecouteur = ('document.addEventListener("visitorConsentCollected", function (event) {\n'
                "  // if (event.detail.marketingAllowed) {}\n  fbq('init', '1');\n});")
    verifie(tmp_path, bloc(ecouteur), Counter({("Meta Pixel", NC): 1}), 1)


def test_GA16_appel_imbrique_non_remonte_limite_connue(tmp_path):
    corps = ("function load() {\n  fbq('init', '1');\n}\nfunction go() {\n  load();\n}\n"
             "if (window.Shopify.customerPrivacy.analyticsProcessingAllowed()) {\n  go();\n}")
    verifie(tmp_path, bloc(corps), Counter({("Meta Pixel", NC): 1}), 1)


# ---------- GD : le script de la CMP elle-même ----------

@pytest.mark.parametrize("script, traceur", [(COOKIEBOT_SCRIPT, COOKIEBOT), (ONETRUST_SCRIPT, ONETRUST)])
def test_GD1_cmp_seule_non_conditionnee_code_0(tmp_path, script, traceur):
    racine = theme(tmp_path, page(script))
    code, data = analyser(racine)
    assert code == 0
    assert paires(data) == Counter({(traceur, NC): 1})
    code, ligne = resume(racine)
    assert code == 0
    assert ligne == "1 script(s) tiers, 1 non conditionné(s) (dont 1 script(s) de CMP, hors code 1), 0 fichier(s) non analysé(s)"


def test_GD2_cmp_et_meta_pixel_code_1(tmp_path):
    racine = theme(tmp_path, page(COOKIEBOT_SCRIPT, FBQ_NU))
    code, data = analyser(racine)
    assert code == 1
    assert paires(data) == Counter({(COOKIEBOT, NC): 1, ("Meta Pixel", NC): 1})
    code, ligne = resume(racine)
    assert code == 1
    assert ligne == "2 script(s) tiers, 2 non conditionné(s) (dont 1 script(s) de CMP, hors code 1), 0 fichier(s) non analysé(s)"


def test_GD2_bibliotheque_et_cmp_dans_le_resume(tmp_path):
    racine = theme(tmp_path, page(JQUERY, COOKIEBOT_SCRIPT))
    code, ligne = resume(racine)
    assert code == 0
    assert ligne == ("2 script(s) tiers, 2 non conditionné(s) (dont 1 bibliothèque(s) CDN et 1 script(s) de CMP, "
                     "hors code 1), 0 fichier(s) non analysé(s)")


def test_GD2_bibliotheque_seule_resume_inchange(tmp_path):
    code, ligne = resume(theme(tmp_path, page(JQUERY)))
    assert code == 0
    assert ligne == "1 script(s) tiers, 1 non conditionné(s) (dont 1 bibliothèque(s) CDN, hors code 1), 0 fichier(s) non analysé(s)"


@pytest.mark.parametrize("url, traceur, code_attendu", [
    ("https://consent.cookiebot.com/uc.js", COOKIEBOT, 0),
    ("https://CONSENT.Cookiebot.COM/uc.js", COOKIEBOT, 0),
    ("//consent.cookiebot.com/uc.js", COOKIEBOT, 0),
    ("https://cdn.cookielaw.org/scripttemplates/otSDKStub.js", ONETRUST, 0),
    ("https://CDN.CookieLaw.org/scripttemplates/otSDKStub.js", ONETRUST, 0),
    ("https://consent.cookiebot.com.example.com/uc.js", INCONNU, 1),
    ("https://cdn.cookielaw.org.example.com/scripttemplates/otSDKStub.js", INCONNU, 1),
    ("https://evil-cdn.cookielaw.org/scripttemplates/otSDKStub.js", INCONNU, 1),
    ("https://example.com/consent.cookiebot.com/uc.js", INCONNU, 1),
])
def test_GD3_hote_exact_casse_ignoree(tmp_path, url, traceur, code_attendu):
    code, data = analyser(theme(tmp_path, page(f'<script src="{url}"></script>')))
    assert code == code_attendu
    assert paires(data) == Counter({(traceur, NC): 1})


def test_GD5_app_cmp_ne_change_pas_le_statut_d_un_script_de_cmp(tmp_path):
    code, data = analyser(theme(tmp_path, page(COOKIEBOT_SCRIPT), reglages(app(CMP_APP))))
    assert code == 0
    assert [(t["traceur"], t["statut"], "condition" in t) for t in data["trouvailles"]] == [(COOKIEBOT, NC, False)]


# ---------- GD4 : sources officielles des CMP ----------

def _lignes_tableau_cmp():
    lignes = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    for i, l in enumerate(lignes):
        cellules = [c.strip() for c in l.strip().strip("|").split("|")]
        if l.strip().startswith("|") and cellules[:2] == ["CMP", "Source officielle"]:
            rows = []
            for suite in lignes[i + 2:]:
                if not suite.strip().startswith("|"):
                    break
                rows.append([c.strip() for c in suite.strip().strip("|").split("|")])
            return rows
    raise AssertionError("tableau « CMP | Source officielle » absent du README")


def test_GD4_tableau_sources_officielles_des_cmp():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "### Sources officielles des CMP" in readme
    rows = {r[0]: " ".join(r[1:]) for r in _lignes_tableau_cmp()}
    assert set(rows) == {"Cookiebot", "OneTrust", "Usercentrics", "iubenda", "Didomi"}  # étendu en V2.5
    assert erreurs_sources(rows, set(rows)) == []
    for nom, texte in rows.items():
        assert len(re.findall(r"https://[^\s)]+", texte)) == 1, nom
    assert "cookiebot.com" in rows["Cookiebot"]
    assert "onetrust.com" in rows["OneTrust"]


def test_GD4_chaque_cmp_du_code_a_une_source():
    from shopify_consent.model import CMPS
    rows = {r[0] for r in _lignes_tableau_cmp()}
    assert CMPS == {COOKIEBOT, ONETRUST}
    assert {c.removeprefix("CMP (").removesuffix(")") for c in CMPS} <= rows  # V2.5 : le tableau couvre aussi les CMP en blocage manuel


# ---------- README et CLAUDE.md ----------

def _section(titre):
    t = (ROOT / "README.md").read_bytes().decode("utf-8")
    assert f"\n## {titre}\n" in t, titre
    return t.split(f"\n## {titre}\n", 1)[1].split("\n## ", 1)[0]


CODE_1 = "au moins un script non conditionné, hors bibliothèques sur CDN public et scripts de CMP"


def test_code_1_hors_cmp_readme_et_claude_md():
    assert CODE_1 in _section("Codes de sortie")
    claude = (ROOT / "CLAUDE.md").read_bytes().decode("utf-8")
    codes = claude.split("## Codes de sortie", 1)[1].split("\n## ", 1)[0]
    assert f"1 : {CODE_1}" in codes


def test_readme_limites_v24():
    limites = _section("Limites connues")
    for mot in ("var nom = function", "fonctions fléchées", "else", "Consent Mode v2", "Cookiebot", "OneTrust",
                "function go()"):
        assert mot in limites, mot
    assert "hoisting" not in limites.lower()


def test_readme_resume_et_regle_a_v24():
    readme = (ROOT / "README.md").read_bytes().decode("utf-8")
    assert "script(s) de CMP, hors code 1" in readme
    assert "visitorConsentCollected" in readme
    assert "saleOfDataAllowed" in readme
