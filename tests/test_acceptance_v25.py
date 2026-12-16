"""Critères V2.5 : GB CMP en blocage manuel (OneTrust, Usercentrics, iubenda, Didomi, avec leurs variantes
officielles), lecture de data-suppressedsrc / suppressedsrc, GC Cookiebot en blocage automatique (règle d), README.

Chaque test écrit un mini-thème dans tmp_path (octets UTF-8, fins de ligne LF) et lit la sortie du CLI en octets
(UTF-8, CRLF ramenés à LF). Aucun ordre de trouvailles n'est supposé : comparaison par Counter.
Les balises sont des reproductions minimales écrites pour ces tests, d'après les marquages des pages officielles.
"""
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
INCONNU = "tiers non identifié"
BIBLIOTHEQUE = "bibliothèque (CDN public)"
COOKIEBOT = "CMP (Cookiebot)"
ONETRUST = "CMP (OneTrust)"
NC, C = "non_conditionne", "conditionne"
AUTO = "cmp_auto_a_verifier"
APP = "app_cmp_a_verifier"
MENTION_AUTO = " [conditionné par blocage auto Cookiebot (à vérifier)]"
CMP_APP = "hulk-gdpr-cookie-consent-bar"
FB = "https://connect.facebook.net/en_US/fbevents.js"
KLAVIYO = "https://static.klaviyo.com/onsite/js/AbC123/klaviyo.js"
FB_SRC = f'<script src="{FB}"></script>'
UC_AUTO = ('<script id="Cookiebot" src="https://consent.cookiebot.com/uc.js" data-cbid="x" '
           'data-blockingmode="auto" type="text/javascript"></script>')

MARQUAGES = {
    "OneTrust": 'type="text/plain" class="optanon-category-C0002"',
    "Usercentrics": 'type="text/plain" data-usercentrics="Facebook Pixel"',
    "iubenda": 'type="text/plain" class="_iub_cs_activate"',
    "Didomi": 'type="didomi/javascript" data-vendor="facebook"',
}


# ---------- outils ----------

def page(*scripts):
    return ("<!doctype html>\n<html>\n<head>\n" + "\n".join(scripts)
            + "\n</head>\n<body>\n{{ content_for_layout }}\n</body>\n</html>\n")


def app(handle):
    return {"type": f"shopify://apps/{handle}/blocks/app-embed/0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0",
            "disabled": False, "settings": {}}


def reglages(*blocs):
    courant = {"blocks": {f"bloc{i}": b for i, b in enumerate(blocs)}}
    return json.dumps({"current": courant}, ensure_ascii=False, indent=2) + "\n"


def theme(tmp_path, liquid, settings=None, snippets=None):
    racine = tmp_path / "theme"
    (racine / "layout").mkdir(parents=True)
    (racine / "layout" / "theme.liquid").write_bytes(liquid.encode("utf-8"))
    if settings is not None:
        (racine / "config").mkdir()
        (racine / "config" / "settings_data.json").write_bytes(settings.encode("utf-8"))
    for nom, contenu in (snippets or {}).items():
        (racine / "snippets").mkdir(exist_ok=True)
        (racine / "snippets" / nom).write_bytes(contenu.encode("utf-8"))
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


def triplets(data):
    return Counter((t["traceur"], t["statut"], t.get("condition")) for t in data["trouvailles"])


def verifie(tmp_path, scripts, attendu, code_attendu, **kw):
    code, data = analyser(theme(tmp_path, page(*scripts), **kw))
    assert code == code_attendu
    assert triplets(data) == attendu
    return data


# ---------- GB : CMP en blocage manuel ----------

def balise_src(cmp):
    attr = "data-suppressedsrc" if cmp == "iubenda" else "src"
    return f'<script {MARQUAGES[cmp]} {attr}="{FB}"></script>'


def balise_inline(cmp):
    return f"<script {MARQUAGES[cmp]}>\nfbq('init', '1');\n</script>"


@pytest.mark.parametrize("cmp", sorted(MARQUAGES))
@pytest.mark.parametrize("forme", [balise_src, balise_inline], ids=["src", "inline"])
def test_GB1_marquage_cmp_conditionne(tmp_path, cmp, forme):
    verifie(tmp_path, [forme(cmp)], Counter({("Meta Pixel", C, None): 1}), 0)


