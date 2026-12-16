"""Critères V2.6 : HA fichiers JavaScript du thème (assets/*.js, assets/*.js.liquid), HB apps posées en bloc de
section (apps_blocs), HC pixels noscript, README.

Chaque test écrit un mini-thème dans tmp_path (octets UTF-8, fins de ligne LF) et lit la sortie du CLI en octets
(UTF-8, CRLF ramenés à LF). Aucun ordre de trouvailles n'est supposé, sauf dans le test de tri (HA).
Les extraits de code sont ceux des pages officielles citées dans le README (entités HTML décodées) ou des
reproductions minimales écrites pour ces tests.
"""
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

from test_recette_v16 import _lignes_tableau_sources

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"
INCONNU = "tiers non identifié"
NON_IDENTIFIE = "Google (balise non identifiée)"
NC, C = "non_conditionne", "conditionne"
AUTO = "cmp_auto_a_verifier"
APP = "app_cmp_a_verifier"
CMP_APP = "hulk-gdpr-cookie-consent-bar"
UUID = "0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0"
CONSENT = "window.Shopify.customerPrivacy.marketingAllowed();"
UC_AUTO = ('<script id="Cookiebot" src="https://consent.cookiebot.com/uc.js" data-cbid="x" '
           'data-blockingmode="auto" type="text/javascript"></script>')

# Partie JavaScript du snippet officiel Meta Pixel (sans balise <script>).
META_JS = """!function(f,b,e,v,n,t,s)
{if(f.fbq)return;n=f.fbq=function(){n.callMethod?
n.callMethod.apply(n,arguments):n.queue.push(arguments)};
if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';
n.queue=[];t=b.createElement(e);t.async=!0;
t.src=v;s=b.getElementsByTagName(e)[0];
s.parentNode.insertBefore(t,s)}(window, document,'script',
'https://connect.facebook.net/en_US/fbevents.js');
fbq('init', '123456');
fbq('track', 'PageView');
"""
META_NOSCRIPT = ('<noscript><img height="1" width="1" style="display:none"\n'
                 '  src="https://www.facebook.com/tr?id=123456&ev=PageView&noscript=1"/></noscript>')
# Snippet officiel Google Tag Manager (partie <head>, sans balise <script>), id écrit avec une variable Liquid.
GTM_JS = """(function(w,d,s,l,i){w[l]=w[l]||[];w[l].push({'gtm.start':
new Date().getTime(),event:'gtm.js'});var f=d.getElementsByTagName(s)[0],
j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;j.src=
'https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);
})(window,document,'script','dataLayer','GTM-{{ settings.gtm_id }}');
"""
GTM_NOSCRIPT = ('<noscript><iframe src="https://www.googletagmanager.com/ns.html?id=GTM-ABCDEFGH" height="0" '
                'width="0" style="display:none;visibility:hidden"></iframe></noscript>')
FONCTION = "function initPixel() {\n  fbq('init', '1');\n  fbq('track', 'PageView');\n}"
TEST_A = "if (window.Shopify.customerPrivacy.analyticsProcessingAllowed()) {\n  initPixel();\n}"

DAWN_JS = """animations.js cart.js cart-disclosure-modal.js cart-disclosure-tooltip.js cart-drawer.js cart-notification.js
constants.js customer.js details-disclosure.js details-modal.js disclosures.js facets.js global.js localization-form.js
magnify.js main-search.js media-gallery.js password-modal.js pickup-availability.js predictive-search.js
price-per-item.js product-form.js product-info.js product-modal.js product-model.js pubsub.js quantity-popover.js
quick-add.js quick-add-bulk.js quick-order-list.js recipient-form.js search-form.js share.js show-more.js
standard-actions-override.js theme-editor.js""".split()


# ---------- outils ----------

def page(*scripts):
    return ("<!doctype html>\n<html>\n<head>\n" + "\n".join(scripts)
            + "\n</head>\n<body>\n{{ content_for_layout }}\n</body>\n</html>\n")


def ecrire(racine, chemin, contenu):
    p = racine / chemin
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(contenu if isinstance(contenu, bytes) else contenu.encode("utf-8"))


def theme(tmp_path, liquid=None, fichiers=None):
    racine = tmp_path / "theme"
    ecrire(racine, "layout/theme.liquid", page() if liquid is None else liquid)
    for chemin, contenu in (fichiers or {}).items():
        ecrire(racine, chemin, contenu)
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


def numero(texte, motif):
    """Numéro (à partir de 1) de la première ligne qui contient `motif`."""
    for i, l in enumerate(texte.split("\n"), 1):
        if motif in l:
            return i
    raise AssertionError(motif)


def reglages(**cles):
    return json.dumps({"current": cles}, ensure_ascii=False, indent=2) + "\n"


def app(handle, bloc="app-embed"):
    return {"type": f"shopify://apps/{handle}/blocks/{bloc}/{UUID}", "settings": {}}


def modele(sections):
    return json.dumps({"sections": sections, "order": list(sections)}, indent=2) + "\n"


# ---------- HA : fichiers JavaScript du thème ----------

def test_HA1_asset_meta_pixel_ligne_de_la_premiere_occurrence(tmp_path):
    texte = "// pixel du thème\n// chargé par le layout\n" + META_JS
    code, data = analyser(theme(tmp_path, fichiers={"assets/tracking.js": texte}))
    assert code == 1
    assert [(t["fichier"], t["ligne"], t["traceur"], t["statut"]) for t in data["trouvailles"]] == [
        ("assets/tracking.js", numero(texte, "fbq('init'"), "Meta Pixel", NC)]
    assert data["trouvailles"][0]["ligne"] > 3


def test_HA2_asset_conditionne_par_customer_privacy(tmp_path):
    code, data = analyser(theme(tmp_path, fichiers={"assets/tracking.js": CONSENT + "\n" + META_JS}))
    assert code == 0
    assert triplets(data) == Counter({("Meta Pixel", C, None): 1})


@pytest.mark.parametrize("texte, statut, code_attendu", [
    (FONCTION + "\n" + TEST_A + "\n", C, 0),
    (FONCTION + "\ninitPixel();\n" + TEST_A + "\n", NC, 1),
    ("fbq('init', '1');\n" + CONSENT + "\n", NC, 1),
    ("// " + CONSENT + "\nfbq('init', '1');\n", NC, 1),
])
def test_HA2_regle_a_des_fonctions_et_des_commentaires(tmp_path, texte, statut, code_attendu):
    code, data = analyser(theme(tmp_path, fichiers={"assets/t.js": texte}))
    assert code == code_attendu
    assert triplets(data) == Counter({("Meta Pixel", statut, None): 1})


def test_HA3_asset_liquid_gtm_avec_variable(tmp_path):
    code, data = analyser(theme(tmp_path, fichiers={"assets/gtm.js.liquid": GTM_JS}))
    assert code == 1
    assert [(t["fichier"], t["traceur"], t["statut"]) for t in data["trouvailles"]] == [
        ("assets/gtm.js.liquid", "GTM", NC)]


def test_HA3_asset_liquid_commentaire_liquid_masque(tmp_path):
    texte = "{% comment %}\nfbq('init', '1');\n{% endcomment %}\n" + GTM_JS
    code, data = analyser(theme(tmp_path, fichiers={"assets/gtm.js.liquid": texte}))
    assert triplets(data) == Counter({("GTM", NC, None): 1})


def test_HA3_asset_js_simple_commentaire_liquid_non_masque(tmp_path):
    texte = "{% comment %}\nfbq('init', '1');\n{% endcomment %}\n"
    code, data = analyser(theme(tmp_path, fichiers={"assets/x.js": texte}))
    assert code == 1
    assert triplets(data) == Counter({("Meta Pixel", NC, None): 1})


def test_HA4_createElement_url_litterale_ligne_de_l_affectation(tmp_path):
    texte = ("(function () {\n  var s = document.createElement('script');\n  s.async = true;\n"
             "  s.src = 'https://static.klaviyo.com/onsite/js/klaviyo.js?company_id=ABC';\n"
             "  document.head.appendChild(s);\n})();\n")
    code, data = analyser(theme(tmp_path, fichiers={"assets/kl.js": texte}))
    assert code == 1
    assert [(t["fichier"], t["ligne"], t["traceur"], t["statut"]) for t in data["trouvailles"]] == [
        ("assets/kl.js", 4, "Klaviyo", NC)]