@pytest.mark.parametrize("attributs", [
    f'type="text/plain" class="_iub_cs_activate-inline" src="{FB}"',
    f'type="text/plain" class="_iub_cs_activate" suppressedsrc="{FB}"',
    f'type="didomi/javascript" data-vendor-raw="facebook" src="{FB}"',
    f'type="didomi/javascript" data-purposes="measure_ad_performance" src="{FB}"',
    f'type="DIDOMI/JavaScript" data-vendor="facebook" src="{FB}"',
    f'type="text/plain" class="optanon-category-C0002-C0003-C0005" src="{FB}"',
    f'TYPE="Text/Plain" class="OPTANON-CATEGORY-c0002" src="{FB}"',
    f'type="text/plain" class="a optanon-category-C0004 b" src="{FB}"',
    f'type="text/plain" class="b  _iub_cs_activate" data-iub-purposes="3" data-suppressedsrc="{FB}"',
])
def test_GB1_variantes_officielles(tmp_path, attributs):
    verifie(tmp_path, [f"<script {attributs}></script>"], Counter({("Meta Pixel", C, None): 1}), 0)


def test_GB2_data_suppressedsrc_sans_marquage_lu_comme_src(tmp_path):
    data = verifie(tmp_path, [f'<script async data-suppressedsrc="{FB}"></script>'],
                   Counter({("Meta Pixel", NC, None): 1}), 1)
    assert data["trouvailles"][0]["url_ou_signature"] == FB


def test_GB2_suppressedsrc_sans_marquage_lu_comme_src(tmp_path):
    data = verifie(tmp_path, [f'<script async suppressedsrc="{FB}"></script>'], Counter({("Meta Pixel", NC, None): 1}), 1)
    assert data["trouvailles"][0]["url_ou_signature"] == FB


def test_GB2_src_et_data_suppressedsrc_une_trouvaille_par_url(tmp_path):
    verifie(tmp_path, [f'<script src="{FB}" data-suppressedsrc="{KLAVIYO}"></script>'],
            Counter({("Meta Pixel", NC, None): 1, ("Klaviyo", NC, None): 1}), 1)


def test_GB2_trois_attributs_trois_urls(tmp_path):
    autre = "https://cdn.example-tracker.com/t.js"
    verifie(tmp_path, [f'<script src="{FB}" data-suppressedsrc="{KLAVIYO}" suppressedsrc="{autre}"></script>'],
            Counter({("Meta Pixel", NC, None): 1, ("Klaviyo", NC, None): 1, (INCONNU, NC, None): 1}), 1)


def test_GB2_meme_url_une_seule_trouvaille(tmp_path):
    verifie(tmp_path, [f'<script src="{FB}" data-suppressedsrc="{FB}"></script>'], Counter({("Meta Pixel", NC, None): 1}), 1)


def test_GB2_about_blank_et_data_suppressedsrc_marque(tmp_path):
    verifie(tmp_path, [f'<script type="text/plain" class="_iub_cs_activate" src="about:blank" '
                       f'data-suppressedsrc="{FB}"></script>'],
            Counter({("Meta Pixel", C, None): 1}), 0)


@pytest.mark.parametrize("attributs", [
    f'type="text/javascript" class="optanon-category-C0002" src="{FB}"',
    f'class="optanon-category-C0002" src="{FB}"',
    f'type="text/javascript" data-usercentrics="Facebook Pixel" src="{FB}"',
    f'data-usercentrics="Facebook Pixel" src="{FB}"',
    f'type="text/javascript" class="_iub_cs_activate" data-suppressedsrc="{FB}"',
    f'class="_iub_cs_activate" data-suppressedsrc="{FB}"',
    f'type="text/javascript" data-vendor="facebook" src="{FB}"',
    f'data-vendor="facebook" src="{FB}"',
    f'type="text/plain" class="optanon-category" src="{FB}"',
    f'type="text/plain" class="optanon-category-" src="{FB}"',
    f'type="text/plain" class="optanon-category-Cx" src="{FB}"',
    f'type="text/plain" class="_iub_cs_activatex" data-suppressedsrc="{FB}"',
    f'type="text/plain" data-usercentrics="" src="{FB}"',
    f'type="text/plain" data-usercentrics="   " src="{FB}"',
    f'type="didomi/javascript" data-vendor="" src="{FB}"',
    f'type="didomi/javascript" data-vendor-raw="" src="{FB}"',
    f'type="didomi/javascript" data-purposes="" src="{FB}"',
    f'type="text/plain" data-vendor="facebook" src="{FB}"',
])
def test_GB3_marquage_incomplet_non_conditionne(tmp_path, attributs):
    verifie(tmp_path, [f"<script {attributs}></script>"], Counter({("Meta Pixel", NC, None): 1}), 1)