def test_HA4_url_affectee_deux_fois_ligne_de_la_premiere(tmp_path):
    url = "https://cdn.example-tracker.com/t.js"
    texte = ("var s = document.createElement('script');\nvar a = 1;\nvar b = 2;\nvar c = 3;\n"
             f"s.src = '{url}';\nvar d = 4;\nvar e = 5;\nvar f = 6;\ns.setAttribute('src', '{url}');\n")
    code, data = analyser(theme(tmp_path, fichiers={"assets/t.js": texte}))
    assert [(t["ligne"], t["traceur"], t["url_ou_signature"]) for t in data["trouvailles"]] == [(5, INCONNU, url)]


def test_HA_signature_plusieurs_fois_ligne_de_la_premiere(tmp_path):
    texte = "var a = 1;\nvar b = 2;\nfbq('a');\nvar c = 3;\nvar d = 4;\nvar e = 5;\nfbq('b');\n"
    code, data = analyser(theme(tmp_path, fichiers={"assets/t.js": texte}))
    assert [(t["ligne"], t["traceur"]) for t in data["trouvailles"]] == [(3, "Meta Pixel")]


def test_HA5_assets_de_dawn_v16_2_0_aucune_trouvaille():
    racine = FIXTURES / "e1_dawn_assets"
    assert "v16.2.0" in (racine / "SOURCE.txt").read_text(encoding="utf-8")
    assert (racine / "LICENSE.md").is_file()
    assert sorted(p.name for p in (racine / "assets").iterdir()) == sorted(DAWN_JS)
    code, data = analyser(racine)
    assert code == 0
    assert data["trouvailles"] == []
    assert data["non_analyses"] == []


def test_HA6_fichiers_hors_perimetre_non_lus(tmp_path):
    fbq = "fbq('init', '1');\n"
    racine = theme(tmp_path, fichiers={
        "assets/base.css": fbq, "assets/logo.svg": fbq, "assets/data.json": fbq, "assets/style.css.liquid": fbq,
        "assets/sous-dossier/x.js": fbq, "assets/sous-dossier/y.js.liquid": fbq, "assets/notes.txt": fbq})
    code, data = analyser(racine)
    assert code == 0
    assert data["trouvailles"] == [] and data["non_analyses"] == []


def test_HA7_asset_non_utf8(tmp_path):
    racine = theme(tmp_path, page("<script>\nfbq('init', '1');\n</script>"), {"assets/x.js": b"var a = '\xff\xfe';\n"})
    code, data = analyser(racine)
    assert code == 2
    assert [u["fichier"] for u in data["non_analyses"]] == ["assets/x.js"]
    assert data["non_analyses"][0]["raison"].startswith("encodage invalide")
    assert triplets(data) == Counter({("Meta Pixel", NC, None): 1})
    code, sortie = lancer(racine)
    assert code == 2 and "assets/x.js" in sortie and "non analysé" in sortie


def test_HA7_asset_liquid_mal_ferme(tmp_path):
    code, data = analyser(theme(tmp_path, fichiers={"assets/x.js.liquid": "{% if x %}\nfbq('init', '1');\n"}))
    assert code == 2
    assert [u["fichier"] for u in data["non_analyses"]] == ["assets/x.js.liquid"]
    assert data["non_analyses"][0]["raison"].startswith("Liquid invalide")
    assert data["trouvailles"] == []


def test_HA7_asset_js_simple_liquid_mal_ferme_sans_echec(tmp_path):
    code, data = analyser(theme(tmp_path, fichiers={"assets/x.js": "{% if x %}\nvar a = 1;\n"}))
    assert code == 0
    assert data["trouvailles"] == [] and data["non_analyses"] == []


def test_HA_regle_c_s_applique_aux_assets(tmp_path):
    reglages_app = reglages(blocks={"b0": {"type": f"shopify://apps/{CMP_APP}/blocks/app-embed/{UUID}",
                                           "disabled": False, "settings": {}}})
    racine = theme(tmp_path, fichiers={"assets/t.js": "fbq('init', '1');\n", "config/settings_data.json": reglages_app})
    code, data = analyser(racine)
    assert code == 0
    assert triplets(data) == Counter({("Meta Pixel", C, APP): 1})


def test_HA_regle_d_ne_s_applique_jamais_aux_assets(tmp_path):
    racine = theme(tmp_path, page(UC_AUTO), {"assets/t.js": "fbq('init', '1');\n"})
    code, data = analyser(racine)
    assert code == 1
    assert triplets(data) == Counter({("Meta Pixel", NC, None): 1, ("CMP (Cookiebot)", NC, None): 1})


def test_HA_sortie_triee_par_fichier_ligne_signature(tmp_path):
    racine = theme(tmp_path, page("<script>\nfbq('init', '1');\n</script>"),
                   {"assets/b.js": "fbq('x');\n", "assets/a.js": "var a;\ngtag('config', 'G-X');\nfbq('y');\n"})
    code, data = analyser(racine)
    cles = [(t["fichier"], t["ligne"], t["url_ou_signature"]) for t in data["trouvailles"]]
    assert cles == sorted(cles)
    assert [c[0] for c in cles][:2] == ["assets/a.js", "assets/a.js"] and cles[-1][0] == "layout/theme.liquid"


# ---------- HB : apps posées en bloc de section ----------

def test_HB1_bloc_d_app_dans_un_template(tmp_path):
    bloc = app("judge-me-reviews", "preview_badge")
    racine = theme(tmp_path, fichiers={"templates/product.json": modele({"main": {"type": "main-product",
                                                                                  "blocks": {"b1": bloc}}})})
    code, data = analyser(racine)
    assert code == 0
    assert data["apps_blocs"] == ["judge-me-reviews"]
    assert data["apps_actives"] == []
    assert data["trouvailles"] == []


def test_HB1_code_inchange_avec_trouvaille(tmp_path):
    racine = theme(tmp_path, page("<script>\nfbq('init', '1');\n</script>"),
                   {"templates/product.json": modele({"main": {"type": "x", "blocks": {"b": app("judge-me-reviews")}}})})
    code, data = analyser(racine)
    assert code == 1
    assert data["apps_blocs"] == ["judge-me-reviews"]


def test_HB2_imbrique_groupe_de_sections_et_settings_data(tmp_path):
    imbrique = {"type": "x", "blocks": {"b1": {"type": "group", "blocks": {"b2": app("nested-app")}}}}
    racine = theme(tmp_path, fichiers={
        "templates/index.json": modele({"s1": imbrique}),
        "sections/footer-group.json": modele({"f": {"type": "footer", "blocks": {"b": app("footer-app")}}}),
        "templates/customers/login.json": modele({"l": {"type": "x", "blocks": [app("login-app")]}}),
        "sections/sous/x.json": modele({"s": {"type": "x", "blocks": {"b": app("jamais-lu")}}}),
        "config/settings_data.json": reglages(sections={"hdr": {"type": "header", "blocks": {"a": app("settings-app")}}}),
        "templates/collection.json": modele({"s": {"type": "x", "blocks": {"a": app("nested-app")}}}),
    })
    code, data = analyser(racine)
    assert code == 0
    assert data["apps_blocs"] == ["footer-app", "login-app", "nested-app", "settings-app"]


def test_HB2_current_donne_comme_nom_de_preset(tmp_path):
    settings = json.dumps({"current": "Mon thème", "presets": {"Mon thème": {
        "sections": {"hdr": {"type": "header", "blocks": {"a": app("preset-app")}}}}}})
    code, data = analyser(theme(tmp_path, fichiers={"config/settings_data.json": settings}))
    assert code == 0
    assert data["apps_blocs"] == ["preset-app"]


def test_HB2_commentaire_de_tete_tolere(tmp_path):
    texte = "/*\n * IMPORTANT: auto-generated\n */\n" + modele({"s": {"type": "x", "blocks": {"b": app("entete-app")}}})
    code, data = analyser(theme(tmp_path, fichiers={"templates/product.json": texte}))
    assert code == 0
    assert data["apps_blocs"] == ["entete-app"]


def test_HB2_section_absente_de_order_lue_quand_meme(tmp_path):
    texte = json.dumps({"sections": {"s": {"type": "x", "blocks": {"b": app("hors-order")}}}, "order": []})
    code, data = analyser(theme(tmp_path, fichiers={"templates/product.json": texte}))
    assert data["apps_blocs"] == ["hors-order"]


@pytest.mark.parametrize("section", [
    {"type": "x", "blocks": {"b": {**app("desactivee"), "disabled": True}}},
    {"type": "x", "disabled": True, "blocks": {"b": app("desactivee")}},
    {"type": "x", "blocks": {"parent": {"type": "group", "disabled": True, "blocks": {"b": app("desactivee")}}}},
])
def test_HB3_desactive_non_liste(tmp_path, section):
    code, data = analyser(theme(tmp_path, fichiers={"templates/product.json": modele({"s": section})}))
    assert code == 0
    assert data["apps_blocs"] == []