def test_GB4_type_liquid_indecidable(tmp_path):
    verifie(tmp_path, [f'<script type="{{{{ script_type }}}}" class="optanon-category-C0002" src="{FB}"></script>'],
            Counter({("Meta Pixel", NC, None): 1}), 1)


def test_GB5_cookieyes_non_reconnu(tmp_path):
    verifie(tmp_path, [f'<script data-cookieyes="cookieyes-analytics" src="{FB}"></script>'],
            Counter({("Meta Pixel", NC, None): 1}), 1)


# ---------- GB6 : sources officielles des CMP ----------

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


def test_GB6_tableau_cinq_cmp_une_url_et_une_date():
    rows = {r[0]: " ".join(r[1:]) for r in _lignes_tableau_cmp()}
    domaines = {"Cookiebot": "cookiebot.com", "OneTrust": "onetrust.com", "Usercentrics": "usercentrics.com",
                "iubenda": "iubenda.com", "Didomi": "didomi.io"}
    assert set(rows) == set(domaines)
    for nom, texte in rows.items():
        urls = re.findall(r"https://[^\s)]+", texte)
        assert len(urls) == 1, nom
        hote = urls[0].split("/")[2]
        assert hote == domaines[nom] or hote.endswith("." + domaines[nom]), nom
        assert re.search(r"\(.+\)", texte), f"{nom} : date ou « date non affichée » attendue"


# ---------- GC : Cookiebot en blocage automatique (règle d) ----------

def test_GC1_script_apres_uc_auto_conditionne_a_verifier(tmp_path):
    racine = theme(tmp_path, page(UC_AUTO, FB_SRC))
    code, data = analyser(racine)
    assert code == 0
    assert triplets(data) == Counter({("Meta Pixel", C, AUTO): 1, (COOKIEBOT, NC, None): 1})
    code, sortie = lancer(racine)
    assert code == 0
    assert sortie.count(MENTION_AUTO) == 1
    ligne = [l for l in sortie.split("\n") if "Meta Pixel" in l]
    assert len(ligne) == 1 and ligne[0].endswith(MENTION_AUTO)


@pytest.mark.parametrize("uc", [
    UC_AUTO.replace('"auto"', '"AUTO"'),
    UC_AUTO.replace("uc.js", "uc.js?cbid=x"),
    UC_AUTO.replace("https://consent", "//consent"),
    UC_AUTO.replace("consent.cookiebot.com", "CONSENT.Cookiebot.COM"),
])
def test_GC1_variantes_de_uc_js_auto(tmp_path, uc):
    verifie(tmp_path, [uc, FB_SRC], Counter({("Meta Pixel", C, AUTO): 1, (COOKIEBOT, NC, None): 1}), 0)


def test_GC2_script_avant_uc_js(tmp_path):
    verifie(tmp_path, [FB_SRC, UC_AUTO], Counter({("Meta Pixel", NC, None): 1, (COOKIEBOT, NC, None): 1}), 1)


@pytest.mark.parametrize("valeur", ["ignore", "IGNORE"])
def test_GC2_data_cookieconsent_ignore(tmp_path, valeur):
    verifie(tmp_path, [UC_AUTO, f'<script data-cookieconsent="{valeur}" src="{FB}"></script>'],
            Counter({("Meta Pixel", NC, None): 1, (COOKIEBOT, NC, None): 1}), 1)


@pytest.mark.parametrize("uc, traceur_uc", [
    ('<script id="Cookiebot" src="https://consent.cookiebot.com/uc.js" data-cbid="x"></script>', COOKIEBOT),
    ('<script id="Cookiebot" src="https://consent.cookiebot.com/uc.js" data-cbid="x" data-blockingmode="manual"></script>',
     COOKIEBOT),
    ('<script src="https://consent.cookiebot.com.example.com/uc.js" data-blockingmode="auto"></script>', INCONNU),
])
def test_GC3_pas_de_blocage_auto(tmp_path, uc, traceur_uc):
    verifie(tmp_path, [uc, FB_SRC], Counter({("Meta Pixel", NC, None): 1, (traceur_uc, NC, None): 1}), 1)


def test_GC3_fichier_juge_seul(tmp_path):
    code, data = analyser(theme(tmp_path, page(UC_AUTO), snippets={"x.liquid": FB_SRC + "\n"}))
    assert code == 1
    assert Counter((t["fichier"], t["traceur"], t["statut"], t.get("condition")) for t in data["trouvailles"]) == Counter({
        ("layout/theme.liquid", COOKIEBOT, NC, None): 1, ("snippets/x.liquid", "Meta Pixel", NC, None): 1})