def test_HB3_handle_cookie_en_bloc_ne_conditionne_rien(tmp_path):
    racine = theme(tmp_path, page("<script>\nfbq('init', '1');\n</script>"),
                   {"templates/product.json": modele({"s": {"type": "x", "blocks": {"b": app("cookie-banner-pro")}}})})
    code, data = analyser(racine)
    assert code == 1
    assert data["apps_blocs"] == ["cookie-banner-pro"]
    assert triplets(data) == Counter({("Meta Pixel", NC, None): 1})


def test_HB4_dawn_aucune_app_en_bloc():
    code, data = analyser(FIXTURES / "e1_dawn")
    assert code == 0
    assert data["apps_blocs"] == []


def test_HB4_cle_toujours_presente_y_compris_en_erreur_globale():
    code, data = analyser(FIXTURES / "c3_no_liquid")
    assert code == 2
    assert data["apps_blocs"] == []


@pytest.mark.parametrize("chemin, contenu, debut_raison", [
    ("templates/index.json", '{"sections": {\n', "JSON invalide"),
    ("templates/index.json", "[]\n", "structure inattendue"),
    ("templates/index.json", "42\n", "structure inattendue"),
    ("templates/index.json", b'{"sections": {"a": "\xff"}}', "encodage invalide"),
    ("sections/header-group.json", "{nope", "JSON invalide"),
    ("templates/customers/login.json", "null", "structure inattendue"),
])
def test_HB5_json_illisible_non_analyse(tmp_path, chemin, contenu, debut_raison):
    racine = theme(tmp_path, page("<script>\nfbq('init', '1');\n</script>"), {chemin: contenu})
    code, data = analyser(racine)
    assert code == 2
    assert [u["fichier"] for u in data["non_analyses"]] == [chemin]
    assert data["non_analyses"][0]["raison"].startswith(debut_raison)
    assert triplets(data) == Counter({("Meta Pixel", NC, None): 1})
    assert data["apps_blocs"] == []


def test_HB5_current_sections_non_objet(tmp_path):
    code, data = analyser(theme(tmp_path, fichiers={"config/settings_data.json": reglages(sections=[])}))
    assert code == 2
    assert [u["fichier"] for u in data["non_analyses"]] == ["config/settings_data.json"]
    assert "current.sections" in data["non_analyses"][0]["raison"]


def test_HB_sortie_texte_apres_les_apps_actives(tmp_path):
    settings = reglages(blocks={"b0": {"type": f"shopify://apps/klaviyo/blocks/app-embed/{UUID}", "disabled": False,
                                        "settings": {}}},
                        sections={"s": {"type": "x", "blocks": {"b": app("zz-app"), "c": app("aa-app")}}})
    code, sortie = lancer(theme(tmp_path, fichiers={"config/settings_data.json": settings}))
    assert code == 0
    assert "apps en bloc (non analysées) : aa-app, zz-app" in sortie
    assert sortie.index("apps actives (non analysées) : klaviyo") < sortie.index("apps en bloc (non analysées)")


def test_HB_sortie_texte_rien_si_vide(tmp_path):
    code, sortie = lancer(theme(tmp_path))
    assert "apps en bloc" not in sortie


# ---------- HC : pixels noscript ----------

def balise_noscript(src, balise="img"):
    return f'<noscript><{balise} src="{src}"></{balise}></noscript>' if balise == "iframe" else \
        f'<noscript><img src="{src}"></noscript>'


def test_HC1_snippet_meta_complet(tmp_path):
    snippet = "<script>\n" + CONSENT + "\n" + META_JS + "</script>\n" + META_NOSCRIPT
    code, data = analyser(theme(tmp_path, page(snippet)))
    assert code == 1
    assert triplets(data) == Counter({("Meta Pixel", C, None): 1, ("Meta Pixel", NC, None): 1})
    nc = [t for t in data["trouvailles"] if t["statut"] == NC][0]
    assert nc["url_ou_signature"].startswith("https://www.facebook.com/tr?")