def test_GC4_deja_conditionne_par_a_ou_b_sans_condition(tmp_path):
    privacy = "<script>\nwindow.Shopify.customerPrivacy.analyticsProcessingAllowed();\nfbq('init', '1');\n</script>"
    onetrust = f'<script type="text/plain" class="optanon-category-C0004" src="{KLAVIYO}"></script>'
    verifie(tmp_path, [UC_AUTO, privacy, onetrust],
            Counter({("Meta Pixel", C, None): 1, ("Klaviyo", C, None): 1, (COOKIEBOT, NC, None): 1}), 0)


def test_GC4_app_cmp_et_uc_auto_une_seule_condition(tmp_path):
    racine = theme(tmp_path, page(UC_AUTO, FB_SRC), settings=reglages(app(CMP_APP)))
    code, data = analyser(racine)
    assert code == 0
    assert triplets(data) == Counter({("Meta Pixel", C, AUTO): 1, (COOKIEBOT, NC, None): 1})
    code, sortie = lancer(racine)
    ligne = [l for l in sortie.split("\n") if "Meta Pixel" in l]
    assert len(ligne) == 1
    assert ligne[0].endswith(MENTION_AUTO)
    assert "app CMP" not in ligne[0]


def test_GC4_app_cmp_avant_uc_auto_inchange(tmp_path):
    verifie(tmp_path, [FB_SRC, UC_AUTO], Counter({("Meta Pixel", C, APP): 1, (COOKIEBOT, NC, None): 1}), 0,
            settings=reglages(app(CMP_APP)))


def test_GC4_bibliotheques_et_cmp_exclues(tmp_path):
    jquery = '<script src="https://code.jquery.com/jquery-3.6.0.min.js"></script>'
    ot = '<script src="https://cdn.cookielaw.org/scripttemplates/otSDKStub.js" data-domain-script="x"></script>'
    verifie(tmp_path, [UC_AUTO, jquery, ot],
            Counter({(BIBLIOTHEQUE, NC, None): 1, (ONETRUST, NC, None): 1, (COOKIEBOT, NC, None): 1}), 0)


def test_GC5_liquid_mal_ferme_non_analyse(tmp_path):
    code, data = analyser(theme(tmp_path, page(UC_AUTO, "{% if settings.x %}", FB_SRC)))
    assert code == 2
    assert [u["fichier"] for u in data["non_analyses"]] == ["layout/theme.liquid"]
    assert data["trouvailles"] == []


def test_GC6_inline_apres_uc_auto(tmp_path):
    verifie(tmp_path, [UC_AUTO, "<script>\nfbq('init', '1');\n</script>"],
            Counter({("Meta Pixel", C, AUTO): 1, (COOKIEBOT, NC, None): 1}), 0)


def test_GC6_createElement_apres_uc_auto(tmp_path):
    bloc = ("<script>\nvar s = document.createElement('script');\n"
            "s.src = 'https://cdn.example-tracker.com/t.js';\ndocument.head.appendChild(s);\n</script>")
    verifie(tmp_path, [UC_AUTO, bloc], Counter({(INCONNU, C, AUTO): 1, (COOKIEBOT, NC, None): 1}), 0)


def test_GC6_filtre_script_tag_apres_et_avant(tmp_path):
    filtre = f"{{{{ '{FB}' | script_tag }}}}"
    verifie(tmp_path, [UC_AUTO, filtre], Counter({("Meta Pixel", C, AUTO): 1, (COOKIEBOT, NC, None): 1}), 0)
    verifie(tmp_path / "b", [filtre, UC_AUTO], Counter({("Meta Pixel", NC, None): 1, (COOKIEBOT, NC, None): 1}), 1)


# ---------- README ----------

def _section(titre):
    t = (ROOT / "README.md").read_bytes().decode("utf-8")
    assert f"\n## {titre}\n" in t, titre
    return t.split(f"\n## {titre}\n", 1)[1].split("\n## ", 1)[0]


def test_readme_limites_v25():
    limites = _section("Limites connues")
    for mot in ("data-blockingmode", 'type="{{', "CookieYes", "C0002", "snippet", "didomi/html"):
        assert mot in limites, mot


def test_readme_regles_v25():
    readme = (ROOT / "README.md").read_bytes().decode("utf-8")
    for mot in ("cmp_auto_a_verifier", "data-suppressedsrc", "optanon-category-C", "data-usercentrics",
                "_iub_cs_activate", "didomi/javascript", "conditionné par blocage auto Cookiebot (à vérifier)"):
        assert mot in readme, mot