def test_HC2_snippet_gtm_du_body(tmp_path):
    liquid = ("<!doctype html>\n<html>\n<head>\n</head>\n<body>\n<!-- Google Tag Manager (noscript) -->\n"
              + GTM_NOSCRIPT + "\n<!-- End Google Tag Manager (noscript) -->\n{{ content_for_layout }}\n</body>\n</html>\n")
    code, data = analyser(theme(tmp_path, liquid))
    assert code == 1
    assert [(t["traceur"], t["statut"], t["ligne"], t["url_ou_signature"]) for t in data["trouvailles"]] == [
        ("GTM", NC, numero(liquid, "<noscript><iframe"), "https://www.googletagmanager.com/ns.html?id=GTM-ABCDEFGH")]


@pytest.mark.parametrize("src, traceur", [
    ("https://www.facebook.com/tr?id=1&ev=PageView&noscript=1", "Meta Pixel"),
    ("HTTPS://WWW.FACEBOOK.COM/TR?id=1", "Meta Pixel"),
    ("//www.facebook.com/tr?id=1", "Meta Pixel"),
    ("https://www.facebook.com/trending", INCONNU),
    ("https://ct.pinterest.com/v3/?tid=YOUR_TAG_ID&event=init&noscript=1", "Pinterest"),
    ("https://CT.Pinterest.COM/v3/?tid=1", "Pinterest"),
    ("https://www.googletagmanager.com/ns.html?id=GTM-ABC", "GTM"),
    ("https://WWW.GoogleTagManager.com/ns.html?id=GTM-ABC", "GTM"),
    ("https://www.googletagmanager.com/ns.html?id=GT-ABC", NON_IDENTIFIE),
    ("https://www.googletagmanager.com/ns.html?id=G-ABC", NON_IDENTIFIE),
    ("https://www.googletagmanager.com/ns.html?id=GTM-{{ settings.x }}", NON_IDENTIFIE),
    ("https://www.googletagmanager.com/ns.html", NON_IDENTIFIE),
    ("https://px.ads.linkedin.com/collect/?pid=1&fmt=gif", INCONNU),
    ("https://ad.doubleclick.net/ddm/activity/src=1;type=x;cat=y", INCONNU),
])
def test_HC_nommage_des_pixels_noscript(tmp_path, src, traceur):
    code, data = analyser(theme(tmp_path, page(balise_noscript(src))))
    assert code == 1
    assert [(t["traceur"], t["statut"], t["url_ou_signature"]) for t in data["trouvailles"]] == [(traceur, NC, src)]
    assert "condition" not in data["trouvailles"][0]


def test_HC_forme_balise_majuscules_et_deux_balises_ligne_de_la_balise(tmp_path):
    liquid = page("<NOSCRIPT>", '<IMG SRC="https://px.ads.linkedin.com/collect/?pid=1">',
                  '<IFRAME SRC="https://www.googletagmanager.com/ns.html?id=GTM-ABC"></IFRAME>', "</NOSCRIPT>")
    code, data = analyser(theme(tmp_path, liquid))
    assert code == 1
    assert sorted((t["ligne"], t["traceur"]) for t in data["trouvailles"]) == [
        (numero(liquid, "<IMG"), INCONNU), (numero(liquid, "<IFRAME"), "GTM")]


@pytest.mark.parametrize("script", [
    '<noscript><img src="{{ image | image_url }}"></noscript>',
    '<noscript><img src="https://cdn.shopify.com/s/files/1/0001/x.png"></noscript>',
    '<noscript><img src="/relatif.png"></noscript>',
    '<noscript><img src="data:image/gif;base64,R0lGODlhAQABAAAAACw="></noscript>',
    '<img src="https://www.facebook.com/tr?id=1&ev=PageView&noscript=1">',
    '<!-- <noscript><img src="https://www.facebook.com/tr?id=1"></noscript> -->',
    '{% comment %}<noscript><img src="https://www.facebook.com/tr?id=1"></noscript>{% endcomment %}',
    '<noscript><link rel="stylesheet" href="https://example.com/a.css"></noscript>',
])
def test_HC4_rien(tmp_path, script):
    code, data = analyser(theme(tmp_path, page(script)))
    assert code == 0
    assert data["trouvailles"] == []


def test_HC5_app_cmp_ne_conditionne_pas_un_pixel_noscript(tmp_path):
    settings = reglages(blocks={"b0": {"type": f"shopify://apps/{CMP_APP}/blocks/app-embed/{UUID}",
                                       "disabled": False, "settings": {}}})
    racine = theme(tmp_path, page(META_NOSCRIPT, "<script>\nfbq('init', '1');\n</script>"),
                   {"config/settings_data.json": settings})
    code, data = analyser(racine)
    assert code == 1
    assert triplets(data) == Counter({("Meta Pixel", NC, None): 1, ("Meta Pixel", C, APP): 1})


def test_HC5_uc_js_auto_ne_conditionne_pas_un_pixel_noscript(tmp_path):
    racine = theme(tmp_path, page(UC_AUTO, META_NOSCRIPT, "<script>\nfbq('init', '1');\n</script>"))
    code, data = analyser(racine)
    assert code == 1
    assert triplets(data) == Counter({("Meta Pixel", NC, None): 1, ("Meta Pixel", C, AUTO): 1,
                                      ("CMP (Cookiebot)", NC, None): 1})


def test_HC6_noscript_dans_un_if_liquid_reste_non_conditionne(tmp_path):
    code, data = analyser(theme(tmp_path, page("{% if settings.pixel %}", META_NOSCRIPT, "{% endif %}")))
    assert code == 1
    assert triplets(data) == Counter({("Meta Pixel", NC, None): 1})


def test_HC6_liquid_mal_ferme_non_analyse(tmp_path):
    code, data = analyser(theme(tmp_path, page("{% if settings.pixel %}", META_NOSCRIPT)))
    assert code == 2
    assert data["trouvailles"] == []
    assert [u["fichier"] for u in data["non_analyses"]] == ["layout/theme.liquid"]


def test_HC_pas_de_noscript_dans_les_assets(tmp_path):
    code, data = analyser(theme(tmp_path, fichiers={"assets/x.js.liquid": META_NOSCRIPT + "\n", "assets/y.js": META_NOSCRIPT}))
    assert code == 0
    assert data["trouvailles"] == []


# ---------- README ----------

def _readme():
    return (ROOT / "README.md").read_bytes().decode("utf-8")


def _section(titre):
    t = _readme()
    assert f"\n## {titre}\n" in t, titre
    return t.split(f"\n## {titre}\n", 1)[1].split("\n## ", 1)[0]


def _lignes_tableau_noscript():
    lignes = _readme().splitlines()
    for i, l in enumerate(lignes):
        cellules = [c.strip() for c in l.strip().strip("|").split("|")]
        if l.strip().startswith("|") and cellules[:3] == ["Traceur", "Motif noscript", "Source officielle"]:
            rows = []
            for suite in lignes[i + 2:]:
                if not suite.strip().startswith("|"):
                    break
                rows.append([c.strip() for c in suite.strip().strip("|").split("|")])
            return rows
    raise AssertionError("tableau « Traceur | Motif noscript | Source officielle » absent du README")


def test_README_tableau_des_motifs_noscript():
    rows = {r[0]: r for r in _lignes_tableau_noscript()}
    assert set(rows) == {"Meta Pixel", "GTM", "Pinterest"}
    sources = {r[0]: " ".join(r[1:]) for r in _lignes_tableau_sources()}
    motifs = {"Meta Pixel": "facebook.com/tr", "GTM": "googletagmanager.com/ns.html", "Pinterest": "ct.pinterest.com"}
    for nom, r in rows.items():
        assert len(r) == 3, nom
        assert motifs[nom] in r[1], nom
        urls = re.findall(r"https://[^\s)]+", r[2])
        assert len(urls) == 1, nom
        assert urls[0] in sources[nom], nom  # même URL que le tableau des sources officielles des traceurs
        assert re.search(r"\(.+\)", r[2]), f"{nom} : date ou « date non affichée » attendue"


def test_README_regles_v26():
    readme = _readme()
    for mot in ("assets/*.js", "*.js.liquid", "apps_blocs", "apps en bloc (non analysées)", "<noscript>",
                "templates/**/*.json", "sections/*.json", "current.sections"):
        assert mot in readme, mot
    assert "Le pixel `<noscript>` (`ct.pinterest.com`) n'est pas analysé" not in readme
    assert "pixels en balise `noscript`, app blocks de sections, `assets/*.js`" not in readme


def test_README_limites_v26():
    limites = _section("Limites connues")
    for phrase in ("jugé même s'il n'est chargé nulle part", "(d) ne s'applique jamais aux assets",
                   "Le code des apps en bloc n'est jamais analysé", "absente de `order`", "LinkedIn", "doubleclick"):
        assert phrase in limites, phrase


def test_README_codes_de_sortie_v26():
    codes = _section("Codes de sortie")
    assert "JSON de template" in codes and "asset" in codes
